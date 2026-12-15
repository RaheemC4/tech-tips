"""Dated model comparisons bundled with Tech Lounge, never installation offers.

Keep the version, date and device list together when reviewing a new package.
Use the driver version, not the package version. Sources are in docs/USER-GUIDE.md.
"""
from dataclasses import dataclass
from datetime import date
import re

import device_inventory
import drivers


@dataclass(frozen=True)
class Release:
    family: str
    kind: str
    models: frozenset
    name: str
    branch: str
    version: str
    published: str


# Model IDs, not a motherboard subsystem, driver instance or machine identifier.
# The Intel download pages give publication dates for Graphics and Ethernet.
# The system components use the driver's INF date. These are comparison dates,
# not a prediction of which driver Windows will select for a specific OEM.
_RELEASES = (
    Release('graphics', 'display', frozenset('4C8B 4680 4682 4690 4692 A780 A782'.split()),
            r'\bUHD Graphics (?:730|770)\b', r'(?:31|32)\.0\.101\.', '32.0.101.7095', '2026-12-04'),
    Release('ethernet', 'net', frozenset(['1563', '15D1']),
            r'\bX550\b', r'4\.1\.', '4.1.272.0', '2026-10-16'),
    Release('gpio', 'system', frozenset(['INTC1055', 'INTC1056', 'INTC1085']),
            r'\bSerial IO GPIO Host Controller\b', r'30\.100\.', '30.100.2629.16', '2026-07-13'),
    Release('mei', 'system', frozenset('7AE8 51E0 54E0 7A68'.split()),
            r'\bManagement Engine Interface\b', r'2[56]\d{2}\.', '2632.10.6.0', '2026-08-02'),
)


def baseline(model, device, build):
    """Only called for unambiguous Intel targets on Windows 11 x64."""
    if build < 22631:
        return None
    if model.startswith('PCI\\VEN_8086&DEV_'):
        code = model.split('&')[1].removeprefix('DEV_')
    elif model.startswith('ACPI\\'):
        code = model[5:]
    else:
        return None
    name = device_inventory.device_name(device)
    try:
        date.fromisoformat(device['date'])
    except (TypeError, ValueError):
        return None
    for release in _RELEASES:
        if (code in release.models and release.kind == device['kind'].lower()
                and re.search(release.name, name, re.I)
                and re.match(release.branch, device['version'])):
            return release
    return None


def newer_graphics(base, version, published):
    return bool(base and base.family == 'graphics' and re.match(base.branch, version)
                and drivers.compare_versions(base.version, version) == -1
                and published > base.published)


def comparison(model, device, build, newer=None):
    release = baseline(model, device, build)
    if release is None:
        return None
    version, published = release.version, release.published
    if newer:
        version, published, listing = newer
    if (drivers.compare_versions(device['version'], version) == -1
            and device['date'] < published):
        row = {'reference': release.family, 'name': device_inventory.device_name(device),
               'provider': device['provider'], 'installed': device['version'],
               'version': version, 'date': published}
        if newer:
            row['listing'] = listing
        return row
    return None
