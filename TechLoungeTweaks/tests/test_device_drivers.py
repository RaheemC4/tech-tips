"""Native inventory and driver selection. Never contact Windows Update or change a driver."""
from contextlib import nullcontext
import io
import json
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from unittest.mock import Mock, patch

SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))
import device_inventory as inventory
import driver_updates as updates
import main


DEVICE = dict(instance='private-instance', hardware=['USB\\VID_0001'], problem=0, kind='MEDIA',
              description='Headset', provider='Sample', version='1.2', date='2025-06-07', inf='audio.inf')
OFFER = dict(id='update-id', revision=2, hardware=['usb\\vid_0001'], eligible=True, provider='Sample',
             title='Headset (1.3)', model='Sample headset', date='2026-01-05')


class InventoryTests(unittest.TestCase):
    def test_grouping_keeps_different_versions_and_problems_separate(self):
        rows = inventory.grouped([DEVICE, dict(DEVICE, instance='other'), dict(DEVICE, version='1.1'),
                                  dict(DEVICE, problem=24)])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0], dict(group='Audio', name='Headset', count=2, problem=0,
                                      kind='MEDIA', provider='Sample', version='1.2',
                                      date='2025-06-07', inf='audio.inf'))
        self.assertNotIn('private-instance', json.dumps(rows))

    def test_filetime_and_hardware_list_are_locale_independent(self):
        self.assertEqual(inventory._decode(16, (116444736000000000).to_bytes(8, 'little')), '1970-01-01')
        self.assertIsNone(inventory._decode(16, b'\xff' * 8))
        self.assertEqual(inventory._decode(0x2012, 'usb\\a\0usb\\b\0\0'.encode('utf-16-le')),
                         ['USB\\A', 'USB\\B'])

    def test_inventory_is_local_and_handles_nvidia_version(self):
        with patch.object(inventory, 'devices', return_value=[dict(DEVICE, kind='Display',
                version='32.0.15.6094', provider='NVIDIA')]), patch('main.log'), \
                patch.object(updates, '_helper', side_effect=AssertionError('unexpected scan')):
            result = main.Api.__new__(main.Api).device_inventory()
        self.assertEqual(result['devices'][0]['displayVersion'], '560.94')
        self.assertEqual(result['devices'][0]['version'], '32.0.15.6094')


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.control = updates.DriverUpdates()
        self.devices = self.enterContext(patch.object(inventory, 'devices', return_value=[DEVICE]))
        self.search = self.enterContext(patch.object(updates, '_search', return_value=[OFFER, OFFER]))
        self.helper = self.enterContext(patch.object(updates, '_helper', side_effect=AssertionError('unexpected helper')))

    def selection(self):
        rows = self.control.scan()['offers']
        self.assertEqual(len(rows), 1)
        self.assertNotIn('private-instance', json.dumps(rows))
        self.assertNotIn('VID_0001', json.dumps(rows))
        self.assertEqual(rows[0]['installed'], '1.2')
        self.assertTrue(rows[0]['key'])
        return rows[0]['key']

    def stage(self, offers, *responses):
        self.pipe = io.BytesIO()
        reply = b''.join(json.dumps(v).encode()+b'\n' for v in ({'offers':offers}, *responses))
        self.helper.side_effect = None
        self.helper.return_value = nullcontext(Mock(stdin=self.pipe, stdout=io.BytesIO(reply)))

    def test_uncertain_and_special_offers_do_not_get_installation_keys(self):
        for offer, devices, reason in (
            (OFFER, [], 'unmatched'), (OFFER, [dict(DEVICE, hardware=['USB\\VID_00010'])], 'unmatched'),
            (OFFER, [DEVICE, dict(DEVICE, instance='second')], 'multiple'),
            (OFFER, [dict(DEVICE, kind='Display')], 'graphics'),
            (dict(OFFER, **{'class':'Display'}), [], 'graphics'),
            (OFFER, [dict(DEVICE, problem=24)], 'status'), (OFFER, [dict(DEVICE, problem=None)], 'status'),
            (OFFER, [dict(DEVICE, kind='Firmware')], 'windows'),
            (dict(OFFER, **{'class':'Firmware'}), [DEVICE], 'windows'),
            (dict(OFFER, eligible=False), [DEVICE], 'windows'),
        ):
            with self.subTest(reason=reason):
                self.devices.return_value, self.search.return_value = devices, [offer]
                row, = self.control.scan()['offers']
                self.assertEqual((row['key'], row['reason']), (None, reason))

    def test_selection_requires_latest_scan_and_cannot_be_forged(self):
        old = self.selection()
        self.selection()
        for value in [None, old, OFFER, 'update-id', 'select 0', 'https://example.invalid/bad.exe']:
            with self.assertRaisesRegex(updates.DriverError,'expired'):
                self.control.install(value, Mock())

    def test_exact_offer_reordered_after_review_and_install_reboot(self):
        key = self.selection()
        self.stage([dict(OFFER,id='new-id'), OFFER], {'ready':True}, {'installed':True,'reboot':True})
        phases = []
        self.assertEqual(self.control.install(key, phases.append),
                         {'ok':True,'reboot':True,'message':'Driver installed.'})
        self.assertEqual(self.pipe.getvalue(), b'install\nselect 1\ninstall\n')
        self.assertEqual(len(phases),2)
        with self.assertRaisesRegex(updates.DriverError,'expired'):
            self.control.install(key, Mock())

    def test_changed_or_duplicated_offer_stops_before_download(self):
        for fresh in [[], [dict(OFFER,revision=3)], [dict(OFFER, eligible=False)], [OFFER, OFFER]]:
            self.stage(fresh)
            with self.assertRaisesRegex(updates.DriverError, 'offer changed'):
                self.control.install(self.selection(), Mock())
            self.assertEqual(self.pipe.getvalue(), b'install\n')

    def test_changed_device_or_version_stops_at_each_boundary(self):
        for before, after, sent in [([], [DEVICE], b'install\n'),
                ([dict(DEVICE, instance='replaced')], [DEVICE], b'install\n'),
                ([DEVICE], [dict(DEVICE,version='1.4')], b'install\nselect 0\n')]:
            self.devices.side_effect = [[DEVICE], before, after]
            self.stage([OFFER], {'ready':True})
            with self.assertRaisesRegex(updates.DriverError,'device or its driver changed'):
                self.control.install(self.selection(), Mock())
            self.assertEqual(self.pipe.getvalue(), sent)

    def test_failed_download_and_partial_install(self):
        self.stage([OFFER], {'error':'Failure to download'})
        with self.assertRaisesRegex(updates.DriverError,'Failure to download'):
            self.control.install(self.selection(), Mock())
        self.assertEqual(self.pipe.getvalue(), b'install\nselect 0\n')
        self.stage([OFFER], {'ready':True}, {'installed':False, 'reboot':True, 'code':'0x80240022'})
        result = self.control.install(self.selection(), Mock())
        self.assertFalse(result['ok'])
        self.assertTrue(result['reboot'])
        self.assertIn('0x80240022',result['message'])

    def test_public_bridge_cancel_concurrency_and_admin_access(self):
        api = main.Api.__new__(main.Api)
        api._device_updates = self.control
        api._jobslock = threading.Lock()
        api._jobs = {}
        api._window = Mock()
        api._emit = Mock()
        self.enterContext(patch('main.log'))
        with patch('main.is_admin', return_value=False):
            self.assertFalse(api.install_device_driver('bad')['ok'])
        self.control.action = 'install'
        self.assertFalse(api.cancel_driver_scan())
        self.assertFalse(api.close()['ok'])
        self.assertFalse(api.scan_device_drivers()['ok'])
        self.control.action = None
        def cancel(event):
            self.assertTrue(api.cancel_driver_scan())
            self.assertTrue(event.is_set())
            return []
        self.search.side_effect = cancel
        self.assertTrue(api.scan_device_drivers()['cancelled'])
        self.assertEqual(api.active_jobs()[0]['state'], 'cancelled')
        self.search.side_effect = None
        key = api.scan_device_drivers()['offers'][0]['key']
        self.assertNotIn(key, json.dumps(api.active_jobs()))
        self.stage([OFFER], {'ready':True}, {'installed':True})
        with patch('main.is_admin', return_value=True):
            self.assertTrue(api.install_device_driver(key)['ok'])
        self.assertEqual(api.active_jobs()[0]['state'], 'done')
        self.assertIsNone(self.control.action)

    def test_closed_app_never_starts_a_scan(self):
        api = main.Api.__new__(main.Api)
        api._device_updates = self.control
        api._close_in_progress = True
        with patch('main.log'):
            self.assertFalse(api.scan_device_drivers()['ok'])
        self.search.assert_not_called()


