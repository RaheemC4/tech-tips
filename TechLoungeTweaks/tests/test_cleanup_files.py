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
