"""Windows Update driver offers. Installation is always an explicit, single-offer action."""
import json
from pathlib import Path
import secrets
import subprocess
import threading
import time

import device_inventory
import drivers


class DriverError(Exception):
    pass


class Cancelled(DriverError):
    pass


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
    current, reason = _match(offer, device_inventory.devices())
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

        fresh = exchange('install', 180)['offers']
        indices = [i for i, row in enumerate(fresh) if row == offer]
        if len(indices) != 1:
            raise DriverError('The Windows Update offer changed. Check again before installing.')
        _validate(offer, original)
        progress('Downloading the driver through Windows Update')
        if exchange(f'select {indices[0]}', 600).get('ready') is not True:
            raise DriverError('Windows could not prepare this driver.')
        _validate(offer, original)
        progress('Installing the driver. Follow any Windows prompts.')
        return exchange('install')


class DriverUpdates:
    """One operation per app. The WebView only receives temporary selection keys."""
    def __init__(self):
        self.lock = threading.Lock()
        self.action = None
        self.cancel = threading.Event()
        self._choices = {}

    def stop_scan(self):
        with self.lock:
            if self.action == 'scan':
                self.cancel.set()
                return True
            return False

    def scan(self):
        self._choices.clear()
        offers = _search(self.cancel)
        devices = device_inventory.devices()
        if self.cancel.is_set():
            raise Cancelled('Driver check cancelled.')
        rows = []
        seen = set()
        for offer in offers:
            identity = (offer.get('id'), offer.get('revision'))
            if identity in seen:
                continue
            seen.add(identity)
            device, reason = _match(offer, devices)
            key = None
            if not reason:
                key = secrets.token_hex(16)
                self._choices[key] = (offer, device)
            rows.append({
                'key': key, 'reason': reason, 'title': offer.get('title'),
                'provider': offer.get('provider'), 'date': offer.get('date'),
                'name': device_inventory.device_name(device) if device else offer.get('model'),
                'installed': device.get('version') if device else None,
            })
        return {'ok': True, 'offers': rows}

    def install(self, key, progress):
        choice = self._choices.get(key) if isinstance(key, str) else None
        if not choice:
            raise DriverError('This selection has expired. Check for drivers again.')
        # Invalidate even on failure. Retrying must begin with a new search.
        self._choices.clear()
        result = _install(*choice, progress)
        ok = result.get('installed') is True
        return {'ok': ok, 'reboot': bool(result.get('reboot')),
                'message': ('Driver installed.' if ok else
                            f"Windows could not confirm installation ({result.get('code', 'unknown')}). Check Windows Update.")}

