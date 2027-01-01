"""Tech Lounge Tweaks - native window, web UI.

The UI is HTML/CSS rendered by the WebView2 runtime that ships with
Windows 11. Every bit of the logic below is the same backend the previous
build used - only the presentation layer changed.
"""

import sys

if __name__ == "__main__" and sys.argv[1:2] == ["--hardware"]:
    from hardware_access import entry
    sys.exit(entry(sys.argv[2:]))

# The tray starts the same executable for short, windowless jobs. Let each
# worker load only the modules it needs, before importing the desktop host.
if __name__ == "__main__" and sys.argv[1:2] == ["--companion-worker"]:
    from companion_worker import entry
    sys.exit(entry(sys.argv[2:]))

import ctypes
import threading
from contextlib import nullcontext


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin():
    import subprocess
    args = sys.argv[1:] if getattr(sys, 'frozen', False) else sys.argv
    ctypes.windll.shell32.ShellExecuteW(
        None, 'runas', sys.executable, subprocess.list2cmdline(args), None, 1)


# Direct launches used to load the whole desktop host twice. The tray
# requests elevation at launch and short companion jobs have already exited.
if __name__ == "__main__" and getattr(sys, "frozen", False) and not is_admin():
    relaunch_as_admin()
    sys.exit(0)

# Start loading the CLR while Python imports the dashboard. All GUI work,
# including the WinForms and WebView2 setup, remains on the UI thread.
_runtime = None
if __name__ == "__main__" and getattr(sys, "frozen", False):
    _runtime = threading.Thread(target=__import__, args=("clr",))
    _runtime.start()

import functools
import re
import os
import json
import math
import time
import traceback
import tempfile
from concurrent.futures import Future, ThreadPoolExecutor

# Establish monitor-aware coordinates and native cursor scaling before UI imports.
if sys.platform == 'win32':
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

import webview

import apps
import bootparse
import nvprofile
import graphics_profiles
import nv_display
import nv_video
import nv_bench
import subprocess
import tuning
import cleanup
import drivers
import driver_updates
import nettest
import sysinfo
import startup_summary
import virt
import debloat
import tweak_undo
import defender_remover
from updates import UpdateManager
import companion_signals
from tool_windows import FloatingTools
from windows_setup import WindowsSetup
from package_layout import log_path, hide_support_folders
from ui_assets import serve_ui
from tweaks_engine import build_tweaks, CATEGORY_ORDER, run, ps

ICON_FOR = {
    "Performance": "bolt", "Graphics": "gpu", "GPU": "gpu",
    "Networking": "net", "Power": "bolt", "Advanced": "cpu",
    "System": "wrench", "Privacy": "shield", "Explorer & UI": "folder",
}


def here(*parts):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


# --------------------------------------------------------------------------
# Diagnostics
# --------------------------------------------------------------------------

def _log_path():
    return log_path()


LOGFILE = _log_path()
_loglock = threading.Lock()


