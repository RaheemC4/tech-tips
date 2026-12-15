"""Driver selection, verified package updates and single-package driver removal."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import threading
import time

import device_inventory
import driver_catalog
import driver_packages
import drivers

VOICE_CLARITY_ID = r'SWC\VEN_MSFT&AUDIO_EFFECTPACK_VOICECLARITY'
RECENT_WINDOWS_SECONDS = 5 * 60


class DriverError(Exception):
    pass


class Cancelled(DriverError):
    pass


def _serviceable(device):
    """Only identified devices with a third-party OEM package."""
    return (bool(device.get('instance'))
            and bool(device.get('version')) and bool(device.get('provider'))
            and not device['provider'].casefold().startswith('microsoft')
            and re.fullmatch(r'oem[0-9]+\.inf', device.get('inf') or '', re.I) is not None)


def _removable(device):
    return (device.get('problem') == 0 and (device.get('kind') or '').casefold() in
            {'net', 'bluetooth', 'media', 'camera', 'image', 'printer', 'printqueue'}
            and _serviceable(device))


def _check_package(original):
    inf = original['inf'].casefold()
    matches = [d for d in device_inventory.devices(include_disconnected=True)
               if (d.get('inf') or '').casefold() == inf]
    if matches != [original]:
        raise DriverError('This package changed or is shared by other devices. Check Device Manager.')


def _pnputil(*args):
    tool = Path(os.environ['SystemRoot']) / 'System32' / 'pnputil.exe'
    return subprocess.run([str(tool), *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW).returncode


def _backup_package(inf):
    folder = Path(os.environ['LOCALAPPDATA']) / 'TechLoungeTweaks' / 'Driver backups'
    folder.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix=inf + '-', dir=folder))
    if _pnputil('/export-driver', inf, str(dest)) != 0 or not any(dest.rglob('*.inf')):
        raise DriverError('The driver backup failed. The driver was left installed.')
    return dest


def export_inventory(folder):
    """Export public driver details only. Never write scan keys or device IDs."""
    import csv
    rows = device_inventory.grouped(device_inventory.devices())
    path = Path(folder) / time.strftime('Tech Lounge drivers %Y-%m-%d %H%M%S.csv')

    def cell(value):
        text = str(value) if value is not None else ''
        # Device names and providers can be arbitrary strings in a spreadsheet.
        return "'" + text if text.lstrip().startswith(('=', '+', '-', '@')) else text

    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
        writer.writerow(['Device', 'Category', 'Provider', 'Installed version', 'Driver date', 'Driver file', 'Devices'])
        for row in rows:
            writer.writerow(cell(row[k]) for k in ('name', 'group', 'provider', 'version', 'date', 'inf', 'count'))
    return str(path)


def _match(offer, devices):
    """Only a single, exact match can be selected. Windows still owns ranking."""
    keys = {k.upper() for k in offer.get('hardware', []) if k}
    matches = [d for d in devices if keys.intersection(d.get('hardware', []))]
    if (str(offer.get('class')).casefold() == 'display'
            or any(d.get('kind', '').casefold() == 'display' for d in matches)):
        return None, 'graphics'
    if len(matches) != 1:
        return None, 'multiple' if matches else 'unmatched'
    device = matches[0]
    if device.get('problem') != 0:
        return device, 'status'
    if (offer.get('eligible') is not True or not offer.get('id') or not offer.get('revision')
            or not offer.get('title') or not offer.get('provider')
            or not device.get('kind') or device['kind'].casefold() == 'firmware'
            or str(offer.get('class')).casefold() == 'firmware'):
        return device, 'windows'
    return device, ''


def _read(message):
    if not message:
        raise DriverError('Windows Update did not respond. Check Windows Update and try again.')
    data = json.loads(message)
    if data.get('error'):
        raise DriverError(data['error'])
    return data


def _helper():
    script = Path(__file__).with_name('driver_bridge.ps1').read_text(encoding='utf-8')
    return subprocess.Popen(
        [str(drivers._powershell()), '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', script],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW)


def _search(cancel, *, online=True):
    deadline = time.monotonic() + 180
    with _helper() as proc:
        request = b'scan\n' if online else b'offline\n'
        try:
            while not cancel.is_set():
                try:
                    out, _ = proc.communicate(request, timeout=.4)
                    return _read(out)['offers']
                except subprocess.TimeoutExpired:
                    request = None
                    if time.monotonic() >= deadline:
                        raise DriverError('Windows Update took too long. Check your connection and try again.')
            raise Cancelled('Driver check cancelled.')
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()


def _validate(offer, original):
    current, reason = _match(offer, device_inventory.devices_for_update())
    if reason or current != original:
        raise DriverError('The device or its driver changed. Check again before installing.')


def _install(offer, original, progress):
    # The child searches again and waits for permission at both boundaries.
    # Closing stdin on any mismatch releases it without an installation.
    with _helper() as proc:
        def exchange(command, timeout=None):
            proc.stdin.write((command + '\n').encode('ascii'))
            proc.stdin.flush()
            if timeout is None:
                # Once Windows is servicing a driver never terminate its installer.
                return _read(proc.stdout.readline())
            timer = threading.Timer(timeout, proc.kill)
            timer.start()
            try:
                reply = proc.stdout.readline()
            finally:
                timer.cancel()
                timer.join()
            if not reply:
                raise DriverError('Windows Update stopped responding before installation. Check again.')
            return _read(reply)

        lookup = exchange('install', 180)
        fresh = lookup['offers']
        indices = [i for i, row in enumerate(fresh) if row == offer]
        if len(indices) != 1:
            raise DriverError('The Windows Update offer changed. Check again before installing.')
        _validate(offer, original)
        if indices[0] in lookup.get('cached', []):
            progress('Checking saved download', download='checking')
        else:
            progress('Preparing the Windows Update driver', download='downloading')
        ready = exchange(f'select {indices[0]}', 600)
        if ready.get('reboot'):
            return ready
        if ready.get('ready') is not True:
            raise DriverError('Windows could not prepare this driver.')
        progress('Checking the downloaded driver', download='downloaded', install='checking',
                 reused=bool(ready.get('reused')))
        _validate(offer, original)
        progress('Installing the driver. Follow any Windows prompts.', install='installing')
        return exchange('install')


class DriverUpdates:
    """One operation per app. The WebView only receives temporary selection keys."""
    def __init__(self):
        self.lock = threading.Lock()
        self.action = None
        self.cancel = threading.Event()
        self._choices = {}
        self._removals = {}
        self._rollbacks = {}
        self.recovery = None
        self._last_online = None
        self._refresh = None

    def cancel_refresh(self):
        # Called under lock. A late Windows response must never replace the
        # selection keys of a new check, rollback or installation.
        if self._refresh:
            self._refresh['stop'].set()
            self._refresh = None

    def refresh_windows(self, token):
        with self.lock:
            pending = self._refresh
            if not pending or pending['token'] != token or pending.get('started'):
                return False
            pending['started'] = True
        try:
            offers = pending['windows'].result()
            if pending['stop'].is_set() or device_inventory.devices() != pending['devices']:
                return False
        except (DriverError, OSError, ValueError):
            return False
        with self.lock:
            if pending is not self._refresh:
                return False
            pending['offers'] = offers
            return True

    def complete_refresh(self, token):
        # The UI takes the normal action lock before committing. Until then
        # the quick results stay usable, including during an online timeout.
        with self.lock:
            pending = self._refresh
            if self.action or not pending or pending['token'] != token or 'offers' not in pending:
                return None
            self._refresh = None
            return self._results(pending['devices'], pending['matches'], pending['partial'],
                                 pending['offers'])

    def inventory(self):
        devices = device_inventory.devices()
        rows = device_inventory.grouped(devices)
        packages = {}
        for device in devices:
            inf = (device.get('inf') or '').casefold()
            packages[inf] = device if inf not in packages else None
        removals = {}
        rollbacks = {}
        for row in rows:
            device = packages.get((row.get('inf') or '').casefold())
            if device and _removable(device):
                key = secrets.token_hex(16)
                removals[key] = device
                row['removeKey'] = key
            if device and device.get('hardware') and ('removeKey' in row or (
                    (device.get('kind') or '').lower() == 'display' and _serviceable(device))):
                key = secrets.token_hex(16)
                rollbacks[key] = device
                row['rollbackKey'] = key
        with self.lock:
            self._removals = removals
            self._rollbacks = rollbacks
        return rows

    def _invalidate_actions(self):
        self._rollbacks.clear()
        self._choices.clear()
        self._removals.clear()

    def rollback(self, key, progress):
        device = self._rollbacks.get(key) if isinstance(key, str) else None
        if not device:
            raise DriverError('Refresh the installed driver list and choose the device again.')
        self._last_online = None
        self._invalidate_actions()
        _check_package(device)
        progress('Backing up your current driver')
        backup = _backup_package(device['inf'])
        _check_package(device)
        progress('Waiting for Windows to restore the previous driver')
        try:
            reboot = device_inventory.rollback(device['instance'])
        except OSError as exc:
            if getattr(exc, 'winerror', None) == 1223:
                raise DriverError('Rollback cancelled. Your current driver is still installed.') from exc
            raise DriverError('Windows could not restore this driver. Check Device Manager.') from exc
        if reboot is None:
            raise DriverError('Windows has no previous driver for this device. Your driver was left in place.')
        for delay in (0, .3, .8, 1.5):
            if delay:
                time.sleep(delay)
            try:
                active = driver_packages.active_device(device_inventory.devices(), device)
            except OSError:
                continue
            if (active.get('problem') == 0 and active.get('version')
                    and (active['version'], active.get('inf')) != (device['version'], device['inf'])):
                return dict(ok=True, reboot=reboot, backup=str(backup), restartDevices=[device_inventory.device_name(device)] if reboot else [],
                            message=f"Restored driver {active['version']}." + (' Restart your PC to finish.' if reboot else ''))
        return dict(ok=False, reboot=reboot, backup=str(backup), restartDevices=[device_inventory.device_name(device)] if reboot else [],
                    message='Restart your PC to finish the rollback.' if reboot else
                    'Could not confirm the previous driver. Check Device Manager.')

    def backup(self, key, progress):
        choice = self._choices.get(key) if isinstance(key, str) else None
        if not choice or not re.fullmatch(r'oem\d+\.inf', choice[1].get('inf') or '', re.I):
            raise DriverError('Check for updates again to find this driver.')
        device = choice[1]
        if device not in device_inventory.devices():
            raise DriverError('This driver changed. Check for updates again.')
        progress('Backing up ' + device_inventory.device_name(device))
        return {'ok': True, 'backup': str(_backup_package(device['inf'])), 'message': 'Driver backup saved.'}

    def uninstall(self, key, progress):
        self._last_online = None
        device = self._removals.get(key) if isinstance(key, str) else None
        if not device or not _removable(device):
            raise DriverError('This selection has expired. Refresh the list of installed drivers.')
        self._invalidate_actions()
        _check_package(device)
        progress('Backing up the installed driver')
        backup = _backup_package(device['inf'])
        _check_package(device)
        progress('Uninstalling the selected driver')
        # Never force a removal or let the helper reboot the PC.
        code = _pnputil('/delete-driver', device['inf'], '/uninstall')
        reboot = code == 3010
        ok = reboot or (code == 0 and not any(
            (d.get('inf') or '').casefold() == device['inf'].casefold() for d in device_inventory.devices()))
        status = ('Restart your PC to finish uninstalling.' if reboot else 'Driver uninstalled.' if ok
                  else 'Could not confirm removal. Check Device Manager.')
        return {'ok': ok, 'reboot': reboot, 'message': status, 'backup': str(backup),
                'restartDevices': [device_inventory.device_name(device)] if reboot else []}

    def stop_scan(self):
        with self.lock:
            self.cancel_refresh()
            if self.action == 'scan':
                self.cancel.set()
                return True
            return False

    def _windows_offers(self, recent):
        if recent:
            try:
                return _search(self.cancel, online=False), True
            except Cancelled:
                raise
            except (DriverError, OSError, ValueError):
                if self.cancel.is_set():
                    raise Cancelled('Driver check cancelled.')
                # Windows may have cleared its local update database.
        return _search(self.cancel), False

    def scan(self, progress=None, *, automatic=False, quick=False):
        with self.lock:
            self.cancel_refresh()
        # Invalidate selections immediately, but keep unconsumed retry keys
        # until a successful scan replaces the previous batch on screen.
        self._choices = {k: v for k, v in self._choices.items() if k.startswith('retry:')}
        windows_error = None
        # Only automatic return visits can use Windows' own recent inventory.
        # Never persist device IDs, old offers or installation keys to disk.
        recent = False
        devices = None
        previous = self._last_online
        self._last_online = None
        if automatic and previous and 0 <= time.monotonic() - previous[0] < RECENT_WINDOWS_SECONDS:
            devices = device_inventory.devices()
            recent = devices == previous[1]
        if progress:
            progress('Checking devices against recent Windows Update results and the live catalog' if recent
                     else 'Checking Windows Update and the Microsoft Update Catalog')
        # On first entry let the live Windows check run alongside the catalog.
        # It has a separate lifetime once the catalog becomes actionable.
        early = automatic and quick and not recent
        stop = threading.Event() if early else self.cancel
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            windows = pool.submit(_search, stop) if early else pool.submit(self._windows_offers, recent)
            if devices is None:
                devices = device_inventory.devices()
            matches, partial = driver_catalog.compare(devices, self.cancel)
            if early and not windows.done():
                result = self._results(devices, matches, partial, [], local=True)
                with self.lock:
                    if self.cancel.is_set():
                        raise Cancelled('Driver check cancelled.')
                    result['refresh'] = secrets.token_hex(16)
                    self._refresh = dict(token=result['refresh'], stop=stop, windows=windows,
                                         devices=devices, matches=matches, partial=partial)
                return result
            if progress and not windows.done() and not self.cancel.is_set():
                line = ('No matches in the catalog. Waiting for Windows Update.'
                        if not matches and not partial else 'Finishing the Windows Update check')
                progress(line, driverPreview=[row.copy() for row, _ in matches])
            try:
                offers, local = (windows.result(), False) if early else windows.result()
            except Cancelled:
                raise
            except (DriverError, OSError, ValueError) as exc:
                windows_error = exc
                offers, local = [], False
            return self._results(devices, matches, partial, offers, windows_error, previous, local)
        except Exception:
            stop.set()
            raise
        finally:
            pool.shutdown(wait=not early)

    def _results(self, devices, matches, partial, offers, windows_error=None, previous=None, local=False):
        if self.cancel.is_set():
            raise Cancelled('Driver check cancelled.')
        rows = []
        choices = {}
        seen = set()
        offered = set()
        # Distinguish alternative releases for one device without exposing its instance ID.
        device_groups = {}
        for offer in offers:
            # Keep the full Windows result order for the fresh install lookup.
            if (any(key and key.upper() == VOICE_CLARITY_ID for key in offer.get('hardware', []))
                    or ((offer.get('model') or '').strip().casefold() == 'voice clarity'
                        and (offer.get('provider') or '').casefold() in ('microsoft', 'microsoft corporation'))):
                continue
            identity = (offer.get('id'), offer.get('revision'))
            if identity in seen:
                continue
            seen.add(identity)
            offered.update(k.upper() for k in offer.get('hardware', []) if k)
            device, reason = _match(offer, devices)
            key = None
            if not reason:
                key = secrets.token_hex(16)
                choices[key] = (offer, device)
            rows.append({
                'deviceGroup': device_groups.setdefault(device['instance'], len(device_groups)) if key else None,
                'key': key, 'reason': reason, 'title': offer.get('title'),
                'release': f"{identity[0]}/{identity[1]}" if all(identity) else None,
                'provider': offer.get('provider'), 'date': offer.get('date'),
                'name': device_inventory.device_name(device) if device else offer.get('model'),
                'installed': device.get('version') if device else None,
                'installedInf': device.get('inf') if device else None,
            })

        comparisons = []
        for match, device in matches:
            row = match.copy()
            if offered.intersection(device['hardware']):
                continue
            source = driver_packages.source(row, device)
            if source:
                row['package'] = source
                row['deviceGroup'] = device_groups.setdefault(device['instance'], len(device_groups))
                row['key'] = secrets.token_hex(16)
                # Preserve the server-side selection even if the UI changes its copy.
                choices[row['key']] = (row.copy(), device)
            row['installedInf'] = device.get('inf')
            comparisons.append(row)
        if self.cancel.is_set():
            raise Cancelled('Driver check cancelled.')
        if windows_error and not comparisons:
            raise DriverError('Windows Update could not complete the check. Please try again.') from windows_error
        recovery = self.recovery.reconcile(devices, rows + comparisons, choices) if self.recovery else {}
        self._choices = choices
        if not windows_error and not partial:
            self._last_online = previous if local else (time.monotonic(), devices)
        return {'ok': True, 'offers': rows, 'catalogPartial': partial, 'windowsUnavailable': bool(windows_error),
                'recentWindows': local and bool(previous), 'recovery': recovery,
                'catalog': [item for item in comparisons if 'catalogId' in item],
                'references': [item for item in comparisons if 'reference' in item]}

    def install(self, key, progress):
        self._last_online = None
        if isinstance(key, list):
            return self._install_batch(key, progress)
        choice = self._choices.get(key) if isinstance(key, str) else None
        if not choice:
            raise DriverError('This selection has expired. Check for drivers again.')
        if choice[0].get('package'):
            return self._install_batch([key], progress)
        # Invalidate even on failure. Retrying must begin with a new search.
        self._invalidate_actions()
        result = _install(*choice, lambda line, **_: progress(line))
        ok = result.get('installed') is True
        return {'ok': ok, 'reboot': bool(result.get('reboot')),
                'message': ('Driver installed.' if ok else
                            f"Windows could not confirm installation ({result.get('code', 'unknown')}). Check Windows Update.")}

    def _install_batch(self, keys, progress):
        if not keys or any(not isinstance(k, str) or k not in self._choices for k in keys):
            raise DriverError('A selection has expired. Check for drivers again.')
        choices = [self._choices[k] for k in keys]
        # Progress stays in the user's selection order, even when two devices
        # have the same name and Windows needs a different servicing order.
        slots = {d.get('instance'): i for i, (_, d) in enumerate(choices)}
        if not all(slots) or len(slots) != len(choices):
            raise DriverError('Choose only one update per device.')
        self._invalidate_actions()
        # Windows Update controls its own downloads. Complete those before
        # direct network changes, then install Intel graphics last.
        def install_order(item):
            offer, device = item
            if offer.get('reference') == 'graphics':
                return 2
            if not offer.get('package'):
                return 0
            return {'net': 1, 'display': 2}.get(device.get('kind', '').lower(), 0)

        choices.sort(key=install_order)
        total = len(choices)
        if self.recovery:
            self.recovery.remember(choices)
        done = 0
        reboot = shutdown = False
        restart_devices = []
        retries = [None] * total

        rows = [{'download': 'waiting', 'install': 'waiting'} for _ in choices]
        sequence = 0

        def publish(line, throttle=0):
            nonlocal sequence
            sequence += 1
            # Replace rows rather than mutating a snapshot already on the GUI thread.
            progress(line, driverProgress=rows.copy(), driverStep=sequence, throttle=throttle)

        def reporter(device):
            slot = slots[device['instance']]
            label = device_inventory.device_name(device)

            def report(line, *, download=None, install=None, percent=None, reused=False):
                previous = rows[slot]
                rows[slot] = {'download': download or previous['download'],
                              'install': install or previous['install']}
                if reused or previous.get('reused'):
                    rows[slot]['reused'] = True
                if percent is not None:
                    rows[slot]['percent'] = percent
                publish(f'{label} · {line}', .08 if percent is not None and percent < 100 else 0)
            return report

        def failed(offer, device, error, state='failed'):
            slot = slots[device['instance']]
            reason = (str(error) if isinstance(error, (str, DriverError, driver_packages.PackageError))
                      else 'Windows could not finish this update. Try again.')
            row = rows[slot]
            rows[slot] = {'download': 'downloaded' if row['download'] in ('downloaded', 'verifying') else
                          'failed' if state == 'failed' else 'blocked',
                          'install': state, 'detail': reason}
            if row.get('reused'):
                rows[slot]['reused'] = True
            if state == 'failed':
                # Issue a new one-use key for this exact release only. The retry
                # still checks the live device, package, and Windows eligibility.
                retries[slot] = 'retry:' + secrets.token_hex(16)
                self._choices[retries[slot]] = (offer, device)
            publish(f'{device_inventory.device_name(device)} · {reason}')

        with ExitStack() as files:
            ready = []
            # Finish the downloads before changing either network adapter.
            # A bad package cannot reach its installer or block another device.
            for offer, device in choices:
                payload = None
                if offer.get('package'):
                    report = reporter(device)
                    report('Checking the download', download='checking')
                    try:
                        payload = files.enter_context(driver_packages.prepare(offer, device, report))
                    except Exception as exc:
                        # Isolate the package provider. No installer has run yet.
                        failed(offer, device, exc)
                        continue
                    report('Download verified', download='downloaded')
                ready.append((offer, device, payload))

            for offer, device, payload in ready:
                report = reporter(device)
                try:
                    if offer.get('package'):
                        report('Checking the driver', install='checking')
                        result = driver_packages.install(offer, device, report, _backup_package, payload)
                    else:
                        report('Checking Windows Update', download='checking')
                        result = _install(offer, device, report)
                    if not isinstance(result, dict) or not (
                            isinstance(result.get('installed'), bool) or result.get('reboot') is True):
                        raise ValueError('Missing driver installation result')
                except Exception as exc:
                    # A lost response after setup started is ambiguous. Don't
                    # issue a retry that could run the same installer twice.
                    stage = rows[slots[device['instance']]]['install']
                    if stage in ('installing', 'confirming') and not isinstance(exc, driver_packages.PackageError):
                        failed(offer, device, 'Windows did not confirm the result. Check Device Manager.', 'unconfirmed')
                    else:
                        failed(offer, device, exc)
                    continue
                # A restart request applies to this device. Each subsequent
                # installer decides whether Windows can service its own device.
                reboot |= bool(result.get('reboot'))
                shutdown |= bool(result.get('shutdown'))
                if result.get('reboot') or result.get('shutdown'):
                    restart_devices.append(device_inventory.device_name(device))
                if result.get('installed') is True:
                    done += 1
                    report('Installed', download='downloaded', install='installed')
                else:
                    state = 'unconfirmed' if result.get('unconfirmed') else 'failed'
                    if result.get('shutdown') or result.get('reboot'):
                        state = 'shutdown' if result.get('shutdown') else 'restart'
                    reason = result.get('message') or 'Windows could not confirm the new driver version.'
                    failed(offer, device, reason, state)

        # Earlier adapters can finish reconnecting while later devices install.
        # One local read covers the whole batch, without re-running any setup.
        pending = [(offer, device) for offer, device in choices if offer.get('package')
                   and rows[slots[device['instance']]]['install'] == 'unconfirmed']
        if pending:
            try:
                devices = device_inventory.devices_for_update()
            except OSError:
                devices = []
            for offer, device in pending:
                active = driver_packages.active_device(devices, device)
                if driver_catalog.same_version(active.get('version'), offer['version']) and active.get('problem') == 0:
                    done += 1
                    reporter(device)('Installed', download='downloaded', install='installed')

        if self.recovery and done:
            self.recovery.forget([(offer, device) for offer, device in choices
                                  if rows[slots[device['instance']]]['install'] == 'installed'])
        message = f'{done} of {total} installed.'
        if done != total:
            message += ' ' + (rows[0]['detail'] if total == 1 else 'See each driver for details.')
        if shutdown:
            message += ' Shut down your PC and turn it back on to finish.'
        elif reboot:
            message += ' Restart your PC to finish.'
        publish(message)
        return {'ok': done == total, 'reboot': reboot, 'shutdown': shutdown, 'installedCount': done,
                'message': message, 'driverProgress': rows, 'retryKeys': retries, 'restartDevices': restart_devices}
