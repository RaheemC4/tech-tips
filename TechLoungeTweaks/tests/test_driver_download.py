import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import drivers

URL = 'https://us.download.nvidia.com/Windows/test/driver.exe'


@unittest.skipUnless(os.name == 'nt', 'Windows Downloads and file sharing')
class DriverDownloadTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "User's redirected downloads"
        self.folder.mkdir()
        self.response = io.BytesIO(b'test')
        self.response.geturl = lambda: URL
        self.response.headers = {'Content-Length': '4'}
        self.enterContext(patch.object(drivers, 'downloads_folder', return_value=self.folder))
        self.enterContext(patch('drivers.urllib.request.urlopen', return_value=self.response))
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=temp.name))
        self.stage_root = Path(temp.name) / 'TechLoungeTweaks' / 'DriverSetup'
        self.launch = self.enterContext(patch('drivers.os.startfile'))
        self.setup = self.enterContext(patch('drivers._launch_nvidia'))

    def test_redirected_folder_keeps_old_copy_and_opens_verified_installer(self):
        previous = self.folder / 'driver.exe'
        previous.write_bytes(b'old')
        path = drivers.download(URL, 'NVIDIA')
        self.assertEqual(Path(path).parent, self.folder)
        self.assertEqual(Path(path).read_bytes(), b'test')
        self.assertEqual(previous.read_bytes(), b'old')
        def verify(locked):
            with self.assertRaises(PermissionError):
                Path(locked).write_bytes(b'changed')
            return 'NVIDIA Corporation'
        def unpack(source, dest, report):
            self.assertEqual(source, path)
            verify(source)
            (dest / 'setup.exe').write_bytes(b'fixture')
        stages = []
        with patch.object(drivers, '_publisher', side_effect=verify) as publisher, \
                patch.object(drivers, '_unpack_nvidia', side_effect=unpack):
            drivers.open_installer(path, 'NVIDIA', status=stages.append)
        self.assertEqual(self.setup.call_count, 1)
        stage = self.setup.call_args.args[0]
        self.assertEqual(stage.parent, self.stage_root)
        self.assertEqual([c.args[0] for c in publisher.call_args_list], [path, str(stage / 'setup.exe')])
        self.assertEqual(stages, ['Verifying driver publisher…', 'Unpacking NVIDIA driver…',
                                  'Checking NVIDIA setup…', 'Opening NVIDIA installer…'])
        self.launch.assert_not_called()

    def test_wrong_inner_publisher_cleans_up_without_running_either_executable(self):
        path = drivers.download(URL, 'NVIDIA')
        def unpack(source, dest, report):
            (dest / 'setup.exe').write_bytes(b'wrong publisher')
        with patch.object(drivers, '_publisher', side_effect=['NVIDIA Corporation', 'Wrong']), \
                patch.object(drivers, '_unpack_nvidia', side_effect=unpack):
            with self.assertRaisesRegex(ValueError, 'publisher'):
                drivers.open_installer(path, 'NVIDIA')
        self.setup.assert_not_called()
        self.launch.assert_not_called()
        self.assertEqual(list(self.stage_root.iterdir()), [])
        self.assertEqual(Path(path).read_bytes(), b'test')

    def test_cancel_during_extraction_stops_only_our_extractor_and_cleans_stage(self):
        path = drivers.download(URL, 'NVIDIA')
        with patch.object(drivers, '_publisher', return_value='NVIDIA Corporation'), \
                patch('drivers.subprocess.Popen') as popen, \
                patch('drivers.time.monotonic', side_effect=[0, 1]):
            process = popen.return_value.__enter__.return_value
            process.poll.return_value = None
            with self.assertRaises(drivers.Cancelled):
                drivers.open_installer(path, 'NVIDIA', should_cancel=iter([False, False, True]).__next__)
            process.kill.assert_called_once()
            process.wait.assert_called_once()
        self.assertEqual(list(self.stage_root.iterdir()), [])
        self.setup.assert_not_called()
        self.launch.assert_not_called()

    def test_failed_unpack_keeps_download_and_never_runs_the_wrapper(self):
        path = drivers.download(URL, 'NVIDIA')
        with patch.object(drivers, '_publisher', return_value='NVIDIA Corporation'):
            with self.assertRaisesRegex(ValueError, 'unpack'):
                drivers.open_installer(path, 'NVIDIA')
        self.assertEqual(list(self.stage_root.iterdir()), [])
        self.assertTrue(Path(path).exists())
        self.setup.assert_not_called()
        self.launch.assert_not_called()

    def test_other_vendor_keeps_direct_interactive_launch(self):
        path = self.folder / 'driver.exe'
        path.write_bytes(b'fixture')
        with patch.object(drivers, '_publisher', return_value='Advanced Micro Devices, Inc.'):
            drivers.open_installer(str(path), 'AMD')
        self.launch.assert_called_once_with(str(path), 'open', cwd=os.environ['SystemRoot'])
        self.setup.assert_not_called()

    def test_builtin_publisher_verification_reads_system_signature(self):
        # Resolve the built-in verifier even under a PowerShell 7 module path.
        path = Path(os.environ['SystemRoot']) / 'explorer.exe'
        self.assertIn('Microsoft', drivers._publisher(str(path)))
        self.launch.assert_not_called()

    def test_cancel_or_wrong_publisher_never_launches(self):
        path = drivers.download(URL, 'NVIDIA')
        with patch.object(drivers, '_publisher', return_value='Unknown'):
            with self.assertRaises(ValueError):
                drivers.open_installer(path, 'NVIDIA')
        with patch.object(drivers, '_publisher', return_value='NVIDIA Corporation'):
            with self.assertRaises(drivers.Cancelled):
                drivers.open_installer(path, 'NVIDIA', lambda: True)
        self.launch.assert_not_called()

    def test_partial_discarded(self):
        self.response.headers['Content-Length'] = '6'
        with self.assertRaises(ValueError):
            drivers.download(URL, 'NVIDIA')
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_cancelled_download_discarded(self):
        with self.assertRaises(drivers.Cancelled):
            drivers.download(URL, 'NVIDIA', should_cancel=lambda: True)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_wrong_host_or_extension_rejected(self):
        self.response.geturl = lambda: 'https://other.example/driver.exe'
        for url in [URL, URL + '.cmd', URL.replace('driver.exe', 'file.exe:bad.exe')]:
            with self.assertRaises(ValueError):
                drivers.download(url, 'NVIDIA')
        self.assertEqual(list(self.folder.iterdir()), [])
