"""GPU driver detection and update checking.

NVIDIA exposes a public lookup endpoint (the same one their download page
uses). AMD publishes no equivalent, so for Radeon we report the installed
version and link to the official page.
"""

from contextlib import contextmanager
import ctypes
import json
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
import os
import re
import urllib.parse
import urllib.request

from tweaks_engine import ps

NV_API = ("https://gfwsl.geforce.com/services_toolkit/services/com/nvidia/"
          "services/AjaxDriverService.php")
NV_PAGE = "https://www.nvidia.com/Download/index.aspx"
AMD_PAGE = "https://www.amd.com/en/support/download/drivers.html"
INTEL_PAGE = "https://www.intel.com/content/www/us/en/download-center/home.html"


def vendor_page(vendor):
    return {"NVIDIA": NV_PAGE, "AMD": AMD_PAGE,
            "Intel": INTEL_PAGE}.get(vendor, NV_PAGE)

UA = {"User-Agent": "Mozilla/5.0 TechLoungeTweaks/1.0"}

# psid = product series, pfid = product family. osID 135 = Windows 11 64-bit.
NV_SERIES = [
    (r"RTX\s*50\d\d", 131, 1092),
    (r"RTX\s*40\d\d", 127, 979),
    (r"RTX\s*30\d\d", 120, 929),
    (r"RTX\s*20\d\d", 107, 858),
    (r"GTX\s*16\d\d", 108, 862),
    (r"GTX\s*10\d\d", 101, 815),
]


def detect_gpus():
    """[(name, driver_version, vendor)] for real display adapters."""
    rc, out = ps("Get-CimInstance Win32_VideoController | Select-Object "
                 "Name,DriverVersion | ConvertTo-Json -Compress")
    try:
        data = json.loads((out or "").strip())
    except Exception:
        return []
    if isinstance(data, dict):
        data = [data]
    gpus = []
    for g in data:
        name = (g.get("Name") or "").strip()
        if not name or re.search(r"(?i)basic display|remote|virtual|meta",
                                 name):
            continue
        ver = (g.get("DriverVersion") or "").strip()
        vendor = "Other"
        if re.search(r"(?i)nvidia|geforce|quadro|rtx|gtx", name):
            vendor = "NVIDIA"
        elif re.search(r"(?i)\bamd\b|radeon|\brx\s?\d", name):
            vendor = "AMD"
        elif re.search(r"(?i)intel", name):
            vendor = "Intel"
        gpus.append((name, ver, vendor))
    return gpus


def nvidia_marketing_version(driver_version):
    """32.0.15.6094 -> 560.94 (NVIDIA's own numbering)."""
    digits = re.sub(r"\D", "", driver_version or "")
    if len(digits) < 5:
        return driver_version or "Unknown"
    tail = digits[-5:]
    return f"{tail[:3]}.{tail[3:]}"


def _series_ids(name):
    for pattern, psid, pfid in NV_SERIES:
        if re.search(pattern, name, re.I):
            return psid, pfid
    return NV_SERIES[0][1], NV_SERIES[0][2]


def version_tuple(v):
    """'616.56' -> (616, 56). Used for real ordering, never string equality."""
    parts = re.findall(r"\d+", str(v or ""))
    return tuple(int(p) for p in parts) if parts else ()


def compare_versions(installed, latest):
    """-1 installed older, 0 same, 1 installed newer. None if uncomparable."""
    a, b = version_tuple(installed), version_tuple(latest)
    if not a or not b:
        return None
    n = max(len(a), len(b))
    a += (0,) * (n - len(a))
    b += (0,) * (n - len(b))
    return (a > b) - (a < b)


