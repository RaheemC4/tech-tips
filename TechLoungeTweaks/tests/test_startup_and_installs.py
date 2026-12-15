"""Regression coverage for repeated hardware reads and concurrent installers."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from main import Api


class StartupAndInstallTests(unittest.TestCase):
    def test_preloaded_overview_is_consumed_only_once(self):
        api = Api()
        with patch.object(api, '_tweaks'), \
                patch("main.startup_summary.load", side_effect=[{'CPU': 'Saved'}, {'CPU': 'New'}]) as read, \
                patch("main.startup_summary.load_tweaks", return_value=[]):
            api._warm_tweaks()
            self.assertEqual(api.init()['specs']['CPU'], 'Saved')
            read.assert_called_once()
            self.assertEqual(api.init()['specs']['CPU'], 'New')

    def test_overview_is_visible_before_background_scans_begin(self):
        api = Api()
        api._window = Mock()
        shown = threading.Event()
        api._window.show.side_effect = shown.set
        scans = []
        ran = threading.Event()

        def scan():
            scans.append(shown.is_set())
            ran.set()

        api._background_start = scan
        api._updates = Mock()
        with patch("main.startup_summary.load", return_value={"CPU": "Cached"}), \
             patch("main.startup_summary.load_tweaks", return_value=[]):
            self.assertEqual(api.init()["specs"], {"CPU": "Cached"})
        api._updates.start_automatic.assert_not_called()
        self.assertFalse(ran.is_set())
        api.reveal()
        self.assertTrue(ran.wait(3))
        api.reveal()
        api._updates.start_automatic.assert_called_once()
        self.assertEqual(scans, [True])

    def test_simultaneous_clicks_share_one_background_job(self):
        api = Api.__new__(Api)
        api._jobs, api._jobslock, api._dl_cancel = {}, threading.Lock(), set()
        api._emit = Mock()
        api._driver_offers = {0: ('test', 'NVIDIA')}
        reserve = api._job_new
        def together(*args, **kwargs):
            barrier.wait(3)
            return reserve(*args, **kwargs)
        api._job_new = together
        with patch('main.threading'), patch('main.log'), ThreadPoolExecutor(max_workers=2) as pool:
            for fn, args in [(api.app_install, ('steam',)), (api.download_driver, ('test','NVIDIA')),
                             (api.resource_task, ('sfc',))]:
                with self.subTest(operation=fn.__name__):
                    barrier = threading.Barrier(2)
                    requests = [pool.submit(fn, *args) for _ in range(2)]
                    results = [req.result(5) for req in requests]
                    self.assertEqual(sum(r['started'] for r in results), 1)
                    self.assertEqual(next(r['job']['state'] for r in results if not r['started']), 'running')
        self.assertEqual(api._emit.call_count, 3)

    def test_pending_reads_are_shared_and_refresh_discards_old_results(self):
        api = Api.__new__(Api)
        api._cache = {}
        api._cachelock = threading.Lock()
        entered, release = threading.Event(), threading.Event()
        def slow():
            entered.set()
            self.assertTrue(release.wait(3))
            return 'previous'
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(api._cached, 'disk', slow)
            self.assertTrue(entered.wait(3))
            pending = api._cache['disk']
            waiting = threading.Event()
            result = pending.result
            def join():
                waiting.set()
                return result(timeout=3)
            with patch.object(pending, 'result', side_effect=join):
                second = pool.submit(api._cached, 'disk', lambda: 'duplicate')
                self.assertTrue(waiting.wait(3))
                with patch('main.threading.Thread'):
                    api.refresh_all()
                self.assertEqual(api._cached('disk', lambda: 'fresh'), 'fresh')
                release.set()
                self.assertEqual(first.result(timeout=3), 'previous')
                self.assertEqual(second.result(timeout=3), 'previous')
        self.assertEqual(api._cached('disk', lambda: 'duplicate'), 'fresh')

    def test_failed_read_can_be_retried(self):
        api = Api.__new__(Api)
        api._cache = {}
        api._cachelock = threading.Lock()
        with self.assertRaises(OSError):
            api._cached('disk', Mock(side_effect=OSError('busy')))
        self.assertEqual(api._cached('disk', lambda: 'ready'), 'ready')

    def test_summary_and_sections_share_hardware_reads_until_refresh(self):
        api = Api.__new__(Api)
        api._cache = {}
        api._cachelock = threading.Lock()
        rows = {
            "CPU": [[("Name", "Test CPU")]],
            "Graphics": [[("Name", "Test GPU")]],
            "Memory": [[("Total capacity", "32 GB"), ("Running at", "6000 MT/s")]],
            "Mainboard": [[("Manufacturer", "Test"), ("Product", "Board")]],
            "Windows": [[("Edition", "Windows 11 Pro"), ("Build", "26200")]],
            "Storage": [[("Model", "Test SSD")]],
        }
        readers = {key: Mock(return_value=value) for key, value in rows.items()}
        sections = [(key, "", fn) for key, fn in readers.items()]
        with patch("main.sysinfo.SECTIONS", sections), \
                patch("main.sysinfo.disk_inventory", return_value=[{"Model": "Test SSD"}]) as disks:
            first = api.specs()
            readers["Storage"].assert_not_called()
            # The overview and individual tabs share the same live readings.
            self.assertEqual(api.specs(), first)
            for name in rows:
                api.sysinfo_section(name)
            for reader in readers.values():
                reader.assert_called_once()
            disks.assert_called_once()
            readers["Storage"].assert_called_once_with([{"Model": "Test SSD"}])
            self.assertEqual(first, {"CPU": "Test CPU", "Graphics": "Test GPU",
                "Memory": "32 GB @ 6000 MT/s", "Motherboard": "Test Board",
                "Windows": "Windows 11 Pro (build 26200)", "Storage": "Test SSD"})
            with patch("main.threading.Thread"):
                api.refresh_all()
            self.assertEqual(api.specs(), first)
            api.sysinfo_section("Storage")
            self.assertEqual(disks.call_count, 2)
            for reader in readers.values():
                self.assertEqual(reader.call_count, 2)

    def test_opening_overview_does_not_query_unrelated_hardware_tabs(self):
        api = Api()
        api._nv_startup = Mock()
        api.scan = Mock(return_value=[])
        api.specs = Mock(return_value={'CPU':'CPU 1'})
        api.bios_info = Mock()
        api.sysinfo_section = Mock()
        with patch('main.startup_summary.save'):
            api._background_start()
        self.assertTrue(api._startup_updates_ready)
        api.specs.assert_called_once()
        api.bios_info.assert_not_called()
        api.sysinfo_section.assert_not_called()

    def test_hardware_arrives_while_tweak_scan_is_still_running(self):
        api = Api.__new__(Api)
        api._cache = {}
        api._cachelock = threading.Lock()
        api._nv_startup = Mock()
        hardware_arrived = threading.Event()
        api.specs = Mock(return_value={"CPU": "Live CPU"})
        events = []
        def emit(name, data):
            events.append((name, data))
            if name == "specs":
                hardware_arrived.set()
        api._emit = emit
        def scan():
            self.assertTrue(hardware_arrived.wait(3), "Hardware waited behind the scan")
            return []
        api.scan = scan
        with patch("main.startup_summary.save") as save:
            api._background_start()
        self.assertIn(("specs", {"CPU": "Live CPU"}), events)
        self.assertIn(("scanned", {"tweaks": [], "categories": []}), events)
        save.assert_called_once_with({"CPU": "Live CPU"})

    def test_simultaneous_installs_only_remove_their_own_downloads(self):
        api = Api.__new__(Api)
        api._dl_cancel = set()
        api._job_update = Mock()
        api._job_finish = Mock()
        entered, release = threading.Event(), threading.Event()
        paths = {}

        def install(app_id, dest, **kwargs):
            paths[app_id] = Path(dest)
            (Path(dest) / "installer.exe").write_bytes(app_id.encode())
            if app_id == "first":
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("Test synchronisation timed out")
                if not (Path(dest) / "installer.exe").exists():
                    return False, "Active download was deleted"
            return True, "Installed."

        with tempfile.TemporaryDirectory() as tmp, \
                patch.dict(os.environ, LOCALAPPDATA=tmp), \
                patch("main.apps.install", side_effect=install):
            base = Path(tmp) / "TechLoungeTweaks/installers"
            base.mkdir(parents=True)
            unrelated = base / "unrelated.txt"
            unrelated.write_text("keep")
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(api._run_app_install, "first", "app:first")
                try:
                    self.assertTrue(entered.wait(5))
                    pool.submit(api._run_app_install, "second", "app:second").result(5)
                    self.assertNotEqual(paths["first"], paths["second"])
                    self.assertTrue((paths["first"] / "installer.exe").exists())
                    self.assertFalse(paths["second"].exists())
                finally:
                    release.set()
                first.result(5)
            self.assertFalse(paths["first"].exists())
            self.assertEqual(unrelated.read_text(), "keep")
            self.assertEqual(api._job_finish.call_count, 2)
            self.assertTrue(all(call.args[1] == "done"
                                for call in api._job_finish.call_args_list))

    def test_failed_install_cleans_only_its_temporary_directory(self):
        api = Api.__new__(Api)
        api._dl_cancel = set()
        api._job_finish = Mock()
        with tempfile.TemporaryDirectory() as tmp, \
                patch.dict(os.environ, LOCALAPPDATA=tmp), \
                patch("main.apps.install", side_effect=RuntimeError("fixture failure")):
            api._run_app_install("shiftd", "app:shiftd")
            self.assertEqual(list((Path(tmp) / "TechLoungeTweaks/installers").iterdir()), [])
            self.assertEqual(api._job_finish.call_args.args[1], "error")
            self.assertIn("fixture failure", api._job_finish.call_args.kwargs["result"]["message"])