def log(msg):
    try:
        with _loglock:
            with open(LOGFILE, "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception:
        pass


def traced(fn):
    """Log every bridge call and never let an exception cross into JS.

    A raised exception rejects the JS promise, which the front end could
    only see as a null - so failures looked like nothing happening.
    """
    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        t0 = time.time()
        private = ('install_device_driver', 'uninstall_device_driver', 'backup_device_driver',
                   'rollback_device_driver', 'restore_saved_tweak', 'folder_compression', 'save_play_settings',
                   'graphics_edit', 'graphics_read', 'graphics_review', 'graphics_tools', 'restore_group')
        logged_args = () if fn.__name__ in private else args
        log(f"-> {fn.__name__}{logged_args!r}")
        activity = getattr(self, '_activity_lock', None)
        tracked = activity is not None and fn.__name__ not in ('updates_status', 'active_jobs', 'updates_restart', 'close')
        if tracked:
            with activity:
                if self._auto_restart_committed:
                    return {'ok': False, 'message': 'Restarting to finish the app update.'}
                self._active_calls += 1
        try:
            out = fn(self, *args, **kwargs)
            log(f"<- {fn.__name__} ok in {time.time() - t0:.1f}s")
            return out
        except Exception:
            tb = traceback.format_exc()
            log(f"!! {fn.__name__} FAILED after {time.time() - t0:.1f}s\n{tb}")
            return {"__error__": tb.strip().splitlines()[-1], "trace": tb}
        finally:
            if tracked:
                with activity:
                    self._active_calls -= 1
    return wrapper


class Api:
    def save_dashboard_list(self, name, items):
        return startup_summary.save_list(name, items)

    @traced
    def companion_theme(self, value=None):
        from companion_worker import theme
        return theme(value)

    @traced
    def companion_motion(self, quiet):
        import winreg
        if not isinstance(quiet, bool):
            raise ValueError("Expected a Reduce motion switch value")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\TechLoungeTweaks') as key:
            winreg.SetValueEx(key, 'ReduceMotion', 0, winreg.REG_SZ, '1' if quiet else '0')

    def __init__(self):
        self._hardware = None
        self._close_in_progress = False
        self._updates = UpdateManager()
        self._cache_review = None
        self._cache_lock = threading.Lock()
        self._compression = None
        self._auto_restart_lock = threading.Lock()
        self._activity_lock = threading.Lock()
        self._active_calls = 0
        self._auto_restart_committed = False
        self._startup_updates_ready = False
        self._startup_started = False
        self._tool_launch_lock = threading.Lock()
        self._floating_tools = FloatingTools(self._tool_visibility, self._return_tool_focus)
        self._debloat_run_lock = threading.Lock()
        self._windows_setup = WindowsSetup(here("vendor", "mas"))
        self._tweaks_cache = None
        self._tlock = threading.Lock()
        self._window = None
        self._locked = set()
        self._applied = set()
        self._cache = {}
        self._cachelock = threading.Lock()
        self._nv_checked = 0.0      # when the NVIDIA state was last verified
        self._nv_scanning = False
        self._running = {}          # key -> Popen, for cancellable tasks
        self._busy = set()          # guards double-clicks
        # Long-running jobs (SFC, DISM, disk check, driver download, boot,
        # restore point). Kept server-side so the UI can leave the tab and
        # come back to find the job still running with its live progress.
        self._jobs = {}             # key -> job dict
        self._jobslock = threading.Lock()
        self._dl_cancel = set()     # driver-download job keys asked to cancel
        self._device_updates = driver_updates.DriverUpdates()

    # NOTE: deliberately a private method, NOT a @property.
    #
    # pywebview builds its JS bridge with `for name in dir(api): getattr(api, name)`.
    # Every public property is therefore EVALUATED while the bridge is being
    # injected. As a property, this ran build_tweaks() - which shells out to
    # PowerShell for GPU detection - on the injection thread. If that was slow
    # or hung, window.pywebview.api was never created: the window rendered but
    # no bridge call ever reached Python. Keeping it underscored means dir()
    # skips it and nothing expensive runs during injection.
    def _warm_tweaks(self):
        # Overlap the two display-only cache reads with WebView startup.
        # Never wait for this worker or its hardware scan on the first frame.
        self._first_view = (startup_summary.load_tweaks(), startup_summary.load())
        try:
            self._tweaks()
            log("tweaks: built")
        except Exception:
            log("tweaks: build FAILED\n" + traceback.format_exc())

    def _tweaks(self):
        with self._tlock:
            if self._tweaks_cache is None:
                self._tweaks_cache = {t.key: t for t in build_tweaks()}
            return self._tweaks_cache

    # ---------------------------------------------------------- window
    # Driven through Win32 rather than pywebview's own helpers: those run on
    # pywebview's thread and were not reliably reaching the native window.
    def _hwnd(self):
        # The actual instance handle; title searches can target another build.
        try:
            return self._window.native.Handle.ToInt64() or None
        except Exception:
            return None

    def _begin_native_drag(self, hit=2):
        from ctypes import wintypes
        user=ctypes.WinDLL('user32',use_last_error=True)
        user.GetAsyncKeyState.argtypes=[ctypes.c_int]
        user.GetAsyncKeyState.restype=ctypes.c_short
        user.GetCursorPos.argtypes=[ctypes.POINTER(wintypes.POINT)]
        user.SendMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
        user.SendMessageW.restype=ctypes.c_ssize_t
        hwnd=self._hwnd()
        # A quick click/release must not leave Windows in a sticky move loop.
        if not hwnd or not user.GetAsyncKeyState(1)&0x8000:
            return
        point=wintypes.POINT()
        if not user.GetCursorPos(ctypes.byref(point)):
            return
        position=(point.x&0xffff)|((point.y&0xffff)<<16)
        # This runs on the owning WinForms UI thread, so ReleaseCapture releases
        # the WebView's mouse capture before starting Windows' native move loop.
        user.ReleaseCapture()
        user.SendMessageW(hwnd,0x00A1,hit,position)  # WM_NCLBUTTONDOWN / HTCAPTION

    @traced
    def start_drag(self):
        if not self._hwnd():
            return False
        from System import Action
        # Never run the modal native move loop on a pywebview API worker thread.
        self._window.native.BeginInvoke(Action(self._begin_native_drag))
        return True

    @traced
    def start_resize(self, edge):
        hits = {'w':10, 'e':11, 'n':12, 'nw':13, 'ne':14, 's':15, 'sw':16, 'se':17}
        if edge not in hits or not self._hwnd():
            return False
        from System import Action
        self._window.native.BeginInvoke(Action(lambda: self._begin_native_drag(hits[edge])))
        return True

    def _set_window_state(self, action):
        from System import Action
        from System.Windows.Forms import FormWindowState
        native=self._window.native
        def apply():
            if getattr(self, '_native_frame', None):
                self._native_frame.change_state(action)
                return
            if action=='minimize':
                native.WindowState=FormWindowState.Minimized
            else:
                native.WindowState=(FormWindowState.Normal if native.WindowState==FormWindowState.Maximized
                                    else FormWindowState.Maximized)
        native.BeginInvoke(Action(apply))
        return True

    @traced
    def minimize(self):
        return self._set_window_state('minimize')

    @traced
    def maximize(self):
        return self._set_window_state('maximize')

    def _exit_from_tray(self):
        # Keep system operations and save prompts safe. Cancel downloads we
        # own, then close every floating window via the normal shutdown path.
        if hasattr(self, '_device_updates'):
            self._device_updates.stop_scan()
        while True:
            active = [job for job in self.active_jobs() if job.get('state') == 'running']
            for job in active:
                if job.get('kind') == 'driver':
                    self._dl_cancel.add(job['key'])
            setup = getattr(self._windows_setup, '_process', None)
            if (not active and not self._busy and not defender_remover.is_running()
                    and not getattr(getattr(self, '_compression', None), 'changing_system', False)
                    and not self._updates.status()['busy'] and (not setup or setup.poll() is not None)):
                break
            time.sleep(.25)
        self.close()

    def _on_closing(self):
        if getattr(self, '_shutdown_complete', False):
            return True
        self.close()
        return False  # Native X / Alt+F4 must use the same asynchronous shutdown.

    @traced
    def close(self):
        if nv_bench.LOCK.locked():
            return {'ok': False, 'message': 'Wait for the NVIDIA capture to finish.'}
        if getattr(getattr(self, '_compression', None), 'changing_system', False):
            return {'ok': False, 'message': 'Windows is still working. You can minimise the app until it finishes.'}
        if defender_remover.is_running():
            return {'ok': False, 'message': 'Wait for the Defender removal to finish before closing the app.'}
        if not self._window:
            return {'ok': False, 'message': 'Window is not ready.'}
        controller = getattr(self, '_device_updates', None)
        with controller.lock if controller else threading.Lock():
            if getattr(self, '_close_in_progress', False):
                return {'ok': True}
            if controller and controller.action in ('install', 'uninstall', 'backup', 'rollback'):
                return {'ok': False, 'message': 'Wait for Windows to finish the driver operation.'}
            with nv_display.LOCK:
                self._close_in_progress = True
                try:
                    nv_display.stop()
                except (OSError, ValueError) as exc:
                    log('Check display after shutdown: ' + str(exc))
            if controller:
                controller.cancel.set()
                controller.cancel_refresh()
        def destroy():
            try:
                folders = getattr(self, '_compression', None)
                if folders:
                    folders.stop.set()
                    with folders.lock:  # Let Windows finish the current file and commit its undo record.
                        pass
                tools=getattr(self,'_floating_tools',None)
                with getattr(self,'_tool_launch_lock',threading.Lock()):
                    closed = not tools or tools.shutdown()
                if not closed:
                    self._window.evaluate_js("banner('A tool is waiting to close. Finish its save or busy prompt, then close TechLoungeTweaks again.')")
                    return
                # Visual feedback is optional and must never prevent shutdown.
                if not getattr(self, '_native_frame', None):
                    try:
                        delay = self._window.evaluate_js('typeof prepareWindowClose === "function" ? prepareWindowClose() : 0')
                        if isinstance(delay, (int, float)) and 0 < delay <= 200:
                            time.sleep(delay / 1000)
                    except Exception:
                        pass
                if getattr(self, '_hardware', None):
                    self._hardware.close()
                self._shutdown_complete=True
                if getattr(self, '_updates', None):
                    self._updates.stop_automatic()
                # Post the close to WinForms instead of synchronously invoking
                # it from a timer while the WebView bridge is still unwinding.
                from System import Action
                def finish():
                    if getattr(self, '_native_frame', None):
                        self._native_frame.close(self._window.native)
                    else:
                        self._window.native.Close()
                self._window.native.BeginInvoke(Action(finish))
            except Exception:
                self._shutdown_complete=False
                log('close failed\n' + traceback.format_exc())
            finally:
                if not getattr(self, '_shutdown_complete', False) and getattr(self, '_updates', None):
                    self._updates.reopen_version = None
                    self._updates._set(restarting=False)
                    self._auto_restart_committed = False
                self._close_in_progress=False
        # Keep save/tool checks and shutdown off the bridge thread.
        threading.Thread(target=destroy, daemon=True).start()
        return {'ok': True}

    # ---------------------------------------------------------- tweaks
    def _payload(self, t):
        return {
            "key": t.key, "name": t.name, "desc": t.desc,
            "category": t.category, "warning": t.warning,
            "icon": ICON_FOR.get(t.category, "cpu"),
            "restart": t.needs_restart,
            "applied": None if t.error else t.key in getattr(self, "_applied", set()),
            "locked": False,
        }

    @traced
    def scan(self):
        with tweak_undo.LOCK:
            return self._scan_locked()

    _maintenance = None  # Only the running dashboard records changes.
    _history = None

    def _record(self, label, changes=None, restart=False, shutdown=False, reasons=()):
        if self._maintenance:
            self._maintenance.record(label, changes, restart, shutdown, reasons)

    def _can_undo(self):
        return any(t.undo.records for t in (getattr(self, '_tweaks_cache', None) or {}).values())

    def maintenance_summary(self):
        if not self._maintenance:
            return None
        result = self._maintenance.summary()
        result["undo"] = self._can_undo()
        switches = getattr(self, '_tweaks_cache', None)
        if switches:
            result['savedSupport'] = sum(bool(t.history_fields) for t in switches.values())
            result['totalSwitches'] = len(switches)
        return result

    def health_readings(self):
        # A read-only sample must not block closing or write to the log every five seconds.
        import health_readings
        try:
            return health_readings.snapshot()
        except (OSError, ValueError):
            return None

    def hardware(self, action, key='', value=None):
        from hardware_session import Session
        with self._cache_lock:
            if self._close_in_progress:
                return {'error':'The dashboard is closing.'}
            if self._hardware is None:
                self._hardware = Session()
        try:
            return self._hardware.run(self, action, key, value)
        except ValueError as exc:
            return {'error':str(exc)}
        except FileExistsError:
            return {'error':'Choose a new file. Existing files are kept.'}
        except Exception as exc:
            log('Inspector read failed: ' + type(exc).__name__)
            return {'error':'Windows could not finish this request. Check access and scan again.'}

    def health_devices(self):
        # Read only the local status. Refreshing the driver's full inventory
        # here would invalidate selections in an open update session.
        import device_inventory
        import maintenance
        try:
            rows = device_inventory.devices()
        except OSError:
            return None
        problems = [device_inventory.device_name(d) for d in rows if maintenance.device_problem(d)]
        missing = [device_inventory.device_name(d) for d in rows if d.get('problem') == 24]
        if not any(type(d.get('problem')) is int for d in rows):
            return None
        if self._maintenance:
            self._maintenance.device_errors = len(problems)
        return {'problems': problems, 'missing': missing}

    def _tracked(self):
        from tweaks_engine import retired_priority
        retired = retired_priority()
        return {**self._tweaks(), retired.key: retired}

    @traced
    def tuning_report(self):
        with tweak_undo.LOCK:
            report = tuning.report(self._tracked().values())
            try:
                report['tray'] = companion_signals.available('Play')
            except ImportError:
                report['tray'] = False
            return report

    @traced
    def save_play_settings(self, data):
        try:
            config = tuning.validate(data)
            tuning.save('PlaySettings', json.dumps(config))
            try:
                companion_signals.signal('Play')
            except (OSError, ImportError):
                pass
            return {'ok': True, 'config': config}
        except (ValueError, OSError) as exc:
            return {'ok': False, 'message': str(exc)}

    @traced
    def select_game(self):
        paths = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False,
                                               file_types=('Game executable (*.exe)',))
        return os.path.basename(paths[0]) if paths else None

    @traced
    def graphics_read(self, exe):
        try:
            profile = graphics_profiles.inspect(exe)
            profile['baseline'] = nvprofile.baseline(profile)
            return profile
        except (OSError, ValueError) as exc:
            return {'message': str(exc)}

    @traced
    def graphics_review(self, exe, revision, edits, undo=False):
        try:
            return graphics_profiles.review(exe, revision, edits, undo)
        except (ValueError, OSError) as exc:
            return {'message': str(exc)}

    @traced
    def graphics_edit(self, exe, revision, edits, undo=False, approved=None):
        if not isinstance(approved, dict) or not approved:
            return {'ok': False, 'message': 'Review changes before saving.'}
        if not is_admin():
            return {'ok': False, 'message': 'Open Tech Lounge as administrator.'}
        try:
            count = graphics_profiles.apply(exe, revision, edits, undo, approved)
        except (OSError, ValueError) as exc:
            return {'ok': False, 'message': str(exc)}
        finally:
            self._nv_drop_cache()
        self._record('NVIDIA · ' + (exe or 'Global') + f' · {count} verified')
        return {'ok': True, 'message': f'Verified {count} changes. Restart the game to use them.'}

    @traced
    def graphics_tools(self, action, data):
        if not isinstance(data, dict) or getattr(self, '_close_in_progress', False):
            return {'ok': False, 'message': 'Open the Control Centre and try again.'}
        try:
            return {'ok': True, 'result': self._graphics_tool(action, data)}
        except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            return {'ok': False, 'message': str(exc)}

    def _graphics_tool(self, action, data):
        from pathlib import Path
        exe = data.get('exe', '')
        if action == 'library':
            return nvprofile.library()
        if action == 'hardware':
            return nv_bench.hardware()
        if action == 'runs':
            return nv_bench.history(exe)
        if action == 'capture':
            return nv_bench.capture(exe, data['seconds'])
        if action == 'video':
            return nv_video.status()
        if action == 'videoSave':
            if not is_admin():
                raise ValueError('Open as administrator to save video settings.')
            return nv_video.apply(data['revision'], data['edits'], data['undo'])
        if action == 'displays':
            return nv_display.status()
        if action in ('preview','finish','arm','stop'):
            with nv_display.LOCK:
                if self._close_in_progress:
                    raise ValueError('The dashboard is closing.')
                if action == 'preview':
                    return nv_display.preview(data['id'], data['field'], data['before'], data['value'])
                if action == 'finish':
                    return nv_display.finish(data['token'], data['keep'] is True)
                if action == 'arm':
                    nv_display.arm(data['id'], exe, data['enable'])
                else:
                    nv_display.stop()
                return nv_display.status()
        if action == 'app':
            if not nv_bench.APP.is_file():
                raise ValueError('NVIDIA app is not installed.')
            with drivers._verified(nv_bench.APP, 'NVIDIA'):
                os.startfile(str(nv_bench.APP))
            return 'Opened NVIDIA app.'
        if action == 'windows':
            os.startfile('ms-settings:display')
            return 'Opened Windows Display settings.'
        if action == 'csv':
            exe = graphics_profiles.executable(exe)
            paths = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False,
                                                   file_types=('PresentMon CSV (*.csv)',))
            if not paths:
                return None
            with open(paths[0], 'rb') as stream:
                raw = stream.read(32*1024*1024+1)
            if len(raw)>32*1024*1024:
                raise ValueError('Choose a capture under 32 MB.')
            with nv_bench.LOCK:
                return nv_bench.record(exe, raw.decode('utf-8-sig','replace'), None, None, 'CSV')
        if action in ('import','export','baseline'):
            profile = graphics_profiles.inspect(exe)
            if profile['revision'] != data['revision']:
                raise ValueError('This profile has changed. Reload before continuing.')
            if action == 'baseline':
                return nvprofile.baseline(profile, True)
            if action == 'import':
                paths = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False,
                                                       file_types=('NVIDIA profile (*.nip)',))
                if paths:
                    with open(paths[0], 'rb') as stream:
                        return nvprofile.import_nip(stream.read(4*1024*1024+1),profile)
                return None
            xml = nvprofile.export_nip(profile)
            paths = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename='TechLounge.nip',
                                                   file_types=('NVIDIA profile (*.nip)',))
            if paths:
                path = Path(paths[0] if isinstance(paths, (tuple,list)) else paths)
                if path.suffix.lower() != '.nip':
                    raise ValueError('Choose a new .nip file.')
                with path.open('xb') as stream:
                    stream.write(xml)
                return 'Exported supported custom overrides.'
            return None
        raise ValueError('Unknown Control Centre action.')

    @traced
    def restore_group(self, tokens, competitive):
        if type(competitive) is not bool or not isinstance(tokens, dict) or not tokens or len(tokens) > 100:
            return {'ok': False, 'message': 'Choose saved changes to restore.'}
        with tweak_undo.LOCK:
            if competitive:
                valid = {r['key']: r['restore'] for r in self.tuning_report()['rows'] if r['restore']}
            else:
                valid = {r['key']: r['id'] for r in self.saved_tweaks()}
            skipped = []
            for key, token in tokens.items():
                if (key not in valid or token != valid[key]
                        or not self.restore_saved_tweak(key, token).get('ok')):
                    skipped.append(key)
            return {'ok': not skipped, 'skipped': skipped,
                    'message': f'Restored {len(tokens)-len(skipped)} of {len(tokens)}. '
                               + ('Review skipped settings in Monitor.' if skipped else 'Check PC status for restart advice.')}

    @traced
    def saved_tweaks(self):
        with tweak_undo.LOCK:
            return self._history.available(self._tracked().values()) if self._history else []

    @traced
    def restore_saved_tweak(self, key, token):
        if not self._history or not is_admin():
            return {'ok': False, 'message': 'Open Tech Lounge as administrator to undo this change.'}
        with tweak_undo.LOCK:
            t = self._tracked().get(key) if isinstance(key, str) else None
            try:
                if not t or not self._history.restore(t, token):
                    return {'ok': False, 'message': 'This setting changed. Review it again in Tweaks.'}
            except OSError:
                return {'ok': False, 'message': 'Windows could not restore this switch. Check it in Tweaks.'}
            verified = self._read_tweak(t)
            if verified is True and key in self._tweaks():
                self._applied.add(key)
            else:
                self._applied.discard(key)
            self._save_tray_count()
            self._record('Undid ' + t.name, {key: verified}, restart=t.needs_restart, reasons=[t.name])
            return {'ok': True, 'applied': verified, 'message': 'Restored the previous setting.' +
                    (' Restart Windows to finish.' if t.needs_restart else '')}

    def _scan_locked(self):
        """Run every detection check in parallel.

        Serially this took ~15 s - most checks shell out to PowerShell, and
        that blocked the UI thread hard enough for Windows to show the
        'not responding' dialog.
        """
        tweaks = list(self._tweaks().values())
        with ThreadPoolExecutor(max_workers=12) as pool:
            readings = list(pool.map(self._read_tweak, tweaks))
        self._applied = {t.key for t, value in zip(tweaks, readings) if value is True}
        self._locked = set()
        payload = [dict(self._payload(t), applied=value) for t, value in zip(tweaks, readings)]
        self._scan_complete = True
        if self._maintenance:
            self._maintenance.scan(payload)
        self._save_tray_count(payload)
        return payload

    def _save_tray_count(self, payload=None):
        # The tray reads a verified count on open. It never launches a scan of its own.
        if not getattr(self, '_scan_complete', False):
            return
        if self._history:
            try:
                tuning.publish(self._tracked().values())
            except OSError as exc:
                log(f'Tray monitoring unavailable: {exc}')
        # A stale dashboard closing later must not overwrite a newer scan.
        startup_summary.save_tweaks(payload if payload is not None else
                                    [self._payload(t) for t in self._tweaks().values()])
        try:
            import winreg
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\TechLoungeTweaks') as key:
                winreg.SetValueEx(key, 'TweakCount', 0, winreg.REG_SZ,
                                  f'{len(self._applied)} of {len(self._tweaks())} tweaks applied')
        except OSError:
            pass

    @traced
    def reveal(self):
        """Reveal only after Home has been laid out and painted by WebView2."""
        if self._window:
            self._window.show()
            _close_splash()
        # Hardware reads and tool discovery can block the first WinForms show.
        # Start them once, only after Overview is visible.
        with self._activity_lock:
            if self._startup_started or getattr(self, '_close_in_progress', False):
                return True
            self._startup_started = True
        threading.Thread(target=self._background_start, daemon=True).start()
        self._updates.start_automatic()
        return True

    @traced
    def init(self):
        """Read the last known Overview without starting any scans."""
        self._applied = getattr(self, "_applied", set())
        snapshot = vars(self).pop('_first_view', None)
        tweaks, specs = snapshot or (startup_summary.load_tweaks(), startup_summary.load())
        return {
            # Recent results are display-only until the live scan arrives.
            # Building tweaks can block the bridge. Mutations use the live engine.
            "categories": list(CATEGORY_ORDER),
            "tweaks": tweaks,
            "admin": is_admin(),
            "specs": specs,
            "scanning": True,
            "open_updates": "--updates" in sys.argv,
            "open_hardware": "--inspect" in sys.argv,
            "hardware_view": "History" if "--history" in sys.argv else "Settings" if "--settings" in sys.argv else "Devices",
            "theme": self.companion_theme(),
            "preferences": startup_summary.preferences(),
        }

    def _return_tool_focus(self):
        # Foreground activation must run on the host's WinForms UI thread.
        if not self._window or getattr(self,'_close_in_progress',False): return
        def activate():
            native=self._window.native
            from System.Windows.Forms import FormWindowState
            if native.IsDisposed or native.WindowState == FormWindowState.Minimized: return
            native.BringToFront()
            native.Activate()
        try:
            from System import Action
            native=self._window.native
            if native.InvokeRequired:
                native.Invoke(Action(activate))
            else:
                activate()
        except Exception:
            pass

    @traced
    def defender_remover_log_folder(self):
        return defender_remover.open_log_folder()

    def _tool_visibility(self, key, visible):
        if self._window:
            try:
                self._window.evaluate_js('toolVisibility(' + json.dumps(key) + ',' + json.dumps(visible) + ')')
            except Exception:
                pass

    @traced
    def tools_overlay_regions(self, regions):
        import math
        if not isinstance(regions,list) or len(regions)>2:
            return {'ok': False}
        checked=[]
        for region in regions:
            if not isinstance(region,list) or len(region)!=5:
                return {'ok': False}
            if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in region):
                return {'ok': False}
            x,y,w,h,scale=region
            if w<0 or h<0 or not 0<scale<=8:
                return {'ok': False}
            checked.append(tuple(region))
        self._floating_tools.overlay_regions=tuple(checked)
        return {'ok': True}

    @traced
    def tools_close(self, key):
        return self._floating_tools.close_tool(key)

    @traced
    def tools_hide(self, key):
        return {'ok': self._floating_tools.hide(key)}

    @traced
    def updates_status(self):
        state = self._updates.status()
        lock = getattr(self, '_auto_restart_lock', None)
        if (state.get('ready') and state.get('ready_kind') not in ('installed', 'installer')
                and not state.get('restarting') and not state['busy'] and not state['checking']
                and lock and lock.acquire(False)):
            threading.Thread(target=self._restart_automatically, daemon=True).start()
        return state

    def _restart_automatically(self):
        try:
            if not self._startup_updates_ready or tuning.playing():
                return
            with self._activity_lock:
                # A silent restart must not discard a live session's Undo.
                if self._active_calls or self._can_undo():
                    return
                self._auto_restart_committed = True
            result = self.updates_restart()
            if not result.get('ok'):
                with self._activity_lock:
                    self._auto_restart_committed = False
        except Exception:
            with self._activity_lock:
                self._auto_restart_committed = False
            log('automatic restart deferred\n' + traceback.format_exc())
        finally:
            self._auto_restart_lock.release()

    @traced
    def updates_check(self):
        return self._updates.start(manual=True)

    @traced
    def updates_apply(self, key):
        return self._updates.apply(key)

    @traced
    def updates_apply_all(self):
        return self._updates.apply_all()

    @traced
    def updates_cancel(self):
        self._updates.cancel.set()
        return {'ok': True}

    @traced
    def updates_launch(self, key):
        with self._tool_launch_lock:
            if getattr(self,'_close_in_progress',False):
                return {'ok': False, 'message': 'TechLoungeTweaks is closing.'}
            return self._launch_tool(key)

    def _launch_tool(self, key):
        self._floating_tools.hide_others(key)
        if self._floating_tools.focus(key):
            return {'ok': True}
        result = self._updates.launch(key)
        if result.get('ok'):
            try:
                owner = self._window.native.Handle.ToInt64()
            except Exception:
                owner = self._hwnd()
            self._floating_tools.attach(key, result['pid'], owner, result.get('folder'), self._updates.startup_guards.pop(key,None))
        return result

    @traced
    def updates_rollback(self, key):
        return self._updates.rollback(key)

    @traced
    def updates_restart(self):
        setup = getattr(getattr(self, '_windows_setup', None), '_process', None)
        if getattr(self, '_busy', set()) or (setup is not None and setup.poll() is None):
            return {'ok': False, 'message': 'Waiting for the current system action to finish.'}
        state = self._updates.status()
        installed = state.get('ready_kind') in ('installer', 'installed')
        if defender_remover.is_running() or (not installed and (self._floating_tools.has_open_windows()
                or any(p.poll() is None for p in self._updates.processes.values()))):
            return {'ok': False, 'message': 'Finish the current tool action before restarting.'}
        if state['busy'] or any(j.get('state') == 'running' for j in self.active_jobs()):
            return {'ok': False, 'message': 'Finish or cancel active jobs before restarting.'}
        if installed:
            with self._activity_lock:
                if self._active_calls or self._auto_restart_committed:
                    return {'ok': False, 'message': 'Waiting for the current action to finish.'}
                self._auto_restart_committed = True
        try:
            result = self._updates.restart()
            if result.get('ok'):
                closing = self.close()
                if closing.get('ok'):
                    return result
                result = closing
        except Exception:
            if installed:
                self._auto_restart_committed = False
            raise
        if installed:
            self._auto_restart_committed = False
            self._updates.reopen_version = None
            self._updates._set(restarting=False)
        return result

    def _background_start(self):
        # The NVIDIA read shells out to Profile Inspector and is the slowest
        # thing at startup, so give it its own thread right away - it must not
        # sit behind the tweak scan, specs and every sysinfo section. Backup
        # then warm run in sequence on this thread so the two -exportCustomized
        # calls never overlap.
        nvidia = threading.Thread(target=self._nv_startup, daemon=True)
        nvidia.start()
        hardware = threading.Thread(target=self._load_startup_specs, daemon=True)
        hardware.start()
        try:
            tweaks = self.scan()
            cats = [c for c in CATEGORY_ORDER
                    if any(t["category"] == c for t in tweaks)]
            self._emit("scanned", {"tweaks": tweaks, "categories": cats})
        except Exception:
            log("background scan FAILED\n" + traceback.format_exc())
        hardware.join()
        # A silent restart must wait for startup reads and NVIDIA backup work.
        nvidia.join()
        self._startup_updates_ready = True

    def _load_startup_specs(self):
        try:
            specs = self._cached("specs", self.specs)
            with self._cachelock:
                if self._cache.get("specs") is not specs:
                    return
            startup_summary.save(specs)
            self._emit("specs", specs)
        except Exception:
            log("startup hardware read failed\n" + traceback.format_exc())

    def _nv_startup(self):
        try:
            self._warm_nvidia()
        except Exception:
            log("nv warm FAILED\n" + traceback.format_exc())

    @staticmethod
    def _read_tweak(t):
        try:
            value = bool(t.check())
            return None if getattr(t, 'error', None) else value
        except Exception:
            return None

    @traced
    def toggle(self, key, want):
        return self._toggle(key, want, single=True)

    def _toggle(self, key, want, single=False):
        if type(want) is not bool:
            return {'ok': False, 'message': 'Choose on or off.'}
        t = self._tweaks().get(key)
        if not t:
            return {'ok': False, 'message': 'Unknown tweak.'}
        with tweak_undo.LOCK:
            was_on = key in self._applied
            error = None
            try:
                with self._history.journal(t, want) if self._history else nullcontext():
                    t.apply() if want else t.revert()
            except Exception as exc:
                error = str(exc)
            verified = self._read_tweak(t)
            if verified is True:
                self._applied.add(key)
            else:
                self._applied.discard(key)
            if single:
                self._save_tray_count()
            if error or verified is None or verified != want:
                return {'ok': False, 'applied': verified, 'message': error or
                        ('Could not verify the current setting.' if verified is None else
                         'The requested state did not read back. Windows may require a restart or enforce another policy.')}
            if single:
                self._record(t.name + (' · On' if verified else ' · Off'), {key: verified},
                             restart=was_on != verified and getattr(t, 'needs_restart', False), reasons=[t.name])
            return {'ok': True, 'applied': verified}

    def _bulk_targets(self, targets, mode, operation_id=None):
        if operation_id is not None and (type(operation_id) is not int or
                                         not 1 <= operation_id <= 2147483647):
            return {'ok': False, 'message': 'Invalid tweak progress request.'}
        with tweak_undo.LOCK:
            failures = {}
            previous = self._applied.copy()
            for completed, (key, want) in enumerate(targets.items(), 1):
                self._emit('tweak_progress', {'operation': operation_id, 'key': key,
                           'phase': 'working', 'completed': completed - 1,
                           'total': len(targets)})
                result = self._toggle(key, want)
                if not result.get('ok'):
                    failures[key] = result.get('message', 'Change failed.')
                self._emit('tweak_progress', {'operation': operation_id, 'key': key,
                           'phase': 'verified' if result.get('ok') else 'failed',
                           'applied': result.get('applied'),
                           'message': result.get('message', ''),
                           'completed': completed, 'total': len(targets)})
            applied = {key: self._read_tweak(self._tweaks()[key]) for key in targets}
            self._applied.difference_update(targets)
            self._applied.update(key for key, value in applied.items() if value is True)
            self._save_tray_count()
            for key, want in targets.items():
                if applied.get(key) is None or applied[key] != want:
                    failures.setdefault(key, 'The final state could not be verified.')
            if targets:
                reasons = [self._tweaks()[key].name for key in targets if key not in failures
                           and (key in previous) != applied[key] and getattr(self._tweaks()[key], 'needs_restart', False)]
                self._record(f'Tweaks · {len(targets)-len(failures)} of {len(targets)} verified', applied,
                             restart=bool(reasons), reasons=reasons)
            return {'ok': not failures, 'mode': mode, 'applied': applied,
                    'failed': list(failures), 'errors': failures}

    # Only the switches explicitly listed in the Recommended catalogue.
    RECOMMENDED_KEYS = debloat.RECOMMENDED_EXISTING

    @traced
    def bulk_tweaks(self, mode, confirmed=False, operation_id=None, selected=None):
        """Apply presets, explicit off defaults, or undo only this session's changes."""
        tweaks = self._tweaks()
        if mode == 'all' and confirmed is not True:
            return {'ok': False, 'message': 'Confirm Apply All before continuing.'}
        if mode == 'revert':
            with tweak_undo.LOCK:
                sessions = {id(t.undo): t.undo for t in tweaks.values()}
                had_changes = any(s.records for s in sessions.values())
                failures = {}
                for session in sessions.values():
                    restored = set(session.records)
                    failures.update(session.restore())
                    if self._history:
                        self._history.forget_session(tweaks.values(), restored - session.records.keys())
                applied = {key: self._read_tweak(t) for key, t in tweaks.items()}
                previous = self._applied
                self._applied = {key for key, value in applied.items() if value is True}
                self._save_tray_count()
                if had_changes:
                    # Reading all switches during undo must not dismiss unrelated
                    # restart warnings for switches the user didn't touch.
                    changed = {key: applied[key] for key in self._applied ^ previous if key in applied}
                    reasons = [tweaks[key].name for key, value in changed.items()
                               if value is not None and getattr(tweaks[key], 'needs_restart', False)]
                    self._record('Some session changes could not be restored' if failures else
                                 'Restored this session’s tweaks', changed,
                                 restart=bool(reasons), reasons=reasons)
                return {'ok': not failures, 'mode': mode, 'applied': applied,
                        'failed': list(failures), 'errors': failures}
        if mode not in ('all', 'recommended', 'defaults'):
            return {'ok': False, 'message': 'Unknown bulk mode.'}
        allowed = self.RECOMMENDED_KEYS
        if selected is not None:
            if (mode != 'recommended' or not isinstance(selected, list) or
                    any(not isinstance(key, str) or key not in allowed for key in selected)):
                return {'ok': False, 'message': 'Invalid preset selection.'}
            allowed = frozenset(selected)
        targets = {key: mode != 'defaults' for key in tweaks
                   if mode != 'recommended' or key in allowed}
        result = self._bulk_targets(targets, mode, operation_id)
        result['skipped'] = sorted(set(tweaks) - set(targets))
        installed = getattr(getattr(self, '_updates', None), 'install_root', None)
        if mode == 'recommended' and installed and 'applied' in result:
            try:
                import temp_menu
                result['memory_shortcut'] = temp_menu.shortcut(True, memory=True)['enabled']
            except Exception as exc:
                log(f"Reduce Memory registration failed: {exc}")
                result['memory_shortcut'] = False
            if not result['memory_shortcut']:
                result['ok'] = False
                result['failed'].append('memory_shortcut')
                result['errors']['memory_shortcut'] = 'Could not add Reduce Memory to the desktop menu.'
        return result

    @traced
    def bulk(self, category, want, operation_id=None):
        if type(want) is not bool:
            return {'ok': False, 'message': 'Choose on or off.'}
        # A category change must never pause or resume Windows Update.
        targets = {key: want for key, t in self._tweaks().items()
                   if t.category == category and key != 'pause_windows_updates'}
        if not targets:
            return {'ok': False, 'message': 'Unknown or empty category.'}
        return self._bulk_targets(targets, category, operation_id)

    # ------------------------------------------------------------ info
    @traced
    def specs(self):
        def first(groups, k):
            for rows in groups or []:
                for a, b in rows:
                    if a == k and b and b != "N/A":
                        return b
            return "Unknown"
        try:
            mem = self.sysinfo_section("Memory")
            mb = self.sysinfo_section("Mainboard")
            win = self.sysinfo_section("Windows")
            # Overview needs a model, not every volume's capacity and health.
            disks = self._cached("disks", sysinfo.disk_inventory)
            return {
                "CPU": first(self.sysinfo_section("CPU"), "Name"),
                "Graphics": first(self.sysinfo_section("Graphics"), "Name"),
                "Memory": f'{first(mem, "Total capacity")} @ '
                          f'{first(mem, "Running at")}',
                "Motherboard": f'{first(mb, "Manufacturer")} '
                               f'{first(mb, "Product")}',
                "Windows": f'{first(win, "Edition")} '
                           f'(build {first(win, "Build")})',
                "Storage": next((str(d["Model"]) for d in disks if d.get("Model")), "Unknown"),
            }
        except Exception as e:
            return {"Error": str(e)}

    def _cached(self, key, producer):
        """Share a running read with other callers. Refresh invalidates even pending reads."""
        with self._cachelock:
            owner = key not in self._cache
            if owner:
                self._cache[key] = Future()
            entry = self._cache[key]
        if not owner:
            return entry.result() if isinstance(entry, Future) else entry
        try:
            value = producer()
        except BaseException as exc:
            with self._cachelock:
                if self._cache.get(key) is entry:
                    del self._cache[key]
            entry.set_exception(exc)
            raise
        with self._cachelock:
            if self._cache.get(key) is entry:
                self._cache[key] = value
        entry.set_result(value)
        return value

    @traced
    def sysinfo_section(self, name):
        fn = dict((n, f) for n, _i, f in sysinfo.SECTIONS).get(name)
        if not fn:
            return []

        def build():
            try:
                groups = fn(self._cached("disks", sysinfo.disk_inventory)) if name == "Storage" else fn()
                return [[list(r) for r in group] for group in groups]
            except Exception as e:
                return [[["Error", str(e)]]]
        return self._cached("sys:" + name, build)

    @traced
    def refresh_all(self):
        """Refresh the overview. Detail tabs share live reads on demand."""
        with self._cachelock:
            for key in list(self._cache):
                if not key.startswith("nv:"):
                    del self._cache[key]
        threading.Thread(target=self._load_startup_specs, daemon=True).start()
        return True

    def _warm_nvidia(self):
        """Silently re-read the machine's real NVIDIA state, in the background.

        Runs at every startup (and again when the page is opened), so settings
        changed outside this app - NVIDIA Control Panel, Profile Inspector, a
        driver reinstall - are reflected instead of trusting our own marker.
        """
        if self._nv_scanning:
            return
        self._nv_scanning = True
        try:
            st = self._nv_status()
            if not st.get("nvidia"):
                with self._cachelock:
                    self._cache["nv:status"] = st
                    self._cache["nv:settings"] = []
                    self._nv_checked = time.time()
                self._emit("nvready", {})
                return
            try:
                with graphics_profiles.LOCK:
                    res = nvprofile.scan_state()
                st = dict(res["status"])
                st["nvidia"] = True
                with self._cachelock:
                    self._cache["nv:status"] = st
                    self._cache["nv:settings"] = res["settings"]
                    self._nv_checked = time.time()
                log(f"nv state: {st.get('state')} "
                    f"{st.get('matched')}/{st.get('total')}")
            except Exception:
                log("nv scan FAILED\n" + traceback.format_exc())
                with self._cachelock:
                    self._cache.setdefault("nv:status", st)
                    self._cache.setdefault("nv:settings", [])
            self._emit("nvready", {})
        finally:
            self._nv_scanning = False

    def _nv_recheck(self, max_age=45):
        """Kick a silent re-scan if the cached state is stale. Never blocks."""
        with self._cachelock:
            fresh = (time.time() - self._nv_checked) < max_age
        if fresh or self._nv_scanning:
            return
        threading.Thread(target=self._warm_nvidia, daemon=True).start()

    def _nv_status(self):
        st = nvprofile.status()
        try:
            gpus = drivers.detect_gpus()
            st["nvidia"] = any(v == "NVIDIA" for _, _, v in gpus)
            # Name the non-NVIDIA card so the block can say what it found.
            non_nv = [n for n, _i, v in gpus if v != "NVIDIA" and n]
            st["gpu_name"] = non_nv[0] if (non_nv and not st["nvidia"]) else None
        except Exception:
            st["nvidia"] = True
            st["gpu_name"] = None
        return st

    def _nv_drop_cache(self):
        with self._cachelock:
            self._cache.pop("nv:status", None)
            self._cache.pop("nv:settings", None)
            self._nv_checked = 0.0

    @traced
    def sysinfo_sections(self):
        return [n for n, _i, _f in sysinfo.SECTIONS]

    # --------------------------------------------------------- network
    def speed_network(self, enable=None):
        import speedtest_cli
        return speedtest_cli.preference(enable)

    def speed_server(self, change=None):
        import speedtest_cli
        return speedtest_cli.server_choice(change)

    def speed_servers(self):
        import speedtest_cli
        return speedtest_cli.list_servers()

    @traced
    def nettest(self, first_start=False):
        try:
            network = self.speed_network()
            if network == "first" and first_start is True:
                network = self.speed_network(True)
            res = nettest.run_test(
                progress=lambda label, frac: self._emit(
                    "netprogress", {"label": label, "frac": frac}),
                on_partial=lambda stage, r: self._emit(
                    "netpartial", {"stage": stage, "res": _clean(r)}),
                on_live=lambda stage, r: self._emit(
                    "netlive", {"stage": stage, "res": _clean(r)}),
                use_ookla=network == "ookla",
                server_id=self.speed_server().get("id") if network == "ookla" else None)
            result = _clean(res)
            _remember_speed_test(result)
            return result
        except Exception as e:
            return {"error": str(e)}

    def _emit(self, event, data):
        """Push an event to the page.

        Uses run_js, not evaluate_js: evaluate_js waits for a return value
        from the GUI thread, and calling it from a worker thread is what
        makes the window stop responding.
        """
        if not getattr(self, "_window", None):
            return
        import json
        script = (f"window.onPy && window.onPy({json.dumps(event)},"
                  f"{json.dumps(data)})")
        try:
            if hasattr(self._window, "run_js"):
                self._window.run_js(script)
            else:
                self._window.evaluate_js(script)
        except Exception as e:
            log(f"emit {event} failed: {e}")

    # --------------------------------------------------------- cleanup
    @traced
    def clean_scan(self):
        return cleanup.summary()

    @traced
    def memory_management(self, enabled=None):
        import temp_menu
        return temp_menu.management(enabled)

    @traced
    def clear_standby(self, confirmed=False):
        import temp_menu
        return temp_menu.clear_standby(confirmed)

    @traced
    def folder_compression(self, operation, value=None, option=None):
        with self._activity_lock:
            if getattr(self, '_close_in_progress', False):
                return {'ok': False, 'message': 'The app is closing.'}
            if self._compression is None:
                from folder_compression import FolderCompression
                self._compression = FolderCompression()
        result = self._compression.request(operation, value, option,
            lambda: self._window.create_file_dialog(webview.FileDialog.FOLDER, allow_multiple=False),
            lambda data: self._emit('folderprogress', data),
            closing=lambda: getattr(self, '_close_in_progress', False))
        if result.get("ok"):
            if operation == "compact":
                self._record("Windows compression · " + result["system"])
            elif operation == "apply" and result.get("files"):
                self._record(("Uncompressed" if result.get("undo") else "Compressed") +
                             f' folder files · {result["files"]} changed')
        return result

    @traced
    def scan_caches(self):
        import cache_cleanup
        try:
            with self._cache_lock:
                self._cache_review = None
                report, self._cache_review = cache_cleanup.scan()
                return report
        except (ValueError, OSError) as exc:
            return {"ok": False, "message": str(exc)}

    def _cleanup_log(self, name, freed, skipped):
        self._emit("cleanlog", {"name": name, "freed": cleanup.human(freed), "skipped": skipped})

    @traced
    def clean_caches(self, selected):
        import cache_cleanup
        try:
            with self._cache_lock:
                review, self._cache_review = self._cache_review, None
                result = cache_cleanup.clean(selected, review, log=self._cleanup_log)
            if result.get("ok"):
                self._record("Advanced cleanup · Freed " + result["freed"])
            return result
        except (ValueError, OSError) as exc:
            return {"ok": False, "message": str(exc)}

    @traced
    def clean_run(self, selected):
        try:
            result = cleanup.clean_categories(selected, self._cleanup_log,
                progress=lambda name, fraction: self._emit('cleanprogress', {'name': name, 'fraction': fraction}))
            if result.get("ok"):
                detail = result.get("notice") or (f"{result['skipped']} skipped" if result["skipped"] else "")
                self._record("Disk cleanup · Freed " + result["freed"] + (" · " + detail if detail else ""))
            return result
        except ValueError as exc:
            return {"ok": False, "message": str(exc)}

    # --------------------------------------------------------- drivers
    @traced
    def device_inventory(self):
        # Keep this out of startup, overview and the separate GPU tray worker.
        rows = self._device_updates.inventory()
        if self._maintenance:
            import maintenance
            self._maintenance.device_errors = sum(row.get('count', 1) for row in rows
                                                  if maintenance.device_problem(row))
        for row in rows:
            if row['group'] == 'Graphics' and 'nvidia' in (row['provider'] or '').casefold():
                row['displayVersion'] = drivers.nvidia_marketing_version(row['version'])
        return {'devices': rows}

    @traced
    def driver_utility(self, target):
        if target == 'manager':
            import subprocess
            system = os.path.join(os.environ['SystemRoot'], 'System32')
            subprocess.Popen([os.path.join(system, 'mmc.exe'), os.path.join(system, 'devmgmt.msc')])
        elif target == 'windows':
            os.startfile('ms-settings:windowsupdate-optionalupdates')
        elif target == 'history':
            os.startfile('ms-settings:windowsupdate-history')
        else:
            return False
        return True

    @traced
    def cancel_driver_scan(self):
        return self._device_updates.stop_scan()

    @traced
    def scan_device_drivers(self, automatic=False):
        return self._device_action('scan', automatic=automatic is True)

    @traced
    def refresh_driver_sources(self, token):
        return self._device_updates.refresh_windows(token)

    @traced
    def finish_driver_refresh(self, token):
        return self._device_updates.complete_refresh(token)

    @traced
    def export_driver_list(self):
        folders = self._window.create_file_dialog(webview.FileDialog.FOLDER, allow_multiple=False)
        if not folders:
            return {'cancelled': True}
        try:
            return {'ok': True, 'path': driver_updates.export_inventory(folders[0])}
        except OSError:
            return {'ok': False, 'message': 'Couldn’t save the driver list. Try another folder.'}

    @traced
    def backup_device_driver(self, key):
        if not is_admin():
            return {'ok': False, 'message': 'Administrator access is required to back up a driver.'}
        return self._device_action('backup', key)

    @traced
    def install_device_driver(self, key):
        if not is_admin():
            return {'ok': False, 'message': 'Administrator access is required. Use Windows Update to install this driver.'}
        return self._device_action('install', key)

    @traced
    def uninstall_device_driver(self, key):
        if not is_admin():
            return {'ok': False, 'message': 'Administrator access is required to uninstall a driver.'}
        return self._device_action('uninstall', key)

    @traced
    def rollback_device_driver(self, key):
        if not is_admin():
            return {'ok': False, 'message': 'Administrator access is required to restore a driver.'}
        return self._device_action('rollback', key)

    def _device_action(self, action, key=None, *, automatic=False):
        # Bridge calls already run on workers. Keep a job visible across navigation
        # and prevent the unattended app updater from interrupting servicing.
        controller = self._device_updates
        with controller.lock:
            if controller.action or getattr(self, '_close_in_progress', False):
                return {'ok': False, 'message': 'A driver operation is already in progress or the app is closing.'}
            controller.action = action
            if action != 'backup':
                controller.cancel_refresh()
            controller.cancel.clear()
        job = 'device-drivers'
        status = 'Checking Windows Update' if action == 'scan' else 'Checking the selected driver'
        try:
            self._job_new(job, 'device-drivers', status)
            def progress(line, **fields):
                self._job_update(job, line=line, cancellable=action == 'scan', **fields)
            progress(status)
            try:
                if action == 'scan':
                    result = controller.scan(progress, automatic=automatic, quick=automatic)
                elif action == 'backup':
                    result = controller.backup(key, progress)
                elif action == 'uninstall':
                    result = controller.uninstall(key, progress)
                elif action == 'rollback':
                    result = controller.rollback(key, progress)
                else:
                    result = controller.install(key, progress)
                    for index, row in enumerate(result.get('driverProgress', []), 1):
                        if row.get('install') != 'installed':
                            log(f"Driver {index}: {row.get('install')} · {row.get('detail','')[:240]}")
            except driver_updates.DriverError as exc:
                result = {'ok': False, 'message': str(exc),
                          'cancelled': isinstance(exc, driver_updates.Cancelled)}
            except Exception:
                log('Windows driver operation failed\n' + traceback.format_exc())
                result = {'ok': False, 'message': 'Could not finish the driver operation. Check Windows Update.'}
            state = 'done' if result['ok'] else 'cancelled' if result.get('cancelled') else 'error'
            if action in ('install', 'uninstall', 'rollback') and (result['ok'] or result.get('installedCount')
                                                      or result.get('reboot') or result.get('shutdown')):
                self._record("Driver removed" if action == 'uninstall' else
                             "Driver rollback · " + result['message'] if action == 'rollback' else
                             "Driver updates · " + result['message'], restart=result.get('reboot'),
                             shutdown=result.get('shutdown'), reasons=result.get('restartDevices') or
                             [{'install': 'Driver updates', 'uninstall': 'Driver removal', 'rollback': 'Driver rollback'}[action]])
            # Keep the single-use choices and device details out of the job log.
            self._job_finish(job, state, line=result.get('message', 'Driver check complete'))
            return result
        finally:
            with controller.lock:
                controller.action = None

    @traced
    def check_drivers(self):
        out = []
        try:
            for name, ver, vendor in drivers.detect_gpus():
                latest = None
                installed = ver or "Unknown"
                if vendor == "NVIDIA":
                    installed = drivers.nvidia_marketing_version(ver)
                    latest = drivers.nvidia_latest(name)
                latest_ver = latest[0] if latest else None
                # Decide the verdict here, with a real numeric comparison.
                # The UI used to do `latest === installed`, so ANY difference
                # - including an installed driver NEWER than the one the
                # vendor lists - was reported as "update available".
                cmp = drivers.compare_versions(installed, latest_ver)
                status = {None: "unknown", -1: "update",
                          0: "current", 1: "ahead"}[cmp]
                out.append({"name": name, "vendor": vendor,
                            "installed": installed,
                            "latest": latest_ver,
                            "status": status,
                            "url": latest[1] if latest else None,
                            "page": drivers.vendor_page(vendor)})
        except Exception as e:
            return {"error": str(e)}
        self._driver_offers = {i: (g["url"], g["vendor"]) for i, g in enumerate(out)
                               if g["status"] == "update" and g["url"]}
        return {"gpus": out}

    @traced
    def download_driver(self, url, vendor, idx=0):
        """Start a driver download as a job. Returns immediately; the UI
        follows it through the job registry."""
        if getattr(self, '_driver_offers', {}).get(idx) != (url, vendor):
            return {"started": False, "message": "Check for driver updates again."}
        return self._start_worker("driver:" + str(idx), "driver", "Driver download",
                                  self._run_download, url, vendor)

    def _run_download(self, url, vendor, jobkey):
        try:
            path = drivers.download(
                url, vendor,
                progress=lambda f: self._job_update(jobkey, throttle=0.2,
                    progress=f, line=f"{int(f*100)}%"),
                should_cancel=lambda: jobkey in self._dl_cancel)
            drivers.open_installer(
                path, vendor, should_cancel=lambda: jobkey in self._dl_cancel,
                status=lambda line: self._job_update(jobkey, progress=None, line=line))
            self._job_finish(jobkey, "done",
                             result={"ok": True, "path": path},
                             line="Installer opened")
        except drivers.Cancelled:
            self._job_finish(jobkey, "cancelled",
                             result={"ok": False, "cancelled": True},
                             line="Cancelled")
        except Exception as e:
            self._job_finish(jobkey, "error",
                             result={"ok": False, "error": str(e)},
                             line="Failed")
        finally:
            self._dl_cancel.discard(jobkey)

    @traced
    def cancel_download(self, jobkey):
        self._dl_cancel.add(jobkey)
        return {"ok": True}

    @traced
    def defender_remover_open(self, mode=None, confirmed=False):
        return defender_remover.launch(mode,confirmed)

    @traced
    def defender_remover_status(self):
        return defender_remover.status()

    @traced
    def defender_remover_machine(self):
        return defender_remover.machine_state()

    # ---------------------------------------------------------- defender
    _DEF_READ = r"""
$ErrorActionPreference='SilentlyContinue'
$s = Get-MpComputerStatus
if ($null -eq $s) { '{"present":false}'; exit }
$o = [ordered]@{
  present     = $true
  realtime    = [bool]$s.RealTimeProtectionEnabled
  antispyware = [bool]$s.AntispywareEnabled
  behavior    = [bool]$s.BehaviorMonitorEnabled
  onaccess    = [bool]$s.OnAccessProtectionEnabled
  ioav        = [bool]$s.IoavProtectionEnabled
  nis         = [bool]$s.NISEnabled
  tamper      = [bool]$s.IsTamperProtected
  amservice   = [bool]$s.AMServiceEnabled
}
$o | ConvertTo-Json -Compress
"""

    # Only ever runs when Tamper Protection is OFF - otherwise Windows refuses
    # these and we never call it. Every line here is reversed by _DEF_ENABLE.
    _DEF_DISABLE = r"""
$ErrorActionPreference='SilentlyContinue'
Set-MpPreference -DisableRealtimeMonitoring $true
Set-MpPreference -DisableBehaviorMonitoring $true
Set-MpPreference -DisableOnAccessProtection $true
Set-MpPreference -DisableIOAVProtection $true
Set-MpPreference -DisableScriptScanning $true
Set-MpPreference -DisableIntrusionPreventionSystem $true
reg add "HKLM\SOFTWARE\Microsoft\Windows Defender Security Center\Notifications" /v DisableNotifications /t REG_DWORD /d 1 /f | Out-Null
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Notifications" /v DisableEnhancedNotifications /t REG_DWORD /d 1 /f | Out-Null
'done'
"""

    _DEF_ENABLE = r"""
$ErrorActionPreference='SilentlyContinue'
Set-MpPreference -DisableRealtimeMonitoring $false
Set-MpPreference -DisableBehaviorMonitoring $false
Set-MpPreference -DisableOnAccessProtection $false
Set-MpPreference -DisableIOAVProtection $false
Set-MpPreference -DisableScriptScanning $false
Set-MpPreference -DisableIntrusionPreventionSystem $false
reg delete "HKLM\SOFTWARE\Microsoft\Windows Defender Security Center\Notifications" /v DisableNotifications /f | Out-Null
reg delete "HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Notifications" /v DisableEnhancedNotifications /f | Out-Null
'done'
"""

    def _defender_payload(self, d):
        present = bool(d.get("present"))
        realtime = bool(d.get("realtime"))
        # The toggle follows REAL-TIME PROTECTION - the thing the user actually
        # controls and the part that scans files as they run and download.
        # It must NOT depend on AMServiceEnabled: the antimalware *service*
        # stays resident even with real-time protection off and cannot be
        # stopped from PowerShell, so folding it in here left the toggle stuck
        # on no matter how many times it was turned off.
        active = present and realtime
        items = [
            {"label": "Real-time protection", "on": realtime},
            {"label": "Behaviour monitoring", "on": bool(d.get("behavior"))},
            {"label": "On-access scanning", "on": bool(d.get("onaccess"))},
            {"label": "Downloaded-file & web scanning", "on": bool(d.get("ioav"))},
            {"label": "Network inspection", "on": bool(d.get("nis"))},
        ]
        return {"present": present, "active": active,
                "tamper": bool(d.get("tamper")),
                # The always-resident service, shown for transparency but never
                # part of the on/off decision - Windows will not let anything
                # stop it while Defender is the active antivirus.
                "engine_resident": bool(d.get("amservice")),
                "items": items}

    @traced
    def defender_status(self):
        rc, out = ps(self._DEF_READ)
        try:
            d = json.loads((out or "").strip() or "{}")
        except Exception:
            d = {}
        return self._defender_payload(d)

    @traced
    def defender_set(self, on):
        st = self.defender_status()
        if not st.get("present"):
            return {"ok": True, "status": st,
                    "message": "Defender is not installed on this PC."}
        if on:
            ps(self._DEF_ENABLE)
            return {"ok": True, "status": self.defender_status()}

        # Turning OFF. Windows forbids this while Tamper Protection is on, and
        # no tool can flip that switch - only the user, in the Windows Security
        # UI. Open that exact page and tell them.
        if st.get("tamper"):
            try:
                os.startfile("windowsdefender://threatsettings")
            except Exception:
                pass
            return {"ok": False, "tamper": True, "status": st,
                    "message": ("Tamper Protection is on. Turn it off in the "
                                "Windows Security window that just opened "
                                "(Virus & threat protection > Manage settings), "
                                "then tap the toggle again.")}
        ps(self._DEF_DISABLE)
        return {"ok": True, "status": self.defender_status()}

    # ---------------------------------------------------------- nvidia profile
    @traced
    def nvprofile_status(self):
        # Answer instantly from the startup scan, then quietly re-verify in the
        # background - the page updates itself via the "nvready" event.
        st = self._cached("nv:status", self._nv_status)
        self._nv_recheck()
        return st

    @traced
    def nvprofile_settings(self):
        return self._cached("nv:settings", nvprofile.profile_settings)

    @traced
    def nvprofile_refresh(self):
        """Force an immediate re-read (the page's Refresh)."""
        self._nv_drop_cache()
        threading.Thread(target=self._warm_nvidia, daemon=True).start()
        return True

    @traced
    def nvprofile_ready(self):
        """True once the NVIDIA page can be filled with no waiting."""
        with self._cachelock:
            return "nv:settings" in self._cache

    # ------------------------------------------------------------- apps
    @traced
    def app_catalog(self):
        return apps.catalog()

    @traced
    def app_install(self, app_id):
        """Install one catalogue app as a background job."""
        entry = apps.by_id(app_id)
        if not entry:
            return {"started": False, "error": "Unknown app."}
        return self._start_worker("app:" + app_id, "app", entry["name"],
                                  self._run_app_install, app_id)

    # Stops RTSS, then runs RivaTuner Statistics Server's own uninstaller
    # silently. Reading the UninstallString from the registry means this keeps
    # working across RTSS versions instead of hardcoding a path.
    _REMOVE_RTSS = r"""
$ErrorActionPreference='SilentlyContinue'
Get-Process RTSS,EncoderServer,RTSSHooksLoader64 -EA SilentlyContinue |
  Stop-Process -Force -EA SilentlyContinue
$roots = @(
  'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',
  'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall')
$e = Get-ChildItem $roots -EA SilentlyContinue |
  ForEach-Object { Get-ItemProperty $_.PSPath -EA SilentlyContinue } |
  Where-Object { $_.DisplayName -like '*RivaTuner*' } | Select-Object -First 1
if ($e -and $e.UninstallString) {
  $u = $e.UninstallString.Trim('"')
  try {
    Start-Process -FilePath $u -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait
    'removed'
  } catch { 'error: ' + $_.Exception.Message }
} else { 'not-present' }
"""

    def _run_app_install(self, app_id, jobkey):
        base = os.path.join(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()),
                            "TechLoungeTweaks", "installers")
        try:
            os.makedirs(base, exist_ok=True)
            # Each job owns its downloads; one completed install cannot delete
            # another job's installer while it is being fetched or executed.
            with tempfile.TemporaryDirectory(prefix="app-", dir=base,
                                              ignore_cleanup_errors=True) as dest:
                ok, msg = apps.install(
                    app_id, dest,
                    on_progress=lambda f: self._job_update(jobkey, throttle=0.2,
                                                           progress=f),
                    on_line=lambda t: self._job_update(jobkey, throttle=0.25,
                                                       line=t),
                    should_cancel=lambda: jobkey in self._dl_cancel)
        except Exception as e:
            log(f"app {app_id} FAILED\n" + traceback.format_exc())
            ok, msg = False, str(e) or "The install could not run."

        # Per-app post-install cleanup. MSI Afterburner's installer bundles
        # RivaTuner Statistics Server and installs it silently; the user did
        # not want that, and there is no version-stable silent flag to untick
        # it. So let Afterburner install, then remove RTSS with its OWN
        # registered uninstaller (read from the registry, so it is version
        # independent). Best-effort - never fails the install itself.
        if ok and app_id == "afterburner":
            try:
                self._job_update(jobkey, throttle=0.0,
                                 line="Removing RivaTuner (RTSS)…")
                r = ps(self._REMOVE_RTSS)
                log(f"rtss remove: rc={r[0]} {r[1][:200]}")
                if "removed" in (r[1] or "").lower():
                    msg = "Installed (without RivaTuner)."
            except Exception:
                log("rtss remove FAILED\n" + traceback.format_exc())
        cancelled = jobkey in self._dl_cancel
        self._dl_cancel.discard(jobkey)
        self._job_finish(jobkey,
                         "cancelled" if cancelled else ("done" if ok else "error"),
                         result={"ok": ok, "state": "clean" if ok else "problem",
                                 "message": msg},
                         line=msg[:160])
    @traced
    def cancel_app(self, jobkey):
        self._dl_cancel.add(jobkey)
        return {"ok": True}

    # ---------------------------------------------- Microsoft Store / Xbox
    # Microsoft Store product IDs, for the winget --source msstore fallback.
    _STORE_IDS = {
        "store": ["9WZDNCRFJBMP"],                 # Microsoft Store
        "xbox":  ["9MV0B5HZVK9Z", "9NZKPSTSNW4P"],  # Xbox app, Xbox Game Bar
    }
    # Where the "get it from Microsoft" button sends people when nothing else
    # works. ms-windows-store: deep links open the Store app directly.
    _STORE_URLS = {
        "store": "https://apps.microsoft.com/detail/9wzdncrfjbmp",
        "xbox":  "https://apps.microsoft.com/detail/9mv0b5hz vk9z".replace(" ", ""),
    }

    _STORE_PKGS = {
        "store": ["Microsoft.WindowsStore", "Microsoft.StorePurchaseApp",
                  "Microsoft.DesktopAppInstaller"],
        "xbox": ["Microsoft.XboxGamingOverlay", "Microsoft.GamingApp",
                 "Microsoft.XboxApp", "Microsoft.XboxIdentityProvider",
                 "Microsoft.XboxSpeechToTextOverlay",
                 "Microsoft.Xbox.TCUI", "Microsoft.XboxGameOverlay"],
    }

    @traced
    def store_status(self):
        """Which of the Store / Xbox packages are installed for this user."""
        names = self._STORE_PKGS["store"] + self._STORE_PKGS["xbox"]
        filt = ",".join(f"'{n}'" for n in names)
        rc, out = ps(f"$n=@({filt}); "
                     "Get-AppxPackage | Where-Object {$n -contains $_.Name} | "
                     "Select-Object -ExpandProperty Name | ConvertTo-Json -Compress")
        present = []
        try:
            data = json.loads((out or "").strip() or "[]")
            present = [data] if isinstance(data, str) else list(data or [])
        except Exception:
            pass
        return {
            "store": any(n in present for n in self._STORE_PKGS["store"]),
            "xbox": any(n in present for n in self._STORE_PKGS["xbox"]),
            "present": present,
        }

    @traced
    def store_set(self, which, on):
        """Install or remove the Store / Xbox app family. which: store|xbox|both"""
        groups = (["store", "xbox"] if which == "both" else [which])
        names = []
        for g in groups:
            names += self._STORE_PKGS.get(g, [])
        if not names:
            return {"ok": False, "message": "Unknown package group."}
        filt = ",".join(f"'{n}'" for n in names)

        if not on:
            ps(f"$n=@({filt}); Get-AppxPackage | "
               "Where-Object {$n -contains $_.Name} | Remove-AppxPackage "
               "-ErrorAction SilentlyContinue")
            return {"ok": True, "status": self.store_status()}

        # Step 1: re-register from the payload Windows still holds on disk.
        # This is the supported route and works whenever the package was
        # uninstalled rather than stripped out of the image.
        ps(
            f"$n=@({filt}); Get-AppxPackage -AllUsers | "
            "Where-Object {$n -contains $_.Name} | ForEach-Object "
            "{Add-AppxPackage -DisableDevelopmentMode -Register "
            "\"$($_.InstallLocation)\\AppXManifest.xml\" "
            "-ErrorAction SilentlyContinue}")
        st = self.store_status()
        if all(st.get(g) for g in groups):
            return {"ok": True, "status": st}

        # Step 2: nothing to re-register - the payload is gone. Pull the apps
        # straight from Microsoft via winget's Store source. This is how you
        # "force install" the Xbox app and the Store on a debloated image, as
        # long as winget itself survived.
        exe = apps.winget_path()
        if exe:
            ids = []
            for g in groups:
                ids += self._STORE_IDS.get(g, [])
            for pid in ids:
                try:
                    run([exe, "install", "--id", pid, "--source", "msstore",
                         "--accept-package-agreements",
                         "--accept-source-agreements", "--silent",
                         "--disable-interactivity"])
                except Exception:
                    pass
            st = self.store_status()
            if all(st.get(g) for g in groups):
                return {"ok": True, "status": st, "via": "winget"}

        # Step 3: even winget could not do it (its own Store framework was
        # stripped too). Hand off to the official Store listing.
        return {"ok": False, "status": st, "stripped": True,
                "store_url": self._STORE_URLS["xbox" if "xbox" in groups
                                              else "store"],
                "message": ("Windows and winget both have no copy of these to "
                            "install from - this image had the Store framework "
                            "itself stripped out, not just uninstalled. Use the "
                            "button below to get them from Microsoft.")}

    # ---------------------------------------------------- virtualisation
    @traced
    def virt_status(self):
        return virt.status()

    @traced
    def virt_set(self, mode):
        ok, message, changes = virt.set_mode(mode)
        return {"ok": ok, "message": message, "changes": changes,
                "status": virt.status()}

    @traced
    def open_url(self, url):
        import webbrowser
        webbrowser.open(url)
        return True

    # ----------------------------------------------------------- jobs
    # A job is any action that takes a while: SFC/DISM/disk check, a driver
    # download, the boot optimizer, a restore point. The registry lets the UI
    # walk away and come back to a still-running job instead of a fresh "Run"
    # button. Every job dict carries: key, kind, label, state
    # (running/done/error/cancelled), an optional 0..1 progress, a short
    # status line and, when finished, a result payload.

    def _start_worker(self, key, kind, label, worker, *args):
        existing = self._job_new(key, kind, label, indeterminate=False)
        if existing:
            return {"started": False, "job": existing}
        try:
            threading.Thread(target=worker, args=(*args, key), daemon=True).start()
        except RuntimeError:
            message = "Couldn’t start this task. Please try again."
            self._job_finish(key, "error", {"ok": False, "message": message}, message)
            return {"started": False, "message": message}
        return {"started": True, "key": key}

    def _job_new(self, key, kind, label, indeterminate=True):
        """Reserve this key atomically. Return a snapshot only if it was already running."""
        job = {"key": key, "kind": kind, "label": label, "state": "running",
               "progress": None if indeterminate else 0.0,
               "line": "", "result": None, "cancellable": True,
               "started": time.time(), "elapsed": 0}
        with self._jobslock:
            existing = self._jobs.get(key)
            if existing and existing["state"] == "running":
                return {k: v for k, v in existing.items() if k != "_sent"}
            if kind in ("app", "driver"):
                self._dl_cancel.discard(key)
            self._jobs[key] = job
        self._emit("job", dict(job))
        # A throttled update can swallow the last line of a burst, and a tool
        # that then goes quiet for minutes (DISM) leaves the page looking
        # frozen. This re-sends the current state once a second so the elapsed
        # timer keeps moving and the newest line always lands.
        try:
            threading.Thread(target=self._job_heartbeat, args=(key, job), daemon=True).start()
        except RuntimeError:
            # Progress events still work if the optional elapsed-time ticker cannot start.
            log("Could not start job timer for " + key)

    def _job_heartbeat(self, key, original):
        while True:
            time.sleep(1.0)
            with self._jobslock:
                job = self._jobs.get(key)
                if job is not original or job.get("state") != "running":
                    return
                job["elapsed"] = int(time.time() - job.get("started", 0))
                job["_sent"] = time.time()
                snap = {k: v for k, v in job.items() if k != "_sent"}
            self._emit("job", snap)

    def _job_update(self, key, throttle=0.0, **fields):
        """Update a job. throttle caps how often the page is told - SFC emits
        a progress line several times a second and every emit costs a run_js
        hop on the GUI thread."""
        with self._jobslock:
            job = self._jobs.get(key)
            if not job:
                return
            job.update(fields)
            now = time.time()
            if throttle and (now - job.get("_sent", 0.0)) < throttle:
                return
            job["_sent"] = now
            snap = {k: v for k, v in job.items() if k != "_sent"}
        self._emit("job", snap)

    def _job_finish(self, key, state, result=None, line=""):
        with self._jobslock:
            job = self._jobs.get(key)
            if not job:
                return
            job["state"] = state
            job["result"] = result
            job["line"] = line
            job["progress"] = 1.0
            job["elapsed"] = int(time.time() - job.get("started", 0))
            snap = {k: v for k, v in job.items() if k != "_sent"}
        log(f"job {key}: {state} {snap.get('result')}")
        self._emit("job", snap)

    @traced
    def active_jobs(self):
        """Every job the UI should still be showing (running, or finished but
        not yet acknowledged). Called when a page mounts so it can restore the
        running state after a tab switch."""
        with self._jobslock:
            return [{k: v for k, v in j.items() if k != "_sent"}
                    for j in self._jobs.values()]

    @traced
    def job_state(self, key):
        with self._jobslock:
            j = self._jobs.get(key)
            return dict(j) if j else None

    @traced
    def ack_job(self, key):
        """The UI has shown the finished result - drop it from the registry."""
        with self._jobslock:
            j = self._jobs.get(key)
            if j and j.get("state") != "running":
                self._jobs.pop(key, None)
        return True

    # ----------------------------------------------------------- tools
    @traced
    def debloat_status(self):
        return debloat.status()

    @traced
    def debloat_apply(self, mode, selected=None, confirmed=False):
        if mode == 'all' and confirmed is not True:
            return {'ok': False, 'message': 'Confirm Apply All before continuing.'}
        try:
            debloat.selection(mode, selected)
        except ValueError as exc:
            return {'ok': False, 'message': str(exc)}
        if not self._debloat_run_lock.acquire(blocking=False):
            return {'ok': False, 'message': 'Debloat is already running. Check its progress in the tab.'}
        self._job_new('debloat', 'debloat', 'Debloat & Customization')
        self._job_update('debloat', cancellable=False, line='Preparing Win11Debloat…')
        def work():
            try:
                result = debloat.apply(mode, selected, lambda p: self._job_update('debloat', **p))
                self._job_finish('debloat', 'done' if result.get('ok') else 'error', result)
            except Exception as exc:
                self._job_finish('debloat', 'error', {'ok': False, 'message': str(exc)})
            finally:
                self._debloat_run_lock.release()
        threading.Thread(target=work, daemon=True).start()
        return {'ok': True, 'key': 'debloat'}

    @traced
    def windows_status(self):
        return self._windows_setup.status()

    @traced
    def windows_editions(self):
        return self._windows_setup.editions()

    @traced
    def windows_change_edition(self, target, confirmed=False):
        return self._windows_setup.change_edition(target, confirmed)

    @traced
    def windows_setup(self, action):
        return self._windows_setup.launch(action)

    @traced
    def restore_point(self):
        if "restore" in self._busy:
            return {"ok": False, "created": False,
                    "message": "A restore point is already being created."}
        self._busy.add("restore")
        try:
            rc, out = run(["powershell", "-NoProfile", "-Command",
                           "$ErrorActionPreference = 'Stop'; "
                           "Enable-ComputerRestore -Drive 'C:\\'; "
                           "Checkpoint-Computer -Description "
                           "'TechLoungeTweaks' -RestorePointType "
                           "'MODIFY_SETTINGS' "
                           "-WarningVariable skipped -WarningAction SilentlyContinue; "
                           "if ($skipped) { 'TLT_SKIPPED' } else { 'TLT_CREATED' }"])
            # Windows can skip a checkpoint with a localised warning and exit 0.
            status = (out or "").strip()
            if rc == 0 and status == "TLT_CREATED":
                self._record("Created a Windows restore point")
                return {"ok": True, "created": True, "message": "Restore point created."}
            if rc == 0 and (status == "TLT_SKIPPED" or "already been created" in status.lower()):
                return {"ok": True, "created": False,
                        "message": ("Windows skipped this save. This can happen if it "
                                    "made a restore point in the last 24 hours.")}
            return {"ok": False, "created": False,
                    "message": "Couldn’t confirm a new restore point. Check System Protection in Windows."}
        finally:
            self._busy.discard("restore")

    @traced
    def boot_optimizer(self, mode="preview"):
        import base64
        import subprocess
        import tempfile
        import boot_payload
        from tweaks_engine import CREATE_NO_WINDOW
        events = []
        try:
            folder = os.path.join(os.environ.get("LOCALAPPDATA",
                                                 tempfile.gettempdir()),
                                  "TechLoungeTweaks")
            os.makedirs(folder, exist_ok=True)
            ps1 = os.path.join(folder, "Optimize-Boot.ps1")
            with open(ps1, "w", encoding="utf-8", newline="") as fh:
                fh.write(base64.b64decode(boot_payload.B64).decode("utf-8"))
            args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", ps1, "-RollbackFilePath",
                    os.path.join(folder, "boot-rollback.json")]
            if mode == "undo":
                args.append("-Rollback")
            if mode == "preview":
                args.append("-WhatIf")
            p = subprocess.Popen(args, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, text=True,
                                 bufsize=1, encoding="utf-8",
                                 errors="replace",
                                 creationflags=CREATE_NO_WINDOW)
            section = ""
            for line in p.stdout:
                ev = bootparse.parse_line(line)
                if not ev:
                    continue
                if ev[0] == "step":
                    section = ev[1]
                events.append([ev[0], ev[1], ev[2], section])
                self._emit("bootline", {"kind": ev[0], "text": ev[1],
                                        "detail": ev[2]})
            p.wait()
        except Exception as e:
            return {"error": str(e)}
        planned, done, skipped, attention, findings = bootparse.summarise(
            [tuple(e) for e in events])
        return {"planned": planned, "done": done, "skipped": skipped,
                "attention": attention, "findings": findings}

    @staticmethod
    def _sys32(exe):
        """Absolute path to a System32 tool.

        Never rely on PATH here: a frozen app's PATH starts with the
        PyInstaller extraction dir, and resolving 'chkdsk' through it was
        producing [WinError 5] Access is denied on CreateProcess.
        """
        root = os.environ.get("SystemRoot", r"C:\Windows")
        for sub in ("System32", "Sysnative"):
            cand = os.path.join(root, sub, exe)
            if os.path.exists(cand):
                return cand
        return exe

    def _res_cmds(self):
        return {
            "sfc": [self._sys32("sfc.exe"), "/scannow"],
            "dism": [self._sys32("dism.exe"), "/Online",
                     "/Cleanup-Image", "/RestoreHealth"],
            "chkdsk": [self._sys32("chkdsk.exe"), "C:", "/scan"],
        }

    @staticmethod
    def _verdict(key, text, rc, cancelled):
        """Turn tool output into a plain answer: was anything wrong or not."""
        if cancelled:
            return "cancelled", "Cancelled before it finished."
        low = (text or "").lower()

        if key == "sfc":
            if "did not find any integrity violations" in low:
                return "clean", "No problems found. All protected system files are intact."
            if "found corrupt files and successfully repaired" in low:
                return "fixed", "Found corrupt files and repaired them all."
            if "unable to fix" in low:
                return "problem", ("Found corrupt files it could NOT repair. "
                                   "Run Windows Image Repair, then run this again.")
            if "could not perform" in low:
                return "problem", "Could not run the repair operation."
        elif key == "dism":
            if "the restore operation completed successfully" in low or \
                    "the operation completed successfully" in low:
                return "clean", "Component store is healthy. Repair completed successfully."
            if "the component store is repairable" in low:
                return "fixed", "Damage found and repaired."
            if "error" in low or rc not in (0, None):
                return "problem", f"DISM reported an error (exit code {rc})."
        elif key == "chkdsk":
            if "found no problems" in low or "no further action is required" in low:
                return "clean", "No problems found on the drive."
            if "unable to obtain a handle" in low or "access denied" in low:
                return "problem", ("Windows would not let the scan open the "
                                   "drive. Close other disk tools and retry.")
            if ("found problems" in low or "errors found" in low
                    or "run chkdsk with the /f" in low):
                return "problem", ("Errors found on the drive. Run "
                                   "'chkdsk C: /f' from an admin prompt, "
                                   "then reboot to repair them.")
            # chkdsk's own exit codes, in plain English.
            return {
                0: ("clean", "No problems found on the drive."),
                1: ("problem", "Errors were found on the drive. Run "
                               "'chkdsk C: /f' from an admin prompt and "
                               "reboot to repair them."),
                2: ("clean", "No errors. Some tidy-up is still pending - "
                             "it needs 'chkdsk C: /f' to finish, but "
                             "nothing is wrong."),
                3: ("problem", "The scan could not complete. Usually another "
                               "program is using the drive - reboot and "
                               "try again."),
            }.get(rc, ("problem", f"Finished with an unexpected result "
                                  f"(code {rc})."))

        if rc == 0:
            return "clean", "Finished with no errors reported."
        return "problem", f"Finished with exit code {rc}."

    _RES_LABELS = {"sfc": "System File Checker",
                   "dism": "Windows Image Repair",
                   "chkdsk": "Disk Check"}

    @traced
    def resource_task(self, key):
        """Start a repair scan as a background job. Returns immediately; the
        UI follows it through the job registry / 'job' events."""
        if key not in self._RES_LABELS:
            return {"started": False, "error": "Unknown repair tool."}
        return self._start_worker("res:" + key, "resource", self._RES_LABELS[key],
                                  self._run_resource, key)

    def _run_resource(self, key, jobkey):
        """Runs on a worker thread. EVERY exit path must finish the job with a
        real state + message, and log what happened - a silent thread here is
        what made the page show a bare 'Finished.' with no explanation."""
        import subprocess
        from tweaks_engine import CREATE_NO_WINDOW
        collected = []
        proc = None
        rc = None
        try:
            if not is_admin():
                # sfc / dism / chkdsk all refuse to do anything unelevated and
                # exit within a second. Say so instead of reporting a result.
                self._job_finish(jobkey, "error", result={
                    "ok": False, "state": "problem",
                    "message": ("This scan needs administrator rights and the "
                                "app is not elevated. Close it and reopen with "
                                "Run as administrator.")})
                log(f"resource {key}: refused, not elevated")
                return

            cmd = self._res_cmds()[key]
            # These tools write UTF-16 to a redirected pipe, so decode bytes
            # ourselves rather than letting Python assume UTF-8 - reading them
            # as UTF-8 produced NUL-riddled junk that matched none of the
            # verdict phrases, so every scan came back with a generic result.
            popen_kw = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL,
                            creationflags=CREATE_NO_WINDOW)
            log(f"resource {key}: spawning {cmd}")
            try:
                proc = subprocess.Popen(cmd, **popen_kw)
            except OSError as e:
                if getattr(e, "winerror", None) != 5:
                    raise
                log(f"resource {key}: direct spawn denied, retrying via cmd.exe")
                proc = subprocess.Popen(
                    [self._sys32("cmd.exe"), "/c"] + cmd, **popen_kw)

            self._running[key] = proc
            # Decode FIRST, split lines second. Splitting the raw bytes on
            # b"\r" is wrong for UTF-16LE, where a newline is 0D 00 - the
            # orphaned 00 shifts every later line by one byte and the text
            # comes out as CJK gibberish.
            raw = b""            # undecoded bytes (may end mid-character)
            text_buf = ""        # decoded text not yet split into lines
            enc = None
            while True:
                # read1: hand back whatever has arrived. Plain read(n) blocks
                # until it has all n bytes, so a tool that goes quiet mid-run
                # (DISM does, for minutes) showed nothing at all.
                chunk = proc.stdout.read1(4096)
                if not chunk:
                    break
                raw += chunk
                if enc is None:
                    enc = self._sniff_encoding(raw)
                    if enc is None and len(raw) < 64:
                        continue          # not enough to tell yet
                    enc = enc or "cp1252"
                if enc == "utf-16-le":
                    usable = len(raw) - (len(raw) % 2)   # whole code units only
                else:
                    usable = len(raw)
                if usable:
                    text_buf += raw[:usable].decode(enc, "replace")
                    raw = raw[usable:]
                # Now split on real newlines in the decoded text.
                parts = re.split(r"[\r\n]+", text_buf)
                text_buf = parts.pop()          # keep the incomplete tail
                for part in parts:
                    part = self._clean_line(part)
                    if not part:
                        continue
                    collected.append(part)
                    # These tools report their own percentage ("Verification
                    # 21% complete.", DISM's [====  30.0% ====]) - use it for a
                    # real progress bar instead of a bar that just animates.
                    pct = self._parse_percent(part)
                    fields = {"line": part[:160]}
                    if pct is not None:
                        fields["progress"] = pct
                    self._job_update(jobkey, throttle=0.25, **fields)
            leftover = (text_buf + raw.decode(enc or "cp1252", "replace")
                        ).strip("\x00 \t\r\n")
            if leftover:
                collected.append(leftover)
            proc.wait()
            rc = proc.returncode
            log(f"resource {key}: exit {rc}, {len(collected)} lines")
        except Exception as e:
            self._running.pop(key, None)
            msg = str(e)
            if getattr(e, "winerror", None) == 5:
                msg = ("Windows refused to start the tool (Access denied). "
                       "Usually antivirus blocking it - "
                       f"{'the app IS elevated' if is_admin() else 'the app is NOT running as admin'}.")
            log(f"resource {key} FAILED\n" + traceback.format_exc())
            self._job_finish(jobkey, "error",
                             result={"ok": False, "state": "problem",
                                     "message": msg or "The scan could not run."})
            return

        cancelled = getattr(proc, "_tl_cancelled", False)
        self._running.pop(key, None)
        blob = " ".join(collected[-60:])
        try:
            state, message = self._verdict(key, blob, rc, cancelled)
        except Exception:
            log(f"resource {key}: verdict failed\n" + traceback.format_exc())
            state, message = "problem", f"Finished with exit code {rc}."
        if not message:
            message = f"Finished with exit code {rc}."
        log(f"resource {key}: verdict {state} - {message}")
        self._job_finish(jobkey, "cancelled" if cancelled else "done",
                         result={"ok": state in ("clean", "fixed"),
                                 "state": state, "message": message})

    _PCT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
    _CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

    @classmethod
    def _clean_line(cls, text):
        """DISM redraws its progress bar with backspaces and pads it with
        '=' and spaces; strip that down to something readable."""
        text = cls._CTRL.sub("", text)
        text = text.replace("\x7f", "")
        # [=========  42.0%  =========]  ->  42.0%
        bar = re.match(r"^\s*\[[=\s]*([\d.]+%)[=\s]*\]\s*$", text)
        if bar:
            return bar.group(1) + " complete"
        return text.strip(" \t")

    @classmethod
    def _parse_percent(cls, line):
        """0..1 progress out of a tool's own output line, or None."""
        m = cls._PCT.search(line)
        if not m:
            return None
        try:
            val = float(m.group(1))
        except ValueError:
            return None
        if 0.0 <= val <= 100.0:
            return val / 100.0
        return None

    @staticmethod
    def _sniff_encoding(raw):
        """Which codec this console tool is using. sfc.exe emits UTF-16LE down
        a pipe; dism and chkdsk emit the ANSI codepage. Returns None when
        there is not enough evidence yet."""
        if raw.startswith(b"\xff\xfe"):
            return "utf-16-le"
        head = raw[:256]
        if not head:
            return None
        # UTF-16LE ASCII text puts a NUL in every odd position.
        odd_nuls = sum(1 for i in range(1, len(head), 2) if head[i] == 0)
        odd_total = len(range(1, len(head), 2))
        if odd_total and odd_nuls / odd_total > 0.8:
            return "utf-16-le"
        if b"\x00" not in head:
            return "cp1252"
        return None

    @traced
    def cancel_task(self, key):
        # Accept either the raw key ("sfc") or the job key ("res:sfc").
        raw = key.split(":", 1)[1] if key.startswith("res:") else key
        proc = self._running.get(raw)
        if not proc:
            return {"ok": False}
        try:
            setattr(proc, "_tl_cancelled", True)
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        except Exception as e:
            log(f"cancel {raw}: {e}")
        return {"ok": True}

    @traced
    def bios_info(self):
        import biosinfo

        def build():
            try:
                rows = [list(r) for r in biosinfo.collect()]
                supported, label, _ns = biosinfo.vendor_support()
                return {"rows": rows, "supported": supported, "label": label}
            except Exception as e:
                return {"rows": [["Error", str(e)]], "supported": False}
        return self._cached("bios", build)