def nvidia_latest(gpu_name):
    """Newest Game Ready driver as (version, url), or None.

    Asks for several results and picks the highest version rather than
    trusting the API's ordering - requesting a single result was handing
    back an older driver than the one already installed.
    """
    psid, pfid = _series_ids(gpu_name)
    params = {
        "func": "DriverManualLookup", "psid": psid, "pfid": pfid,
        "osID": 135, "languageCode": 1033, "isWHQL": 1, "beta": "null",
        "dltype": -1, "dch": 1, "upCRD": 0, "qnf": 0, "ctk": "null",
        "sort1": 0, "numberOfResults": 10,
    }
    url = NV_API + "?" + urllib.parse.urlencode(params)
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return None

    best = None
    for entry in (data.get("IDS") or []):
        info = entry.get("downloadInfo") or {}
        ver = str(info.get("Version") or "").strip()
        dl = str(info.get("DownloadURL") or "").strip()
        if not ver or not dl:
            continue
        if best is None or version_tuple(ver) > version_tuple(best[0]):
            best = (ver, dl)
    return best


def is_official(url, vendor):
    """Only ever hand back a download that really is on the vendor's host."""
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.port not in (None, 443) or parts.username is not None:
            return False
        host = parts.hostname or ""
    except Exception:
        return False
    host = host.lower()
    allowed = {
        "NVIDIA": ("nvidia.com", "nvidia.cn", "geforce.com"),
        "AMD": ("amd.com", "ati.com"),
    }.get(vendor, ())
    return url.lower().startswith("https://") and any(
        host == d or host.endswith("." + d) for d in allowed)


class Cancelled(Exception):
    pass


def downloads_folder():
    """Resolve the current user's Downloads shell folder, including redirects."""
    folder_id = uuid.UUID('374DE290-123F-4565-9164-39C4925E467B').bytes_le
    path = ctypes.c_wchar_p()
    result = ctypes.windll.shell32.SHGetKnownFolderPath(folder_id, 0, None, ctypes.byref(path))
    if result:
        raise OSError('Windows could not find your Downloads folder.')
    try:
        return Path(path.value)
    finally:
        ctypes.windll.ole32.CoTaskMemFree(path)


def download(url, vendor, progress=None, should_cancel=None):
    if not is_official(url, vendor):
        raise ValueError('Unexpected driver download address.')
    name = urllib.parse.urlsplit(url).path.rsplit('/', 1)[-1]
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.()-]*\.exe', name, re.I) or PureWindowsPath(name).is_reserved():
        raise ValueError('Unexpected driver installer name.')
    folder = downloads_folder()
    folder.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as resp:
        if not is_official(resp.geturl(), vendor):
            raise ValueError('Driver download left the vendor website.')
        total = int(resp.headers.get('Content-Length') or 0)
        got = 0
        # Keep partial files out of the executable path. Windows rename never
        # overwrites an existing download, including one from a simultaneous job.
        with tempfile.NamedTemporaryFile(dir=folder, suffix='.part', delete=False) as fh:
            partial = Path(fh.name)
            try:
                while True:
                    if should_cancel and should_cancel():
                        raise Cancelled()
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    fh.write(chunk)
                    got += len(chunk)
                    if progress and total:
                        progress(got / total)
                if not got or (total and got != total):
                    raise ValueError('Driver download was incomplete. Try again.')
                fh.close()
                for n in range(1000):
                    dest = folder / (name if not n else f'{name[:-4]} ({n}).exe')
                    try:
                        partial.rename(dest)
                        return str(dest)
                    except FileExistsError:
                        continue
                raise FileExistsError('Too many copies of this driver in Downloads.')
            finally:
                fh.close()
                partial.unlink(missing_ok=True)


def _powershell():
    return Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'


def _publisher(path):
    # Pass paths as data, including redirected folders containing quotes.
    script = """$s = Get-AuthenticodeSignature -LiteralPath $env:TLT_DRIVER
if ($s.Status -ne 'Valid') { exit 1 }
$s.SignerCertificate.GetNameInfo('SimpleName', $false)"""
    command = _powershell()
    result = subprocess.run([str(command), '-NoProfile', '-NonInteractive', '-Command', script],
                            env=dict(os.environ, TLT_DRIVER=path,
                                     PSModulePath=str(command.parent / 'Modules')),
                            capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW, timeout=90)
    return result.stdout.decode('ascii', 'replace').strip() if not result.returncode else ''


