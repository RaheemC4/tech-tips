"""Native inventory and driver selection. Never contact Windows Update or change a driver."""
from contextlib import nullcontext
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))
import device_inventory as inventory
import driver_catalog as catalog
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

    def test_export_contains_public_details_and_escapes_spreadsheet_formulas(self):
        import csv
        device = dict(DEVICE, description='=HYPERLINK("test")', provider=' +1')
        with tempfile.TemporaryDirectory() as folder, patch.object(inventory, 'devices', return_value=[device]):
            path = Path(updates.export_inventory(folder))
            self.assertEqual(path.parent, Path(folder))
            data = path.read_text(encoding='utf-8-sig')
            header, row = list(csv.reader(io.StringIO(data)))
            self.assertEqual(header[0], 'Device')
            self.assertEqual(row[0], "'" + device['description'])
            self.assertTrue(row[2].startswith("'"))
            self.assertNotIn(device['instance'], data)
            self.assertNotIn(device['hardware'][0], data)

    def test_cancelled_export_and_unelevated_backup_do_nothing(self):
        api = main.Api.__new__(main.Api)
        api._window = Mock()
        api._window.create_file_dialog.return_value = None
        with patch('main.log'), patch('main.is_admin', return_value=False), \
                patch.object(updates, 'export_inventory') as export, patch.object(api, '_device_action') as action:
            self.assertTrue(api.export_driver_list()['cancelled'])
            self.assertFalse(api.backup_device_driver('key')['ok'])
            export.assert_not_called()
            action.assert_not_called()

    def test_backup_requires_live_unchanged_driver_and_keeps_update_available(self):
        controller = updates.DriverUpdates()
        device = dict(DEVICE, inf='oem42.inf')
        controller._choices = {'key': (OFFER, device), 'builtin': (OFFER, DEVICE)}
        with patch.object(updates, '_backup_package', return_value='Backup') as backup, \
                patch.object(inventory, 'devices', return_value=[dict(device, version='2.0')]) as read:
            for invalid in ['oem42.inf', 'expired', 'builtin', 'key', ['key']]:
                with self.assertRaises(updates.DriverError):
                    controller.backup(invalid, Mock())
            backup.assert_not_called()
            read.return_value = [device]
            self.assertEqual(controller.backup('key', Mock())['backup'], 'Backup')
            backup.assert_called_once_with('oem42.inf')
            self.assertIn('key', controller._choices)

    def test_filetime_and_hardware_list_are_locale_independent(self):
        self.assertEqual(inventory._decode(16, (116444736000000000).to_bytes(8, 'little')), '1970-01-01')
        self.assertIsNone(inventory._decode(16, b'\xff' * 8))
        self.assertEqual(inventory._decode(0x2012, 'usb\\a\0usb\\b\0\0'.encode('utf-16-le')),
                         ['USB\\A', 'USB\\B'])

    def test_inventory_is_local_and_handles_nvidia_version(self):
        with patch.object(inventory, 'devices', return_value=[dict(DEVICE, kind='Display',
                version='32.0.15.6094', provider='NVIDIA')]), patch('main.log'), \
                patch.object(updates, '_helper', side_effect=AssertionError('unexpected scan')):
            api = main.Api.__new__(main.Api)
            api._device_updates = updates.DriverUpdates()
            result = api.device_inventory()
        self.assertEqual(result['devices'][0]['displayVersion'], '560.94')
        self.assertEqual(result['devices'][0]['version'], '32.0.15.6094')


