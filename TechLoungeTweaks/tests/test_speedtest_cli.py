import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import nettest
import speedtest_cli as cli


SERVER = {"name": "BeFibre", "location": "Belper", "id": 65375, "ip": "private"}
RESULT = {"type": "result", "server": SERVER, "ping": {"latency": 5, "jitter": 1.2},
          "download": {"bandwidth": 111093750, "latency": {"iqm": 15}},
          "upload": {"bandwidth": 105000000, "latency": {"iqm": 59}},
          "interface": {"externalIp": "private"}, "result": {"url": "private"}}


class OptionalServers(unittest.TestCase):
    def test_directory_uses_only_listing_mode_and_returns_public_labels(self):
        import companion_worker
        with patch.object(cli, "_client", return_value=b"fixture"), patch.object(cli.subprocess, "Popen") as launch:
            process = launch.return_value.__enter__.return_value
            process.stdout = [json.dumps({"type": "serverList", "servers": [
                SERVER, SERVER, dict(SERVER, id=False), dict(SERVER, id="--host=invalid"),
                {"id": 4, "name": "Other", "location": " Newcastle\n"}]}).encode()]
            process.wait.return_value = 0
            result = companion_worker.execute("speed-servers", None, lambda _: None)
            self.assertEqual(result, {"servers": [{"id":65375, "label":"BeFibre · Belper"},
                                                   {"id":4, "label":"Other · Newcastle"}]})
            self.assertCountEqual(launch.call_args.args[0][1:], ["--servers", "--format=json"])
        with self.assertRaises(ValueError):
            companion_worker.execute("speed-servers", {"url":"unexpected"}, lambda _: None)

    def test_manual_run_targets_only_the_chosen_id_and_never_silently_switches(self):
        with patch.object(cli, "_client", return_value=b"fixture"), patch.object(cli.subprocess, "Popen") as launch, \
             patch.object(nettest, "tcp_ping", side_effect=AssertionError("built-in fallback")):
            process = launch.return_value.__enter__.return_value
            process.stdout = [json.dumps(RESULT).encode()]
            process.wait.return_value = 0
            result = nettest.run_test(use_ookla=True, server_id=65375)
            self.assertIn("--server-id=65375", launch.call_args.args[0])
            self.assertEqual(result["download_server"], "BeFibre · Belper")
            self.assertEqual(result["download_mbps"], 888.75)
            process.stdout = [json.dumps(dict(RESULT,server=dict(SERVER,id=1))).encode()]
            self.assertIn("error", nettest.run_test(use_ookla=True, server_id=65375))
            process.stdout = []
            process.wait.return_value = 1
            self.assertIn("65375", nettest.run_test(use_ookla=True, server_id=65375)["error"])

    def test_selection_round_trip_and_invalid_id_rejection(self):
        registry = MagicMock()
        selected = {"id":65375, "label":"BeFibre · Belper"}
        with patch.dict(sys.modules, {"winreg":registry}):
            registry.QueryValueEx.side_effect = [FileNotFoundError(), (json.dumps(selected),1), ("{}",1)]
            self.assertEqual(cli.server_choice(), {})
            cli.server_choice(selected)
            self.assertEqual(json.loads(registry.SetValueEx.call_args.args[-1]),selected)
            self.assertEqual(cli.server_choice(), selected)
            cli.server_choice({})
            self.assertEqual(cli.server_choice(), {})
            for bad in (True,0,-1,1.5,2**31,"65375 --host=local",None):
                with self.assertRaises(ValueError):
                    cli.server_choice({"id":bad})
            self.assertEqual(registry.SetValueEx.call_count,2)

    def test_personal_choice_is_versioned_and_shared_with_tray(self):
        registry = MagicMock()
        registry.QueryValueEx.side_effect = [FileNotFoundError(), ("ookla-old", 1),
                                             (cli.OPT_IN, 1), ("builtin", 1), ("builtin", 1)]
        with patch.dict(sys.modules, {"winreg": registry}):
            self.assertEqual(cli.preference(), "first")
            self.assertEqual(cli.preference(), "first")
            registry.SetValueEx.assert_not_called()
            self.assertEqual(cli.preference(True), "ookla")
            self.assertEqual(registry.SetValueEx.call_args.args[-1], cli.OPT_IN)
            self.assertEqual(cli.preference(False), "builtin")
            self.assertEqual(cli.preference(), "builtin")
        tray = (Path(cli.__file__).parent / "companion/TrayTools.cs").read_text(encoding="utf-8")
        self.assertIn('OoklaChoice="' + cli.OPT_IN + '"', tray)
        self.assertIn('Program.Save("SpeedTestNetwork"', tray)

    def test_only_explicit_use_contacts_ookla_and_selection_failure_falls_back(self):
        for enabled in (False, True):
            with patch.object(cli, "_measure", side_effect=TimeoutError()) as start, \
                 patch.object(nettest.time, "perf_counter", side_effect=[0, 0, 5]), \
                 patch.object(nettest.time, "sleep"), patch.object(nettest, "tcp_ping", return_value=6), \
                 patch.object(nettest, "select_servers", return_value=([("", "A")], [("", "B")])), \
                 patch.object(nettest, "_run_phase", return_value=(100, [8])):
                result = nettest.run_test(use_ookla=enabled)
                self.assertEqual(start.called, enabled)
                self.assertEqual(result.get("fallback", False), enabled)
                self.assertEqual(result["download_server"], "A")
                self.assertEqual(result["upload_server"], "B")

    def test_automatic_choice_each_time_units_progress_latency_and_privacy(self):
        for name, city in (("BeFibre", "Belper"), ("Other provider", "Manchester")):
            server = dict(SERVER, name=name, location=city)
            events = [dict(type="testStart", server=server),
                      dict(type="ping", ping=dict(latency=5, progress=1)),
                      dict(type="download", download=dict(bandwidth=50000000, progress=.4)),
                      dict(type="upload", upload=dict(bandwidth=12500000, progress=.1)),
                      dict(RESULT, server=server)]
            live, progress = [], []
            with patch.object(cli, "_client", return_value=b"fixture"), \
                 patch.object(cli.subprocess, "Popen") as launch, \
                 patch.object(nettest, "tcp_ping", side_effect=AssertionError("second test")):
                process = launch.return_value.__enter__.return_value
                process.stdout = [json.dumps(event).encode() + b"\n" for event in events]
                process.wait.return_value = 0
                result = nettest.run_test(use_ookla=True, on_live=lambda _, r: live.append(r),
                                          progress=lambda *args: progress.append(args))
                args = launch.call_args.args[0]
                self.assertFalse(any(arg.startswith(("--server-id", "--host")) for arg in args))
                self.assertIn("--progress=yes", args)
                self.assertFalse(Path(args[0]).exists())
            self.assertEqual(live[1]["download_mbps"], 400)
            self.assertEqual(live[2]["upload_mbps"], 100)
            self.assertIn(("Testing download", .4), progress)
            self.assertEqual(result["download_server"], f"{name} · {city}")
            self.assertEqual(result["upload_server"], result["download_server"])
            self.assertEqual(result["download_mbps"], 888.75)
            self.assertEqual(result["upload_mbps"], 840)
            self.assertEqual(result["increase_ms"], 54)
            self.assertEqual(result["grade"], "B")
            self.assertNotIn("private", json.dumps([live, result]))

    def test_untrusted_download_is_never_executed(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"LOCALAPPDATA": folder}), \
             patch.object(cli.urllib.request, "urlopen", return_value=io.BytesIO(b"unknown")), \
             patch.object(cli.subprocess, "Popen") as launch:
            self.assertIsNone(cli.run(None, None))
            launch.assert_not_called()

    def test_no_second_test_or_invented_grade_after_a_partial_transfer(self):
        def interrupt(emit, server_id):
            emit({"type": "download", "download": RESULT["download"]})
            raise OSError("unavailable")
        with patch.object(cli, "_measure", side_effect=interrupt), \
             patch.object(nettest, "tcp_ping", side_effect=AssertionError("second test")):
            self.assertIn("error", nettest.run_test(use_ookla=True))
        with patch.object(cli, "_measure", side_effect=lambda emit, _: emit(dict(RESULT, upload={"bandwidth": 10}))):
            result = nettest.run_test(use_ookla=True)
            self.assertIsNone(result["increase_ms"])
            self.assertEqual(result["grade"], "-")
