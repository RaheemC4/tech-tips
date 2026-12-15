"""On-demand, reversible folder compression. The UI never supplies a file path."""
from contextlib import closing
import ctypes
from dataclasses import dataclass
from heapq import nlargest
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import stat
import threading
import time

import cleanup
from file_handles import checked_open, info, StandardInfo
import win_compression as win

MEDIA = frozenset((".mp3 .aac .m4a .flac .ogg .opus .jpg .jpeg .png .webp .heic .avif .gif .jxl "
                   ".mp4 .mov .avi .mkv .webm .wmv .m4v .mpeg .bik .bk2 .zip .7z .rar .gz .xz .bz2 "
                   ".cab .iso .zst .pak .wim .esd .msix .appx").split())
SKIP = stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_REPARSE_POINT | (
    stat.FILE_ATTRIBUTE_OFFLINE | stat.FILE_ATTRIBUTE_ENCRYPTED | 0x40000 | 0x400000)  # Recall on open/access
SKIP_FILE = SKIP | stat.FILE_ATTRIBUTE_READONLY | stat.FILE_ATTRIBUTE_SPARSE_FILE | stat.FILE_ATTRIBUTE_COMPRESSED
RESERVE = 64 * 1024 * 1024


def _root(path):
    root = Path(os.path.abspath(path))
    if (not root.drive or root.drive.startswith("\\") or root == root.parent
            or not win.local_ntfs(root.anchor) or cleanup._unsafe_path(root) or not root.is_dir()):
        raise ValueError("Choose a folder saved on this PC. Whole drives, shortcuts and files stored only online can’t be used here.")
    if root != root.resolve(strict=True):
        raise ValueError("Choose the original folder instead of a shortcut.")
    protected = [Path(root.anchor) / name for name in (
        "Windows", "Program Files", "Program Files (x86)", "ProgramData", "Recovery",
        "System Volume Information", "$Recycle.Bin", "WindowsApps", "Boot", "EFI")]
    protected += [Path(p) for p in cleanup.SELF_DIRS]
    protected += [Path(os.environ[key]) for key in (
        "SystemRoot", "ProgramData", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA", "APPDATA",
        "OneDrive", "OneDriveConsumer", "OneDriveCommercial") if os.environ.get(key)]
    home = Path.home()
    protected += [home / "AppData", home / "Dropbox", home / "OneDrive", home / "Proton Drive"]
    if (root in (home, home.parent, Path(root.anchor) / "Users")
            or any(root.is_relative_to(p) or p.is_relative_to(root) for p in protected)
            or any(p.stat().st_file_attributes & SKIP for p in (root, *root.parents) if p != p.parent)):
        raise ValueError("Choose a different folder on this PC. Windows, apps’ private folders and cloud storage are protected.")
    meta = root.stat()
    return root, f"{meta.st_dev:x}-{meta.st_ino:x}"


@dataclass(frozen=True, slots=True)
class File:
    path: str
    key: bytes
    written: int
    changed: int
    size: int
    allocated: int
    algorithm: int | None


def _file_row(root, file):
    return dict(name=os.path.relpath(file.path, root), size=cleanup.human(file.size))


def _inspect(path, handle, basic):
    data = info(handle, 1, StandardInfo)
    if basic.attributes & SKIP_FILE or data.links != 1 or data.pending or data.size < 4096:
        raise OSError("Excluded file.")
    # FILE_ID_INFO includes the volume and the 128-bit file identifier.
    key = bytes(info(handle, 18, ctypes.c_ubyte * 24))
    return File(path, key, basic.written, basic.changed, data.size, data.allocated, win.backing(handle))


def _walk(root, stop):
    pending = [root]
    while pending:
        if stop.is_set():
            return
        folder = pending.pop()
        try:
            if cleanup._unsafe_path(folder):
                yield None
                continue
            with os.scandir(folder) as entries:
                for entry in entries:
                    if stop.is_set():
                        return
                    try:
                        meta = entry.stat(follow_symlinks=False)
                        if meta.st_file_attributes & SKIP:
                            yield None
                        elif stat.S_ISDIR(meta.st_mode):
                            pending.append(entry.path)
                        elif (not stat.S_ISREG(meta.st_mode) or meta.st_size < 4096
                              or meta.st_file_attributes & SKIP_FILE):
                            yield None
                        else:
                            with checked_open(entry.path, 0x80, share=7) as (handle, basic):
                                file = _inspect(entry.path, handle, basic)
                            yield file
                    except OSError:
                        yield None
        except OSError:
            if folder == root:
                raise
            yield None