class CatalogTests(unittest.TestCase):
    uid = '12345678-1234-5678-1234-123456789abc'
    model = r'PCI\VEN_8086&DEV_7AF0&SUBSYS_00748086'
    wifi = dict(DEVICE, description='Wi-Fi', provider='Intel', kind='Net', version='24.60.0.3',
                hardware=[model + '&REV_11', model, r'PCI\VEN_8086&DEV_7AF0'])
    listing = f"""<tr><td></td><td><a onclick='goToDetails("{uid}");'>Intel</a></td>
        <td>Windows 11 Client, version 25H2 and later, Servicing Drivers</td>
        <td>Drivers</td><td>7/29/2026</td><td>24.70.0.3</td></tr>"""
    detail = r"""<span id="ScopedViewHandler_labelArchitecture_Separator">Architecture:</span> AMD64 </div>
        <span id="ScopedViewHandler_driverProvider">Intel</span>
        <span id="ScopedViewHandler_driverClass">Networking</span>
        <span id="ScopedViewHandler_version">24.70.0.3</span>
        <span id="ScopedViewHandler_versionDate">7/29/2026</span>
        <div id="driverhwIDs"><div>pci\ven_8086&amp;dev_7af0&amp;subsys_00748086</div></div>"""

    def setUp(self):
        self.enterContext(patch.dict(catalog.os.environ, PROCESSOR_ARCHITECTURE='AMD64'))
        self.enterContext(patch.object(catalog.sys, 'getwindowsversion', return_value=Mock(build=26200)))
        self.fetch = self.enterContext(patch.object(catalog, '_get', side_effect=[self.listing, self.detail]))
        self.devices = self.enterContext(patch.object(inventory, 'devices', return_value=[self.wifi]))
        self.search = self.enterContext(patch.object(updates, '_search', return_value=[]))
        self.control = updates.DriverUpdates()

    def test_matching_catalog_listing_has_no_install_key_or_private_identifiers(self):
        result = self.control.scan()
        row, = result['catalog']
        self.assertEqual(result['offers'], [])
        self.assertEqual((row['version'], row['date'], row['catalogId']), ('24.70.0.3', '2026-07-29', self.uid))
        self.assertNotIn('key', row)
        self.assertNotIn('private-instance', str(result) + str(self.fetch.call_args_list))
        self.assertNotIn('VEN_8086', str(result))
        self.assertNotIn('REV_11', str(self.fetch.call_args_list))
        with self.assertRaises(updates.DriverError):
            self.control.install(self.uid, print)

    def test_invalid_or_incompatible_results_are_never_suggested(self):
        for old, new in [('00748086', 'BBCD1234'), ('&amp;subsys_00748086', ''), ('AMD64', 'ARM64'),
                         ('24.70.0.3', '24.80.0.3'), ('7/29/2026', '7/29/2024'),
                         ('Intel', 'Unknown'), ('Networking', 'Video')]:
            with self.subTest(change=new):
                self.assertIsNone(catalog._matches(self.detail.replace(old, new), self.wifi, '24.70.0.3'))
        self.assertEqual(catalog._listings(self.listing, '24.70.0.3', 26200), [])
        self.assertEqual(catalog._listings(self.listing, '24.60.0.3', 26100), [])
        self.assertIsNone(catalog._model(dict(self.wifi, hardware=[self.model + r'\SERIAL123'])))
        bluetooth = dict(self.wifi, kind='Bluetooth', hardware=[r'USB\VID_8087&PID_0026&REV_0002',
                                                               r'USB\VID_8087&PID_0026'])
        page = self.detail.replace('Networking', 'OtherHardware').replace(
            r'pci\ven_8086&amp;dev_7af0&amp;subsys_00748086', r'usb\vid_8087&amp;pid_0026&amp;rev_0002')
        self.assertEqual(catalog._matches(page, bluetooth, '24.70.0.3'), '2026-07-29')
        self.assertIsNone(catalog._matches(page.replace('rev_0002', 'rev_0003'), bluetooth, '24.70.0.3'))

    def test_catalog_requires_matching_bus_provider_and_device(self):
        for vendor, provider in [('2357', 'TP-Link'), ('2001', 'D-Link'), ('0846', 'NETGEAR'),
                                 ('0B05', 'ASUS'), ('7392', 'Edimax'), ('050D', 'Belkin')]:
            model = 'USB\\VID_' + vendor + '&PID_ABCD'
            self.assertEqual(catalog._model(dict(self.wifi, hardware=[model], provider=provider)), model)
            self.assertIsNone(catalog._model(dict(self.wifi, hardware=[model], provider='Intel')))
        for vendor, provider in [('10EC', 'Realtek'), ('168C', 'Qualcomm Atheros'), ('14C3', 'MediaTek'),
                                 ('15B3', 'Mellanox Technologies'),
                                 ('1002', 'Advanced Micro Devices, Inc.'), ('10DE', 'NVIDIA'), ('14E4', 'Broadcom'),
                                 ('11AB', 'Marvell'), ('1D6A', 'Aquantia Corp.')]:
            model = self.model.replace('8086&', vendor + '&')
            device = dict(self.wifi, hardware=[model], provider=provider)
            page = self.detail.replace('8086&amp;', vendor + '&amp;').replace('Intel', provider)
            self.assertEqual(catalog._model(device), model)
            self.assertEqual(catalog._matches(page, device, '24.70.0.3'), '2026-07-29')
            self.assertIsNone(catalog._matches(page.replace(provider, 'Intel'), device, '24.70.0.3'))
            self.assertIsNone(catalog._model(dict(device, provider='Intel')))
            self.assertIsNone(catalog._model(dict(device, hardware=[model + r'\SERIAL'])))
        self.assertEqual(catalog._model(dict(self.wifi, hardware=[r'USB\VID_0BDA&PID_1234'],
                                            provider='Realtek')), r'USB\VID_0BDA&PID_1234')

        for vid, provider in [('0A5C', 'Broadcom Corp.'), ('0B95', 'ASIX Electronics Corp.')]:
            usb = rf'USB\VID_{vid}&PID_1790'
            self.assertEqual(catalog._model(dict(self.wifi, hardware=[usb], provider=provider)), usb)
            self.assertIsNone(catalog._model(dict(self.wifi, hardware=[usb], provider='Intel')))

    def test_model_refresh_requires_newer_date_version_and_matching_family(self):
        model = r'PCI\VEN_8086&DEV_1563&SUBSYS_ABCD0001'
        self.devices.return_value = [dict(self.wifi, description='Intel(R) Ethernet Controller X550',
                                          hardware=[model], version='4.1.272.0', date='2026-10-16')]
        detail = (self.detail.replace('7af0', '1563').replace('24.70.0.3', '4.1.277.0')
                  .replace('7/29/2026', '11/20/2026'))
        for data in (detail, detail.replace('1563', '1555'), detail.replace('11/20', '9/10'),
                     detail.replace('AMD64', 'ARM64'), detail.replace('Intel', 'Other')):
            self.fetch.side_effect = ['<div id="ctl00_catalogBody_noResultText"></div>',
                                      self.listing.replace('24.70.0.3', '4.1.277.0'), data]
            result = self.control.scan()
            self.assertFalse(result['catalog'] or result['offers'])
            self.assertFalse(self.control._choices)
            if data == detail:
                row, = result['references']
                self.assertEqual((row['version'], row['listing']), ('4.1.277.0', self.uid))
            else:
                self.assertFalse(result['references'])

    def test_concurrent_check_resolves_overlap_before_issuing_keys(self):
        catalog_done = threading.Event()
        def windows(cancel):
            self.assertTrue(catalog_done.wait(1), "Catalog waited for Windows Update")
            return [dict(OFFER, hardware=[self.model])]
        def fetch(path):
            if 'Search.aspx' in path:
                return self.listing
            catalog_done.set()
            return self.detail
        self.fetch.side_effect = fetch
        self.search.side_effect = windows
        self.devices.return_value = [dict(self.wifi, inf='oem1.inf')]
        result = self.control.scan()
        self.assertEqual(result['catalog'], [])
        self.assertEqual(len(result['offers']), 1)
        self.assertEqual(list(self.control._choices), [result['offers'][0]['key']])

    def test_background_windows_commit_replaces_overlaps_once_and_only_for_same_inventory(self):
        self.devices.return_value = [dict(self.wifi, inf='oem1.inf')]
        wait = threading.Event()
        self.addCleanup(wait.set)
        def online(cancel):
            wait.wait(2)
            return [dict(OFFER, hardware=[self.model])]
        self.search.side_effect = online
        first = self.control.scan(automatic=True, quick=True)
        key = first['catalog'][0]['key']
        self.assertIn(key, self.control._choices)
        ticket = first['refresh']
        self.assertFalse(self.control.refresh_windows('stale'))
        wait.set()
        self.assertTrue(self.control.refresh_windows(ticket))
        self.assertIn(key, self.control._choices)
        final = self.control.complete_refresh(ticket)
        self.assertFalse(final['catalog'])
        self.assertTrue(final['offers'][0]['key'])
        self.assertNotIn(key, self.control._choices)
        self.assertIsNone(self.control.complete_refresh(ticket))
        self.assertEqual(self.search.call_count, 1)

    def test_late_windows_results_do_not_replace_new_actions_or_changed_devices(self):
        for changed in (False, True):
            self.fetch.side_effect = [self.listing, self.detail]
            wait = threading.Event()
            self.addCleanup(wait.set)
            self.search.side_effect = lambda stop: wait.wait(2) and []
            first = self.control.scan(automatic=True, quick=True)
            wait.set()
            if changed:
                self.devices.return_value = []
            else:
                self.control.stop_scan()
            self.assertFalse(self.control.refresh_windows(first['refresh']))
            self.assertIsNone(self.control.complete_refresh(first['refresh']))

    def test_graphics_listing_must_improve_on_the_installable_package(self):
        model = self.model.replace('7AF0', '4680')
        self.devices.return_value = [dict(self.wifi, description='Intel UHD Graphics 770', kind='Display',
            hardware=[model], inf='oem1.inf', version='32.0.101.7088', date='2026-06-17')]
        for version, expected in [('32.0.101.7090', 'intel'), ('32.0.101.7096', 'catalog')]:
            with self.subTest(version=version):
                detail = (self.detail.replace('7af0', '4680').replace('24.70.0.3', version)
                          .replace('Networking', 'Video').replace('7/29/2026', '12/10/2026'))
                self.fetch.side_effect = [self.listing.replace('24.70.0.3', version), detail,
                                          '<div id="ctl00_catalogBody_noResultText"></div>']
                result = self.control.scan()
                row, = result['catalog'] + result['references']
                self.assertEqual(row['package'], expected)
                self.assertTrue(row['key'])

    def test_auto_refresh_finds_newer_exact_package_without_promoting_other_oems(self):
        model = r'PCI\VEN_8086&DEV_1563&SUBSYS_00748086'
        self.devices.return_value = [dict(self.wifi, description='Intel Ethernet Controller X550',
            hardware=[model], inf='oem1.inf', version='4.1.272.0', date='2026-10-16')]
        detail = (self.detail.replace('7af0', '1563').replace('24.70.0.3', '4.1.277.0')
                  .replace('7/29/2026', '11/20/2026'))
        for page in (detail, detail.replace('00748086', 'ABCD0001')):
            self.fetch.side_effect = ['<div id="ctl00_catalogBody_noResultText"></div>',
                                      self.listing.replace('24.70.0.3', '4.1.277.0'), page]
            result = self.control.scan()
            self.assertEqual(bool(result['catalog']), page == detail)
            self.assertEqual(bool(self.control._choices), page == detail)

    def test_skip_already_offered_and_ambiguous_devices(self):
        # The two providers race. A Windows result always wins, even if
        # the catalog request was already underway.
        self.search.return_value = [dict(OFFER, hardware=[self.model])]
        self.assertEqual(self.control.scan()['catalog'], [])
        self.fetch.reset_mock()
        self.search.return_value = []
        self.devices.return_value = [self.wifi, self.wifi]
        self.assertEqual(self.control.scan()['catalog'], [])
        self.fetch.assert_not_called()

    def test_model_references_are_review_only_and_skip_newer_or_ambiguous_devices(self):
        self.fetch.side_effect = None
        self.fetch.return_value = '<div id="ctl00_catalogBody_noResultText"></div>'
        for kind, name, model, current in [
                ('Display', 'Intel(R) UHD Graphics 730', r'PCI\VEN_8086&DEV_4682&SUBSYS_12345678', '32.0.101.7088'),
                ('Net', 'Intel(R) Ethernet Controller X550', r'PCI\VEN_8086&DEV_1563&SUBSYS_ABCD0001', '4.1.267.0'),
                ('System', 'Intel(R) Serial IO GPIO Host Controller', r'ACPI\INTC1056', '30.100.2531.31'),
                ('System', 'Intel(R) Management Engine Interface #1', r'PCI\VEN_8086&DEV_7AE8&SUBSYS_00660077', '2603.9.4.0')]:
            device = dict(self.wifi, kind=kind, description=name, hardware=[model], version=current, date='2026-06-17')
            self.devices.return_value = [device]
            result = self.control.scan()
            self.assertEqual(result['offers'] + result['catalog'], [])
            ref, = result['references']
            self.assertEqual(ref['name'], name)
            self.assertNotIn(model, str(ref))
            self.assertNotIn('key', ref)
            self.assertNotIn('catalogId', ref)
            with self.assertRaises(updates.DriverError):
                self.control.install(ref['reference'], print)
            for altered in (dict(version=ref['version']), dict(date='2027-01-01'), dict(provider='Other'),
                            dict(hardware=[self.model]), dict(problem=22), dict(kind='Firmware')):
                self.devices.return_value = [dict(device, **altered)]
                self.assertFalse(self.control.scan()['references'], altered)
            self.devices.return_value = [device, device]
            self.assertFalse(self.control.scan()['references'])
        self.devices.return_value = [device]
        self.search.return_value = [dict(OFFER, hardware=[model])]
        self.assertFalse(self.control.scan()['references'])

    def test_exact_catalog_listing_precedes_model_comparison(self):
        ethernet = r'PCI\VEN_8086&DEV_1563&SUBSYS_ABCD0001'
        self.devices.return_value = [dict(self.wifi, description='Intel(R) Ethernet Controller X550',
                                          hardware=[ethernet], version='4.1.267.0', date='2025-09-04')]
        self.fetch.side_effect = [self.listing.replace('24.70.0.3', '4.1.270.0'),
                                  self.detail.replace('7af0', '1563').replace('00748086', 'abcd0001')
                                  .replace('24.70.0.3', '4.1.270.0')]
        result = self.control.scan()
        self.assertEqual(len(result['catalog']), 1)
        self.assertEqual(result['references'], [])
        self.fetch.side_effect = OSError('offline')
        result = self.control.scan()
        self.assertTrue(result['catalogPartial'])
        self.assertEqual(result['references'][0]['reference'], 'ethernet')

    def test_catalog_errors_keep_real_windows_offers_and_cancellation_invalidates_choices(self):
        self.devices.return_value = [self.wifi, DEVICE]
        self.search.return_value = [OFFER]
        self.fetch.side_effect = [OSError('offline'), '<html>temporarily unavailable</html>']
        for _ in range(2):
            result = self.control.scan()
            self.assertTrue(result['catalogPartial'])
            self.assertTrue(result['offers'][0]['key'])
        self.fetch.side_effect = lambda path: self.control.cancel.set() or self.listing
        with self.assertRaises(updates.Cancelled):
            self.control.scan()
        self.assertFalse(self.control._choices)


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

    def test_quick_automatic_check_requires_a_recent_live_check_and_same_devices(self):
        with patch.object(updates.time, 'monotonic', return_value=1000) as now, \
             patch.object(updates.driver_catalog, 'compare', return_value=([], False)) as catalog:
            first = self.control.scan(automatic=True)
            self.assertFalse(first['recentWindows'])
            now.return_value += 100
            quick = self.control.scan(automatic=True)
            self.search.assert_called_with(self.control.cancel, online=False)
            self.assertTrue(quick['recentWindows'])
            self.assertNotEqual(first['offers'][0]['key'], quick['offers'][0]['key'])
            now.return_value += 201
            self.assertFalse(self.control.scan(automatic=True)['recentWindows'])
            self.assertFalse(self.control.scan()['recentWindows'])
            self.devices.return_value = [dict(DEVICE, version='1.3')]
            self.assertFalse(self.control.scan(automatic=True)['recentWindows'])
            self.assertEqual(catalog.call_count, 5)
            self.assertEqual([c.kwargs.get('online', True) for c in self.search.call_args_list],
                             [True, False, True, True, True])

    def test_quick_check_falls_back_to_live_and_is_invalidated_by_install(self):
        self.selection()
        self.search.side_effect = [OSError('no local data'), [OFFER], [OFFER]]
        result = self.control.scan(automatic=True)
        self.assertFalse(result['recentWindows'])
        self.assertFalse(result['windowsUnavailable'])
        self.assertEqual(self.search.call_count, 3)
        self.stage([OFFER], {'ready':True}, {'installed':True, 'reboot':False})
        self.control.install(result['offers'][0]['key'], Mock())
        self.assertFalse(self.control.scan(automatic=True)['recentWindows'])

    def test_quick_check_cancel_does_not_start_an_online_retry(self):
        self.selection()
        self.search.side_effect = updates.Cancelled('Cancelled')
        with self.assertRaises(updates.Cancelled):
            self.control.scan(automatic=True)
        self.assertEqual(self.search.call_count, 2)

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

    def test_voice_clarity_is_skipped_without_affecting_other_audio_or_download_indices(self):
        voice = dict(OFFER, id='voice', hardware=[r'swc\ven_msft&audio_effectpack_voiceclarity'],
                     model='Voice Clarity', provider='Microsoft Corporation',
                     title='Microsoft Corporation AudioProcessingObject Driver Update (1.0.4.55794)')
        self.devices.return_value = [DEVICE, dict(DEVICE, description='Voice Clarity',
                                                 hardware=[voice['hardware'][0].upper()])]
        self.search.return_value = [voice]
        self.assertEqual(self.control.scan()['offers'], [])
        self.search.return_value = [dict(voice, model='Localized name'), OFFER]
        key = self.selection()
        self.stage([voice, OFFER], {'ready':True}, {'installed':True})
        self.assertTrue(self.control.install(key, Mock())['ok'])
        self.assertEqual(self.pipe.getvalue(), b'install\nselect 1\ninstall\n')
        self.search.return_value = [dict(voice, hardware=[])]
        self.assertEqual(self.control.scan()['offers'], [])

    def test_exact_offer_reordered_after_review_and_install_reboot(self):
        key = self.selection()
        self.stage([dict(OFFER,id='new-id'), OFFER], {'ready':True}, {'installed':True,'reboot':True})
        phases = []
        self.assertEqual(self.control.install(key, phases.append),
                         {'ok':True,'reboot':True,'message':'Driver installed.'})
        self.assertEqual(self.pipe.getvalue(), b'install\nselect 1\ninstall\n')
        self.assertEqual(phases, ['Preparing the Windows Update driver',
                                  'Checking the downloaded driver',
                                  'Installing the driver. Follow any Windows prompts.'])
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
            self.assertFalse(api.install_device_driver(['bad'])['ok'])
            self.assertFalse(api.uninstall_device_driver('bad')['ok'])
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

    def test_windows_update_streams_each_phase_without_exposing_install_keys(self):
        api = main.Api.__new__(main.Api)
        api._device_updates = self.control
        api._jobslock = threading.Lock()
        api._jobs = {}
        api._emit = Mock()
        api._record = Mock()
        key = self.selection()
        self.stage([OFFER], {'ready':True}, {'installed':True})
        with patch('main.log'), patch('main.is_admin', return_value=True), patch.object(api, '_job_heartbeat'):
            result = api.install_device_driver([key])
            job, = api.active_jobs()
        snapshots = [call.args[1] for call in api._emit.call_args_list
                     if 'driverProgress' in call.args[1] and call.args[1]['state']=='running']
        self.assertEqual([snap['driverStep'] for snap in snapshots], list(range(1, len(snapshots)+1)))
        self.assertIn([{'download':'downloading', 'install':'waiting'}], [s['driverProgress'] for s in snapshots])
        self.assertIn([{'download':'downloaded', 'install':'installing'}], [s['driverProgress'] for s in snapshots])
        self.assertEqual(result['driverProgress'], [{'download':'downloaded', 'install':'installed'}])
        self.assertEqual(job['driverProgress'], result['driverProgress'])
        self.assertNotIn(key, json.dumps(snapshots))
        self.assertNotIn('private-instance', json.dumps(snapshots))

    def batch_keys(self):
        self.devices.return_value = [dict(DEVICE, instance=str(i), hardware=[f'ID{i}']) for i in range(3)]
        self.search.return_value = [dict(OFFER, id=str(i), hardware=[f'ID{i}']) for i in range(3)]
        return [o['key'] for o in self.control.scan()['offers']]

    def test_alternative_versions_share_a_safe_group_but_never_a_batch(self):
        self.devices.return_value = [DEVICE]
        self.search.return_value = [OFFER, dict(OFFER, id='alternate')]
        rows = self.control.scan()['offers']
        self.assertEqual([r['deviceGroup'] for r in rows], [0, 0])
        self.assertNotIn(DEVICE['instance'], str(rows))
        with patch.object(updates, '_install') as install, self.assertRaises(updates.DriverError):
            self.control.install([r['key'] for r in rows], Mock())
        install.assert_not_called()

    def test_batch_selection_is_atomic_and_one_time(self):
        a, b, c = self.batch_keys()
        with patch.object(updates, '_install', return_value={'installed': True}) as install:
            for invalid in ([], [a, 'expired'], [b, b], [None], [a, {}]):
                with self.assertRaises(updates.DriverError):
                    self.control.install(invalid, Mock())
            install.assert_not_called()
            result = self.control.install([c, a], Mock())
            self.assertTrue(result['ok'])
            self.assertEqual([call.args[0]['id'] for call in install.call_args_list], ['2', '0'])
            with self.assertRaises(updates.DriverError):
                self.control.install([b], Mock())

    def test_batch_retains_restart_and_checks_each_next_installer(self):
        with patch.object(updates, '_install', side_effect=[
                {'installed': True}, {'installed': True, 'reboot': True}, {'installed': True}]):
            result = self.control.install(self.batch_keys(), Mock())
        self.assertTrue(result['ok'])
        self.assertTrue(result['reboot'])
        self.assertEqual(result['restartDevices'], ['Headset'])
        self.assertEqual(result['installedCount'], 3)

    def test_batch_continues_after_failed_install_or_changed_device(self):
        for stop in ({'installed': False}, updates.DriverError('Changed')):
            with self.subTest(stop=stop), patch.object(updates, '_install',
                    side_effect=[{'installed': True}, stop, {'installed': True}]) as install:
                result = self.control.install(self.batch_keys(), Mock())
                self.assertFalse(result['ok'])
                self.assertEqual(result['installedCount'], 2)
                self.assertFalse(result['reboot'])
                self.assertEqual(install.call_count, 3)

    def test_windows_restart_block_does_not_block_other_packages(self):
        self.stage([OFFER], {'reboot':True, 'message':'Restart first.'})
        key = self.selection()
        self.control._choices['another'] = ({'package':'intel'}, dict(DEVICE, instance='another'))
        with patch.object(updates.driver_packages, 'prepare', return_value=nullcontext('verified')), \
                patch.object(updates.driver_packages, 'install', return_value={'installed':True}):
            result = self.control.install([key, 'another'], Mock())
        self.assertTrue(result['reboot'])
        self.assertEqual([r['install'] for r in result['driverProgress']], ['restart', 'installed'])
        self.assertEqual(result['retryKeys'], [None, None])

    def test_closed_app_never_starts_a_scan(self):
        api = main.Api.__new__(main.Api)
        api._device_updates = self.control
        api._close_in_progress = True
        with patch('main.log'):
            self.assertFalse(api.scan_device_drivers()['ok'])
        self.search.assert_not_called()


