"""Profile edits use named controls only. Profile Inspector is not required."""
import hashlib
import json
import re
import threading
import time
import winreg

import nv_driver
from nv_controls import CONTROLS, META, BALANCED, ZERO_OK, valid

LOCK = threading.RLock()
STORE = r'Software\TechLoungeTweaks\GraphicsUndo'

HISTORY = 12


def executable(value):
    if not isinstance(value, str) or not re.fullmatch(r'[\w(][\w .()+-]{0,175}\.exe', value, re.I):
        raise ValueError('Enter just the game filename, such as cs2.exe.')
    return value.lower()


def _read(driver, exe):
    name, count = driver.select(exe)
    rows, unavailable = {}, []
    apps = driver.applications(count) if count and hasattr(driver, 'applications') else []
    for key, (sid, label, options) in CONTROLS.items():
        meta = META[key]
        if meta['scope'] == ('global' if exe else 'game'):
            continue
        state = driver.read(sid)
        if state is not None:
            value, custom = state
            source = getattr(driver, 'source', 'Inherited') if value is not None else 'Driver default'
            if not name and value is not None:
                source = 'Inherited'
            rows[key] = dict(label=label, options=options, value=value, custom=bool(name and custom),
                             source=source, zero=key in ZERO_OK, **meta)
        else:
            unavailable.append(label)
    revision = hashlib.sha256(json.dumps([exe, name, count, apps, rows]).encode()).hexdigest()
    return dict(exe=exe, name=name, count=count, rows=rows, revision=revision, apps=apps, unavailable=unavailable)


def _receipt(exe, data=None):
    key = hashlib.sha256(exe.encode()).hexdigest()
    flags = winreg.KEY_WOW64_64KEY
    if data is not None:
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, STORE, 0, flags | winreg.KEY_SET_VALUE) as h:
            winreg.SetValueEx(h, key, 0, winreg.REG_SZ, json.dumps(data))
        return
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, STORE, 0, flags | winreg.KEY_READ) as h:
            raw, kind = winreg.QueryValueEx(h, key)
        if kind == winreg.REG_SZ and len(raw) < 512000:
            item = json.loads(raw)
            if isinstance(item, dict):
                return item
    except (FileNotFoundError, ValueError, RecursionError):
        pass
    return {}


def _matches(row, value):
    return (not row['custom'] if value is None else row['custom'] and row['value'] == value)


def _entries(profile):
    saved = _receipt(profile['exe'])
    if saved.get('profile') != profile['name']:
        return []
    items = saved.get('history', [saved])
    return [entry for entry in items[:HISTORY] if isinstance(entry, dict)
            and isinstance(entry.get('changes'), dict)] if isinstance(items, list) else []


def _previous(profile, entry):
    result = {}
    for key, pair in entry['changes'].items():
        if (key in profile['rows'] and isinstance(pair, list) and len(pair) == 2
                and all(v is None or type(v) is int and 0 <= v <= 0xffffffff for v in pair)
                and _matches(profile['rows'][key], pair[1])):
            result[key] = pair[0]
    return result


def inspect(exe):
    with LOCK, nv_driver.session() as driver:
        profile = _read(driver, executable(exe) if exe != '' else '')
        entries = _entries(profile)
        profile['history'] = [dict(time=e.get('time'), changes=e['changes'], restore=_previous(profile, e))
                              for e in entries]
        profile['undo'] = list(_previous(profile, entries[0])) if entries else []
        profile['balanced'] = BALANCED
        profile['warnings'] = conflicts(profile['rows'], {})
        return profile


def expand(rows, edits):
    """Coupled values must be visible in the review before committing."""
    changes = dict(edits)
    def link(key, value):
        if key in rows:
            if key in changes and changes[key] != value:
                raise ValueError('Conflicting values for ' + rows[key]['label'] + '.')
            changes[key] = value
    if 'limit' in edits:
        link('panelLimit', edits['limit'])
    elif 'panelLimit' in edits:
        link('limit', edits['panelLimit'])
    if 'latency' in edits:
        mode = edits['latency']
        link('queue', None if mode is None else int(mode > 0))
        link('ull', None if mode is None else int(mode == 2))
    if 'gsync' in edits:
        link('request', edits['gsync'])
    return changes


