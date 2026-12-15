"""Real WOF operations on newly created fixtures only. No Windows compression changes."""
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import folder_compression as folders
import win_compression as win
from file_handles import checked_open
from main import Api


class FolderTests(unittest.TestCase):
    def setUp(self):
        # Normal user Temp is protected by the app, so create a private test tree alongside this test.
        scratch = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent, prefix="tl-owned-")
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)
        if not win.local_ntfs(self.base.anchor):
            self.skipTest("Needs local NTFS.")
        self.root = self.base / "Game & music (1)"
        self.root.mkdir()
        self.db = self.base / "settings" / "history.db"
        self.job = folders.FolderCompression(self.db)
        self.progress = Mock()

    def put(self, name, data=b"0123456789abcdef" * 8192):
        path = self.root / name
        self.assertTrue(path.resolve().is_relative_to(self.base))
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
        return path

    def call(self, action, value=None, option=True):
        return self.job.request(action, value, option, lambda: [str(self.root)], self.progress)

    def apply(self, review, method):
        result = self.call("apply", review["token"],method)
        self.assertTrue(result["ok"],result)
        return result

    def test_methods_and_undo_across_restarts(self):
        sample = self.put("nested/Café 文章.dat")
        original = hashlib.sha256(sample.read_bytes()).digest()
        for method in ("LZX", "XPRESS4K", "XPRESS8K", "XPRESS16K"):
            with self.subTest(method=method):
                review = self.call("browse")
                self.assertEqual((review["files"], review["compressed"]), (1,0))
                result = self.apply(review, method)
                self.assertEqual((result["files"],result["skipped"]),(1,0))
                self.assertNotEqual(result["saved"],"0 B")
                self.assertEqual(hashlib.sha256(sample.read_bytes()).digest(), original)
                with checked_open(sample, 0x80) as (h, _):
                    self.assertEqual(win.backing(h),win.ALGORITHMS[method])
                self.job = folders.FolderCompression(self.db)
                review = self.call("review",self.job.history()[0]["id"])
                self.assertTrue(review["owned"])
                result = self.apply(review, "uncompress")
                self.assertEqual(result["files"],1)
                self.assertEqual(self.job.history(),[])
                self.assertEqual(self.call("review",result["id"])["files"],1)
                with checked_open(sample, 0x80) as (h, _):
                    self.assertIsNone(win.backing(h))
                self.assertEqual(hashlib.sha256(sample.read_bytes()).digest(), original)

    @patch.object(win, "compact_status", return_value="On")
    def test_windows_savings_counts_a_compressed_file_once(self, status):
        # A Windows binary may have several hard links. Create that layout in our copy.
        sample = self.put("Bin/Café 文章.dat")
        self.apply(self.call("browse"), "XPRESS8K")
        (self.root / "alias.dat").hardlink_to(sample)
        self.put("ordinary.dat")
        with checked_open(sample, 0x80) as (handle, _):
            allocated = win.info(handle, 1, win.StandardInfo).allocated
        self.assertLess(allocated, 131072)
        with patch.object(win, "_compact_exe", return_value=self.root / "Bin/compact.exe"):
            ticket = self.call("status")["ticket"]
            result = self.call("savings", ticket)
            self.assertEqual(result, {"ok": True, "normal": 131072, "used": allocated,
                                      "files": 1, "skipped": 0})
            self.assertEqual(sample.read_bytes(), b"0123456789abcdef" * 8192)
            self.assertTrue(self.call("savings", ticket)["ok"])

    @patch.object(win, "compact_status", return_value="On")
    @patch.object(win, "windows_savings", return_value=dict(files=3, normal=2400, used=900, skipped=2))
    def test_previous_measurement_is_for_display_only(self, measure, status):
        self.call("savings", self.call("status")["ticket"])
        self.job = folders.FolderCompression(self.db)
        cached = self.call("savings", self.call("status")["ticket"])
        self.assertEqual(cached["used"], 900)
        self.assertIn("measured", cached)
        self.assertEqual(measure.call_count, 1)
        self.call("savings", self.call("status")["ticket"], "refresh")
        self.assertEqual(measure.call_count, 2)
        with folders.closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("UPDATE measurements SET measured=1")
        self.call("savings", self.call("status")["ticket"])
        self.assertEqual(measure.call_count, 3)
        status.return_value = "Off"
        self.call("status")
        status.return_value = "On"
        self.call("savings", self.call("status")["ticket"])
        self.assertEqual(measure.call_count, 4)

    def test_simultaneous_readers_never_count_the_same_file_twice(self):
        waiting = threading.Barrier(2, timeout=5)
        def entries(folder, buffer):
            if folder in ('A', 'B'):
                return [('file', False, 44)]
            return [('A', True, 1), ('B', True, 2)]
        def read(*args):
            waiting.wait()
            return 8192, 4096
        with patch.object(win, "_candidates", side_effect=entries), \
                patch.object(win, "_compressed_size", side_effect=read):
            self.assertEqual(win.windows_savings(lambda:False, self.progress),
                             dict(files=1, normal=8192, used=4096, skipped=0))

    def test_windows_partial_measurement_cancel_and_no_readable_files(self):
        rows = [("locked", False, 1), ("file", False, 2), ("alias", False, 2), ("plain", False, 3)]
        with patch.object(win, "_candidates", return_value=rows), \
                patch.object(win, "_compressed_size", side_effect=[PermissionError(), (12288, 4096), None]):
            result = win.windows_savings(lambda: False, self.progress)
            self.assertEqual(result, dict(normal=12288, used=4096, files=1, skipped=1))
        with patch.object(win, "_candidates", return_value=[]), self.assertRaises(OSError):
            win.windows_savings(lambda: False, self.progress)
        with patch.object(win, "_candidates") as scan:
            self.assertIsNone(win.windows_savings(lambda: True, self.progress))
            scan.assert_not_called()

    @patch.object(win, "compact_status", return_value="On")
    @patch.object(win, "windows_savings")
    def test_windows_measurement_respects_current_setting_and_folder_access(self, measure, status):
        for state in ("Off", "Unknown"):
            status.return_value = state
            self.assertFalse(self.call("savings", self.call("status")["ticket"])["ok"])
        status.return_value = "On"
        stale = self.call("status")["ticket"]
        current = self.call("status")["ticket"]
        self.assertFalse(self.call("savings", stale)["ok"])
        self.assertFalse(self.call("savings", str(self.root))["ok"])
        measure.assert_not_called()

        def measuring(cancelled, report):
            self.assertFalse(cancelled())
            self.assertTrue(self.call("browse")["ok"])
            self.assertFalse(self.call("savings", current)["ok"])
            report(12)
            self.call("status")
            self.assertTrue(cancelled())
            report(13)
            return dict(files=12, normal=12000, used=4000, skipped=0)

        measure.side_effect = measuring
        self.assertFalse(self.call("savings", current)["ok"])
        self.assertIn(dict(files=12, savings=current), [call.args[0] for call in self.progress.call_args_list])
        self.assertNotIn(dict(files=13, savings=current), [call.args[0] for call in self.progress.call_args_list])
        measure.side_effect = PermissionError()
        self.assertFalse(self.call("savings", self.call("status")["ticket"])["ok"])
        self.assertFalse(self.job.savings_lock.locked())

    def test_preview_is_the_reviewed_set_including_subfolders(self):
        self.put("settings/window.ini", b"s" * 4096)
        self.put("data/Café & tea.bin", b"d" * 16384)
        self.put("skip.PNG")
        self.put("tiny", b"x")
        review = self.call("browse")
        self.assertEqual((review["files"], review["media"], review["skipped"]), (2, 1, 2))
        self.assertEqual(review["examples"], [
            {"name": r"data\Café & tea.bin", "size": "16 KB"},
            {"name": r"settings\window.ini", "size": "4 KB"}])
        self.put("data/later.bin")
        with patch.object(folders, "_walk", side_effect=AssertionError("Unexpected rescan")):
            page = self.call("files", review["token"], {"search": "DATA\\CAFÉ", "offset": 0, "undo": False})
            self.assertEqual(page["total"], 1)
            self.assertEqual(page["items"], [review["examples"][0]])
        self.assertFalse(self.db.exists())
        second = self.call("review", review["id"], False)
        self.assertEqual((second["files"], second["media"], second["skipped"]), (4, 0, 1))
        self.assertFalse(self.call("files", review["token"], {})["ok"])
        self.assertFalse(self.call("files", second["token"], {"offset": -1})["ok"])
        self.assertFalse(self.call("files", second["token"], {"undo": "false"})["ok"])
        self.assertFalse(self.call("files", second["token"], str(self.root))["ok"])
        with patch("folder_compression.time.monotonic", return_value=10**15):
            self.assertFalse(self.call("files", second["token"], {})["ok"])

    def test_preview_pages_and_undo_match_the_operation(self):
        names = {f"sample-{i}.txt" for i in range(28)}
        for name in names:
            self.put(name)
        review = self.call("browse")
        first = self.call("files", review["token"], {})
        self.assertEqual((first["total"], len(first["items"])), (28, 25))
        second = self.call("files", review["token"], {"offset": 25})
        self.assertEqual(len(second["items"]), 3)
        self.assertEqual({f["name"] for f in first["items"] + second["items"]}, names)
        self.assertEqual(self.apply(review, "XPRESS8K")["files"], 28)
        self.assertFalse(self.call("files", review["token"], {})["ok"])
        self.put("new.txt")
        again = self.call("browse")
        self.assertEqual(self.call("files", again["token"], {})["items"], [{"name": "new.txt", "size": "128 KB"}])
        self.assertEqual(self.call("files", again["token"], {"undo": True})["total"], 28)
        self.assertEqual(self.apply(again, "uncompress")["files"], 28)

    def test_links_replacements_archives_and_skipped_files(self):
        import _winapi
        unrelated = self.base / "outside"
        unrelated.mkdir()
        outside = unrelated / "keep.bin"
        outside.write_bytes(b"Z" * 65536)
        junction = self.root / "link"
        _winapi.CreateJunction(str(unrelated),str(junction))
        self.addCleanup(os.rmdir,junction)
        os.link(outside, self.root / "shared.dat")
        media = self.put("movie.MP4")
        archive = self.put("archive.7z")
        change = self.put("update.dat")
        replace = self.put("other.dat")
        keep = self.put("small",b"123")
        compress = self.put("normal")
        review = self.call("browse")
        self.assertEqual((review["files"],review["skipped"]),(3,5))
        change.write_bytes(b"new" * 5000)
        replace.rename(unrelated / "old")
        self.put("other.dat")
        added = self.put("late")
        result = self.apply(review, "XPRESS4K")
        self.assertEqual((result["files"],result["skipped"]),(1,2))
        for path in (outside,media,archive,change,replace,keep,added):
            with checked_open(path,0x80) as (h,_):
                self.assertIsNone(win.backing(h),path)
        with checked_open(compress,0x80) as (h,_):
            self.assertEqual(win.backing(h),0)
        with self.assertRaises(ValueError):
            folders._root(junction)

    def test_no_undo_of_unrelated_compression(self):
        other = self.put("untouched")
        with checked_open(other,0x80000100) as (h,_):
            win.change(h,"XPRESS4K")
        movie = self.put("video.bk2")
        self.apply(self.call("browse",option=False),"LZX")
        undo = self.call("browse")
        self.assertEqual((undo["compressed"],undo["other"],undo["owned"]),(1,1,True))
        self.apply(undo,"uncompress")
        with checked_open(other,0x80) as (h,_):
            self.assertEqual(win.backing(h),0)
        with checked_open(movie,0x80) as (h,_):
            self.assertIsNone(win.backing(h))

    def test_cancel_recovery_duplicate_low_space_and_expiry(self):
        for i in range(4):
            self.put(str(i))
        review = self.call("browse")
        self.assertFalse(self.call("apply",str(self.root),"LZX")["ok"])
        self.assertFalse(self.call("apply",review["token"],"delete")["ok"])
        with patch.object(shutil,"disk_usage",return_value=Mock(free=100)):
            self.assertIn("free space", self.call("apply",review["token"],"LZX")["message"])
        with patch("folder_compression.time.monotonic",return_value=10**15):
            self.assertFalse(self.call("apply", review["token"], "LZX")["ok"])
        original = win.change
        def finish_and_stop(*args):
            output = original(*args)
            self.assertFalse(self.call("apply", review["token"], "LZX")["ok"])
            self.call("stop")
            return output
        with patch.object(win,"change",side_effect=finish_and_stop):
            result=self.apply(review,"LZX")
        self.assertEqual((result["status"],result["files"]),("stopped",1))
        self.assertFalse(self.call("apply",review["token"],"LZX")["ok"])
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT status,changed FROM runs").fetchone(),("stopped",1))
        db.close()
        self.job=folders.FolderCompression(self.db)
        self.assertEqual(self.apply(self.call("review",result["id"]),"uncompress")["files"],1)

    def test_recheck_invalidates_previous_approval_and_handles_no_savings(self):
        sample = self.put("random.dat", os.urandom(256 * 1024))
        before = sample.read_bytes()
        old = self.call("browse")
        fresh = self.call("review", old["id"])
        self.assertFalse(self.call("apply", old["token"], "LZX")["ok"])
        result = self.apply(fresh, "LZX")
        self.assertEqual(sample.read_bytes(), before)
        self.assertEqual(result["files"] + result["unchanged"], 1)
        again = self.call("review", result["id"])
        self.assertTrue(again["ok"])
        if result["files"]:
            self.apply(again, "uncompress")

    def test_interrupted_run_remains_reviewable(self):
        self.put("asset.dat")
        review = self.call("browse")
        with patch.object(win, "change", side_effect=RuntimeError("simulated interruption")):
            with self.assertRaises(RuntimeError):
                self.apply(review, "LZX")
        self.job = folders.FolderCompression(self.db)
        row, = self.job.history()
        self.assertTrue(row["interrupted"])
        self.assertEqual(self.call("review", row["id"])["files"], 1)

    @patch.object(win, "set_compact")
    @patch.object(win, "compact_status")
    def test_windows_checks_live_state_and_consumes_each_choice_once(self, status, change):
        status.side_effect = ["Off", "Off", "On", "On", "Off"]
        check = self.call("status")
        change.assert_not_called()
        self.assertFalse(self.call("compact", check["ticket"], "On")["ok"])
        self.assertFalse(self.call("compact", check["ticket"], False)["ok"])

        def perform(enable):
            self.assertTrue(self.job.changing_system)
            self.assertFalse(self.call("status")["ok"])
            self.assertFalse(self.call("browse")["ok"])
            self.assertFalse(self.call("compact", check["ticket"], True)["ok"])

        change.side_effect = perform
        on = self.call("compact", check["ticket"], True)
        self.assertTrue(on["ok"])
        self.assertEqual(on["system"], "On")
        self.assertFalse(self.job.changing_system)
        self.assertFalse(self.call("compact", check["ticket"], True)["ok"])
        off = self.call("compact", on["ticket"], False)
        self.assertEqual(off["system"], "Off")
        self.assertEqual([c.args for c in change.call_args_list], [(True,), (False,)])
        self.assertFalse(self.db.exists())

    @patch.object(win, "set_compact")
    @patch.object(win, "compact_status")
    def test_windows_unknown_stale_failed_and_unconfirmed(self, status, change):
        status.return_value = "Unknown"
        self.assertIsNone(self.call("status")["ticket"])
        self.assertFalse(self.call("compact", None, True)["ok"])
        status.side_effect = ["Off", "On"]
        self.assertFalse(self.call("compact", self.call("status")["ticket"], True)["ok"])
        change.assert_not_called()
        status.side_effect = None
        status.return_value = "Off"
        change.side_effect = [OSError("test"), 0]
        for _ in range(2):
            ticket = self.call("status")["ticket"]
            self.assertFalse(self.call("compact", ticket, True)["ok"])
            self.assertFalse(self.job.changing_system)
            self.assertFalse(self.call("compact", ticket, True)["ok"])
        self.assertEqual(change.call_count, 2)

    @patch.object(win.subprocess, "run")
    def test_windows_only_uses_builtin_system_operations(self, run):
        exe = str(win._compact_exe())
        self.assertTrue(Path(exe).is_absolute())
        for state, output, code in [
                ("On", b"The system is in the Compact state.", 100),
                ("Off", b"The system is not in the Compact state.", 0),
                ("Unknown", b"Query failed.", 1)]:
            run.return_value = Mock(stdout=output, returncode=code)
            self.assertEqual(win.compact_status(), state)
            self.assertEqual(run.call_args.args[0], [exe, "/CompactOS:query"])
        run.reset_mock()
        with patch.object(win.c.windll.shell32, "IsUserAnAdmin", return_value=0):
            with self.assertRaises(ValueError):
                win.set_compact(True)
        with patch.object(win.c.windll.shell32, "IsUserAnAdmin", return_value=1):
            with self.assertRaises(ValueError):
                win.set_compact("C:\\")
            with patch.object(win, "local_ntfs", return_value=False), self.assertRaises(ValueError):
                win.set_compact(True)
            run.assert_not_called()
            with patch.object(win, "local_ntfs", return_value=True):
                for enable, command in [(True, "always"), (False, "never")]:
                    win.set_compact(enable)
                    self.assertEqual(run.call_args.args[0], [exe, "/CompactOS:" + command])
                    self.assertEqual(run.call_args.kwargs["creationflags"], win.subprocess.CREATE_NO_WINDOW)

    def test_bridge_folder_picker_and_cancel(self):
        api=Api.__new__(Api)
        api._activity_lock=threading.Lock()
        api._active_calls=0
        api._auto_restart_committed=False
        api._window=Mock()
        api._compression=self.job
        api._window.create_file_dialog.return_value=None
        self.assertTrue(api.folder_compression("browse",None,True)["cancelled"])
        self.put("real.bin")
        api._window.create_file_dialog.return_value=(str(self.root),)
        r=api.folder_compression("browse",str(self.base),True)
        self.assertEqual((r["files"],r["path"]),(1,str(self.root)))
        self.assertFalse(api.folder_compression("review",str(self.base),False)["ok"])
        self.assertFalse(self.db.exists())

    def test_protected_targets(self):
        for path in (Path.home(),Path(os.environ["SystemRoot"]),Path(self.base.anchor),Path(os.environ["APPDATA"])):
            with self.subTest(path=path),self.assertRaises(ValueError):
                folders._root(path)
