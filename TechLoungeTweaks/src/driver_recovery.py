"""Read-only hints for the next scan. Never persist install keys or commands."""
import hashlib
import json
import time

import startup_summary
from update_lock import file_lease


def _fingerprint(*values):
    return hashlib.sha256(json.dumps(values, separators=(',', ':')).encode()).hexdigest()


def _device(device):
    return _fingerprint(device['instance'], device.get('hardware'))


def _release(offer, device):
    return _fingerprint(_device(device), device.get('version'), offer.get('package'),
                        offer.get('id'), offer.get('revision'), offer.get('catalogId'),
                        offer.get('reference'), offer.get('version'))


class DriverRecovery:
    def _read(self, path):
        try:
            if path.stat().st_size <= 128 * 1024:
                data = json.loads(path.read_text('utf-8'))
                now = time.time()
                if isinstance(data, dict) and isinstance(data.get('items'), dict):
                    return {k: v for k, v in data['items'].items() if isinstance(v, dict)
                            and type(v.get('time')) is int and 0 <= now - v['time'] < 7 * 86400
                            and isinstance(v.get('device'), str) and isinstance(v.get('target'), str)}
        except (OSError, ValueError, RecursionError):
            pass
        return {}

    def _change(self, edit):
        try:
            path = startup_summary.cache_path('driver-recovery')
            path.parent.mkdir(parents=True, exist_ok=True)
            with file_lease(path.with_suffix('.lock'), timeout=.5):
                items = self._read(path)
                if edit(items):
                    startup_summary._save('driver-recovery', 'items', items)
        except (OSError, RuntimeError, KeyError):
            pass  # A cache failure cannot stop a driver operation.

    def remember(self, choices):
        def add(items):
            # A new choice for the same device supersedes a failed older
            # package. Leave unrelated unfinished selections available.
            replacing = {_device(device) for _, device in choices}
            for key in [k for k, item in items.items() if item['device'] in replacing]:
                del items[key]
            for offer, device in choices:
                items[_release(offer, device)] = dict(device=_device(device), time=int(time.time()),
                                                      target=offer.get('version') or '')
            return True
        self._change(add)

    def forget(self, choices):
        def remove(items):
            old = len(items)
            for offer, device in choices:
                items.pop(_release(offer, device), None)
            return len(items) != old
        self._change(remove)

    def reconcile(self, devices, rows, choices):
        summary = {}
        def check(items):
            if not items:
                return False
            current = {_device(d): d for d in devices if d.get('instance')}
            confirmed = 0
            for key, record in list(items.items()):
                d = current.get(record['device'])
                if d and record['target'] and d.get('version') == record['target'] and d.get('problem') == 0:
                    del items[key]
                    confirmed += 1
            matches = set()
            for row in rows:
                choice = choices.get(row.get('key'))
                if choice and (key := _release(*choice)) in items:
                    row['resume'] = True
                    matches.add(key)
            summary.update(confirmed=confirmed, unmatched=len(items)-len(matches))
            return confirmed > 0
        self._change(check)
        return summary
