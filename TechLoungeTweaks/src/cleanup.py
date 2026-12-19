"""Disk cleanup - find and remove safe-to-delete junk."""

import ctypes
import functools
import json
import os
import shutil
import sys
import stat
import subprocess
import time


def _self_dirs():
    """Folders belonging to this running app - never scan or delete these.

    A PyInstaller one-file build unpacks itself into a %TEMP% _MEI folder, so
    without this the app counts its own ~100 MB of extracted files as
    reclaimable and then cannot delete a single one of them.
    """
    out = set()
    if getattr(sys, '_tl_app_root', None):
        out.add(os.path.normcase(os.path.abspath(sys._tl_app_root)))
    mei = getattr(sys, "_MEIPASS", None)
    if mei:
        out.add(os.path.normcase(os.path.abspath(mei)))
    try:
        out.add(os.path.normcase(os.path.dirname(os.path.abspath(
            sys.executable))))
    except Exception:
        pass
    return out


SELF_DIRS = _self_dirs()


def _is_self(path):
    try:
        n = os.path.normcase(os.path.abspath(path))
    except Exception:
        return False
    return any(n == d or n.startswith(d + os.sep) for d in SELF_DIRS)


LOCAL = os.environ.get("LOCALAPPDATA", "")
WIN = os.environ.get("SystemRoot", r"C:\Windows")
TEMP = os.environ.get("TEMP", "")


def _temp_root():
    """A missing or misconfigured TEMP must never turn a whole drive or profile into a cleanup target."""
    if not os.path.isabs(TEMP) or not os.path.splitdrive(TEMP)[0] or TEMP.startswith(("\\\\", "//")):
        return ""
    root = os.path.normcase(os.path.abspath(TEMP))
    home = os.path.expanduser("~")
    if root.startswith(os.path.normcase(os.path.abspath(WIN)) + os.sep):
        return ""
    protected = [WIN, LOCAL, home]
    protected.extend(os.path.join(home, name) for name in ("Desktop", "Documents", "Downloads", "Pictures",
                                                          "Videos", "Music", "OneDrive"))
    protected.extend(os.environ.get(key) for key in ("APPDATA", "ProgramData", "ProgramFiles", "PUBLIC"))
    if os.path.dirname(root) == root or _is_self(root):
        return ""
    for path in protected:
        if path:
            folder = os.path.normcase(os.path.abspath(path))
            if root == folder or folder.startswith(root + os.sep):
                return ""
    return root


def _paths():
    return [
        ("Your temp files", _temp_root(), "files", True,
         "Temporary files created by your apps."),
        ("Windows temp files", os.path.join(WIN, "Temp"), "files", True,
         "Temporary files created by Windows and installers."),
        ("Windows Update cache", os.path.join(WIN, "SoftwareDistribution",
                                              "Download"), "files", True,
         "Downloaded update files. Windows may download them again."),
        ("Delivery Optimization", "<delivery>", "delivery", True,
         "Windows can clear downloaded updates it no longer needs."),
        ("Crash dumps", os.path.join(LOCAL, "CrashDumps"), "files", True,
         "Diagnostic files saved when apps crash."),
        ("Thumbnail cache", os.path.join(
            LOCAL, "Microsoft", "Windows", "Explorer"), "thumbs", True,
         "File Explorer rebuilds these previews as you browse."),
        ("Windows error reports", os.path.join(
            LOCAL, "Microsoft", "Windows", "WER"), "files", True,
         "Reports saved by Windows after errors."),
        ("Prefetch data", os.path.join(WIN, "Prefetch"), "files", False,
         "Apps may open more slowly while Windows rebuilds this data."),
        ("Recycle Bin", "<recycle>", "recycle", False,
         "Permanently deletes everything in the Recycle Bin."),
    ]


CATEGORY_IDS = ('user_temp', 'windows_temp', 'update_cache', 'delivery_cache',
                'crash_dumps', 'thumbnails', 'error_reports', 'prefetch', 'recycle')


def resolve_categories(selected):
    """Only server-owned catalogue entries may reach the deletion code."""
    if not isinstance(selected, list) or not selected or any(not isinstance(x, str) for x in selected):
        raise ValueError('Select cleanup category IDs, not paths.')
    catalogue = dict(zip(CATEGORY_IDS, _paths()))
    if any(x not in catalogue for x in selected):
        raise ValueError('Unknown cleanup category.')
    items = [catalogue[x][:3] for x in dict.fromkeys(selected)]
    if any(kind not in ('recycle', 'delivery') and not os.path.isabs(path) for _, path, kind in items):
        raise ValueError("Couldn’t verify the cleanup folder. Scan again.")
    return items