def _open_db(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=2)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY, folder TEXT, path TEXT, action TEXT, started INTEGER,
            status TEXT, changed INTEGER DEFAULT 0, skipped INTEGER DEFAULT 0, saved INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY CHECK(id=1), drive TEXT, measured INTEGER, files INTEGER,
            normal INTEGER, used INTEGER, skipped INTEGER);
        CREATE TABLE IF NOT EXISTS managed (
            folder TEXT, file BLOB, written INTEGER, saved INTEGER, PRIMARY KEY(folder,file));
        """)
    return db


def _space(root, needed):
    if shutil.disk_usage(root).free < needed + RESERVE:
        raise ValueError("There isn’t enough free space. Free up some space and try again.")


class FolderCompression:
    def __init__(self, database=None):
        self.database = database or Path(os.environ["LOCALAPPDATA"]) / "TechLoungeTweaks/Compression/history.db"
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.plan = None
        self.system_review = None
        self.savings_lock = threading.Lock()
        self.changing_system = False
        self.selected = None  # Keep the picker choice for a rescan, never the spent approval.

    def history(self):
        if not self.database.is_file():
            return []
        with closing(_open_db(self.database)) as db:
            rows = db.execute("""
                SELECT r.folder, r.path, count(m.file), coalesce(sum(m.saved),0), r.status
                FROM runs r LEFT JOIN managed m ON m.folder=r.folder
                WHERE r.id IN (SELECT max(id) FROM runs GROUP BY folder)
                GROUP BY r.id HAVING count(m.file)>0 OR r.status='interrupted'
                ORDER BY r.id DESC""")
            return [dict(id=k, path=p, files=n, saved=cleanup.human(b), interrupted=status == "interrupted")
                    for k, p, n, b, status in rows]

    def review(self, root, exclude, progress, expected=None):
        self.plan = None
        if not isinstance(exclude, bool):
            raise ValueError("Choose whether to skip photos, videos and archives.")
        root, key = _root(root)
        if expected is not None and key != expected:
            raise ValueError("That folder has moved or been replaced. Choose it again.")
        self.selected = key, root
        managed = {}
        if self.database.is_file():
            with closing(_open_db(self.database)) as db:
                managed = dict(db.execute("SELECT file,written FROM managed WHERE folder=?", (key,)))
        plain, packed, own = [], [], []
        skipped = media = 0
        last = time.monotonic()
        for n, file in enumerate(_walk(root, self.stop), 1):
            if file is not None and file.algorithm is not None and managed.get(file.key) == file.written:
                # Always offer undo, even if the user has changed the media filter.
                own.append(file)
            elif file is None:
                skipped += 1
            elif exclude and os.path.splitext(file.path)[1].lower() in MEDIA:
                media += 1
                skipped += 1
            elif file.algorithm is None:
                plain.append(file)
            else:
                packed.append(file)
            if time.monotonic() - last >= .15:
                progress(dict(checked=n))
                last = time.monotonic()
        if self.stop.is_set():
            return {"cancelled": True}
        token = secrets.token_hex(16)
        # Prefer reversing Tech Lounge's changes. Never mix them with unrelated compressed files.
        restore = own or packed
        self.plan = (token, root, key, exclude, plain, restore, time.monotonic())
        space = sum(max(0, f.size - f.allocated) for f in restore)
        return dict(token=token, path=str(root), id=key, files=len(plain),
                    size=cleanup.human(sum(f.size for f in plain)), skipped=skipped, media=media,
                    examples=[_file_row(root, f) for f in nlargest(3, plain, key=lambda f: f.size)],
                    compressed=len(restore), owned=bool(own), saved=cleanup.human(space),
                    other=len(packed) if own else 0, exclude=exclude)

    def _reviewed(self, token):
        if not self.plan or self.plan[0] != token or time.monotonic() - self.plan[-1] > 900:
            raise ValueError("Review the folder again before making changes.")
        return self.plan

    def preview(self, token, options):
        """Page through the exact in-memory selection. No fresh paths or disk reads."""
        _, root, _, _, plain, packed, _ = self._reviewed(token)
        if not isinstance(options, dict):
            raise ValueError("Choose a file list.")
        offset, undo, search = options.get("offset", 0), options.get("undo", False), options.get("search", "")
        if (type(offset) is not int or offset < 0 or not isinstance(undo, bool)
                or not isinstance(search, str) or len(search) > 260):
            raise ValueError("Check the search or page number.")
        files = packed if undo else plain
        query = search.strip().replace("/", os.sep).casefold()
        if query:
            prefix = len(str(root)) + 1
            files = [f for f in files if query in f.path[prefix:].casefold()]
        return dict(ok=True, total=len(files), items=[_file_row(root, f) for f in files[offset:offset + 25]])

    def run(self, token, action, progress):
        _, root, key, exclude, plain, packed, _ = self._reviewed(token)
        undo = action == "uncompress"
        if not isinstance(action, str) or (not undo and action not in win.ALGORITHMS):
            raise ValueError("Choose a supported compression method.")
        files = packed if undo else plain
        if not files or _root(root)[1] != key:
            raise ValueError("This folder changed. Review it again.")
        largest = max(f.size for f in files)
        growth = sum(max(0, f.size - f.allocated) for f in files) if undo else 0
        _space(root, largest + growth)
        self.plan = None
        changed = skipped = no_gain = saved = 0
        state = "complete"
        last = 0
        with closing(_open_db(self.database)) as db:
            job = db.execute("INSERT INTO runs(folder,path,action,started,status) VALUES(?,?,?,?,?)",
                             (key, str(root), action, int(time.time()), "interrupted")).lastrowid
            db.commit()
            for i, file in enumerate(files):
                if self.stop.is_set():
                    state = "stopped"
                    break
                if time.monotonic() - last >= .15:
                    progress(dict(done=i, total=len(files), saved=cleanup.human(saved)))
                    last = time.monotonic()
                try:
                    _space(root, file.size)
                    # GENERIC_READ | FILE_WRITE_ATTRIBUTES, no sharing. Never open with GENERIC_WRITE.
                    with checked_open(file.path, 0x80000100) as (handle, basic):
                        if _inspect(file.path, handle, basic) != file:
                            skipped += 1
                            continue
                        after = win.change(handle, None if undo else action)
                except ValueError:
                    state = "space"
                    break
                except OSError:
                    skipped += 1
                    continue
                if after is None:
                    no_gain += 1
                    continue
                if undo:
                    db.execute("DELETE FROM managed WHERE folder=? AND file=?", (key, file.key))
                    saved += max(0, file.size - file.allocated)
                else:
                    delta = max(0, file.allocated - after)
                    db.execute("INSERT OR REPLACE INTO managed VALUES (?,?,?,?)",
                               (key, file.key, file.written, delta))
                    saved += delta
                changed += 1
                if changed % 64 == 0:
                    db.commit()
            db.execute("UPDATE runs SET status=?,changed=?,skipped=?,saved=? WHERE id=?",
                       (state, changed, skipped + no_gain, -saved if undo else saved, job))
            db.commit()
        return dict(status=state, files=changed, skipped=skipped, unchanged=no_gain, saved=cleanup.human(saved),
                    path=str(root), id=key, undo=undo, exclude=exclude)

    def _system(self, state):
        ticket = secrets.token_hex(16) if state in ("On", "Off") else None
        self.system_review = (ticket, state) if ticket else None
        return dict(system=state, drive=win.system_drive(), ticket=ticket)

    def _measurement(self, result=None, clear=False):
        """One display-only measurement per installation. Never used to authorise changes."""
        if not result and not self.database.exists():
            return
        try:
            with closing(_open_db(self.database)) as db, db:
                if clear:
                    db.execute("DELETE FROM measurements")
                    return
                drive = win.system_drive()
                if result:
                    db.execute("INSERT OR REPLACE INTO measurements VALUES (1,?,?,?,?,?,?)",
                               (drive, int(time.time()), result["files"], result["normal"],
                                result["used"], result["skipped"]))
                    return
                row = db.execute("SELECT measured,files,normal,used,skipped FROM measurements "
                                 "WHERE id=1 AND drive=?", (drive,)).fetchone()
                if not row or any(type(v) is not int or not 0 <= v < 2**53 for v in row):
                    return
                measured, files, normal, used, skipped = row
                # A Windows update or reboot may have changed the files.
                uptime = ctypes.windll.kernel32.GetTickCount64
                uptime.restype = ctypes.c_ulonglong
                if files and 0 < used <= normal and 0 <= time.time()-measured < min(86400, uptime()/1000):
                    return dict(ok=True, measured=measured, files=files, normal=normal, used=used, skipped=skipped)
        except (OSError, sqlite3.Error):
            pass  # Measurement still works if history is temporarily unavailable.

    def _measure(self, ticket, progress, closing, refresh):
        # This read-only operation must not hold the folder picker or cleanup controls.
        # A refresh, a change to Windows compression or closing the app cancels it.
        def cancelled():
            return self.system_review != (ticket, "On") or (closing and closing())

        if not isinstance(ticket, str) or cancelled() or not self.savings_lock.acquire(blocking=False):
            return {"ok": False}
        try:
            def report(files):
                if not cancelled():
                    progress(dict(savings=ticket, files=files))

            if not refresh:
                previous = self._measurement()
                if previous and not cancelled() and win.compact_status() == "On" and not cancelled():
                    return previous
            if cancelled():
                return {"ok": False}
            result = win.windows_savings(cancelled, report)
            if not result or win.compact_status() != "On" or cancelled():
                return {"ok": False}
            self._measurement(result)
            return dict(ok=True, **result)
        except OSError:
            return {"ok": False}
        finally:
            self.savings_lock.release()

    def _compact(self, ticket, enable):
        # Bind the action to the state the user saw. A stale or repeated click
        # must never run the opposite operation.
        before = "Off" if enable else "On"
        if type(enable) is not bool or not isinstance(ticket, str) or self.system_review != (ticket, before):
            raise ValueError("Check Windows compression again before changing it.")
        self.system_review = None
        self.changing_system = True
        try:
            current = win.compact_status()
            if current != before:
                return dict(ok=False, message="The Windows setting changed or couldn’t be checked. Check again.",
                            **self._system(current))
            try:
                self._measurement(clear=True)
                win.set_compact(enable)
            except OSError:
                return dict(ok=False, message="Windows couldn’t start this change. Check again.",
                            **self._system(win.compact_status()))
            after = win.compact_status()
            if after != ("On" if enable else "Off"):
                return dict(ok=False, message="Couldn’t confirm the change. Check free space and try again.",
                            **self._system(after))
            return dict(ok=True, **self._system(after))
        finally:
            self.changing_system = False

    def request(self, operation, value, option, pick, progress, closing=None):
        if operation == "savings":
            return self._measure(value, progress, closing, option == "refresh")
        if operation == "stop":
            self.stop.set()
            return {"ok": True}
        if not self.lock.acquire(blocking=False):
            return {"ok": False, "message": "Wait for the current compression task to finish."}
        try:
            self.stop.clear()
            if closing and closing():
                return {"ok": False, "message": "The app is closing."}
            if operation == "files":
                return self.preview(value, option)
            if operation == "status":
                state = win.compact_status()
                if state == "Off":
                    self._measurement(clear=True)
                return dict(ok=True, history=self.history(), **self._system(state))
            if operation == "compact":
                return self._compact(value, option)
            if operation == "browse":
                selected = pick()
                if not selected:
                    return {"ok": True, "cancelled": True}
                result = self.review(selected[0], option, progress)
            elif operation == "review":
                source = self.selected[1] if self.selected and self.selected[0] == value else next(
                    (r["path"] for r in self.history() if r["id"] == value), None)
                if not source:
                    raise ValueError("Choose the folder again.")
                result = self.review(source, option, progress, value)
            elif operation == "apply":
                result = self.run(value, option, progress)
            else:
                raise ValueError("Choose a folder operation.")
            return dict(ok=True, **result, history=self.history())
        except ValueError as error:
            return dict(ok=False, message=str(error))
        except (OSError, sqlite3.Error):
            return dict(ok=False, message="Couldn’t access the folder or its history. Close apps using it and try again.")
        finally:
            self.lock.release()
