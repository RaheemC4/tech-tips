"""No system or driver changes. Simulate two boots in a disposable user profile."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance as care
import tweaks_engine as engine


class HistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "summary.json"
        self.enterContext(patch.object(care.startup_summary, "cache_path", return_value=self.path))
        self.boot = self.enterContext(patch.object(care, "boot_id", return_value=10))

    @staticmethod
    def scan(app, *values):
        app.scan([dict(key=str(i), applied=v) for i, v in enumerate(values)])
        return app.summary()

    def test_only_current_boot_has_restart_reasons(self):
        first = care.Maintenance()
        first.record("Switched", restart=True, reasons=['Game mode'])
        care.Maintenance().record("Drivers", restart=True, reasons=['Bluetooth', 'Game mode'])
        self.assertEqual(first.summary()['reasons'], ['Game mode', 'Bluetooth'])
        self.boot.return_value += 1
        checked = first.summary()
        self.assertFalse(checked['restart'])
        self.assertEqual(checked['reasons'], [])
        self.assertEqual(len(checked['events']), 2)

    def test_legacy_restart_note_requires_a_current_boot_request(self):
        old = dict(boot=10, restart=True, events=[dict(time=100, label="Driver updates · 1 of 6 installed. Restart your PC.")])
        care.startup_summary._save('maintenance', 'activity', old)
        with patch('psutil.boot_time', return_value=101):
            self.assertEqual(care.Maintenance().summary()['reasons'], [])
        with patch('psutil.boot_time', return_value=99):
            self.assertEqual(care.Maintenance().summary()['reasons'], ['Driver updates'])
            self.boot.return_value += 1
            self.assertFalse(care.Maintenance().summary()['restart'])

    def test_health_check_separates_missing_devices_and_never_scans_for_updates(self):
        from main import Api
        app = Api.__new__(Api)
        app._maintenance = care.Maintenance()
        devices = [dict(description=name, problem=code) for name, code in (
            ('Keyboard', 24), ('Display', 10), ('Network', 0), ('Disabled', 22), ('Disconnected', 45))]
        with patch('device_inventory.devices', return_value=devices):
            self.assertEqual(app.health_devices(), {'missing':['Keyboard'], 'problems':['Display']})
        self.assertEqual(app.maintenance_summary()['devices'], 1)

    def test_boot_comparison_ignores_failed_checks_and_records_verified_changes(self):
        app = care.Maintenance()
        self.scan(app, False, True, True, False, None)
        app.record("Tweak", {"0": True}, restart=True)
        self.assertTrue(care.Maintenance().summary()["restart"])
        self.boot.return_value += 1
        app = care.Maintenance()
        self.assertFalse(app.summary()["checked"])
        result = self.scan(app, True, False, None, True, False)
        self.assertFalse(result["restart"])
        self.assertEqual(result["compared"], 3)
        self.assertEqual(result["changed"], ["1", "3"])
        self.assertEqual(result["previous"], {"1": True, "3": False})
        self.assertEqual(result["unknown"], ["2"])
        app.record("Reviewed", {"1": False})
        next_check = self.scan(care.Maintenance(), True, False, True, True, False)
        self.assertEqual(next_check["changed"], ["3"])
        self.assertEqual([e["label"] for e in next_check["events"]], ["Reviewed", "Tweak"])

    def test_failed_check_before_and_after_boot_preserves_last_good_reading(self):
        app = care.Maintenance()
        self.scan(app, True, False)
        self.scan(app, None, None)
        self.boot.return_value += 1
        second = care.Maintenance()
        self.assertEqual(self.scan(second, None, False)["compared"], 1)
        self.assertEqual(self.scan(second, False, False)["changed"], ["0"])

    def test_other_open_dashboard_does_not_lose_recent_work_or_restart_notice(self):
        first, second = care.Maintenance(), care.Maintenance()
        self.scan(first, False, False)
        self.scan(second, False, False)
        first.record("First", {"0": True}, restart=True)
        second.record("Second", {"1": True})
        status = first.summary()
        self.assertEqual([item['label'] for item in status["events"]], ["Second", "First"])
        self.assertTrue(second.summary()['restart'])
        self.boot.return_value += 1
        self.assertEqual(self.scan(care.Maintenance(), True, True)['changed'], [])

    def test_denied_system_checks_dont_turn_saved_switches_off(self):
        switches = [t for t in engine.build_tweaks() if t.key in ("dynamic_tick", "mem_compression", "page_combining")]
        self.assertEqual(len(switches), 3)
        app = care.Maintenance()
        app.scan([dict(key=t.key, applied=True) for t in switches])
        self.boot.return_value += 1
        with patch.object(engine, "run", return_value=(1, "Access denied")), \
                patch.object(engine, "ps", return_value=(0, "Get-MMAgent : Access is denied.")):
            for t in switches:
                t.check()
                self.assertTrue(t.error)
        app.scan([dict(key=t.key, applied=None) for t in switches])
        self.assertEqual(app.summary()["compared"], 0)
        self.assertEqual(app.summary()["recorded"], 3)
        with patch.object(engine, "run", return_value=(0, "disabledynamictick  Yes")), \
                patch.object(engine, "ps", return_value=(0, "False\r\n")):
            app.scan([dict(key=t.key, applied=t.check()) for t in switches])
        self.assertEqual(app.summary()["unchanged"], 3)

    def test_concurrent_writes_keep_both_windows_history(self):
        def write(n):
            care.Maintenance().record(str(n), restart=n == 1)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(write, range(12)))
        summary = care.Maintenance().summary()
        self.assertCountEqual([e["label"] for e in summary["events"]], map(str, range(12)))
        self.assertTrue(summary["restart"])

    def test_shutdown_persists_only_until_next_boot(self):
        care.Maintenance().record("Graphics driver", shutdown=True)
        self.assertTrue(care.Maintenance().summary()["shutdown"])
        self.boot.return_value += 1
        self.assertFalse(care.Maintenance().summary()["shutdown"])
        self.boot.return_value = None
        care.Maintenance().record("Test", restart=True)
        self.assertFalse(care.Maintenance().summary()["restart"])

    def test_corrupt_data_and_unknown_boot_never_claim_restart(self):
        self.path.write_text("{")
        self.scan(care.Maintenance(), True, False)
        self.boot.return_value = None
        data = self.scan(care.Maintenance(), False, True)
        self.assertFalse(data["bootKnown"])
        self.assertEqual(data["compared"], 0)
        self.assertFalse(data["changed"])