@contextmanager
def _verified(path, vendor):
    """Prevent replacement while verifying, unpacking or starting an installer."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    handle = kernel.CreateFileW(str(path), 0x80000000, 1, None, 3, 0, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        publisher = _publisher(str(path))
        expected = {'NVIDIA': 'NVIDIA Corporation', 'AMD': 'Advanced Micro Devices, Inc.'}
        if not publisher or publisher.casefold() != expected.get(vendor, '').casefold():
            raise ValueError('Could not verify the driver publisher. The installer was not opened.')
        yield
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def _unpack_nvidia(path, folder, report):
    # Windows libarchive reads the signed 7-Zip self-extractor as an archive.
    # Only the extracted interactive setup should ever be started.
    tar = Path(os.environ['SystemRoot']) / 'System32/tar.exe'
    with subprocess.Popen([str(tar), '-xf', str(path), '-C', str(folder)],
                          creationflags=subprocess.CREATE_NO_WINDOW,
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as process:
        start = time.monotonic()
        last_second = 0
        try:
            while process.poll() is None:
                elapsed = int(time.monotonic() - start)
                if elapsed >= 600:
                    raise TimeoutError('Unpacking the driver took too long. Try again.')
                if elapsed != last_second:
                    report(f'Unpacking NVIDIA driver… {elapsed}s')
                    last_second = elapsed
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    if (process.returncode or not (folder / 'setup.exe').is_file()
            or not (folder / 'setup.cfg').is_file() or not (folder / 'Display.Driver').is_dir()):
        raise ValueError('Could not unpack the NVIDIA driver. Check free space or open the file in Downloads.')


def _launch_nvidia(folder):
    # The tray worker can exit as soon as setup opens. Keep the files in place
    # until the installer exits, even if the user closes Tech Lounge first.
    command = _powershell()
    script = r"""
$ErrorActionPreference = 'Stop'
$dir = Get-Item -LiteralPath $env:TLT_DRIVER_DIR
$root = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'TechLoungeTweaks\DriverSetup'))
if ($dir.Parent.FullName -ne $root -or $dir.Name -notmatch '^[0-9a-f]{32}$' -or
    ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) { exit 1 }
$p = Start-Process -FilePath (Join-Path $dir.FullName 'setup.exe') -WorkingDirectory $dir.FullName -PassThru
[Console]::WriteLine('started')
$p.WaitForExit()
$dir.Refresh()
if ($dir.Exists -and -not ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    Remove-Item -LiteralPath $dir.FullName -Recurse -Force
}
"""
    monitor = subprocess.Popen([str(command), '-NoProfile', '-NonInteractive', '-Command', script],
                               env=dict(os.environ, TLT_DRIVER_DIR=str(folder),
                                        PSModulePath=str(command.parent / 'Modules')),
                               creationflags=subprocess.CREATE_NO_WINDOW,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    with monitor.stdout:
        if monitor.stdout.readline().strip() != b'started':
            monitor.wait()
            raise OSError('NVIDIA setup did not open. You can retry from Downloads.')
    threading.Thread(target=monitor.wait, name='NVIDIA setup cleanup', daemon=True).start()


def open_installer(path, vendor, should_cancel=None, status=None):
    def report(message):
        if should_cancel and should_cancel():
            raise Cancelled()
        if status:
            status(message)

    folder = None
    try:
        report('Verifying driver publisher…')
        with _verified(path, vendor):
            if vendor != 'NVIDIA':
                report('Opening installer…')
                os.startfile(path, 'open', cwd=os.environ['SystemRoot'])
                return
            report('Unpacking NVIDIA driver…')
            root = Path(os.environ['LOCALAPPDATA']) / 'TechLoungeTweaks' / 'DriverSetup'
            stage = root / uuid.uuid4().hex
            stage.mkdir(parents=True)
            folder = stage
            _unpack_nvidia(path, folder, report)
        report('Checking NVIDIA setup…')
        with _verified(folder / 'setup.exe', vendor):
            report('Opening NVIDIA installer…')
            _launch_nvidia(folder)
            folder = None  # The launcher now owns this directory.
    finally:
        if folder is not None:
            shutil.rmtree(folder, ignore_errors=True)
