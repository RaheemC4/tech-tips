"""One prior value per supported switch, with a fresh check before undo.

Only the compiled tweak definitions supply registry locations. Machine changes
keep their history in the machine hive, separate from user-writable history.
Call while holding tweak_undo.LOCK.
"""
import hashlib
import json
import re
import secrets
import time
import winreg

import tweak_undo

STORE = r'Software\TechLoungeTweaks\SwitchHistory'


def _type(field):
    # Existing three-part fields and their saved bindings stay compatible.
    return field[3] if len(field) == 4 else winreg.REG_DWORD


def _valid(values, fields):
    if not isinstance(values, list) or len(values) != len(fields):
        return False
    for field, value in zip(fields, values):
        if value is None:
            continue
        if _type(field) == winreg.REG_DWORD:
            if type(value) is not int or not 0 <= value <= 0xffffffff:
                return False
        elif _type(field) == winreg.REG_SZ:
            if not isinstance(value, str) or not re.fullmatch(
                    r'[0-9]{1,10}|High|Medium|Normal|Low|[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]{8,16}Z', value):
                return False
        else:
            return False
    return True


def snapshot(tweak):
    fields = getattr(tweak, 'history_fields', ())
    if not fields or len({f[0] for f in fields}) != 1:
        return None
    try:
        values = []
        for field in fields:
            item = tweak_undo.read_value(*field[:3])
            if item is not None and item[1] != _type(field):
                return None
            values.append(None if item is None else item[0])
        return values if _valid(values, fields) else None
    except OSError:
        return None


def _binding(tweak):
    return hashlib.sha256(json.dumps([tweak.key, tweak.history_fields]).encode()).hexdigest()


def _write(tweak, record):
    hive = tweak.history_fields[0][0]
    try:
        if record is None:
            with winreg.OpenKey(hive, STORE, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as store:
                winreg.DeleteValue(store, tweak.key)
        else:
            with winreg.CreateKeyEx(hive, STORE, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as store:
                winreg.SetValueEx(store, tweak.key, 0, winreg.REG_SZ, json.dumps(record))
    except OSError:
        pass  # History is optional. Never report a verified change as failed.


def remember(tweak, before):
    if before is None:
        return
    after = snapshot(tweak)
    if after is not None and before != after:
        _write(tweak, dict(id=secrets.token_hex(16), binding=_binding(tweak),
                           time=int(time.time()), before=before, after=after))


def _matching(tweak):
    fields = getattr(tweak, 'history_fields', ())
    if not fields:
        return None
    try:
        entry = tweak_undo.read_value(fields[0][0], STORE, tweak.key)
        if not entry or entry[1] != winreg.REG_SZ or len(entry[0]) > 2048:
            return None
        record = json.loads(entry[0])
        if (isinstance(record, dict) and record.get('binding') == _binding(tweak)
                and isinstance(record.get('id'), str) and len(record['id']) == 32
                and type(record.get('time')) is int and 0 < record['time'] < 10**11
                and _valid(record.get('after'), fields) and _valid(record.get('before'), fields)
                and record['before'] != record['after'] and snapshot(tweak) == record['after']):
            return record
    except (OSError, ValueError, RecursionError):
        pass
    return None


def available(tweaks):
    rows = []
    for tweak in tweaks:
        record = _matching(tweak)
        if record:
            rows.append(dict(id=record['id'], key=tweak.key, name=tweak.name, time=record['time']))
    return sorted(rows, key=lambda row: row['time'], reverse=True)


def restore(tweak, token):
    record = _matching(tweak)
    if not record or record['id'] != token:
        return False
    rollback = []
    try:
        for field, value, current in zip(tweak.history_fields, record['before'], record['after']):
            if value == current:
                continue
            rollback.append(tweak_undo.capture_value(*field[:3]))
            tweak_undo.restore_value(*field[:3], None if value is None else (value, _type(field)))
        if snapshot(tweak) != record['before']:
            raise OSError('Could not verify the restored switch.')
    except OSError:
        for undo in reversed(rollback):
            try:
                undo()
            except OSError:
                pass
        raise
    _write(tweak, None)
    return True


def forget_session(tweaks, restored):
    for tweak in tweaks:
        if getattr(tweak, 'history_fields', ()) and ('external', tweak.key) in restored:
            _write(tweak, None)
