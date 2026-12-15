"""Discover driver listings. The package controller validates and binds eligible downloads."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html import unescape
from http.client import HTTPSConnection, HTTPException
import os
import re
import sys
import time
from urllib.parse import quote

import device_inventory
import drivers
import intel_releases


TRANSIENT_STATUS = {408, 500, 502, 503, 504}

# Send only a non-unique model ID. Keep PCI subsystem information for OEM matching.
_MODEL = re.compile(r'(?:PCI\\VEN_([0-9A-F]{4})&DEV_[0-9A-F]{4}&SUBSYS_[0-9A-F]{8}'
                    r'|USB\\VID_([0-9A-F]{4})&PID_[0-9A-F]{4}|ACPI\\INTC[0-9A-F]{4})')
_CLASSES = {'net': 'Networking', 'bluetooth': 'OtherHardware', 'display': 'Video', 'system': 'OtherHardware'}
# Validate both the bus vendor and the signed provider. Never search arbitrary
# instance strings, device names, serial numbers or unsupported device classes.
_INTEL = ('intel', 'intel corporation')
_REALTEK = ('realtek', 'realtek semiconductor corp.', 'realtek semiconductor corporation')
_QUALCOMM = ('qualcomm', 'qualcomm atheros', 'qualcomm technologies, inc.', 'qualcomm technologies inc.')
_MEDIATEK = ('mediatek, inc.', 'mediatek inc.', 'mediatek')
_BROADCOM = ('broadcom', 'broadcom inc.', 'broadcom corporation', 'broadcom corp.')
_MARVELL = ('marvell', 'marvell semiconductor, inc.', 'marvell technology group ltd.')
_PCI = {'8086': _INTEL, '10EC': _REALTEK, '168C': _QUALCOMM, '17CB': _QUALCOMM,
        '14C3': _MEDIATEK, '1002': ('advanced micro devices, inc.', 'amd'),
        '10DE': ('nvidia', 'nvidia corporation'), '14E4': _BROADCOM, '11AB': _MARVELL,
        '1D6A': ('aquantia', 'aquantia corp.', 'aquantia corporation') + _MARVELL,
        '15B3': ('mellanox', 'mellanox technologies', 'mellanox technologies ltd.', 'nvidia corporation')}
# Network adapters can use a branded USB ID with the chipset maker's driver.
_NETWORK = _REALTEK + _MEDIATEK
_USB = {'8087': _INTEL, '0BDA': _REALTEK, '0E8D': _MEDIATEK, '0CF3': _QUALCOMM,
        '2357': ('tp-link', 'tp-link technologies co., ltd.') + _NETWORK,
        '2001': ('d-link', 'd-link corporation', 'd-link corp.') + _NETWORK,
        '0846': ('netgear', 'netgear, inc.') + _NETWORK,
        '0B05': ('asus', 'asustek computer inc.', 'asustek computer, inc.') + _NETWORK,
        '7392': ('edimax', 'edimax technology co., ltd.') + _NETWORK,
        '050D': ('belkin', 'belkin international, inc.') + _NETWORK,
        '0A5C': _BROADCOM, '0B95': ('asix', 'asix electronics corp.', 'asix electronics corporation')}
_BUILD = {'21H2': 22000, '22H2': 22621, '23H2': 22631, '24H2': 26100, '25H2': 26200}
_VERSION = re.compile(r'[0-9]{1,5}(?:\.[0-9]{1,5}){3}')
_DETAIL = re.compile(r'goToDetails\("([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})"\)')


def same_version(left, right):
    """Realtek writes e.g. 1168.026.50.2025 in an INF and 1168.26.50.2025 in the catalog."""
    return bool(_VERSION.fullmatch(left or '') and _VERSION.fullmatch(right or '')
                and drivers.version_tuple(left) == drivers.version_tuple(right))


def _providers(model):
    match = _MODEL.fullmatch(model)
    if not match:
        return ()
    if match[1]:
        return _PCI.get(match[1], ())
    return _USB.get(match[2], ()) if match[2] else _INTEL


def _model(device):
    kind = (device.get('kind') or '').lower()
    if (device.get('problem') != 0 or kind not in _CLASSES
            or not _VERSION.fullmatch(device.get('version') or '') or not device.get('date')):
        return None
    provider = (device.get('provider') or '').lower()
    if kind == 'system' and (provider not in _INTEL or not re.search(
            r'GPIO Host Controller|Management Engine Interface', device_inventory.device_name(device), re.I)):
        return None
    return next((k for k in device.get('hardware') or [] if provider in _providers(k)), None)


def _get(path):
    # Do not follow redirects or use links from HTML as request URLs.
    conn = HTTPSConnection('www.catalog.update.microsoft.com', timeout=3)
    try:
        conn.request('GET', path, headers={'Accept-Language': 'en-US', 'User-Agent': 'TechLoungeTweaks/1.0'})
        response = conn.getresponse()
        if response.status in TRANSIENT_STATUS:
            raise ConnectionError('Catalog temporarily unavailable')
        data = response.read(1_000_001)
        if response.status != 200 or len(data) > 1_000_000:
            raise OSError('Catalog unavailable')
        return data.decode('utf-8', 'replace')
    finally:
        conn.close()


def _listings(page, installed, build):
    if 'id="ctl00_catalogBody_noResultText"' in page:
        return []
    if not _DETAIL.search(page):
        raise ValueError('Unrecognised catalog response')
    found = []
    for row in re.findall(r'<tr\b[^>]*>.*?</tr>', page, re.S | re.I):
        link = _DETAIL.search(row)
        if not link:
            continue
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S | re.I)
        if len(cells) < 6:
            raise ValueError('Unrecognised catalog row')
        releases = re.findall(r'Windows 11 Client,\s*version (\d\dH\d) and later', cells[2], re.I)
        version = cells[5].strip()
        if (any(tag in _BUILD and build >= _BUILD[tag] for tag in releases)
                and _VERSION.fullmatch(version) and drivers.compare_versions(installed, version) == -1):
            found.append((version, link[1]))
    return sorted(found, key=lambda x: drivers.version_tuple(x[0]), reverse=True)


def _matches(page, device, version, *, family=None):
    fields = dict(re.findall(r'id="ScopedViewHandler_(driverProvider|driverClass|versionDate|version)">([^<]+)<', page))
    if not all(k in fields for k in ('driverProvider', 'driverClass', 'versionDate', 'version')):
        raise ValueError('Unrecognised catalog detail')
    date = datetime.strptime(fields['versionDate'], '%m/%d/%Y').date().isoformat()
    if (not same_version(fields['version'], version) or fields['driverProvider'].lower() not in _providers(_model(device) or '')
            or fields['driverClass'] != _CLASSES[device['kind'].lower()] or date <= device['date']
            or not re.search(r'id="ScopedViewHandler_labelArchitecture_Separator"[^>]*>[^<]*</span>\s*AMD64\s*</div>', page)):
        return None
    # A search hit alone is insufficient. The package must list an exact hardware
    # ID, including the subsystem for PCI or a matching revision for USB.
    _, marker, hardware = page.partition('id="driverhwIDs"')
    if not marker:
        raise ValueError('Missing catalog hardware list')
    hardware = hardware.partition('id="ScopedViewHandler_labelSupportedUpdateIDs"')[0]
    ids = {v.strip().upper() for v in re.findall(r'<div\b[^>]*>([^<>]+)</div>', unescape(hardware))}
    if family:
        # A family match can refresh a comparison, never create an exact offer.
        if any(k == family or k.startswith(family + '&') for k in ids):
            return date
        return None
    if any(k in ids and k.partition('&REV_')[0] == _model(device) for k in device['hardware']):
        return date
    return None


def _offer(device, version, uid, date):
    return {'catalogId': uid, 'name': device_inventory.device_name(device),
            'provider': device['provider'], 'installed': device['version'],
            'version': version, 'date': date}


def compare(devices, cancel):
    """Keep the user-requested search small and preserve Windows results on catalog failure."""
    build = sys.getwindowsversion().build
    if build < 22000 or os.environ.get('PROCESSOR_ARCHITECTURE', '').upper() != 'AMD64':
        return [], False
    targets = {}
    for device in devices:
        model = _model(device)
        if model:
            # Don't propose a single version for an ambiguous group of devices.
            targets[model] = device if model not in targets else None
    targets = [(model, d) for model, d in targets.items() if d]
    if not targets:
        return [], False
    deadline = time.monotonic() + 8

    def read(path):
        if cancel.is_set() or time.monotonic() >= deadline:
            raise TimeoutError
        return _get(path)

    def lookup(item):
        model, device = item
        fallback = intel_releases.comparison(model, device, build)
        base = intel_releases.baseline(model, device, build)
        try:
            page = read('/Search.aspx?q=' + quote(model, safe=''))
            for version, uid in _listings(page, device['version'], build)[:2]:
                date = _matches(read('/ScopedViewInline.aspx?updateid=' + uid), device, version)
                # A review-only listing must not hide a supported Intel installer.
                if date and fallback and base.family == 'graphics' and not intel_releases.newer_graphics(base, version, date):
                    continue
                if date:
                    return _offer(device, version, uid, date), False
            # Intel's bundled version is a floor. Refresh even if the installed
            # driver already equals it. Retain the offline entry on network errors.
            if base:
                family = model.partition('&SUBSYS_')[0]
                if family != model:
                    page = read('/Search.aspx?q=' + quote(family, safe=''))
                candidates = [(v, uid) for v, uid in _listings(page, base.version, build)
                              if re.match(base.branch, v) and drivers.compare_versions(device['version'], v) == -1]
                suggestion = None
                for version, uid in candidates[:2]:
                    detail = read('/ScopedViewInline.aspx?updateid=' + uid)
                    date = _matches(detail, device, version, family=family)
                    if date and date > base.published:
                        # A family search can surface an exact package missed by
                        # the subsystem search. Never promote a related OEM model.
                        if _matches(detail, device, version):
                            return _offer(device, version, uid, date), False
                        if not suggestion:
                            suggestion = intel_releases.comparison(model, device, build, (version, date, uid))
                if suggestion and not fallback:
                    return suggestion, False
            return fallback, False
        except (OSError, HTTPException, ValueError):
            return fallback, True

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lookup, targets))
    rows = [(row, device) for (_, device), (row, _) in zip(targets, results) if row]
    return rows, any(failed for _, failed in results)

