"""Exercise selection, download and validation without applying any real driver."""
from contextlib import nullcontext
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import driver_packages as packages
import driver_updates as updates

DEVICE = dict(instance='one', hardware=[r'USB\VID_8087&PID_1234'], problem=0, kind='Bluetooth',
              description='Bluetooth', provider='Intel', version='1.2.3.4', date='2025-06-07', inf='oem2.inf')
ROW = dict(catalogId='123', installed='1.2.3.4', version='1.3.0.0', name='Bluetooth')


class PackageTests(unittest.TestCase):
    def test_keys_bound_to_scan_and_invalidated_after_failure(self):
        def listings(devices, cancel):
            return [(ROW.copy(), devices[0])], False

        job = updates.DriverUpdates()
        with patch.object(updates, '_search', return_value=[]), \
                patch.object(packages.device_inventory, 'devices', return_value=[DEVICE]), \
                patch.object(packages.catalog, 'compare', side_effect=listings):
            row = job.scan(Mock())['catalog'][0]
        self.assertEqual(row['package'], 'catalog')
        key = row['key']
        row['version'] = 'forged'
        with patch.object(packages, 'prepare', return_value=nullcontext(Path('x.inf'))), \
                patch.object(packages, 'install', side_effect=packages.PackageError('Declined')) as apply:
            with self.assertRaises(updates.DriverError):
                job.install([key, key], Mock())
            result = job.install([key], Mock())
            self.assertEqual(result['installedCount'], 0)
            self.assertIn('Declined', result['message'])
            self.assertEqual(apply.call_args.args[0]['version'], ROW['version'])
            with self.assertRaises(updates.DriverError):
                job.install([key], Mock())
            self.assertEqual(apply.call_count, 1)

    def test_windows_service_failure_preserves_packages_but_cancellation_stops(self):
        with patch.object(updates, '_search', side_effect=updates.DriverError('Offline')) as search, \
                patch.object(packages.device_inventory, 'devices', return_value=[DEVICE]), \
                patch.object(packages.catalog, 'compare', return_value=([(ROW.copy(), DEVICE)], False)):
            results = updates.DriverUpdates().scan()
            self.assertTrue(results['windowsUnavailable'])
            self.assertEqual(results['catalog'][0]['version'], '1.3.0.0')
            self.assertTrue(results['catalog'][0]['key'])
            search.side_effect = updates.Cancelled('Stopped')
            with self.assertRaises(updates.Cancelled):
                updates.DriverUpdates().scan()

    def test_reject_ambiguous_devices_older_packages_and_unbound_versions(self):
        self.assertIsNone(packages.source(dict(ROW, version='1.0.0.0'), DEVICE))
        self.assertIsNone(packages.source(ROW, dict(DEVICE, problem=10)))
        with patch.object(packages.device_inventory, 'devices', return_value=[DEVICE, dict(DEVICE, instance='two')]):
            with self.assertRaises(packages.PackageError):
                packages._validate(DEVICE)

    def test_reject_wrong_download_or_bad_paths(self):
        with tempfile.TemporaryDirectory() as d, patch.object(packages, 'HTTPSConnection') as conn:
            response = conn.return_value.getresponse.return_value
            response.status = 200
            response.getheader.return_value = '3'
            response.read.side_effect = [b'bad', b'']
            with self.assertRaisesRegex(packages.PackageError, 'verification'):
                packages._download(('https://example.invalid/test.cab', 'sha256', bytes(32)), Path(d), Mock())
            for name in ('../hidden', r'..\hidden', '/file', 'file:stream', r'C:\file', 'x/./file'):
                with self.assertRaises(packages.PackageError):
                    packages._output(Path(d), name)
            (Path(d) / 'x.inf').write_text('Class=Bluetooth\nDriverVer=01/06/2026,1.3.0.0\nx=i,USB\\VID_8087&PID_3210')
            with self.assertRaisesRegex(packages.PackageError, 'no matching driver'):
                packages._matching_inf(Path(d), DEVICE, ROW['version'])

    def test_realtek_padded_inf_matches_only_the_exact_numeric_version_and_device(self):
        model = r'PCI\VEN_10EC&DEV_8168&SUBSYS_03141B21'
        device = dict(DEVICE, hardware=[model + '&REV_15', model], provider='Realtek', kind='Net')
        target = '1168.26.50.2025'
        data = 'Class = Net\nDriverVer = 07/10/2025,1168.026.50.2025\nx=i,' + device['hardware'][0]
        with tempfile.TemporaryDirectory() as folder, patch.object(packages, '_verify_inf') as verify:
            root = Path(folder)
            inf = root / 'rt68cx21x64.inf'
            inf.write_text(data, encoding='utf-16')
            self.assertEqual(packages._matching_inf(root, device, target), inf)
            verify.assert_called_once_with(inf)
            for other in ('1168.26.5.2025', '1168.26.50', '1168.26.50.2025.0', target + 'x'):
                with self.assertRaisesRegex(packages.PackageError, 'no matching driver'):
                    packages._matching_inf(root, device, other)
            for content in (data.replace('REV_15', 'REV_16'), data.replace('Net', 'Display'),
                            data.replace('026', '26a'), data + '\nDriverVer=07/11/2025,1.2.3.4'):
                inf.write_text(content)
                with self.assertRaisesRegex(packages.PackageError, 'no matching driver'):
                    packages._matching_inf(root, device, target)
            inf.write_text(data)
            (root / 'second.inf').write_text(data)
            with self.assertRaisesRegex(packages.PackageError, 'Several drivers'):
                packages._matching_inf(root, device, target)
            self.assertEqual(verify.call_count, 1)

    def test_rejected_inf_still_shows_successful_download(self):
        job = updates.DriverUpdates()
        job._choices['update'] = dict(ROW, package='catalog'), DEVICE

        def reject(row, device, report):
            report('Verifying the driver', download='verifying')
            raise packages.PackageError('No match')

        with patch.object(packages, 'prepare', side_effect=reject), patch.object(packages, 'install') as install:
            result = job.install(['update'], Mock())
        self.assertEqual(result['driverProgress'], [dict(download='downloaded', install='failed', detail='No match')])
        install.assert_not_called()

    def test_download_reports_received_bytes_without_guessing_unknown_sizes(self):
        for size in ('10', None):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as d, \
                    patch.object(packages, 'HTTPSConnection') as conn:
                response = conn.return_value.getresponse.return_value
                response.status = 200
                response.getheader.return_value = size
                response.read.side_effect = [b'123', b'4567890', b'']
                report = Mock()
                location = ('https://example.invalid/test.cab', 'sha256', hashlib.sha256(b'1234567890').digest())
                packages._download(location, Path(d), report)
                self.assertEqual([c.kwargs['percent'] for c in report.call_args_list if 'percent' in c.kwargs],
                                 [30, 100] if size else [])

    def test_temporary_download_errors_recover_without_using_partial_files(self):
        location = ('https://example.invalid/test.cab', 'sha256', hashlib.sha256(b'1234').digest())
        for error in (ConnectionResetError(), b'', 503):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as d, \
                    patch.object(packages, 'HTTPSConnection') as conn, patch.object(packages.time, 'sleep'):
                interrupted = Mock(status=error if isinstance(error, int) else 200)
                complete = Mock(status=200)
                interrupted.getheader.return_value = complete.getheader.return_value = '4'
                interrupted.read.side_effect = [b'12', error]
                complete.read.side_effect = [b'1234', b'']
                conn.return_value.getresponse.side_effect = [interrupted, complete]
                report = Mock()
                folder = Path(d) / 'stage'
                folder.mkdir()
                self.assertEqual(packages._acquire(location, folder, report).read_bytes(), b'1234')
                self.assertEqual(conn.call_count, 2)
                self.assertIn('retrying', [call.kwargs.get('download') for call in report.call_args_list])

    def test_catalog_timeout_recovers_before_a_single_download(self):
        with patch.object(packages, '_staging', side_effect=tempfile.TemporaryDirectory), \
                patch.object(packages, '_validate'), patch.object(packages.time, 'sleep'), \
                patch.object(packages, '_location', side_effect=[TimeoutError(), 'verified']) as lookup, \
                patch.object(packages, '_acquire', return_value=Path('driver.cab')) as acquire, \
                patch.object(packages, '_extract'), patch.object(packages, '_matching_inf'):
            with packages.prepare(ROW, DEVICE, Mock()):
                pass
            self.assertEqual(lookup.call_count, 2)
            acquire.assert_called_once()
            self.assertEqual(acquire.call_args.args[0], 'verified')

    def test_download_retries_stop_and_never_relax_verification(self):
        location = ('https://example.invalid/test.cab', 'sha256', hashlib.sha256(b'1234').digest())
        for status, calls in ((200, 1), (403, 1), (503, 3)):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as d, \
                    patch.object(packages, 'HTTPSConnection') as conn, patch.object(packages.time, 'sleep'):
                response = conn.return_value.getresponse.return_value
                response.status = status
                response.getheader.return_value = '4'
                response.read.side_effect = [b'4321', b'']
                folder = Path(d) / 'stage'
                folder.mkdir()
                with self.assertRaises(packages.PackageError):
                    packages._acquire(location, folder, Mock())
                self.assertEqual(conn.call_count, calls)
                self.assertFalse(list((Path(d) / 'TechLoungeDriverCache').iterdir()))

    def test_six_selections_keep_independent_results_on_unexpected_errors(self):
        job = updates.DriverUpdates()
        keys = ['bluetooth', 'wifi', 'mei', 'ethernet', 'graphics', 'gpio']
        for key in keys:
            job._choices[key] = dict(ROW, package='catalog', reference=key), dict(DEVICE, instance=key)

        def prepare(row, device, report):
            if device['instance'] == 'wifi':
                raise RuntimeError('private path')
            return nullcontext(Path('driver.inf'))

        def install(row, device, report, backup, payload):
            key = device['instance']
            report('Installing', install='installing')
            if key == 'mei':
                raise RuntimeError('private path')
            if key == 'ethernet':
                return None
            return {'installed': True, 'reboot': key == 'bluetooth'}

        with patch.object(packages.device_inventory, 'devices', return_value=[]), \
                patch.object(packages, 'prepare', side_effect=prepare) as stage, \
                patch.object(packages, 'install', side_effect=install) as apply:
            result = job.install(keys, Mock())
        self.assertEqual(stage.call_count, 6)
        self.assertEqual([c.args[1]['instance'] for c in apply.call_args_list],
                         ['bluetooth', 'mei', 'ethernet', 'gpio', 'graphics'])
        self.assertEqual([r['install'] for r in result['driverProgress']],
                         ['installed', 'failed', 'unconfirmed', 'unconfirmed', 'installed', 'installed'])
        self.assertEqual([bool(k) for k in result['retryKeys']], [False, True, False, False, False, False])
        self.assertTrue(result['reboot'])
        self.assertEqual(result['installedCount'], 3)
        self.assertNotIn('private path', str(result))

    def test_late_confirmation_matches_only_the_original_device_and_target(self):
        job = updates.DriverUpdates()
        keys = ['late', 'wrong', 'broken', 'current']
        for key in keys:
            job._choices[key] = dict(ROW, package='catalog'), dict(DEVICE, instance=key)
        new = dict(DEVICE, version=ROW['version'])
        current = [dict(new, instance='late'), dict(new, instance='wrong', hardware=['different']),
                   dict(new, instance='broken', problem=10), dict(DEVICE, instance='current')]
        pending = {'installed': False, 'unconfirmed': True, 'message': 'Windows is reconnecting.'}
        with patch.object(packages, 'prepare', return_value=nullcontext(Path('driver.inf'))), \
                patch.object(packages, 'install', return_value=pending) as apply, \
                patch.object(packages.device_inventory, 'devices', return_value=current) as read:
            result = job.install(keys, Mock())
        self.assertEqual(apply.call_count, 4)
        read.assert_called_once()
        self.assertEqual([r['install'] for r in result['driverProgress']],
                         ['installed', 'unconfirmed', 'unconfirmed', 'unconfirmed'])
        self.assertNotIn('detail', result['driverProgress'][0])
        self.assertEqual(result['installedCount'], 1)
        self.assertFalse(any(result['retryKeys']))

    def test_inventory_read_error_recovers_but_changed_device_still_stops(self):
        with patch.object(packages.device_inventory, 'devices',
                          side_effect=[OSError(), [DEVICE], [dict(DEVICE, version='2.0.0.0')]]) as read, \
                patch.object(packages.time, 'sleep'):
            self.assertEqual(packages._validate(DEVICE), DEVICE['hardware'][0])
            with self.assertRaises(packages.PackageError):
                packages._validate(DEVICE)
            self.assertEqual(read.call_count, 3)

    def test_progress_tracks_selection_order_and_retains_final_outcomes(self):
        for failure in ('download', 'install', 'restart', None):
            with self.subTest(failure=failure):
                job = updates.DriverUpdates()
                keys = ['graphics', 'first', 'second']
                for key in keys:
                    job._choices[key] = dict(ROW, package='intel', reference=key), dict(DEVICE, instance=key)
                def prepare(row, device, report):
                    report('Downloading', download='downloading', percent=32)
                    if device['instance']=='second' and failure=='download':
                        raise packages.PackageError('Invalid package')
                    report('Checking', download='verifying')
                    return nullcontext(Path('example.inf'))

                def install(row, device, report, backup, payload):
                    report('Installing', install='installing')
                    if device['instance']=='second':
                        return {'installed': failure != 'install', 'reboot': failure=='restart'}
                    return {'installed': True}

                emit = Mock()
                with patch.object(packages, 'prepare', side_effect=prepare), \
                        patch.object(packages, 'install', side_effect=install):
                    result = job.install(keys, emit)
                snapshots = [call.kwargs['driverProgress'] for call in emit.call_args_list]
                self.assertTrue(any(r[1].get('percent')==32 and r[0]['download']=='waiting'
                                    and r[2]['download']=='waiting' for r in snapshots))
                self.assertEqual(result['driverProgress'], snapshots[-1])
                self.assertEqual([r['install'] for r in snapshots[-1]], {
                    'download':['installed','installed','failed'],
                    'install':['installed','installed','failed'],
                    'restart':['installed','installed','installed'],
                    None:['installed','installed','installed']
                }[failure])
                if failure=='download':
                    self.assertEqual([r['download'] for r in snapshots[-1]], ['downloaded','downloaded','failed'])
                    self.assertFalse(any(rows[2]['install']=='installing' for rows in snapshots))
                else:
                    self.assertTrue(any(r[1]['install']=='installed' and r[2]['install']=='installing'
                                        and r[0]['install']=='waiting' for r in snapshots))

    def test_intel_graphics_is_unattended_and_verified(self):
        device = dict(DEVICE, instance='gpu', version='32.0.101.7088', kind='Display')
        row = dict(package='intel', reference='graphics', version='32.0.101.7095')
        events = []
        with patch.object(packages, '_staging', side_effect=tempfile.TemporaryDirectory), \
                patch.object(packages, '_acquire', side_effect=lambda loc, root, report: root/'download.exe'), \
                patch.object(packages, '_validate', return_value='GPU'), \
                patch.object(packages.drivers, '_verified') as signed, \
                patch.object(packages.subprocess, 'run') as launch, \
                patch.object(packages.device_inventory, 'devices', return_value=[dict(device,version=row['version'])]):
            signed.return_value.__enter__.side_effect = lambda: events.append('verified')
            def run(args, **kwargs):
                events.append('install')
                self.assertEqual(args[1:], ['-s', '--noExtras', '--doNotForceInf'])
                self.assertEqual(args[0], str(Path(kwargs['cwd'])/'download.exe'))
                self.assertEqual(kwargs['creationflags'], packages.subprocess.CREATE_NO_WINDOW)
                self.assertEqual(kwargs['stdin'], packages.subprocess.DEVNULL)
                return Mock(returncode=0)
            launch.side_effect = run
            job = updates.DriverUpdates()
            job._choices['g'] = row, device
            with patch.object(updates, '_backup_package', side_effect=events.append):
                result = job.install(['g'], Mock())
            self.assertTrue(result['ok'], result)
            self.assertEqual(events, ['verified', 'oem2.inf', 'install'])
            self.assertEqual(signed.call_args.args[1], 'Intel')
            self.assertFalse(Path(launch.call_args.kwargs['cwd']).exists())

    def test_graphics_reload_is_confirmed_after_temporary_inventory_errors(self):
        old = dict(DEVICE, instance='display', kind='Display', version='32.0.101.7088')
        new = dict(old, version='32.0.101.7095', inf='oem74.inf')
        row = dict(package='intel', reference='graphics', version=new['version'])
        readings = [OSError('device is restarting'), [], [old], [dict(new, problem=22)], [new]]
        with patch.object(packages, '_validate'), patch.object(packages, 'prepare', return_value=nullcontext(Path('gfx.exe'))), \
                patch.object(packages, '_intel_graphics', return_value={'reboot':False}) as launch, \
                patch.object(updates, '_backup_package'), patch.object(packages.time, 'sleep'), \
                patch.object(packages.device_inventory, 'devices', side_effect=readings):
            job = updates.DriverUpdates()
            job._choices['gfx'] = row, old
            result = job.install(['gfx'], Mock())
        self.assertEqual(result['driverProgress'][0]['install'], 'installed')
        self.assertEqual(result['installedCount'], 1)
        self.assertEqual(result['retryKeys'], [None])
        launch.assert_called_once()

    def test_unconfirmed_install_never_claims_a_different_or_unhealthy_device(self):
        for devices in [[], [dict(DEVICE, instance='other',version=ROW['version'])],
                        [dict(DEVICE, version=ROW['version'], problem=10)], [DEVICE]]:
            with self.subTest(devices=devices), patch.object(packages, '_validate'), \
                    patch.object(packages, 'prepare', return_value=nullcontext(Path('bt.inf'))), \
                    patch.object(packages, '_apply',return_value=False), patch.object(updates,'_backup_package'), \
                    patch.object(packages.time,'sleep'), patch.object(packages.device_inventory,'devices',return_value=devices):
                job = updates.DriverUpdates()
                job._choices['bt'] = dict(ROW, package='catalog'), DEVICE
                result = job.install(['bt'],Mock())
                self.assertFalse(result['ok'])
                self.assertEqual(result['driverProgress'][0]['install'], 'unconfirmed')
                self.assertIn('Windows',result['driverProgress'][0]['detail'])
                self.assertFalse(any(result['retryKeys']))

    def test_bad_signature_never_reaches_backup_or_setup(self):
        row = dict(package='intel', reference='graphics', version='32.0.101.7095')
        job = updates.DriverUpdates()
        job._choices['g'] = row, DEVICE
        with patch.object(packages, '_staging', side_effect=tempfile.TemporaryDirectory), \
                patch.object(packages, '_acquire', return_value=Path('download.exe')), \
                patch.object(packages, '_validate'), \
                patch.object(packages.drivers, '_verified', side_effect=ValueError('Invalid')), \
                patch.object(updates, '_backup_package') as backup, patch.object(packages.subprocess, 'run') as launch:
            result = job.install('g', Mock())
            self.assertFalse(result['ok'])
            self.assertIn('verified',result['message'])
            backup.assert_not_called()
            launch.assert_not_called()

    def test_batch_prepares_all_files_and_only_installs_verified_downloads(self):
        for fail in (False, True):
            with self.subTest(fail=fail):
                job = updates.DriverUpdates()
                keys = ['wifi', 'graphics', 'bluetooth', 'ethernet', 'gpio', 'mei']
                for name in keys:
                    job._choices[name] = (dict(ROW, package='intel' if name in ('graphics','ethernet') else 'catalog',
                                               reference=name), dict(DEVICE, instance=name,
                                               kind='Net' if name in ('wifi','ethernet') else 'Other'))
                events = []
                def prepare(row, device, progress):
                    events.append(('get',device['instance']))
                    if fail and device['instance']=='graphics':
                        raise packages.PackageError('Verification failed')
                    return nullcontext(device['instance']+'.file')
                def install(row, device, report, backup, payload):
                    events.append(('apply',payload))
                    return {'installed': True, 'reboot': device['instance']=='bluetooth'}
                with patch.object(packages, 'prepare', side_effect=prepare), \
                        patch.object(packages,'install',side_effect=install):
                    result = job.install(keys, Mock())
                order = ['bluetooth','gpio','mei','wifi','ethernet','graphics']
                self.assertEqual(events[:6], [('get',name) for name in order])
                applied = order[:-1] if fail else order
                self.assertEqual(events[6:], [('apply',name+'.file') for name in applied])
                self.assertEqual(result['installedCount'], len(applied))
                self.assertEqual(result['ok'], not fail)
                self.assertTrue(result['reboot'])
                if not fail:
                    self.assertIn('6 of 6 installed', result['message'])
                    self.assertEqual(result['message'].count('Restart'), 1)
                self.assertEqual(len(job._choices), int(fail))

    def test_later_failure_is_not_mistaken_for_an_earlier_restart(self):
        job = updates.DriverUpdates()
        for key in ['one', 'two', 'three']:
            job._choices[key] = dict(ROW, package='catalog'), dict(DEVICE, instance=key)
        with patch.object(packages,'prepare',return_value=nullcontext('bt.inf')), \
                patch.object(packages,'install',side_effect=[{'installed':True, 'reboot':True},
                                                             packages.PackageError('Backup failed'),
                                                             {'installed': True}]):
            result = job.install(['one','two','three'], Mock())
        self.assertEqual([row['install'] for row in result['driverProgress']], ['installed','failed','installed'])
        self.assertTrue(result['reboot'])
        self.assertIn('Backup failed', result['driverProgress'][1]['detail'])
        key = result['retryKeys'][1]
        self.assertEqual(result['retryKeys'], [None, key, None])
        self.assertEqual(list(job._choices), [key])
        with patch.object(updates, '_search', side_effect=updates.Cancelled('Cancelled')), \
                patch.object(packages.catalog, 'compare', return_value=([],False)), \
                patch.object(packages.device_inventory, 'devices', return_value=[]):
            with self.assertRaises(updates.Cancelled):
                job.scan()
        self.assertEqual(list(job._choices), [key])
        with patch.object(packages,'prepare', return_value=nullcontext('bt.inf')), \
                patch.object(packages,'install', return_value={'installed':True}) as install:
            self.assertTrue(job.install([key], Mock())['ok'])
            self.assertEqual(install.call_args.args[1]['instance'], 'two')
            with self.assertRaises(updates.DriverError):
                job.install([key], Mock())
            install.assert_called_once()

    def test_unchanged_download_is_reused_only_after_a_fresh_digest_check(self):
        location = ('https://example.invalid/test.cab', 'sha256', hashlib.sha256(b'good').digest())
        with tempfile.TemporaryDirectory() as root, patch.object(packages, 'HTTPSConnection') as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.getheader.return_value = '4'
            response.read.side_effect = [b'good',b'',b'good',b'']
            def acquire():
                with tempfile.TemporaryDirectory(dir=root) as folder:
                    report = Mock()
                    path = packages._acquire(location, Path(folder), report)
                    self.assertEqual(path.read_bytes(), b'good')
                    return any(e.kwargs.get('reused') for e in report.call_args_list)
            self.assertFalse(acquire())
            self.assertTrue(acquire())
            self.assertEqual(connection.call_count, 1)
            saved, = Path(root).rglob('*.cab')
            saved.write_bytes(b'evil')
            self.assertFalse(acquire())
            self.assertEqual(connection.call_count, 2)
            self.assertEqual(saved.read_bytes(), b'good')

    def test_prune_only_removes_our_expired_archives(self):
        import os
        with tempfile.TemporaryDirectory() as root:
            cache = Path(root)
            old, new, unrelated = cache/('0'*64+'.cab'), cache/('1'*128+'.exe'), cache/'other.zip'
            for path in (old, new, unrelated):
                path.write_bytes(b'x')
            for path in (old, unrelated):
                os.utime(path, (1000000000, 1000000000))
            packages._prune(cache)
            self.assertEqual(set(cache.iterdir()), {new, unrelated})

    def test_intel_exit_codes_stop_without_interactive_fallback(self):
        for code, message in ((5, 'support'), (7, 'automatic'), (11, 'space'), (15, 'Close apps'),
                              (16, 'other installation'), (999, '999')):
            with self.subTest(code=code), patch.object(packages.subprocess,'run',return_value=Mock(returncode=code)) as run:
                with self.assertRaisesRegex(packages.PackageError,message):
                    packages._intel_graphics(Path('download.exe'))
                run.assert_called_once()
        for code in (2, 13, 14, 17, 18, 3010):
            with self.subTest(code=code), patch.object(packages.subprocess,'run',return_value=Mock(returncode=code)), \
                    patch.object(packages,'_validate'), patch.object(updates,'_backup_package'), \
                    patch.object(packages,'prepare',return_value=nullcontext(Path('download.exe'))), \
                    patch.object(packages.device_inventory,'devices',return_value=[dict(DEVICE,version=ROW['version'])]):
                job = updates.DriverUpdates()
                job._choices['g'] = dict(ROW, package='intel', reference='graphics'), DEVICE
                result=job.install(['g'], Mock())
                self.assertEqual(result['installedCount'], int(code != 13))
                self.assertEqual(result['reboot'], code not in (17, 18))
                self.assertEqual(result['shutdown'], code in (17, 18))
                self.assertIn('Shut down' if result['shutdown'] else 'Restart', result['message'])

    def test_backup_before_change_and_check_installed_version(self):
        events = []
        with patch.object(packages, '_staging', side_effect=tempfile.TemporaryDirectory), \
                patch.object(packages, '_acquire', return_value=Path('x.cab')), \
                patch.object(packages, '_location'), patch.object(packages, '_extract'), \
                patch.object(packages, '_matching_inf', return_value=Path('bt.inf')), \
                patch.object(packages, '_apply', side_effect=lambda *_: events.append('apply')), \
                patch.object(packages.time, 'sleep'), \
                patch.object(packages.device_inventory, 'devices', return_value=[DEVICE]):
            with packages.prepare(ROW, DEVICE, Mock()) as payload:
                result = packages.install(ROW, DEVICE, Mock(), lambda name: events.append(name), payload)
            self.assertEqual(events, ['oem2.inf', 'apply'])
            self.assertFalse(result['installed'])
