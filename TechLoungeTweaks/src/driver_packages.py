"""Download a selected driver only from Microsoft or a pinned Intel release.

All package data originates in the backend. A model or version on its own is
never an install target. Windows still owns driver ranking and signing policy.
"""
import base64
from contextlib import contextmanager
import ctypes as c
import hashlib
from http.client import HTTPSConnection, HTTPException, IncompleteRead
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlencode, urlsplit
import zipfile

import device_inventory
import driver_catalog as catalog
import drivers
import intel_releases


class PackageError(Exception):
    pass


# Microsoft publishes several different packages with the same version.
# These IDs are the Windows 11 x64 releases listing these specific Intel devices.
_SYSTEM = {
    ('mei', '2632.10.6.0'): ('b72bac3d-08a8-4305-ab19-d18b1323e6a8', 26200),
    ('gpio', '30.100.2629.16'): ('71d7e4be-a9df-4070-810a-59e3202abb3c', 22621),
}
# SHA-512 values published on Intel Download Center pages 727998 and 864990.
_INTEL = {
    ('ethernet', '4.1.272.0'): ('931390/Wired_driver_31.3_x64.zip',
        '3621b7dce617cb57b1e243bccf1defa5cacc8c9f1b8857c9ca1e71591eabe8bd'
        '64259cdadfdfe6041b7eca10c8324657a86592c4f758bb5d0af8c114bee24cd4'),
    ('graphics', '32.0.101.7095'): ('934571/gfx_win_101.7095.exe',
        '1585ff8cea0c15685a8872da6d1f640fe4d18e51ba4ad781eb413e00defa16f8'
        '8a7dd7604d4964e71e8a24cb77885e54f70d6f55f413d14c9e157aab7c092713'),
}
_MAX = 1536 * 1024 * 1024


def source(row, device):
    model = catalog._model(device)
    if (not model or not device.get('instance') or not re.fullmatch(r'oem\d+\.inf', device.get('inf') or '', re.I)
            or device.get('version') != row.get('installed')
            or drivers.compare_versions(row['installed'], row['version']) != -1):
        return None
    if row.get('catalogId'):
        # Only consider display packages for a known Intel model, from the
        # same release branch and beyond the bundled vendor version.
        if device['kind'].lower() == 'display':
            base = intel_releases.baseline(model, device, sys.getwindowsversion().build)
            if intel_releases.newer_graphics(base, row['version'], row['date']):
                return 'catalog'
            return None
        return 'catalog' if device['kind'].lower() in ('bluetooth', 'net', 'system') else None
    pair = row.get('reference'), row.get('version')
    build = sys.getwindowsversion().build
    if intel_releases.comparison(model, device, build) != row:
        return None
    if pair in _INTEL:
        return 'intel'
    if pair in _SYSTEM and build >= _SYSTEM[pair][1]:
        family = model.partition('&SUBSYS_')[0]
        if family in device['hardware'] or family in device.get('compatible', []):
            return 'catalog'
    return None


def _microsoft(uid):
    if not re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}', uid):
        raise PackageError('The update identifier changed. Check again.')
    query = urlencode({'updateIDs': json.dumps([{'size': 0, 'updateID': uid, 'uidInfo': uid}])})
    page = catalog._get('/DownloadDialog.aspx?' + query)
    # Read only the literal file fields. Never evaluate script from the site.
    if (re.findall(r"downloadInformation\[0\]\.updateID\s*=\s*'([^']+)'", page) != [uid]
            or set(re.findall(r'downloadInformation\[0\]\.files\[(\d+)\]', page)) != {'0'}):
        raise PackageError('Microsoft did not return one matching driver package.')
    fields = re.findall(r"downloadInformation\[0\]\.files\[0\]\.(url|sha256)\s*=\s*'([^']+)'", page)
    values = dict(fields)
    if len(fields) != 2 or set(values) != {'url', 'sha256'} or not re.fullmatch(
            r'https://catalog\.s\.download\.windowsupdate\.com/[cd]/msdownload/update/driver/[a-zA-Z0-9_/-]+\.cab',
            values['url']):
        raise PackageError('Couldn’t verify the Microsoft download address.')
    digest = base64.b64decode(values['sha256'], validate=True)
    if len(digest) != 32:
        raise PackageError('Microsoft did not supply a valid checksum.')
    return values['url'], 'sha256', digest


def _location(row, device):
    pair = row.get('reference'), row['version']
    if row['package'] == 'intel':
        name, digest = _INTEL[pair]
        return 'https://downloadmirror.intel.com/' + name, 'sha512', bytes.fromhex(digest)
    uid = row.get('catalogId') or _SYSTEM[pair][0]
    page = catalog._get('/ScopedViewInline.aspx?updateid=' + uid)
    family = None if row.get('catalogId') else catalog._model(device).partition('&SUBSYS_')[0]
    if catalog._matches(page, device, row['version'], family=family) != row['date']:
        raise PackageError('The driver listing changed. Check for updates again.')
    return _microsoft(uid)


