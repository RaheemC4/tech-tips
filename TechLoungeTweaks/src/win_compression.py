"""Keep Windows-managed system compression separate from individual WOF files."""
import ctypes as c
import stat
import struct
import subprocess
import time
from pathlib import Path

from file_handles import StandardInfo, checked_open, info, kernel

ALGORITHMS = {"XPRESS4K": 0, "LZX": 1, "XPRESS8K": 2, "XPRESS16K": 3}
# winioctl.h, FILE_DEVICE_FILE_SYSTEM functions 196 and 197.
_GET_BACKING, _DELETE_BACKING = 0x90310, 0x90314
_PROVIDER_FILE = 2
kernel.DeviceIoControl.argtypes = [c.c_void_p, c.c_uint, c.c_void_p, c.c_uint, c.c_void_p,
                                  c.c_uint, c.POINTER(c.c_uint), c.c_void_p]
kernel.GetDriveTypeW.argtypes = [c.c_wchar_p]
kernel.GetVolumeInformationW.argtypes = [c.c_wchar_p, c.c_void_p, c.c_uint, c.c_void_p, c.c_void_p,
                                         c.c_void_p, c.c_wchar_p, c.c_uint]
wof = c.WinDLL("wofutil", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
wof.WofSetFileDataLocation.argtypes = [c.c_void_p, c.c_uint, c.c_void_p, c.c_uint]
wof.WofSetFileDataLocation.restype = c.c_int32


def _compact_exe():
    # Use the running installation, even with a custom Windows drive or folder.
    directory = c.create_unicode_buffer(32768)
    length = kernel.GetSystemDirectoryW(directory, len(directory))
    if not 0 < length < len(directory):
        raise c.WinError(c.get_last_error())
    return Path(directory.value) / "compact.exe"


def compact_status():
    """A query can exit with code 100 on a compact system. Only trust recognised status text."""
    try:
        result = subprocess.run([str(_compact_exe()), "/CompactOS:query"], capture_output=True,
                                stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW, timeout=8)
        text = b" ".join(result.stdout.lower().split())
        if b"system is in the compact state" in text:
            return "On"
        if b"system is not in the compact state" in text:
            return "Off"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "Unknown"


def system_drive():
    try:
        return _compact_exe().drive
    except OSError:
        return ""


def set_compact(enabled):
    """The Windows utility chooses OS files. No path, wildcard or file method can be supplied."""
    if type(enabled) is not bool:
        raise ValueError("Choose whether to compress Windows.")
    exe = _compact_exe()
    if not c.windll.shell32.IsUserAnAdmin():
        raise ValueError("Open Tech Lounge as an administrator to change Windows compression.")
    if not local_ntfs(exe.anchor):
        raise ValueError("Windows compression isn’t available on this drive.")
    # Do not terminate a running system operation on a timer. Recheck the actual
    # setting afterwards, even if Windows returned an unusual exit code.
    return subprocess.run([str(exe), "/CompactOS:always" if enabled else "/CompactOS:never"],
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode


def local_ntfs(anchor):
    name = c.create_unicode_buffer(32)
    return (kernel.GetDriveTypeW(anchor) == 3 and
            kernel.GetVolumeInformationW(anchor, None, 0, None, None, None, name, len(name)) and
            name.value.upper() == "NTFS")


def backing(handle):
    data = (c.c_uint * 12)()
    length = c.c_uint()
    if not kernel.DeviceIoControl(handle, _GET_BACKING, None, 0, data, c.sizeof(data), c.byref(length), None):
        err = c.get_last_error()
        if err == 342:  # ERROR_OBJECT_NOT_EXTERNALLY_BACKED
            return None
        raise c.WinError(err)
    if length.value < 16 or data[0] != 1 or data[1] != _PROVIDER_FILE or data[3] not in ALGORITHMS.values():
        raise OSError("Unsupported backing provider.")
    return data[3]


# FILE_ID_BOTH_DIR_INFO. NTFS gives each hard link the same 64-bit file ID.
# Directory sizes only help us skip ordinary files. Compressed entries can
# report zero allocation here, so measure each matching file by handle.
_DIR_ENTRY = struct.Struct("<I36xqqII32xQ")


def _candidates(folder, buffer):
    with checked_open(folder, 0x81, share=7, directory=True) as (handle, _):
        while kernel.GetFileInformationByHandleEx(handle, 10, buffer, len(buffer)):
            pos = 0
            while True:
                step, size, allocated, attrs, length, uid = _DIR_ENTRY.unpack_from(buffer, pos)
                start = pos + _DIR_ENTRY.size
                end = start + length
                if (length % 2 or end > len(buffer) or
                        (step and (step % 8 or pos + step < end or pos + step + _DIR_ENTRY.size > len(buffer)))):
                    raise OSError("Unexpected directory information.")
                directory = bool(attrs & stat.FILE_ATTRIBUTE_DIRECTORY)
                if not attrs & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE) and (
                        directory or size > allocated):
                    name = buffer[start:end].decode("utf-16-le", "surrogatepass")
                    if name not in (".", ".."):
                        yield folder + "\\" + name, directory, uid
                if not step:
                    break
                pos += step
        if c.get_last_error() != 18:  # ERROR_NO_MORE_FILES
            raise c.WinError(c.get_last_error())


def _compressed_size(path, uid, cluster):
    with checked_open(path, 0x80, share=7) as (handle, _):
        if backing(handle) is None:
            return None
        data = info(handle, 1, StandardInfo)
        identity = info(handle, 18, c.c_uint64 * 3)
        if not uid or identity[1] != uid or data.pending or data.directory or data.allocated <= 0:
            raise OSError("File changed or unavailable.")
        # An ordinary file occupies whole disk clusters, including its last partial one.
        normal = (data.size + cluster - 1) // cluster * cluster
        return normal, data.allocated


def windows_savings(cancelled, progress):
    """Read only the running Windows tree. No paths or file names leave this function."""
    root = _compact_exe().parent.parent
    sectors, sector_size = c.c_uint(), c.c_uint()
    if not local_ntfs(root.anchor) or not kernel.GetDiskFreeSpaceW(
            c.c_wchar_p(root.anchor), c.byref(sectors), c.byref(sector_size), None, None):
        raise OSError("Can’t measure this drive.")
    cluster = sectors.value * sector_size.value
    if not cluster:
        raise OSError("Unknown disk allocation size.")
    # Two readers overlap Windows file queries. Bound the work to this check
    # and keep one set of file identities across both readers for hard links.
    from concurrent.futures import ThreadPoolExecutor
    from threading import Condition
    gate = Condition()
    pending, seen = [str(root)], set()
    active = normal = used = skipped = 0
    report = time.monotonic() + 0.5

    def read():
        nonlocal active, normal, used, skipped, report
        buffer = c.create_string_buffer(64 * 1024)
        while True:
            with gate:
                gate.wait_for(lambda: pending or not active)
                if not pending or cancelled():
                    return
                folder = pending.pop()
                active += 1
            children = []
            misses = 0
            try:
                for path, directory, uid in _candidates(folder, buffer):
                    if cancelled():
                        return
                    if directory:
                        children.append(path)
                        continue
                    if uid in seen:
                        continue
                    try:
                        sizes = _compressed_size(path, uid, cluster)
                    except OSError:
                        misses += 1
                        continue
                    with gate:
                        if sizes and uid not in seen:
                            seen.add(uid)
                            normal += sizes[0]
                            used += sizes[1]
                        if time.monotonic() >= report:
                            progress(len(seen))
                            report = time.monotonic() + 0.5
            except OSError:
                misses += 1
            finally:
                with gate:
                    active -= 1
                    skipped += misses
                    pending.extend(children)
                    gate.notify_all()

    with ThreadPoolExecutor(max_workers=1) as pool:
        other = pool.submit(read)
        read()
        other.result()
    if cancelled():
        return None
    if not seen or normal < used:
        raise OSError("No reliable measurement.")
    return dict(files=len(seen), normal=normal, used=used, skipped=skipped)


def change(handle, algorithm):
    """Change a single checked file. Never open for data writes, which can itself undo WOF."""
    if algorithm is None:
        length = c.c_uint()
        if not kernel.DeviceIoControl(handle, _DELETE_BACKING, None, 0, None, 0, c.byref(length), None):
            raise c.WinError(c.get_last_error())
        expected = None
    else:
        expected = ALGORITHMS[algorithm]
        settings = (c.c_uint * 2)(expected, 0)  # WOF_FILE_COMPRESSION_INFO_V1
        hr = wof.WofSetFileDataLocation(handle, _PROVIDER_FILE, settings, c.sizeof(settings))
        if hr & 0xffffffff == 0x80070158:  # ERROR_COMPRESSION_NOT_BENEFICIAL
            return None
        if hr < 0:
            raise c.WinError(hr & 0xffff)
    if backing(handle) != expected:
        raise OSError("Windows did not confirm the compression change.")
    return info(handle, 1, StandardInfo).allocated
