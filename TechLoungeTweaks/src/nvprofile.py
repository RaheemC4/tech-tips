"""Local NVIDIA profile library, safe previews and portable setting exchange."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import winreg
import xml.etree.ElementTree as ET

import psutil

import graphics_profiles as graphics
import nv_driver
from nv_controls import BALANCED, CONTROLS, valid


def _app_dir():
    if getattr(sys, 'frozen', False):
        return getattr(sys, '_tl_app_root', os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def status():
    return dict(tool=True, profile=True, checked=False, state='unknown')


def display(row, value):
    if value is None:
        return 'Driver default'
    return (row['options'] or {}).get(value, str(value))


def scan_state():
    profile = graphics.inspect('')
    settings = []
    for key, target in BALANCED.items():
        row = profile['rows'].get(key)
        if row:
            settings.append(dict(name=row['label'], current=display(row, row['value']),
                                 target=display(row, target), custom=row['custom'], key=key))
    matched = sum(r['current'] == r['target'] for r in settings)
    return dict(status=dict(tool=True, profile=True, checked=True, state='ready',
                            matched=matched, total=len(settings)), settings=settings)


def profile_settings():
    return scan_state()['settings']


def import_nip(raw, profile):
    """Read values only. Files never select an executable or trigger an import."""
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError('Choose an individual profile smaller than 4 MB.')
    try:
        text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')
        if '<!' in text or '\x00' in text:
            raise ValueError('Use plain NVIDIA profile XML without declarations or comments.')
        doc = ET.fromstring(text)
    except (UnicodeError, ET.ParseError) as exc:
        raise ValueError('Invalid NVIDIA profile XML.') from exc
    profiles = doc.findall('Profile') if doc.tag == 'ArrayOfProfile' else [doc] if doc.tag == 'Profile' else []
    if len(profiles) != 1:
        raise ValueError('Export one profile at a time in Inspector.')
    lookup = {sid: k for k, (sid, _, _) in CONTROLS.items()}
    edits, skipped = {}, 0
    for item in profiles[0].findall('Settings/ProfileSetting'):
        sid, value = item.findtext('SettingID', ''), item.findtext('SettingValue', '')
        if not re.fullmatch('[0-9]{1,10}', sid) or not re.fullmatch('[0-9]{1,10}', value):
            skipped += 1
            continue
        key = lookup.get(int(sid))
        if key not in profile['rows'] or item.findtext('ValueType') != 'Dword' or not valid(key, int(value)):
            skipped += 1
            continue
        if key in edits:
            raise ValueError('The file repeats a setting. Choose a clean export.')
        edits[key] = int(value)
    if 'limit' in edits and 'panelLimit' in edits and edits['limit'] != edits['panelLimit']:
        raise ValueError('Conflicting frame limits in this file. Choose a single cap in Frame pacing.')
    if not edits:
        raise ValueError('No compatible settings for this target.')
    return dict(edits=edits, skipped=skipped, name=profiles[0].findtext('ProfileName', '')[:160])


def export_nip(profile, values=None):
    root = ET.Element('ArrayOfProfile')
    node = ET.SubElement(root, 'Profile')
    apps = ET.SubElement(node, 'Executeables')
    for name in profile.get('apps', []):
        ET.SubElement(apps, 'string').text = name
    settings = ET.SubElement(node, 'Settings')
    if values is None:
        values = {k:r['value'] for k,r in profile['rows'].items() if r['custom'] and valid(k, r['value'])}
    if not values:
        raise ValueError('No supported custom settings to export.')
    for key, value in values.items():
        sid, label, _ = CONTROLS[key]
        setting = ET.SubElement(settings, 'ProfileSetting')
        for tag, data in [('SettingNameInfo',label),('SettingID',sid),('SettingValue',value),('ValueType','Dword')]:
            ET.SubElement(setting, tag).text = str(data)
    ET.SubElement(node, 'ProfileName').text = profile.get('name') or 'Base Profile'
    ET.indent(root)
    return ET.tostring(root, encoding='utf-16', xml_declaration=True)


def _installed():
    """Read launcher manifests on demand, without crawling game directories."""
    titles = set()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
            steam = Path(winreg.QueryValueEx(key, 'SteamPath')[0])
        roots = [steam]
        paths = steam / 'steamapps/libraryfolders.vdf'
        if paths.is_file():
            roots.extend(Path(p.replace('\\\\','\\')) for p in re.findall(
                r'"path"\s+"([^"]+)"', paths.read_text('utf-8', errors='replace')))
        for root in set(roots):
            if not root.is_absolute() or str(root).startswith('\\\\'):
                continue
            for acf in (root/'steamapps').glob('appmanifest_*.acf'):
                try:
                    with acf.open(encoding='utf-8', errors='replace') as f:
                        titles.update(re.findall(r'"name"\s+"([^"]+)"', f.read(16384)))
                except OSError:
                    continue
    except OSError:
        pass
    known = {}
    epic = Path(os.environ.get('PROGRAMDATA',r'C:\ProgramData'))/'Epic/EpicGamesLauncher/Data/Manifests'
    for path in epic.glob('*.item'):
        try:
            with path.open(encoding='utf-8-sig') as f:
                data = json.loads(f.read(1024*1024))
            exe = graphics.executable(Path(data['LaunchExecutable']).name)
            known[exe] = str(data['DisplayName'])[:160]
        except (ValueError, KeyError, TypeError, OSError):
            continue
    return {normal(title) for title in titles}, known


def normal(title):
    return re.sub(r'[^a-z0-9]', '', title.lower())


def library():
    titles, epic = _installed()
    running = {(p.info['name'] or '').lower() for p in psutil.process_iter(['name'])}
    games = {}
    with graphics.LOCK, nv_driver.session() as driver:
        for title, names in driver.profiles():
            for name in names:
                try:
                    exe = graphics.executable(name)
                except ValueError:
                    continue  # Never strip a path-specific driver association.
                games[exe] = (title, exe in epic or normal(title) in titles)
    for exe, title in epic.items():
        games.setdefault(exe, (title, True))
    for exe in running:
        try:
            games.setdefault(graphics.executable(exe), (exe, False))
        except ValueError:
            pass
    return sorted([[exe,title,installed,exe in running] for exe,(title,installed) in games.items()],
                  key=lambda g:(not g[2], not g[3], g[1].casefold()))


WATCH = r'Software\TechLoungeTweaks\GraphicsBaseline'


def baseline(profile, save=False):
    """User-selected checkpoints. Drift never triggers an automatic write."""
    name = hashlib.sha256(profile['exe'].encode()).hexdigest()
    if save:
        values = {k:[r['value'],r['custom']] for k,r in profile['rows'].items()}
        record = dict(profile=profile['name'], time=int(time.time()), values=values)
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, WATCH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, json.dumps(record))
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WATCH) as key:
            raw, kind = winreg.QueryValueEx(key, name)
        record = json.loads(raw)
        if kind != winreg.REG_SZ or record.get('profile') != profile['name']:
            return None
        delta, restore = [], {}
        for k, (v, custom) in record['values'].items():
            row = profile['rows'].get(k)
            if row and (row['value'],row['custom']) != (v,custom):
                delta.append(k)
                if custom and valid(k,v):
                    restore[k] = v
                elif not custom and row['custom']:
                    restore[k] = None
        return dict(time=int(record['time']), changed=delta, restore=restore)
    except (FileNotFoundError, ValueError, KeyError, AttributeError, TypeError):
        return None
