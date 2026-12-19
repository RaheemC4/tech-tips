"""Cleanup deletes available files while preserving locks and scope guards."""
import ctypes
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import cleanup

class CleanupFileTests(unittest.TestCase):
    def test_delivery_uses_windows_cache_bytes_while_empty_files_are_retiring(self):
        # Windows still listed eight downloads after releasing all their data.
        states = [[dict(CacheSizeBytes=2265201431, Swarms=9)], [dict(CacheSizeBytes=0, Swarms=8)]]
        with patch('sysinfo.read_wmi', side_effect=states) as read, patch.object(cleanup, '_save_estimate'), \
                patch.object(cleanup.subprocess, 'run') as cmd, patch.object(cleanup, '_purge_dir') as purge:
            result = cleanup.clean_categories(['delivery_cache', 'delivery_cache'], None)
            self.assertEqual(result, dict(ok=True, freed='2.1 GB', skipped=0))
            read.assert_called_with('MSFT_DOCurrentStatus', 'CacheSizeBytes,Swarms',
                                    r'root\Microsoft\Windows\DeliveryOptimization')
            cmd.assert_called_once()
            args = cmd.call_args.args[0]
            self.assertTrue(args[0].endswith('powershell.exe'))
            self.assertIn('Delete-DeliveryOptimizationCache -Force', args[-1])
            self.assertNotIn('IncludePinnedFiles', args[-1])
            self.assertTrue(cmd.call_args.kwargs['check'])
            self.assertGreater(cmd.call_args.kwargs['timeout'], 0)
            purge.assert_not_called()

    def test_delivery_invalid_service_status_is_not_an_empty_cache(self):
        for rows in ([], [{}], [dict(CacheSizeBytes=None, Swarms=0)], [dict(CacheSizeBytes=-1, Swarms=1)]):
            with self.subTest(rows=rows), patch('sysinfo.read_wmi', return_value=rows), \
                    patch.object(cleanup.subprocess, 'run') as cmd, self.assertRaises(OSError):
                cleanup._clear_delivery_cache()
            cmd.assert_not_called()

    def test_delivery_rechecks_late_completion_and_reports_retained_bytes(self):
        for final in (0, 3):
            with patch.object(cleanup, '_delivery_size', side_effect=[(9, 2), (9, 2), (6, 1),
                              (final, int(bool(final))), (final, int(bool(final)))]), patch('cleanup.time.sleep'), \
                    patch.object(cleanup, '_save_estimate'), patch.object(cleanup.subprocess, 'run') as cmd:
                result = cleanup.clean_categories(['delivery_cache'], None)
                cmd.assert_called_once()
                self.assertEqual(result['freed'], '6 B' if final else '9 B')
                self.assertEqual(result['skipped'], 1 if final else 0)
                if final:
                    self.assertEqual(result['kept'], ['delivery_cache'])
                    self.assertIn('3 B', result['notice'])

    def test_delivery_failure_or_unreadable_result_never_claims_savings(self):
        with patch.object(cleanup, '_delivery_size', return_value=(123, 4)), \
                patch.object(cleanup.subprocess, 'run', side_effect=cleanup.subprocess.TimeoutExpired('test', 90)):
            self.assertEqual(cleanup._clear_delivery_cache()[:2], (0, 4))
        with patch.object(cleanup.subprocess, 'run') as cmd, patch('cleanup.time.sleep'):
            for after, expected in [(PermissionError(), (0, 4)), ((0, 0), (123, 0)), ((150, 5), (0, 5))]:
                with patch.object(cleanup, '_delivery_size', side_effect=[(123, 4)] + [after] * 4):
                    self.assertEqual(cleanup._clear_delivery_cache()[:2], expected)
            cmd.reset_mock()
            with patch.object(cleanup, '_delivery_size', return_value=(0, 0)):
                self.assertEqual(cleanup._clear_delivery_cache(), (0, 0, ''))
            cmd.assert_not_called()

    def test_shared_estimate_expires_and_cannot_change_the_scan(self):
        with tempfile.TemporaryDirectory() as folder, patch('startup_summary.cache_path', return_value=Path(folder)/'estimate.json'), \
                patch.object(cleanup, 'scan', return_value=[
                    ('Temp', 'unused', '', True, '', 1048576, 1),
                    ('Optional', 'unused', '', False, '', 524288, 1)]), patch.object(cleanup, 'drive_usage', return_value=(1, 1, 0)):
            with patch('time.time', return_value=100):
                self.assertEqual(cleanup.summary()['estimate'], '1.5 MB')
                self.assertEqual(cleanup.last_estimate(), '1.5 MB')
            with patch('time.time', return_value=401):
                self.assertIsNone(cleanup.last_estimate())
            (Path(folder)/'estimate.json').write_text('{"saved":100,"bytes":"bad"}')
            self.assertIsNone(cleanup.last_estimate())
            self.assertEqual([i['bytes'] for i in cleanup.summary()['items']], [1048576, 524288])
            cleanup._save_estimate(None)
            self.assertIsNone(cleanup.last_estimate())

    def test_scan_counts_only_eligible_files_and_skips_app_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'nested').mkdir()
            (root / 'nested' / 'ThumbCache_A').write_bytes(b'a' * 17)
            (root / 'ordinary').write_bytes(b'b' * 3)
            app = root / 'app'
            app.mkdir()
            (app / 'thumbcache_ignore').write_bytes(b'c' * 42)
            with patch.object(cleanup, 'SELF_DIRS', {os.path.normcase(str(app))}):
                self.assertEqual(cleanup._dir_size(folder), (20, 2))
                self.assertEqual(cleanup._dir_size(folder, 'thumbcache'), (17, 1))
                self.assertEqual(cleanup._dir_size(app), (0, 0))
            self.assertEqual((root / 'ordinary').read_bytes(), b'bbb')

    def test_empty_folders_do_not_repeat_ancestor_checks_or_weaken_filters(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for i in range(50):
                (root / str(i)).mkdir()
            eligible = root / "7" / "ThumbCache_A"
            eligible.write_bytes(b"abc")
            ordinary = root / "7" / "other.tmp"
            ordinary.write_bytes(b"stay")
            protected = root / "12" / "ThumbCache_B"
            protected.write_bytes(b"stay")
            with patch.object(cleanup, "SELF_DIRS", {os.path.normcase(str(protected.parent))}), \
                    patch.object(cleanup, "_unsafe_path", wraps=cleanup._unsafe_path) as verify:
                self.assertEqual(cleanup._purge_files(root, "thumbcache"), (3, 1, 1))
                self.assertLessEqual(verify.call_count, 3)
            self.assertFalse(eligible.exists())
            self.assertEqual(ordinary.read_bytes(), b"stay")
            self.assertEqual(protected.read_bytes(), b"stay")

    def test_changed_folder_and_linked_files_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "Temp"
            nested = root / "changed"
            nested.mkdir(parents=True)
            (nested / "new").write_bytes(b"stay")
            outside = Path(folder) / "outside"
            outside.write_bytes(b"protected")
            (root / "linked").hardlink_to(outside)
            with patch.object(cleanup, "_changed_folder", return_value=True):
                self.assertEqual(cleanup._purge_files(root, reviewed_at=2**63-1), (0, 2, 0))
            self.assertTrue((nested / "new").exists())
            self.assertTrue((root / "linked").exists())
            self.assertEqual(outside.read_bytes(), b"protected")

    def test_tray_validates_selection_once_and_reports_each_category(self):
        from companion_worker import execute
        events = []
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "test.tmp"
            file.write_bytes(b"test")
            with patch.object(cleanup, "_paths", return_value=[("Temp", folder, "files", True, "")]) as paths:
                with self.assertRaises(ValueError):
                    execute("clean", [folder], events.append)
                self.assertTrue(file.exists())
                paths.reset_mock()
                result = execute("clean", ["user_temp", "user_temp"], events.append)
                paths.assert_called_once()
            self.assertFalse(file.exists())
            self.assertEqual(result, {"ok": True, "freed": "4 B", "skipped": 0})
            self.assertEqual(events, [{"event": "cleanlog", "data": {"name": "Temp", "freed": "4 B", "skipped": 0}}])

    def test_unsupported_scan_retries_without_trusting_partial_sizes(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'test.tmp').write_bytes(b'abc')
            def unsupported(path, length, result):
                result[0], result[1] = 100, 30
                return 0
            with patch.object(cleanup, '_scanner', return_value=unsupported):
                self.assertEqual(cleanup._dir_size(folder), (3, 1))
            with patch.object(cleanup, '_scanner', side_effect=AssertionError('must use exclusions')):
                self.assertEqual(cleanup._dir_size(folder, 'thumbcache'), (0, 0))
                with patch.object(cleanup, 'SELF_DIRS', {os.path.normcase(str(Path(folder) / 'app'))}):
                    self.assertEqual(cleanup._dir_size(folder), (3, 1))

    def test_readonly_and_writable_files_are_deleted_locked_files_are_skipped(self):
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                                     ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
        kernel.CreateFileW.restype = ctypes.c_void_p
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            locked = root / 'locked.tmp'; locked.write_bytes(b'a' * 41)
            readonly_locked = root / 'readonly-locked.tmp'; readonly_locked.write_bytes(b'b' * 43)
            readonly = root / 'readonly.tmp'; readonly.write_bytes(b'c' * 37)
            writable = root / 'available-after-locked.tmp'; writable.write_bytes(b'd' * 23)
            os.chmod(readonly, stat.S_IREAD); os.chmod(readonly_locked, stat.S_IREAD)
            handles = []
            try:
                for path in (locked, readonly_locked):
                    handle = kernel.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)
                    self.assertNotEqual(handle, ctypes.c_void_p(-1).value)
                    handles.append(handle)
                freed, skipped = cleanup._purge_dir(folder)
                self.assertEqual((freed, skipped), (60, 2))
                self.assertFalse(readonly.exists()); self.assertFalse(writable.exists())
                self.assertTrue(locked.exists()); self.assertTrue(readonly_locked.exists())
                self.assertTrue(os.lstat(readonly_locked).st_file_attributes & stat.FILE_ATTRIBUTE_READONLY)
            finally:
                for handle in handles: kernel.CloseHandle(handle)
                for path in (readonly_locked, readonly):
                    if path.exists(): os.chmod(path, stat.S_IWRITE)
