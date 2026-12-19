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
        def interrupt(emit):
            emit({"type": "download", "download": RESULT["download"]})
            raise OSError("unavailable")
        with patch.object(cli, "_measure", side_effect=interrupt), \
             patch.object(nettest, "tcp_ping", side_effect=AssertionError("second test")):
            self.assertIn("error", nettest.run_test(use_ookla=True))
        with patch.object(cli, "_measure", side_effect=lambda emit: emit(dict(RESULT, upload={"bandwidth": 10}))):
            result = nettest.run_test(use_ookla=True)
            self.assertIsNone(result["increase_ms"])
            self.assertEqual(result["grade"], "-")