def conflicts(rows, edits):
    def at(k):
        return edits.get(k, rows.get(k, {}).get('value'))
    warnings = []
    if at('limit') is not None and at('panelLimit') is not None and at('panelLimit') != at('limit'):
        warnings.append('Driver and Control Panel limits disagree. Edit Max frame rate to align them.')
    if at('fgMode') == 4 and (at('limit') or at('panelLimit') or at('sync') not in (None, 0x08416747)):
        warnings.append('Dynamic Frame Generation needs V-Sync and conventional frame caps off. Check the game too.')
    if at('motion') and at('fgMode') in (2, 4):
        warnings.append('Use either Smooth Motion or Frame Generation for this game.')
    if at('gsync') and at('monitor') in (1,4):
        warnings.append('The monitor override prevents variable refresh.')
    if at('tear') == 0x99941284 and (at('gsync') or at('sync') not in (0x47814940,0x32610244)):
        warnings.append('Adaptive V-Sync needs fixed refresh and V-Sync on or half refresh.')
    if at('cache') == 0 and (at('compile') == 0x64318112 or at('precompile')):
        warnings.append('Shader caching is disabled while pre-compilation is selected.')
    if at('hdr') or at('deband'):
        warnings.append('RTX HDR needs Windows HDR. Disable Auto HDR and in-game HDR for this SDR game.')
    for key in ('sr','rr'):
        if key+'Mode' in rows and at(key+'Mode') == 6 and not at(key+'Scale'):
            warnings.append(rows[key+'Mode']['label'] + ' needs a custom render scale.')
    for key in ('sr','rr','fg'):
        if any(k.startswith(key) and k != key and edits[k] for k in edits) and not at(key):
            warnings.append('Enable the matching ' + key.upper() + ' override for this choice to take effect.')
    return warnings


def _prepare(profile, edits, undo):
    rows = profile['rows']
    if undo:
        entries = _entries(profile)
        edits = _previous(profile, entries[0]) if entries else {}
    else:
        for key, value in edits.items():
            if key not in rows or (value is not None and not valid(key, value)):
                raise ValueError('Choose a supported setting and a listed value within its range.')
        edits = expand(rows, edits)
    if not edits or not edits.keys() <= rows.keys():
        raise ValueError('No matching controls to restore or change.')
    changes = {key: [rows[key]['value'] if rows[key]['custom'] else None, value]
               for key,value in edits.items() if not _matches(rows[key], value)}
    if not changes:
        raise ValueError('The selected settings are already in use.')
    return changes


def review(exe, revision, edits, undo=False):
    if type(undo) is not bool or not isinstance(edits, dict):
        raise ValueError('Invalid graphics change.')
    profile = inspect(exe)
    if revision != profile['revision']:
        raise ValueError('This profile changed. Reload before editing.')
    changes = _prepare(profile, edits, undo)
    return dict(changes=changes, warnings=conflicts(profile['rows'], {k:v[1] for k,v in changes.items()}))


def apply(exe, revision, edits, undo=False, approved=None):
    exe = executable(exe) if exe != '' else ''
    if type(undo) is not bool or not isinstance(edits, dict):
        raise ValueError('Invalid graphics change.')
    with LOCK, nv_driver.session() as driver:
        profile = _read(driver, exe)
        if revision != profile['revision']:
            raise ValueError('This profile changed. Reload it before editing.')
        changes = _prepare(profile, edits, undo)
        if approved is not None and changes != approved:
            raise ValueError('The reviewed changes have expired. Review again.')
        name = profile['name']
        if name is None:
            name, _ = driver.select(exe, create=True)
        for key, (_, value) in changes.items():
            driver.write(CONTROLS[key][0], value)
        previous = _receipt(exe)
        entry = dict(time=int(time.time()), changes=changes)
        history = [entry] + _entries(profile)[:HISTORY-1]
        _receipt(exe, dict(profile=name, history=history))
        try:
            driver.save()
        except OSError:
            _receipt(exe, previous)
            raise
        with nv_driver.session() as check:
            fresh = _read(check, exe)
        if fresh['name'] != name or not all(k in fresh['rows'] and _matches(fresh['rows'][k], v)
                                            for k, (_, v) in changes.items()):
            raise OSError('NVIDIA saved the profile but not all overrides verified. Reload before continuing.')
        return len(changes)
