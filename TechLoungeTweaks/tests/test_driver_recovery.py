"""Recovery may highlight a fresh offer. Saved data can never start setup."""
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import driver_updates as updates
import driver_recovery as recovery
import startup_summary


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'test.json'
        self.enterContext(patch.object(startup_summary, 'cache_path', return_value=self.path))
        self.dev = dict(instance='PRIVATE-SERIAL', hardware=['HW'], version='1.0', problem=0,
                        kind='Net', provider='Example', inf='oem9.inf', description='Wireless')
        self.offer = dict(package='catalog', catalogId='unique-id', version='2.0', installed='1.0')
        self.current = self.enterContext(patch.object(updates.device_inventory, 'devices', return_value=[self.dev]))
        self.enterContext(patch.object(updates, '_search', return_value=[]))
        self.enterContext(patch.object(updates.driver_packages, 'source', return_value='catalog'))
        self.enterContext(patch.object(updates.driver_catalog, 'compare',
            side_effect=lambda rows, _: ([(dict(self.offer), d) for d in rows if d['version']=='1.0'], False)))

    def scan(self):
        job = updates.DriverUpdates()
        job.recovery = recovery.DriverRecovery()
        return job, job.scan()

    def test_restart_recovers_only_same_release_with_a_new_key(self):
        job, scan = self.scan()
        key = scan['catalog'][0]['key']
        with patch.object(updates.driver_packages, 'prepare', return_value=nullcontext('x.inf')), \
                patch.object(updates.driver_packages, 'install', return_value={'reboot':True}) as install:
            job.install([key], Mock())
            record = self.path.read_text()
            for private in (key, 'PRIVATE-SERIAL', 'unique-id'):
                self.assertNotIn(private, record)
            self.current.return_value = [self.dev, dict(self.dev, instance='other')]
            fresh, result = self.scan()
            self.assertEqual([bool(o.get('resume')) for o in result['catalog']], [True, False])
            self.assertNotEqual(key, result['catalog'][0]['key'])
            with self.assertRaises(updates.DriverError):
                fresh.install([key], Mock())
            self.offer['catalogId'] = 'replacement'
            self.assertFalse(any(r.get('resume') for r in self.scan()[1]['catalog']))
            install.assert_called_once()

    def test_interruption_reconciles_only_the_requested_version_on_a_healthy_device(self):
        recovery.DriverRecovery().remember([(self.offer, self.dev)])
        self.current.return_value = [dict(self.dev, version='2.0', problem=10)]
        self.assertEqual(self.scan()[1]['recovery']['confirmed'], 0)
        self.current.return_value = [dict(self.dev, version='2.0')]
        self.assertEqual(self.scan()[1]['recovery']['confirmed'], 1)
        self.assertFalse(self.scan()[1].get('recovery'))

    def test_bad_cache_is_ignored(self):
        self.path.write_text('{"items":[{"key":"fake"}]}')
        self.assertFalse(self.scan()[1].get('recovery'))

    def test_replaced_and_expired_packages_do_not_offer_resume(self):
        cache = recovery.DriverRecovery()
        cache.remember([(self.offer, self.dev)])
        cache.remember([(dict(self.offer, version='3.0'), self.dev)])
        _, result = self.scan()
        self.assertEqual(result['recovery']['unmatched'], 1)
        self.assertNotIn('resume', result['catalog'][0])
        now = recovery.time.time()
        with patch.object(recovery.time, 'time', return_value=now + 8 * 86400):
            self.assertFalse(self.scan()[1]['recovery'])

    def test_rollback_rechecks_before_change_and_verifies_afterwards(self):
        job, _ = self.scan()
        key = job.inventory()[0]['rollbackKey']
        with patch.object(updates, '_backup_package', return_value='saved') as backup, \
                patch.object(updates.device_inventory, 'rollback', return_value=False) as revert:
            self.current.side_effect = [[self.dev], [self.dev], [dict(self.dev, version='0.9', inf='oem5.inf')]]
            result = job.rollback(key, Mock())
            self.assertTrue(result['ok'])
            self.assertIn('0.9', result['message'])
            backup.assert_called_once_with('oem9.inf')
            revert.assert_called_once_with(self.dev['instance'])
            with self.assertRaises(updates.DriverError):
                job.rollback(key, Mock())

    def test_rollback_refuses_a_changed_or_shared_device(self):
        job, _ = self.scan()
        key = job.inventory()[0]['rollbackKey']
        self.current.return_value = [self.dev, dict(self.dev, instance='other')]
        with patch.object(updates.device_inventory, 'rollback') as revert:
            with self.assertRaises(updates.DriverError):
                job.rollback(key, Mock())
            self.assertNotIn('rollbackKey', job.inventory()[0])
            revert.assert_not_called()

    def test_graphics_can_roll_back_but_never_uninstall_or_guess_hardware(self):
        job, _ = self.scan()
        self.current.return_value = [dict(self.dev, kind='Display', problem=43)]
        row = job.inventory()[0]
        self.assertNotIn('removeKey', row)
        cancelled = OSError()
        cancelled.winerror = 1223
        with patch.object(updates, '_backup_package'), \
                patch.object(updates.device_inventory, 'rollback', side_effect=cancelled):
            with self.assertRaisesRegex(updates.DriverError, 'cancelled'):
                job.rollback(row['rollbackKey'], Mock())
        self.current.return_value = [dict(self.dev, hardware=[])]
        self.assertNotIn('rollbackKey', job.inventory()[0])
