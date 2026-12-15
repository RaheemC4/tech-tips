"""Local activity history. Undo uses the live tweak engine, never this file."""
from contextlib import contextmanager, ExitStack
import json
import os
import shutil
import threading
import time
import winreg

import startup_summary
from update_lock import file_lease


# Serialize local writers before they open or initialise the cross-process lock.
_history_writer = threading.Lock()


def device_problem(row):
    # Disabled, missing and disconnected devices have separate states.
    return row.get('problem') not in (None, 0, 22, 24, 45)


def boot_id():
    # Missing on some Windows configurations. Never guess a restart from a clock change.
    try:
        path = r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            value, kind = winreg.QueryValueEx(key, "BootId")
            if kind == winreg.REG_DWORD:
                return value
    except OSError:
        pass


def _read():
    try:
        path = startup_summary.cache_path("maintenance")
        if path.stat().st_size <= 256 * 1024:
            record = json.loads(path.read_text("utf-8"))["activity"]
            if isinstance(record, dict):
                return record
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        pass
    return None


def _states(values):
    if not isinstance(values, dict):
        return {}
    return {k: v for k, v in values.items() if type(v) is bool and len(k) <= 120}


class Maintenance:
    def __init__(self):
        self.lock = threading.Lock()
        self.loaded = False
        self.scanned = False
        self.unknown = []
        self.device_errors = None

    def _load(self):
        saved = _read()
        if saved is None:
            if self.loaded:
                return
            saved = {}
        self.boot = boot_id()
        self.baseline = _states(saved.get("baseline"))
        old = saved.get("boot")
        same_boot = type(old) is int and old == self.boot
        self.reference = (_states(saved.get("reference")) if same_boot else self.baseline.copy()
                          if type(old) is int and self.boot is not None else {})
        # With no boot ID only this window's own requests are trustworthy.
        if not self.loaded or self.boot is not None:
            self.reboot = same_boot and saved.get("restart") is True
            self.shutdown = same_boot and saved.get("shutdown") is True
        events = saved.get("events")
        self.events = [e for e in events[:60] if isinstance(e, dict) and isinstance(e.get("label"), str)
                       and type(e.get("time")) is int and 0 < e["time"] < 10**11] if isinstance(events, list) else []
        if not self.loaded or self.boot is not None:
            self.reasons = []
            if self.reboot or self.shutdown:
                reasons = saved.get('reasons')
                if isinstance(reasons, list):
                    self.reasons = [s[:120] for s in reasons[:64] if isinstance(s, str) and s.strip()]
                elif reasons is None:
                    # Older versions kept only the batch result. Never infer a
                    # pending restart from a previous boot's activity.
                    import psutil
                    try:
                        started = psutil.boot_time()
                        if any(e['time'] >= started and e['label'].startswith('Driver updates · ')
                               and 'restart your pc' in e['label'].lower() for e in self.events):
                            self.reasons = ['Driver updates']
                    except (OSError, psutil.Error):
                        pass
        self.loaded = True

    @contextmanager
    def _change(self):
        # Atomic replacement protects readers. Lock the whole read/modify/write
        # so a second dashboard cannot erase the first one's changes.
        with self.lock, _history_writer, ExitStack() as stack:
            try:
                path = startup_summary.cache_path("maintenance").with_suffix(".lock")
                stack.enter_context(file_lease(path, timeout=0.5))
                writable = True
            except (KeyError, OSError, RuntimeError):
                writable = False  # A history write must never fail the user's action.
            self._load()
            yield
            if writable:
                startup_summary._save("maintenance", "activity", dict(
                    boot=self.boot, baseline=self.baseline, reference=self.reference,
                    events=self.events, restart=self.reboot, shutdown=self.shutdown, reasons=self.reasons))

    def scan(self, payload):
        with self._change():
            self.unknown = [t["key"] for t in payload if t["applied"] is None]
            # Preserve the last known value for a temporarily unreadable switch.
            # Omit it from today's comparison until a real reading is available.
            self.baseline = _states({t["key"]: self.baseline.get(t["key"]) if t["applied"] is None
                                     else t["applied"] for t in payload})
            self.scanned = True

    def record(self, label, changes=None, restart=False, shutdown=False, reasons=()):
        with self._change():
            if changes:
                for key, value in changes.items():
                    if type(value) is bool:
                        self.baseline[key] = value
                        self.reference.pop(key, None)
                        if key in self.unknown:
                            self.unknown.remove(key)
            self.reboot |= bool(restart)
            self.shutdown |= bool(shutdown)
            if restart or shutdown:
                self.reasons = list(dict.fromkeys([*self.reasons, *reasons]))[:64]
            self.events.insert(0, {"label": label[:180], "time": int(time.time())})
            del self.events[60:]

    def summary(self):
        try:
            disk = shutil.disk_usage(os.environ["SystemRoot"])
            free = round(disk.free / 1024**3, 1)
            low = disk.free < min(10 * 1024**3, disk.total * 0.05)
        except (OSError, KeyError):
            low = free = None
        with self.lock:
            self._load()
            compared = self.reference.keys() & self.baseline.keys() if self.scanned else set()
            compared.difference_update(self.unknown)
            changed = sorted(k for k in compared if self.baseline[k] != self.reference[k])
            return dict(events=list(self.events), lowSpace=low, freeGB=free, checked=self.scanned,
                        recorded=len(self.baseline), unchanged=len(compared)-len(changed),
                        restart=self.reboot, shutdown=self.shutdown, bootKnown=self.boot is not None, compared=len(compared),
                        changed=changed, previous={k: self.reference[k] for k in changed},
                        reasons=list(self.reasons), unknown=list(self.unknown), devices=self.device_errors)
