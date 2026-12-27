"""Profile edits use named controls only. Profile Inspector is not required."""
import hashlib
import json
import re
import threading
import winreg

import nv_driver

LOCK = threading.RLock()
STORE = r'Software\TechLoungeTweaks\GraphicsUndo'
BINARY = {0: 'Off', 1: 'On'}
MODEL = {0: 'Game choice', 0xffffff: 'Latest',
         **{i: 'Preset ' + letter for i, letter in enumerate('ABCDEFGHIJKLMNO', 1)}}
# IDs and DWORD options from NVIDIA NvApiDriverSettings.h
CONTROLS = {
    'limit': (0x10835002, 'Max frame rate', None),
    'power': (0x1057EB71, 'Power management', {0: 'Adaptive', 1: 'Maximum performance',
                                            2: 'Driver controlled', 5: 'Optimal power'}),
    'sync': (0x00A879CF, 'Vertical sync', {0x60925292: 'Application controlled',
                                        0x08416747: 'Off', 0x47814940: 'On', 0x18888888: 'Fast'}),
    'refresh': (0x0064B541, 'Preferred refresh rate', {0: 'Application controlled', 1: 'Highest available'}),
    'quality': (0x00CE2691, 'Texture filtering', {0xfffffff6: 'High quality', 0: 'Quality',
                                             10: 'Performance', 20: 'High performance'}),
    'fxaa': (0x1074C972, 'Anti-aliasing · FXAA', BINARY),
    'thread': (0x20C1221E, 'Threaded optimisation', {0: 'Auto', 1: 'On', 2: 'Off'}),
    'triple': (0x20FDD1F9, 'OpenGL triple buffering', BINARY),
    'sr': (0x10E41E01, 'DLSS Super Resolution override', BINARY),
    'srModel': (0x10E41DF3, 'Super Resolution model', MODEL),
    'rr': (0x10E41E02, 'DLSS Ray Reconstruction override', BINARY),
    'rrModel': (0x10E41DF7, 'Ray Reconstruction model', MODEL),
    'fg': (0x10E41E03, 'DLSS Frame Generation override', BINARY),
    'fgModel': (0x10E41DF1, 'Frame Generation model', MODEL),
}


def executable(value):
    if not isinstance(value, str) or not re.fullmatch(r'[\w(][\w .()+-]{0,175}\.exe', value, re.I):
        raise ValueError('Enter just the game filename, such as cs2.exe.')
    return value.lower()


def _read(driver, exe):
    name, count = driver.select(exe)
    rows = {}
    for key, (sid, label, options) in CONTROLS.items():
        state = driver.read(sid)
        if state is not None:
            value, custom = state
            rows[key] = dict(label=label, options=options, value=value, custom=bool(name and custom))
    revision = hashlib.sha256(json.dumps([exe, name, count, rows]).encode()).hexdigest()
    return dict(exe=exe, name=name, count=count, rows=rows, revision=revision)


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
        if kind == winreg.REG_SZ and len(raw) < 8192:
            item = json.loads(raw)
            if isinstance(item, dict):
                return item
    except (FileNotFoundError, ValueError, RecursionError):
        pass
    return {}


def _matches(row, value):
    return (not row['custom'] if value is None else row['custom'] and row['value'] == value)


def _previous(profile):
    receipt = _receipt(profile['exe'])
    changes = receipt.get('changes')
    if not isinstance(changes, dict) or receipt.get('profile') != profile['name']:
        return {}
    result = {}
    for key, pair in changes.items():
        if (key in profile['rows'] and isinstance(pair, list) and len(pair) == 2
                and all(v is None or type(v) is int and 0 <= v <= 0xffffffff for v in pair)
                and _matches(profile['rows'][key], pair[1])):
            result[key] = pair[0]
    return result


def inspect(exe):
    with LOCK, nv_driver.session() as driver:
        profile = _read(driver, executable(exe) if exe != '' else '')
        profile['undo'] = list(_previous(profile))
        return profile


def apply(exe, revision, edits, undo=False):
    exe = executable(exe) if exe != '' else ''
    if type(undo) is not bool or not isinstance(edits, dict):
        raise ValueError('Invalid graphics change.')
    for key, value in edits.items():
        if key not in CONTROLS:
            raise ValueError('Unknown graphics control.')
        choices = CONTROLS[key][2]
        if value is not None and (type(value) is not int or
                not (value in choices if choices else value == 0 or 20 <= value <= 1000)):
            raise ValueError('Choose a listed value or a frame cap of 0 or 20–1000 FPS.')
    with LOCK, nv_driver.session() as driver:
        profile = _read(driver, exe)
        if revision != profile['revision']:
            raise ValueError('This profile changed. Reload it before editing.')
        if undo:
            edits = _previous(profile)
        rows = profile['rows']
        if not edits or not edits.keys() <= rows.keys():
            raise ValueError('No matching controls to restore or change.')
        changes = {key: [rows[key]['value'] if rows[key]['custom'] else None, value]
                   for key, value in edits.items() if not _matches(rows[key], value)}
        if not changes:
            raise ValueError('The selected settings are already in use.')
        name = profile['name']
        if name is None:
            name, _ = driver.select(exe, create=True)
        for key, (_, value) in changes.items():
            driver.write(CONTROLS[key][0], value)
        # Save the pre-edit state before the commit and retain the prior undo on rejection.
        previous = _receipt(exe)
        _receipt(exe, dict(profile=name, changes=changes))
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