def _unsafe_path(path):
    """Do not traverse links/junctions, including ancestors of a selected root."""
    current = os.path.abspath(path)
    while True:
        try:
            info = os.lstat(current)
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                return True
        except OSError:
            return True
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent


@functools.cache
def _scanner():
    # Load only our bundled binary. Source runs and older packages use Python.
    if not getattr(sys, "frozen", False):
        return None
    try:
        dll = os.path.join(sys._MEIPASS, "tlt_scan.dll")
        scan_tree = ctypes.CDLL(dll).scan_tree_v1
        scan_tree.argtypes = (ctypes.c_wchar_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_uint64))
        scan_tree.restype = ctypes.c_int
        return scan_tree
    except (OSError, AttributeError):
        return None


def _dir_size(path, match=None):
    """Read the size from directory entries. Deletion still checks each path separately."""
    if _unsafe_path(path) or _is_self(path):
        return 0, 0
    # Filtered scans and trees containing our own files need per-entry exclusions.
    root = os.path.normcase(os.path.abspath(path)).rstrip(os.sep) + os.sep
    if not match and not any(folder.startswith(root) for folder in SELF_DIRS):
        scanner = _scanner()
        if scanner is not None:
            directory = os.path.abspath(path)
            units = len(directory.encode("utf-16-le", "surrogatepass")) // 2
            result = (ctypes.c_uint64 * 2)()
            if scanner(directory, units, result):
                return result[0], result[1]
    total = files = 0
    pending = [path]
    while pending:
        directory = pending.pop()
        try:
            # Recheck before descent in case a queued directory was replaced.
            info = os.lstat(directory)
            if not stat.S_ISDIR(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                continue
            with os.scandir(directory) as entries:
                for entry in entries:
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if getattr(info, 'st_file_attributes', 0) & 0x400 or stat.S_ISLNK(info.st_mode):
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        if not _is_self(entry.path):
                            pending.append(entry.path)
                    elif stat.S_ISREG(info.st_mode) and (not match or entry.name.lower().startswith(match)):
                        total += info.st_size
                        files += 1
        except OSError:
            continue
    return total, files


def _delivery_size():
    """Use the same counters as Get-DeliveryOptimizationPerfSnap, including relocated caches."""
    try:
        from sysinfo import read_wmi
        status, = read_wmi('MSFT_DOCurrentStatus', 'CacheSizeBytes,Swarms',
                           r'root\Microsoft\Windows\DeliveryOptimization')
        size, count = status['CacheSizeBytes'], status['Swarms']
    except Exception as exc:
        raise OSError("Cannot read Delivery Optimization status.") from exc
    if type(size) is not int or type(count) is not int or size < 0 or count < 0:
        raise OSError("Invalid Delivery Optimization status.")
    # Empty sparse files and hash metadata can outlive the actual downloads.
    return (size, max(1, count)) if size else (0, 0)


def _clear_delivery_cache():
    """Ask Windows to release eligible files. Leave pinned content and state alone."""
    before, count = _delivery_size()
    if not count:
        return 0, 0, ''
    shell = os.path.join(WIN, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    command = (r'$ErrorActionPreference="Stop"; '
               r'Import-Module "$PSHOME\Modules\DeliveryOptimization\DeliveryOptimization.psd1"; '
               r'DeliveryOptimization\Delete-DeliveryOptimizationCache -Force -ErrorAction Stop')
    try:
        subprocess.run([shell, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', command],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=90)
    except (OSError, subprocess.SubprocessError):
        return 0, count, 'Windows couldn’t clear Delivery Optimization. Try again after updates finish.'
    try:
        # The service can finish reclaiming storage just after the command returns.
        after, remaining = _delivery_size()
        for delay in (0.15, 0.35, 0.75):
            if not after:
                break
            time.sleep(delay)
            after, remaining = _delivery_size()
    except OSError:
        return 0, count, 'Couldn’t verify Delivery Optimization. Rescan to check the space left.'
    note = ('Windows kept '+human(after)+' of Delivery Optimization data. It may still be in use.'
            if after else '')
    return max(0, before - after), remaining, note


class _BinInfo(ctypes.Structure):
    _fields_ = [('cbSize', ctypes.c_uint32), ('size', ctypes.c_int64),
                ('count', ctypes.c_int64)]


def _recycle_size():
    # The shell reports this user's bin. Walking $Recycle.Bin directly counts other accounts.
    info = _BinInfo(ctypes.sizeof(_BinInfo))
    query = ctypes.windll.shell32.SHQueryRecycleBinW
    query.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(_BinInfo)]
    query.restype = ctypes.c_long
    if query(None, ctypes.byref(info)) != 0 or info.size < 0 or info.count < 0:
        raise OSError("Windows couldn't read the Recycle Bin.")
    return info.size, info.count


def scan(progress=None):
    """Return [(name, path, kind, default_on, desc, bytes, files)]."""
    out = []
    items = _paths()
    for i, (name, path, kind, default, desc) in enumerate(items):
        if progress:
            progress(name, i / len(items))
        size = files = 0
        try:
            if kind == "recycle":
                size, files = _recycle_size()
            elif kind == "delivery":
                size, files = _delivery_size()
            elif kind == "thumbs":
                if os.path.isdir(path):
                    size, files = _dir_size(path, match="thumbcache")
            elif path and os.path.isdir(path):
                size, files = _dir_size(path)
        except (OSError, AttributeError):
            files = -1
        out.append((name, path, kind, default, desc, size, files))
    if progress:
        progress("Done", 1.0)
    return out


def last_estimate():
    """Display only. Cleanup choices always come from a full scan."""
    import startup_summary
    try:
        path = startup_summary.cache_path('cleanup')
        if path.stat().st_size <= 512:
            record = json.loads(path.read_text('utf-8'))
            n = record['bytes']
            if type(n) is int and 0 <= n < 2**60 and 0 <= time.time() - record['saved'] < 300:
                return human(n)
    except (OSError, TypeError, KeyError, ValueError, OverflowError, RecursionError):
        pass
    return None


def _save_estimate(total):
    import startup_summary
    startup_summary._save('cleanup', 'bytes', total)


def summary():
    """One scan result format for the desktop and the tray."""
    items = scan()
    estimate = sum(max(0, row[5]) for row in items)
    _save_estimate(estimate)
    letter = os.path.splitdrive(WIN)[0].rstrip(":") or "C"
    total, used, free = drive_usage(letter)
    return {
        "estimate": human(estimate),
        "items": [{"id": cid, "name": n, "default": d, "desc": ds,
                   "bytes": b, "files": max(0, f), "unavailable": f < 0, "human": human(b)}
                  for cid, (n, _, _, d, ds, b, f) in zip(CATEGORY_IDS, items)],
        "disk": {"drive": letter, "total": total, "used": used, "free": free,
                 "totalH": human(total), "usedH": human(used), "freeH": human(free)},
    }


def _remove_file(path, reviewed_at):
    """Check age, sharing, identity and size on the same handle used for deletion."""
    from file_handles import checked_open, info, kernel, StandardInfo
    with checked_open(path, 0x10080) as (handle, basic):  # DELETE | FILE_READ_ATTRIBUTES
        if reviewed_at is not None and basic.newer_than(reviewed_at):
            raise OSError("Changed since review.")
        file = info(handle, 1, StandardInfo)
        if file.links != 1 or file.pending:
            raise OSError("Shared or pending deletion.")
        # FileDispositionInfoEx: DELETE | IGNORE_READONLY_ATTRIBUTE, without chmod.
        flags = ctypes.c_uint32(0x11)
        if not kernel.SetFileInformationByHandle(handle, 21, ctypes.byref(flags), ctypes.sizeof(flags)):
            raise ctypes.WinError(ctypes.get_last_error())
        return file.size


def _changed_folder(path, reviewed_at):
    from file_handles import checked_open
    try:
        with checked_open(path, 0x80, share=7, directory=True) as (_, basic):
            return basic.newer_than(reviewed_at)
    except OSError:
        return True


def _purge_dir(path, match=None, *, reviewed_at=None):
    freed, skipped, _ = _purge_files(path, match, reviewed_at=reviewed_at)
    return freed, skipped


def _purge_files(path, match=None, *, reviewed_at=None):
    freed = skipped = removed = 0
    if _unsafe_path(path) or _is_self(path):
        return 0, 1, 0

    # A large Temp tree can have thousands of empty folders. Read each
    # directory once, and verify its ancestors only if we will use its entries.
    root = os.path.abspath(path)
    pending = [root]
    while pending:
        directory = pending.pop()
        try:
            if directory != root:
                attrs = os.lstat(directory).st_file_attributes
                if attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT or not attrs & stat.FILE_ATTRIBUTE_DIRECTORY:
                    skipped += 1
                    continue
            with os.scandir(directory) as entries:
                children = list(entries)
        except OSError:
            skipped += 1
            continue
        if not children:
            continue
        if directory != root and (_unsafe_path(directory) or
                (reviewed_at is not None and _changed_folder(directory, reviewed_at))):
            skipped += 1
            continue
        for entry in children:
            try:
                attrs = entry.stat(follow_symlinks=False).st_file_attributes
                if attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT or _is_self(entry.path):
                    skipped += 1
                elif attrs & stat.FILE_ATTRIBUTE_DIRECTORY:
                    pending.append(entry.path)
                elif not match or entry.name.lower().startswith(match):
                    freed += _remove_file(entry.path, reviewed_at)
                    removed += 1
            except OSError:
                skipped += 1
    return freed, skipped, removed


def clear_temp():
    """One pass over this user's Temp folder. Explorer never supplies a target."""
    started = time.time_ns()
    path = _temp_root()
    if not path or _unsafe_path(path) or not os.path.isdir(path):
        raise ValueError("Couldn’t verify your temporary folder.")
    # Refuse a misdirected TEMP variable before an unattended delete.
    name = os.path.basename(path)
    if name.isdecimal():  # Separate per-session Temp folders.
        name = os.path.basename(os.path.dirname(path))
    if name.lower() not in ("temp", "tmp"):
        raise ValueError("Use Disk cleanup to review this custom Temp location.")
    freed, skipped, removed = _purge_files(path, reviewed_at=started)
    if removed:
        _save_estimate(None)
    return dict(files=removed, freed=human(freed), skipped=skipped)


def _empty_recycle():
    # Both interfaces confirm before calling this. Suppress shell UI and sound.
    empty = ctypes.windll.shell32.SHEmptyRecycleBinW
    empty.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]
    empty.restype = ctypes.c_long
    if empty(None, None, 0x1 | 0x2 | 0x4) != 0:
        raise OSError("Windows couldn't empty the Recycle Bin.")


def clean(selected, progress=None, log=None, *, notes=None):
    """selected = list of (name, path, kind).

    Returns (bytes_freed, files_skipped, per_item). Skipped files are ones
    locked by a running process - expected, and never forced.
    """
    freed = 0
    skipped = 0
    per_item = []
    for i, (name, path, kind) in enumerate(selected):
        if progress:
            progress(name, i / max(1, len(selected)))
        before_freed, before_skipped = freed, skipped
        try:
            if kind == "recycle":
                before, count = _recycle_size()
                if count:
                    _empty_recycle()
                    after, remaining = _recycle_size()
                    freed += max(0, before - after)
                    skipped += remaining
            elif kind == "delivery":
                try:
                    released, kept, note = _clear_delivery_cache()
                except OSError:
                    released, kept, note = 0, 1, 'Windows couldn’t read the Delivery Optimization cache.'
                freed += released
                skipped += kept
                if note and notes is not None:
                    notes.append(note)
            elif path and os.path.isdir(path):
                f, sk = _purge_dir(path, match="thumbcache" if kind == "thumbs" else None)
                freed += f
                skipped += sk
            else:
                skipped += 1
        except OSError:
            skipped += 1
        item_freed = freed - before_freed
        item_skipped = skipped - before_skipped
        per_item.append((name, item_freed, item_skipped))
        if log:
            log(name, item_freed, item_skipped)
    if progress:
        progress("Done", 1.0)
    return freed, skipped, per_item


def clean_categories(selected, log, progress=None):
    """Use the same validated choices in the dashboard and the lightweight tray worker."""
    notes = []
    freed, skipped, items = clean(resolve_categories(selected), log=log, notes=notes, progress=progress)
    _save_estimate(None)
    result = {"ok": True, "freed": human(freed), "skipped": skipped}
    if skipped:
        result["kept"] = [key for key, (_, _, left) in zip(dict.fromkeys(selected), items) if left]
    if notes:
        result["notice"] = ' '.join(notes)
    return result


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} TB"


def drive_usage(letter="C"):
    try:
        total, used, free = shutil.disk_usage(letter + ":\\")
        return total, used, free
    except Exception:
        return 0, 0, 0
