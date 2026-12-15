"""Disposable cache and Temp trees. Never invoke cleanup against the real profile."""
from pathlib import Path
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
import uuid
import winreg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import cache_cleanup
import cleanup
from companion_worker import execute
from main import Api
import temp_menu


class AdvancedCleanupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="tl-cleanup-test-")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.local = self.base / "local"
        self.roaming = self.base / "roaming"
        self.temp = self.base / "Temp"
        self.temp.mkdir()
        self.enterContext(patch.object(cleanup, "TEMP", str(self.temp)))
        self.enterContext(patch.object(cleanup, "LOCAL", str(self.local)))
        self.enterContext(patch.dict(os.environ, APPDATA=str(self.roaming)))
        self.running = self.enterContext(patch.object(cache_cleanup, "_running", return_value=set()))
        self.chrome = self.local / "Google/Chrome/User Data/Default"
        self.api = Api.__new__(Api)
        self.api._cache_review = None
        self.api._cache_lock = threading.Lock()
        self.api._emit = Mock()

    def put(self, path, data=b"12345"):
        self.assertTrue(path.is_relative_to(self.base))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_reviewed_browser_caches_only(self):
        old = self.put(self.chrome / "Cache/Cache_Data/entry")
        second = self.put(self.chrome.parent / "Profile 2/Cache/Cache_Data/entry")
        protected = [self.put(self.chrome / path) for path in (
            "Network/Cookies", "History", "Login Data", "Bookmarks", "Local Storage/db",
            "Cache/outside", "Service Worker/data")]
        protected.append(self.put(self.local / "D3DSCache/shader"))
        report = self.api.scan_caches()["items"]
        self.assertEqual([(r["id"], r["bytes"], r["default"]) for r in report],
                         [("chrome", 10, False), ("directx", 5, False)])
        self.assertNotIn(str(self.base), str(report))
        time.sleep(.025)
        protected.append(self.put(self.chrome / "Cache/Cache_Data/new-file"))
        protected.append(self.put(self.chrome.parent / "Profile 3/Cache/Cache_Data/entry"))
        result = self.api.clean_caches(["chrome", "chrome"])
        self.assertEqual((result["freed"], result["skipped"]), ("10 B", 1))
        self.assertFalse(old.exists() or second.exists())
        self.assertTrue(all(p.read_bytes() == b"12345" for p in protected))
        self.assertFalse(self.api.clean_caches(["chrome"])["ok"])

    def test_app_reopened_or_running(self):
        one = self.put(self.local / "D3DSCache/example")
        two = self.put(self.roaming / "discord/Cache/Cache_Data/example")
        self.api.scan_caches()
        self.running.return_value = {"discord.exe"}
        self.assertIn("Close Discord", self.api.clean_caches(["directx", "discord"])["message"])
        self.assertTrue(one.exists() and two.exists())
        row = self.api.scan_caches()["items"][0]
        self.assertIn("Close Discord", row["blocked"])
        self.running.return_value = set()
        self.assertFalse(self.api.clean_caches(["discord"])["ok"])
        self.assertTrue(two.exists())

    def test_regular_scan_and_advanced_selection_boundaries(self):
        data = self.put(self.local / "NVIDIA/DXCache/data")
        for bad in (None, [str(data)], [], ["user_temp"], ["recycle"], ["nvidia", 1], ["nvidia","invalid"]):
            self.api.scan_caches()
            self.assertFalse(self.api.clean_caches(bad)["ok"])
        self.assertTrue(data.exists())
        self.assertFalse(self.api.clean_run(["nvidia"])["ok"])
        with patch("cleanup.scan", return_value=[]), patch("cleanup.drive_usage", return_value=(0,0,0)):
            before = self.running.call_count
            execute("scan", None, Mock())
            self.assertEqual(self.running.call_count, before)

    def test_replaced_folder_and_junction(self):
        root = self.local / "D3DSCache"
        self.put(root / "example")
        self.api.scan_caches()
        root.rename(root.parent / "previous")
        separate = self.put(self.base / "other/safe.txt")
        import _winapi
        _winapi.CreateJunction(str(separate.parent), str(root))
        self.addCleanup(os.rmdir, root)
        self.assertFalse(self.api.clean_caches(["directx"])["ok"])
        self.assertEqual(self.api.scan_caches()["items"], [])
        self.assertEqual(separate.read_bytes(), b"12345")

    def test_one_click_clears_only_temp_and_counts_zero_byte_files(self):
        data = self.put(self.temp / "data.tmp")
        empty = self.put(self.temp / "tmp" / "empty", b"")
        outside = self.put(self.base / "other/save")
        locked = self.put(self.temp / "busy.tmp")
        with patch("cleanup.WIN", str(self.temp.parent)), self.assertRaises(ValueError):
            execute("clear-temp", None, Mock())
        with patch("cleanup.TEMP", str(outside.parent)), self.assertRaises(ValueError):
            execute("clear-temp", None, Mock())
        for action, extra in (("review-temp", None), ("delete-temp", None),
                              ("clear-temp", str(self.base)), ("clear-temp", ["recycle"])):
            with self.assertRaises(ValueError):
                execute(action, extra, Mock())
        self.assertTrue(data.exists() and empty.exists())
        with locked.open("rb"):
            result = execute("clear-temp", None, Mock())
        self.assertEqual(result, {"files":2,"freed":"5 B","skipped":1})
        self.assertFalse(data.exists() or empty.exists())
        self.assertTrue(locked.exists() and outside.exists())
        self.assertEqual(execute("clear-temp", None, Mock())["files"], 1)
        self.assertEqual(execute("clear-temp", None, Mock())["files"], 0)
        self.assertTrue(outside.exists())

    def test_moves_and_changes_after_review_are_kept(self):
        cache = self.local / "D3DSCache"
        for root in (self.temp, cache):
            with self.subTest(folder=root.name):
                approved = self.put(root / "approved")
                modified = self.put(root / "modified")
                outside = self.base / "incoming" / root.name
                moved = self.put(outside / "old")
                tree = self.put(outside / "nested" / "keep")
                time.sleep(.03)
                if root == cache:
                    self.api.scan_caches()
                else:
                    started = time.time_ns()
                time.sleep(.03)
                moved.rename(root / "moved")
                tree.parent.rename(root / "moved-folder")
                modified.write_bytes(b"new")
                if root == cache:
                    result = self.api.clean_caches(["directx"])
                else:
                    with patch("cleanup.time.time_ns", return_value=started):
                        result = execute("clear-temp", None, Mock())
                    self.assertEqual(result["files"], 1)
                self.assertEqual(result["freed"], "5 B")
                self.assertFalse(approved.exists())
                self.assertEqual((root / "moved").read_bytes(), b"12345")
                self.assertEqual((root / "moved-folder" / "keep").read_bytes(), b"12345")
                self.assertEqual(modified.read_bytes(), b"new")

    def test_shortcut_registration_only_in_disposable_key(self):
        fake = self.base / "Test installation"
        self.put(fake / "current.txt")
        self.put(fake / "TechLounge.exe")
        key = "Software\\TLTest-" + uuid.uuid4().hex
        with patch.object(temp_menu, "VERB", key), patch.object(temp_menu.ctypes, "windll"):
            try:
                self.assertFalse(temp_menu.configure(fake)["enabled"])
                for _ in range(2):
                    self.assertTrue(temp_menu.configure(fake, True)["enabled"])
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key + "\\command") as action:
                    self.assertEqual(winreg.QueryValueEx(action, "")[0], f'"{fake}\\TechLounge.exe" --clear-temp')
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as parent:
                    self.assertEqual(winreg.QueryValueEx(parent, "MUIVerb")[0], "Clear temporary files")
                with self.assertRaises(ValueError):
                    temp_menu.configure(fake, "false")
            finally:
                temp_menu.configure(fake, False)
            self.assertFalse(temp_menu.configure(fake, False)["enabled"])
            with self.assertRaises(FileNotFoundError):
                winreg.OpenKey(winreg.HKEY_CURRENT_USER, key)
