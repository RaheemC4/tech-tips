"""Journal the last twelve changes to each supported switch, newest first.

Only the compiled tweak definitions supply registry locations. Machine changes
keep their history in the machine hive, separate from user-writable history.
Call while holding tweak_undo.LOCK.
"""
import contextlib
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
                    r'[0-9]{1,10}|High|Medium|Normal|Low|[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}|[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]{8,16}Z', value):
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


LIMIT = 12


def _write(tweak, records):
    hive = tweak.history_fields[0][0]
    with winreg.CreateKeyEx(hive, STORE, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as store:
        if records:
            winreg.SetValueEx(store, tweak.key, 0, winreg.REG_SZ, json.dumps(records[:LIMIT]))
        else:
            try:
                winreg.DeleteValue(store, tweak.key)
            except FileNotFoundError:
                pass


def records(tweak):
    fields = getattr(tweak, 'history_fields', ())
    if not fields:
        return []
    entry = tweak_undo.read_value(fields[0][0], STORE, tweak.key)
    if not entry:
        return []
    if entry[1] != winreg.REG_SZ or len(entry[0]) > 32768:
        raise ValueError('Invalid saved history.')
    data = json.loads(entry[0])
    if isinstance(data, dict):  # Upgrade the previous single-entry format on first write.
        data = [data]
    if not isinstance(data, list) or not 1 <= len(data) <= LIMIT:
        raise ValueError('Invalid saved history.')
    binding = _binding(tweak)
    for row in data:
        if not (isinstance(row, dict) and row.get('binding') == binding
                and isinstance(row.get('id'), str) and re.fullmatch('[a-f0-9]{32}', row['id'])
                and type(row.get('time')) is int and 0 < row['time'] < 10**11
                and _valid(row.get('after'), fields) and _valid(row.get('before'), fields)
                and row['before'] != row['after']):
            raise ValueError('Incompatible saved history.')
    return data


@contextlib.contextmanager
def journal(tweak, want):
    fields = getattr(tweak, 'history_fields', ())
    if not fields:
        yield
        return
    before = snapshot(tweak)
    if before is None:
        raise OSError('Could not safely back up the current value. No changes made.')
    previous = records(tweak)
    pending = dict(id=secrets.token_hex(16), binding=_binding(tweak), time=int(time.time()),
                   session=tweak.undo.session, before=before, after=before.copy(), enabled=want)
    def stage(hive, path, name, target):
        for index, field in enumerate(fields):
            if field[:3] == (hive, path, name):
                if target is not None and target[1] != _type(field):
                    raise OSError('Unexpected setting type.')
                if snapshot(tweak) != pending['after']:
                    raise OSError('The setting changed. Refresh before trying again.')
                pending['after'][index] = target[0] if target is not None else None
                if not _valid(pending['after'], fields):
                    raise OSError('Unsupported setting value.')
                _write(tweak, [pending] + previous if pending['after'] != before else previous)
                return
        raise OSError('Unexpected registry field.')
    token = tweak_undo.STAGE.set(stage)
    try:
        yield
    finally:
        tweak_undo.STAGE.reset(token)
        # Retain a recoverable partial change on a failed multi-field write.
        current = snapshot(tweak)
        if current is not None and current != pending['after']:
            if all(v in (a, b) for v, a, b in zip(current, before, pending['after'])):
                pending['after'] = current
                _write(tweak, [pending] + previous if current != before else previous)
            raise OSError('Windows did not keep the requested values. Review Undo changes.')


def inspect(tweak):
    try:
        stack = records(tweak)
    except (OSError, ValueError, RecursionError):
        return [], 'unavailable'
    if not stack:
        return [], 'untracked'
    current = snapshot(tweak)
    return stack, ('unavailable' if current is None else
                   'matched' if current == stack[0]['after'] else 'conflict')


def available(tweaks):
    rows = []
    for tweak in tweaks:
        stack, state = inspect(tweak)
        if state == 'matched':
            record = stack[0]
            rows.append(dict(id=record['id'], key=tweak.key, name=tweak.name, time=record['time'],
                             depth=len(stack), session=record.get('session'),
                             before=record['before'], after=record['after']))
    return sorted(rows, key=lambda row: row['time'], reverse=True)


def restore(tweak, token):
    stack, state = inspect(tweak)
    if state != 'matched' or stack[0]['id'] != token:
        return False
    record = stack[0]
    rollback = []
    try:
        for field, value, current in zip(tweak.history_fields, record['before'], record['after']):
            if value == current:
                continue
            expected = None if current is None else (current, _type(field))
            target = None if value is None else (value, _type(field))
            if tweak_undo.read_value(*field[:3]) != expected:
                raise OSError('Another program changed this value.')
            rollback.append((field, target, expected))
            tweak_undo.restore_value(*field[:3], target)
        if snapshot(tweak) != record['before']:
            raise OSError('Could not verify the restored switch.')
        _write(tweak, stack[1:])
    except OSError:
        for field, target, expected in reversed(rollback):
            try:
                if tweak_undo.read_value(*field[:3]) == target:
                    tweak_undo.restore_value(*field[:3], expected)
            except OSError:
                pass
        raise
    # A later session undo must never replay a stale snapshot over this undo.
    for field in tweak.history_fields:
        key = ('registry', field[0], field[1].lower(), field[2].lower())
        if not stack[1:] or stack[1].get('session') != tweak.undo.session:
            tweak.undo.records.pop(key, None)
        else:
            tweak.undo.refresh(key)
    if not stack[1:] or stack[1].get('session') != tweak.undo.session:
        tweak.undo.records.pop(('external', tweak.key), None)
    return True


def forget_session(tweaks, restored):
    for tweak in tweaks:
        if getattr(tweak, 'history_fields', ()) and ('external', tweak.key) in restored:
            stack, state = inspect(tweak)
            if not stack:
                continue
            session = tweak.undo.session
            owned = [row for row in stack if row.get('session') == session]
            if owned and (snapshot(tweak) == owned[-1]['before'] or len(owned) == LIMIT):
                _write(tweak, [row for row in stack if row.get('session') != session])