def _retry_network(fetch, report):
    # Only repeat read-only requests. Never retry a rejected package or setup.
    for delay in (1, 2, None):
        try:
            return fetch()
        except (ConnectionError, TimeoutError, IncompleteRead) as exc:
            if delay is None:
                raise PackageError('The download was interrupted. Check your connection and retry.') from exc
            report('Download interrupted. Trying again…', download='retrying')
            time.sleep(delay)


def _download(location, folder, progress):
    url, algorithm, expected = location
    parts = urlsplit(url)
    path = folder / ('download' + Path(parts.path).suffix)
    conn = HTTPSConnection(parts.hostname, timeout=30)
    partial = False
    try:
        conn.request('GET', parts.path, headers={'User-Agent': 'TechLoungeTweaks/1.0'})
        response = conn.getresponse()
        if response.status in catalog.TRANSIENT_STATUS:
            raise ConnectionError('Download temporarily unavailable')
        length = int(response.getheader('Content-Length') or 0)
        if response.status != 200 or length < 0 or length > _MAX:
            raise PackageError('The manufacturer download is unavailable. Check again later.')
        digest = hashlib.new(algorithm)
        received = 0
        last = 0
        with path.open('xb') as stream:
            partial = True
            while block := response.read(512 * 1024):
                received += len(block)
                if received > _MAX:
                    raise PackageError('The download exceeded the expected size.')
                stream.write(block)
                digest.update(block)
                if length and (percent := min(100, received * 100 // length)) > last:
                    progress('Downloading the driver', download='downloading', percent=percent)
                    last = percent
        if length and received < length:
            raise ConnectionError('Incomplete download')
        if (length and received != length) or digest.digest() != expected:
            raise PackageError('This download failed verification.')
        partial = False
    finally:
        conn.close()
        if partial:
            path.unlink(missing_ok=True)
    return path


def _prune(cache):
    # Only our content-addressed archives. Staging links keep in-use files alive.
    now = time.time()
    files = []
    for path in cache.iterdir():
        if re.fullmatch(r'(?:[0-9a-f]{64}|[0-9a-f]{128})\.(?:cab|zip|exe)', path.name):
            data = path.lstat()
            if stat.S_ISREG(data.st_mode) and not data.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                files.append((data.st_mtime, data.st_size, path))
    size = 0
    for date, length, path in sorted(files, reverse=True):
        if now - date > 7 * 86400 or size + length > 3 * 1024**3:
            path.unlink(missing_ok=True)
        else:
            size += length


def _acquire(location, folder, report):
    # Both locations inherit Program Files permissions. Link into a clean
    # staging folder for each attempt, never reuse extracted files or commands.
    url, algorithm, expected = location
    suffix = Path(urlsplit(url).path).suffix
    cache = folder.parent / 'TechLoungeDriverCache'
    saved = cache / (expected.hex() + suffix)
    path = folder / ('download' + suffix)
    try:
        cache.mkdir(exist_ok=True)
        if cache.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise OSError('Invalid cache directory')
        _prune(cache)
    except OSError:
        saved = None
    if saved is not None:
        try:
            data = saved.lstat()
            if (stat.S_ISREG(data.st_mode) and data.st_size <= _MAX and
                    not data.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                report('Checking saved download', download='checking')
                with saved.open('rb') as stream:
                    valid = hashlib.file_digest(stream, algorithm).digest() == expected
                if valid:
                    path.hardlink_to(saved)
                    report('Using saved download', download='verifying', reused=True)
                    return path
                saved.unlink()
        except OSError:
            pass
    report('Downloading the driver', download='downloading')
    archive = _retry_network(lambda: _download(location, folder, report), report)
    if saved is not None:
        try:
            saved.hardlink_to(archive)
            _prune(cache)
        except OSError:
            pass  # A cache miss or a full cache must not break a verified download.
    return archive


def _output(root, name):
    parts = name.replace('\\', '/').split('/')
    if any(not p or p in ('.', '..') or p.endswith((' ', '.')) or ':' in p or Path(p).is_reserved() for p in parts):
        raise PackageError('Unexpected path in the driver package.')
    dest = root.joinpath(*parts)
    if len(str(dest)) >= 255 or dest.exists():
        raise PackageError('Invalid or duplicate file in the driver package.')
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


class _CabItem(c.Structure):
    _fields_ = [('name', c.c_wchar_p), ('size', c.c_uint), ('error', c.c_uint),
                ('date', c.c_ushort), ('time', c.c_ushort), ('attributes', c.c_ushort),
                ('target', c.c_wchar * 260)]


def _extract(archive):
    root = archive.parent / 'files'
    root.mkdir()
    if archive.suffix == '.zip':
        with zipfile.ZipFile(archive) as package:
            if sum(i.file_size for i in package.infolist()) > _MAX:
                raise PackageError('The driver package is too large.')
            for item in package.infolist():
                # Intel's bundle contains separate server and older Windows INFs.
                if not item.is_dir() and item.filename.startswith('PROXGB/Winx64/W11/'):
                    with package.open(item) as src, _output(root, item.filename).open('xb') as dst:
                        shutil.copyfileobj(src, dst)
        return root
    # SetupAPI extracts only the targets we supply, with no prompts or other cabinets.
    callback = c.WINFUNCTYPE(c.c_uint, c.c_void_p, c.c_uint, c.c_void_p, c.c_void_p)
    size = 0
    failed = False

    @callback
    def unpack(_, event, data, extra):
        nonlocal size, failed
        if event == 0x11:  # SPFILENOTIFY_FILEINCABINET
            try:
                item = _CabItem.from_address(data)
                size += item.size
                if size <= _MAX:
                    item.target = str(_output(root, item.name))
                    return 1  # FILEOP_DOIT
            except Exception:
                pass
            failed = True
            return 0  # FILEOP_ABORT
        if event == 0x12:
            return 13  # ERROR_INVALID_DATA
        if event == 0x13:
            return c.c_uint.from_address(data + 2 * c.sizeof(c.c_void_p)).value
        return 0

    extract = c.WinDLL('setupapi', winmode=0x800).SetupIterateCabinetW
    extract.argtypes = [c.c_wchar_p, c.c_uint, callback, c.c_void_p]
    if not extract(str(archive), 0, unpack, None) or failed:
        raise PackageError('Windows could not unpack this driver.')
    return root


def _matching_inf(root, device, version):
    ids = set(device['hardware']) | set(device.get('compatible', ()))
    model = catalog._model(device).partition('&SUBSYS_')[0]
    ids = {key for key in ids if key == model or key.startswith(model + '&')}
    matches = []
    for inf in root.rglob('*.inf'):
        raw = inf.read_bytes()
        data = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'latin1')
        text = re.sub(r';[^\r\n]*', '', data).upper()
        versions = re.findall(r'(?m)^[ \t]*DRIVERVER[ \t]*=[^,\r\n]+,[ \t]*([^\r\n]*)', text)
        if (len(versions) != 1 or not catalog.same_version(versions[0].strip(), version)
                or not re.search(r'(?m)^\s*CLASS\s*=\s*' + re.escape(device['kind'].upper()) + r'\s*$', text)):
            continue
        if ids.intersection(re.findall(r',\s*"?((?:PCI|USB|ACPI)\\[\w&]+)', text)):
            matches.append(inf)
    if not matches:
        raise PackageError('This package has no matching driver for your device. Your current driver is unchanged.')
    if len(matches) != 1:
        raise PackageError('Several drivers matched your device. Your current driver is unchanged.')
    _verify_inf(matches[0])
    return matches[0]


def _verify_inf(inf):
    # SP_INF_SIGNER_INFO_V2_W. Windows verifies the INF against its signed catalog.
    class Signer(c.Structure):
        _fields_ = [('size', c.c_uint), ('catalog', c.c_wchar * 260), ('name', c.c_wchar * 260),
                    ('version', c.c_wchar * 260), ('score', c.c_uint)]
    info = Signer()
    info.size = c.sizeof(info)
    verify = c.WinDLL('setupapi', winmode=0x800).SetupVerifyInfFileW
    verify.argtypes = [c.c_wchar_p, c.c_void_p, c.c_void_p]
    if not verify(str(inf), None, c.byref(info)):
        raise PackageError('Windows could not verify the driver signature.')


def _validate(device):
    # Use a unique, present hardware ID, never a broad compatible ID, for the actual change.
    model = catalog._model(device)
    hardware = next((k for k in device['hardware'] if k == model or k.startswith(model + '&REV_')), None)
    current = [d for d in device_inventory.devices_for_update() if hardware in d.get('hardware', ())]
    if not hardware or current != [device]:
        raise PackageError('This device changed or matches multiple devices. Check again.')
    return hardware


def _apply(hardware, inf):
    update = c.WinDLL('newdev', winmode=0x800).UpdateDriverForPlugAndPlayDevicesW
    update.argtypes = [c.c_void_p, c.c_wchar_p, c.c_wchar_p, c.c_uint, c.POINTER(c.c_int)]
    reboot = c.c_int()
    # INSTALLFLAG_NONINTERACTIVE only. Do not force a lower ranked driver or restart the PC.
    if not update(None, hardware, str(inf), 4, c.byref(reboot)):
        raise PackageError('Windows declined this driver. Check Device Manager before trying again.')
    return bool(reboot.value)


def _staging():
    # Program Files inherits an administrator-only write ACL. Do not stage
    # elevated driver files in the user's writable Temp folder.
    path = c.create_unicode_buffer(260)
    if c.WinDLL('shell32', winmode=0x800).SHGetFolderPathW(None, 38, None, 0, path) or not path.value:
        raise PackageError('Could not find a protected download folder.')
    return tempfile.TemporaryDirectory(prefix='TechLoungeDriver-', dir=path.value, ignore_cleanup_errors=True)


@contextmanager
def prepare(row, device, report):
    """Hold each verified download in protected storage until the batch finishes."""
    _validate(device)
    with _staging() as temp:
        try:
            location = _retry_network(lambda: _location(row, device), report)
            archive = _acquire(location, Path(temp), report)
            report('Verifying the driver', download='verifying')
            graphics = row.get('package') == 'intel' and row.get('reference') == 'graphics'
            if graphics:
                if archive.suffix != '.exe':
                    raise PackageError('Unexpected Intel graphics package.')
                with drivers._verified(archive, 'Intel'):
                    yield archive
            else:
                yield _matching_inf(_extract(archive), device, row['version'])
        except (HTTPException, OSError, ValueError, zipfile.BadZipFile) as exc:
            raise PackageError('The package could not be downloaded or verified. Check again later.') from exc


def _intel_graphics(archive):
    # Intel 101.7095 installation_readme.txt, sections VII and VIII. Let
    # Windows rank drivers. Never request a clean install, forced exit or reboot.
    code = subprocess.run([str(archive), '-s', '--noExtras', '--doNotForceInf'],
                          cwd=archive.parent, stdin=subprocess.DEVNULL,
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode
    if code == 13:
        return {'installed': False, 'reboot': True, 'message': 'Intel needs a restart before graphics setup can run.'}
    if code in (17, 18):
        return {'shutdown': True, 'reboot': False}
    if code not in (0, 2, 14, 3010):
        errors = {
            5: 'Intel does not support this device or Windows version.',
            6: 'Intel cancelled the installation.',
            7: 'This installer did not accept automatic installation.',
            8: 'Intel could not find a matching driver.',
            9: 'Intel could not verify the driver signature.',
            10: 'Intel could not verify a package component.',
            11: 'Free up space on the Windows drive and try again.',
            15: 'Close apps that are using the graphics driver and try again.',
            16: 'Wait for the other installation to finish and try again.',
        }
        raise PackageError(errors.get(code, f'Intel graphics setup failed (code {code}).'))
    return {'reboot': code != 0}


def active_device(devices, original):
    matches = [d for d in devices if d.get('instance') == original['instance']]
    if len(matches) == 1 and matches[0].get('hardware') == original['hardware']:
        return matches[0]
    return {}


def install(row, device, report, backup, payload):
    _validate(device)
    report('Backing up your current driver', install='backup')
    backup(device['inf'])
    hardware = _validate(device)
    if payload.suffix == '.exe':
        report('Installing Intel graphics', install='installing')
        result = _intel_graphics(payload)
        if result.get('installed') is False:
            return result
    else:
        report('Installing the signed driver', install='installing')
        result = {'reboot': _apply(hardware, payload)}
    # Re-enumeration can fail while an adapter is being reset, even after
    # setup returned success. Retry only this local read, never the installer.
    report('Checking the installed version', install='confirming')
    for delay in (0, .25, .5, 1, 1, 2, 2, 3):
        if delay:
            time.sleep(delay)
        try:
            active = active_device(device_inventory.devices(), device)
        except OSError:
            active = {}
        if catalog.same_version(active.get('version'), row['version']) and active.get('problem') == 0:
            return dict(result, installed=True)
        if active.get('problem') == 14:
            result['reboot'] = True
        if result.get('reboot') or result.get('shutdown'):
            return dict(result, installed=False, message='Windows accepted the driver. The new version is not active yet.')
    if active.get('problem'):
        note = f"Windows reports a device problem (code {active['problem']}). Check Device Manager."
    elif active.get('version'):
        note = f"Windows still reports version {active['version']}. Check Device Manager after your next restart."
    else:
        note = 'Windows could not read this device after setup. Check its status in Device Manager.'
    return dict(result, installed=False, unconfirmed=True, message=note)
