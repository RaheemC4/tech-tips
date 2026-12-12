"""Run the real tool updater on tiny releases. Never launch a window or go online."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import companion_worker
import openmouse_package as mouse
import updates


class Response(io.BytesIO):
    headers = {}


def sha(data):
    return hashlib.sha256(data).hexdigest()


class OpenMouseUpdates(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.bundle = self.base / 'tools/openmouse' / mouse.EXE
        self.bundle.parent.mkdir(parents=True)
        self.bundle.write_bytes(b'old')
        self.manifest = self.base / 'bundled.json'
        self.manifest.write_text(json.dumps({'openmouse': dict(
            version='1.7.0', exe=mouse.EXE, sha256=sha(b'old'), license_sha256=sha(b'licence'))}))
        self.enterContext(patch.dict(updates.TOOLS, {'openmouse': updates.TOOLS['openmouse']}, clear=True))
        self.manager = self.new_manager()
        self.inventory = self.manager.root / 'installed.json'
        self.exe = b'MZ' + bytes(58) + (64).to_bytes(4, 'little') + b'PE\0\0\x64\x86' + bytes(100)
        self.setup = b"couldn't decompress \xc0\x02: \xc0\x00" + zlib.compress(self.exe, wbits=-15) + mouse.EXE.encode()
        self.url = f'https://github.com/{mouse.REPO}/releases/download/v1.8.0/{mouse.SETUP}'
        self.asset = dict(name=mouse.SETUP, browser_download_url=self.url, digest='sha256:' + sha(self.setup))
        self.release = self.enterContext(patch('updates.get_json', return_value={
            'tag_name': 'v1.8.0', 'assets': [self.asset]}))
        self.response = self.enterContext(patch('updates.response', side_effect=lambda url:
            Response(self.setup if url == self.url else b'licence')))
        self.identity = self.enterContext(patch.object(mouse, 'check_identity'))
        self.run = self.enterContext(patch('subprocess.Popen', side_effect=AssertionError('unexpected launch')))

    def new_manager(self):
        return updates.UpdateManager(root=self.base/'updates', bundle_root=self.base/'tools',
                                     bundle_manifest=self.manifest)

    def worker(self, manager):
        with patch('updates.UpdateManager', return_value=manager):
            return companion_worker.execute('update-tools', None, None)

    def test_silent_tray_upgrade_persists_and_rechecks_without_download(self):
        self.assertTrue(self.worker(self.manager)['ok'])
        self.release.assert_called_once_with(f'https://api.github.com/repos/{mouse.REPO}/releases/latest')
        self.assertEqual(self.identity.call_args.args[1], '1.8.0')
        path = self.manager._tool_path('openmouse')
        self.assertEqual(path.read_bytes(), self.exe)
        self.assertEqual(self.bundle.read_bytes(), b'old')
        installed = json.loads(self.inventory.read_text())['openmouse']
        self.assertEqual(installed['previous']['version'], '1.7.0')
        self.assertEqual(installed['sha256'], sha(self.exe))
        self.assertEqual(json.loads((path.parent/'UPSTREAM.json').read_text())['url'], self.url)
        self.response.reset_mock()
        again = self.new_manager()
        self.assertTrue(self.worker(again)['ok'])
        self.response.assert_not_called()
        self.release.side_effect = OSError('offline')
        again._check(include_app=False)
        self.assertEqual(again._tool_path('openmouse'), path)
        self.assertTrue(again.status()['items'][0]['launch'])
        self.run.assert_not_called()
        with patch('personal_tools.conflicting_copy', return_value=False), patch('tool_startup.StartupGuard'), \
                patch('ctypes.WinDLL') as native:
            native.return_value.NtResumeProcess.return_value = 0
            self.run.side_effect = None
            self.run.return_value.pid = 123
            self.assertTrue(again.launch('openmouse')['ok'])
            self.assertEqual(self.run.call_args.args[0], [str(path)])
            again.processes.clear()
            self.identity.side_effect = ValueError('incorrect version')
            self.assertFalse(again.launch('openmouse')['ok'])
            self.identity.side_effect = None
            path.write_bytes(b'changed')
            self.assertFalse(again.launch('openmouse')['ok'])
            self.run.assert_called_once()

    def test_active_session_defers_and_next_check_retries(self):
        self.manager.processes['openmouse'] = Mock()
        self.manager.processes['openmouse'].poll.return_value = None
        self.assertFalse(self.worker(self.manager)['ok'])
        self.response.assert_not_called()
        self.manager.processes.clear()
        self.assertTrue(self.worker(self.manager)['ok'])
        self.run.assert_not_called()

    def test_scheduled_app_check_and_no_downgrade(self):
        self.manager.automatic = True
        apply = self.manager.apply_all
        with patch.object(self.manager, 'apply_all', side_effect=lambda: apply(background=False)) as scheduled:
            self.manager._check(include_app=False, automatic=True)
            scheduled.assert_called_once()
        self.assertEqual(self.manager.installed['openmouse']['version'], 'v1.8.0')
        self.response.reset_mock()
        self.release.return_value['tag_name'] = 'v1.7.0'
        self.assertTrue(self.worker(self.manager)['ok'])
        self.response.assert_not_called()
        self.run.assert_not_called()

    def test_invalid_releases_and_payloads_keep_the_previous_copy(self):
        self.release.return_value['prerelease'] = True
        self.assertFalse(self.worker(self.manager)['ok'])
        self.release.return_value.pop('prerelease')
        self.asset['browser_download_url'] = self.url.replace('v1.8.0', 'v1.7.0')
        self.assertFalse(self.worker(self.manager)['ok'])
        self.response.assert_not_called()
        self.asset['browser_download_url'] = self.url
        self.asset['digest'] = 'sha256:' + '0'*64
        self.assertFalse(self.worker(self.manager)['ok'])
        self.identity.assert_not_called()
        self.asset['digest'] = 'sha256:' + sha(self.setup)
        self.identity.side_effect = ValueError('wrong product version')
        self.assertFalse(self.worker(self.manager)['ok'])
        self.identity.assert_called_once()
        self.setup = b'unknown packaging'
        self.asset['digest'] = 'sha256:' + sha(self.setup)
        self.assertFalse(self.worker(self.manager)['ok'])
        self.assertFalse(self.inventory.exists())
        self.assertFalse(list(self.manager.root.glob('stage-*')))
        self.assertEqual(self.manager._tool_path('openmouse'), self.bundle)
        self.run.assert_not_called()

    def test_concurrent_writer_and_cancel_keep_original_records(self):
        self.manager._check(include_app=False)
        offer = self.manager.offers['openmouse']
        self.inventory.write_text('invalid')
        self.assertFalse(self.manager._install('openmouse', offer))
        self.assertEqual(self.inventory.read_text(), 'invalid')
        self.inventory.write_text('{"other": {"version": "5"}}')
        self.identity.side_effect = lambda *_: self.manager.cancel.set()
        self.assertFalse(self.manager._install('openmouse', offer))
        self.assertEqual(self.manager._tool_path('openmouse'), self.bundle)
        self.identity.side_effect = None
        self.assertTrue(self.worker(self.manager)['ok'])
        self.assertEqual(json.loads(self.inventory.read_text())['other']['version'], '5')
        self.assertIn('previous', self.manager.installed['openmouse'])
        self.run.assert_not_called()