class RemovalTests(unittest.TestCase):
    def setUp(self):
        self.control = updates.DriverUpdates()
        self.device = dict(DEVICE, inf='oem34.inf')
        self.devices = self.enterContext(patch.object(inventory, 'devices', return_value=[self.device]))
        self.tool = self.enterContext(patch.object(updates, '_pnputil', return_value=0))
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(updates.os.environ, LOCALAPPDATA=root))

    def key(self):
        return self.control.inventory()[0]['removeKey']

    def test_no_removal_for_protected_or_shared_packages(self):
        for change in (dict(kind='System'), dict(kind='Display'), dict(kind='DiskDrive'),
                       dict(provider='Microsoft'), dict(problem=10), dict(inf='../oem34.inf')):
            self.devices.return_value = [dict(self.device, **change)]
            self.assertNotIn('removeKey', self.control.inventory()[0])
        self.devices.return_value = [self.device]
        key = self.key()
        self.devices.return_value.append(dict(self.device, instance='disconnected'))
        with self.assertRaises(updates.DriverError):
            self.control.uninstall(key, Mock())
        self.devices.assert_called_with(include_disconnected=True)
        self.tool.assert_not_called()
        self.assertNotIn('removeKey', self.control.inventory()[0])

    def test_export_must_have_contents_and_identity_is_rechecked(self):
        for exit_code in (1, 0):
            self.tool.return_value = exit_code
            with self.assertRaises(updates.DriverError):
                self.control.uninstall(self.key(), Mock())
        with patch.object(updates, '_backup_package'):
            key = self.key()
            self.devices.side_effect = [[self.device], [dict(self.device, version='1.3')]]
            with self.assertRaises(updates.DriverError):
                self.control.uninstall(key, Mock())
        self.assertEqual([c.args[0] for c in self.tool.call_args_list], ['/export-driver'] * 2)

    def test_remove_only_the_reviewed_package_once_after_backup(self):
        def simulate(command, inf, arg):
            self.assertEqual(inf, 'oem34.inf')
            if command == '/export-driver':
                (Path(arg) / 'sample.inf').write_text('fixture')
            else:
                self.assertEqual((command, arg), ('/delete-driver', '/uninstall'))
                self.devices.return_value = []
            return 0
        self.tool.side_effect = simulate
        key = self.key()
        with self.assertRaises(updates.DriverError):
            self.control.uninstall('oem34.inf', Mock())
        result = self.control.uninstall(key, Mock())
        self.assertTrue(result['ok'])
        self.assertTrue((Path(result['backup']) / 'sample.inf').exists())
        with self.assertRaises(updates.DriverError):
            self.control.uninstall(key, Mock())
        self.assertEqual(self.tool.call_count, 2)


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
        self.assertEqual(rows[1:], [{'ready':True,'reused':False}, {'installed':True, 'reboot':True, 'code':'0x00000000'}])

    def test_missing_confirmation_stops_after_prepare(self):
        rows = self.run_mock(b'install\nselect 0\n', self.session)
        self.assertEqual(rows[1:], [{'ready':True,'reused':False}])

    def test_briefly_busy_windows_installer_can_finish_before_setup(self):
        session = self.session + r"""
        $script:reads = 0
        $fake | Add-Member ScriptProperty IsBusy { $script:reads++; $script:reads -eq 1 }
        """
        rows = self.run_mock(b'install\nselect 0\ninstall\n', session)
        self.assertTrue(rows[-1].get('installed'), rows)

    def test_busy_windows_installer_is_never_forced(self):
        session = self.session + r"""
        function Start-Sleep { param([int]$Milliseconds) }
        $fake | Add-Member NoteProperty IsBusy $true
        """
        rows = self.run_mock(b'install\nselect 0\ninstall\n', session)
        self.assertIn('another update', rows[-1]['error'])

    def test_already_downloaded_windows_update(self):
        session = self.session.replace('IsDownloaded=$false','IsDownloaded=$true').replace(
            '$this.Updates.Item(0).IsDownloaded=$true', "throw 'Duplicate download'")
        rows = self.run_mock(b'install\nselect 0\ninstall\n', session)
        self.assertTrue(rows[1]['reused'])
        self.assertTrue(rows[2]['installed'])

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