@unittest.skipUnless(sys.platform == 'win32', 'uses Windows PowerShell with fake objects')
class BridgeTests(unittest.TestCase):
    def test_cancel_releases_waiting_search_worker(self):
        stop = threading.Event()
        proc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(15)'],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        timer = threading.Timer(.15, stop.set)
        timer.start()
        try:
            with patch.object(updates, '_helper', return_value=proc):
                with self.assertRaises(updates.Cancelled):
                    updates._search(stop)
                self.assertIsNotNone(proc.poll())
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
                proc.wait()

    def test_slow_search_returns_once_without_resending_the_request(self):
        script = "import sys,time; line=sys.stdin.readline(); time.sleep(.6); print('{\"offers\":[]}' if line=='offline\\n' else '')"
        proc = subprocess.Popen([sys.executable, '-c', script],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        with patch.object(updates, '_helper', return_value=proc):
            self.assertEqual(updates._search(threading.Event(), online=False), [])

    # No COM activation in this test. Exercise the same PS5 parsing, one-item
    # collection, download and per-item completion path as the shipped helper.
    session = r"""
    $driver = [pscustomobject]@{
        Identity=@{UpdateID='fake';RevisionNumber=2};Title='Audio (1.3)'
        Type=2;DriverProvider='Sample';DriverClass='MEDIA';DriverHardwareID='USB\ABC'
        WindowsDriverUpdateEntries=@();EulaAccepted=$true;IsDownloaded=$false
        IsHidden=$false;IsInstalled=$false;IsBeta=$false
    }
    $items = [Collections.ArrayList]::new()
    [void]$items.Add($driver)
    $fake = [pscustomobject]@{ClientApplicationID='';Online=$false;Updates=$null}
    $fake | Add-Member ScriptMethod CreateUpdateSearcher { $this }
    $fake | Add-Member ScriptMethod Search {
        if (!$this.Online) { throw 'Expected a new search' }
        return @{ResultCode=2;Warnings=@();Updates=$items}
    }
    $fake | Add-Member ScriptMethod CreateUpdateInstaller { $this }
    $fake | Add-Member ScriptMethod CreateUpdateDownloader { $this }
    $fake | Add-Member ScriptMethod Download {
        if ($this.Updates.Count -ne 1) { throw 'Expected exactly one item' }
        $this.Updates.Item(0).IsDownloaded=$true
        $response = [pscustomobject]@{ResultCode=2}
        $response | Add-Member ScriptMethod GetUpdateResult { @{ResultCode=2} }
        return $response
    }
    $fake | Add-Member ScriptMethod Install {
        if (!$driver.IsDownloaded) { throw 'Expected download' }
        $response = [pscustomobject]@{ResultCode=2;RebootRequired=$false}
        $response | Add-Member ScriptMethod GetUpdateResult {
            @{ResultCode=2;RebootRequired=$true;HResult=0}
        }
        return $response
    }
    $session = $fake
    """

    def run_mock(self, commands, session):
        script = (SRC / 'driver_bridge.ps1').read_text(encoding='utf-8')
        script = script.replace('$session = New-Object -ComObject Microsoft.Update.Session', session)
        script = script.replace('New-Object -ComObject Microsoft.Update.UpdateColl', '[Collections.ArrayList]::new()')
        self.assertNotIn('comobject', script.lower())
        self.assertNotIn('microsoft.update.', script.lower())
        result = subprocess.run([str(updates.drivers._powershell()), '-NoLogo', '-NoProfile',
                                 '-NonInteractive','-Command', script], input=commands, capture_output=True,
                                timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertFalse(result.stderr, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_confirmed_single_driver_in_mock_session(self):
        rows = self.run_mock(b'install\nselect 0\ninstall\n', self.session)
        self.assertEqual(rows[0]['offers'][0]['hardware'], ['USB\\ABC'])
        self.assertTrue(rows[0]['offers'][0]['eligible'])
        self.assertEqual(rows[1:], [{'ready':True}, {'installed':True, 'reboot':True, 'code':'0x00000000'}])

    def test_missing_confirmation_stops_after_prepare(self):
        rows = self.run_mock(b'install\nselect 0\n', self.session)
        self.assertEqual(rows[1:], [{'ready':True}])

    def test_terms_cannot_be_accepted_by_the_bridge(self):
        rows = self.run_mock(b'install\nselect 0\ninstall\n', self.session.replace('EulaAccepted=$true','EulaAccepted=$false'))
        self.assertFalse(rows[0]['offers'][0]['eligible'])
        self.assertEqual(len(rows), 1)

    def test_installer_failure_is_reported_even_if_the_batch_succeeds(self):
        rows = self.run_mock(b'install\nselect 0\ninstall\n', self.session.replace(
            'ResultCode=2;RebootRequired=$true;HResult=0', 'ResultCode=4;RebootRequired=$true;HResult=-1'))
        self.assertEqual(rows[-1], {'installed':False,'reboot':True,'code':'0xFFFFFFFF'})


if __name__ == '__main__':
    unittest.main()