def _remember_speed_test(result):
    """Share only the last complete reading between the dashboard and tray."""
    if any(k in result for k in ("error", "__error__", "download_error", "upload_error", "live_fields")):
        return
    if result.get("grade") not in ("A+", "A", "B", "C", "D", "F"):
        return
    summary = {"grade": result["grade"], "tested_at_ms": time.time_ns() // 1_000_000}
    for key in ("download_mbps", "upload_mbps", "idle_ms"):
        value = result.get(key)
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            return
        if key != "idle_ms" and not value:
            return
        summary[key] = value
    if result.get("network") == "ookla" and result.get("download_server"):
        summary["download_server"] = summary["upload_server"] = result["download_server"][:92]
    if result.get("fallback"):
        summary["fallback"] = True
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\TechLoungeTweaks") as key:
            winreg.SetValueEx(key, "LastSpeedTest", 0, winreg.REG_SZ, json.dumps(summary, ensure_ascii=False))
    except (ImportError, OSError):
        # A read-only profile should still get its live test results.
        pass


def _clean(d):
    """Make results JSON-safe."""
    if isinstance(d, dict):
        return {k: _clean(v) for k, v in d.items()}
    if isinstance(d, (list, tuple)):
        return [_clean(v) for v in d]
    if isinstance(d, float):
        return round(d, 2)
    return d


WEBVIEW2_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def webview2_version():
    """Installed Evergreen WebView2 runtime version, or None.

    pywebview silently falls back to MSHTML (Internet Explorer) when the
    runtime is missing. IE cannot render this UI, so the app comes up as a
    broken white page instead of saying what is wrong. We check first.
    """
    import winreg
    for hive, path in (
        (winreg.HKEY_LOCAL_MACHINE,
         rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_GUID}"),
        (winreg.HKEY_LOCAL_MACHINE,
         rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_GUID}"),
        (winreg.HKEY_CURRENT_USER,
         rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_GUID}"),
    ):
        try:
            with winreg.OpenKey(hive, path) as k:
                pv = winreg.QueryValueEx(k, "pv")[0]
                if pv and pv != "0.0.0.0":
                    return pv
        except OSError:
            continue
    return None


def require_webview2():
    """Return True if we can render. Otherwise explain and bail."""
    ver = webview2_version()
    if ver:
        log(f"webview2 runtime: {ver}")
        return True

    log("webview2 runtime: NOT FOUND - refusing to start on MSHTML")
    url = "https://developer.microsoft.com/microsoft-edge/webview2/"
    msg = (
        "Tech Lounge Tweaks needs the Microsoft WebView2 Runtime, "
        "which is not installed on this PC.\n\n"
        "Without it Windows falls back to Internet Explorer, which cannot "
        "display this app - you would get a broken white window.\n\n"
        "Click OK to open the Microsoft download page. Get the "
        "\"Evergreen Standalone Installer\" for x64, install it, "
        "then reboot and open this app again.\n\n"
        "Note: WebView2 is a normal Windows component used by Office, Teams "
        "and many other apps. It should not be uninstalled."
    )
    try:
        # 0x40 = MB_ICONINFORMATION, 0x1 = MB_OKCANCEL
        rc = ctypes.windll.user32.MessageBoxW(
            None, msg, "WebView2 Runtime required", 0x40 | 0x1)
        if rc == 1:
            os.startfile(url)
    except Exception:
        pass
    return False


def _close_splash():
    """Close the PyInstaller native splash. No-op in non-splash/dev runs."""
    try:
        import pyi_splash  # only present in --splash builds
        pyi_splash.close()
    except Exception:
        pass


def centre_window(window, screen=None):
    """Centre the hidden dashboard using the destination monitor's native pixels."""
    from System.Drawing import Rectangle, Size
    from System.Windows.Forms import Screen, Cursor
    native = window.native
    screen = screen or Screen.FromPoint(Cursor.Position)
    work = screen.WorkingArea
    get_dpi = ctypes.windll.user32.GetDpiForWindow
    get_dpi.argtypes = [ctypes.c_void_p]
    handle = native.Handle.ToInt64()
    dpi = get_dpi(handle) or 96
    width, height = native.Width, native.Height
    if Screen.FromHandle(native.Handle).DeviceName != screen.DeviceName:
        # Moving between monitors can resize the window synchronously. Let that
        # finish before setting the minimum size and computing the final centre.
        native.MinimumSize = Size.Empty
        native.Bounds = Rectangle(work.Left, work.Top, min(width, work.Width), min(height, work.Height))
        target_dpi = get_dpi(handle) or dpi
        width, height = round(width * target_dpi / dpi), round(height * target_dpi / dpi)
        dpi = target_dpi
    minimum = Size(min(round(640 * dpi / 96), work.Width), min(round(420 * dpi / 96), work.Height))
    native.MinimumSize = minimum
    width = min(max(width, minimum.Width), work.Width)
    height = min(max(height, minimum.Height), work.Height)
    native.Bounds = Rectangle(work.Left + (work.Width - width) // 2,
                              work.Top + (work.Height - height) // 2, width, height)


def main():
    hide_support_folders()
    if not is_admin():
        relaunch_as_admin()
        return

    if not require_webview2():
        return

    with serve_ui(here("web"), webview.settings['DEFAULT_HTTP_PORT']) as address:
        api = _show_dashboard(address)
    if getattr(api, '_shutdown_complete', False):
        api._updates.finish_restart()


def _show_dashboard(address):
    log("=" * 50)
    log(f"start: frozen={getattr(sys, 'frozen', False)} exe={sys.executable}")
    from maintenance import Maintenance
    from driver_recovery import DriverRecovery
    import switch_history
    api = Api()
    api._history = switch_history
    api._device_updates.recovery = DriverRecovery()
    api._maintenance = Maintenance()
    window = webview.create_window(
        "Tech Lounge Tweaks",
        address,
        js_api=api,
        width=1380, height=900, min_size=(640, 420),
        resizable=True,
        hidden=True,
        frameless=True, easy_drag=False,
        background_color="#0a0b12",
    )
    api._window = window
    def prepare_native_window():
        from native_frame import NativeFrame
        # WinForms must finish loading pythonnet on the UI thread before
        # hardware queries use System.Management from a worker thread.
        threading.Thread(target=api._warm_tweaks, daemon=True).start()
        def provision_memory():
            try:
                import temp_menu
                temp_menu.provision()
            except Exception as exc:
                log(f"DWM idle check unavailable: {exc}")
        threading.Thread(target=provision_memory, daemon=True).start()
        api._native_frame = NativeFrame(window.native.Handle.ToInt64())
        centre_window(window)
        if api._updates.install_root:
            companion_signals.watch_exit(api._exit_from_tray, lambda view: api._emit('hardware_open', view))
    window.events.before_show += prepare_native_window
    window.events.closing += api._on_closing
    log("window created")

    # THE fix for "hangs on first launch, works on reopen": the app runs as
    # administrator (needed to write HKLM), and WebView2's sandboxed browser
    # process deadlocks against that elevation on the GUI thread. Passing
    # --no-sandbox (plus the GPU-sandbox variant) lets WebView2 initialise
    # inside an elevated process reliably. This env var is the supported way
    # to hand extra flags to WebView2, read at start-up.
    prev = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (
        (prev + " " if prev else "") + "--no-sandbox --disable-gpu-sandbox").strip()

    if _runtime:
        _runtime.join()
    log("starting webview…")
    webview.start(gui="edgechromium", private_mode=False, debug=False)
    return api


if __name__ == "__main__":
    main()
