"""Use isolated per-test registry values, never a real Windows setting."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import uuid
import winreg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import main
import switch_history as history
import tweak_undo
from tweaks_engine import HKCU, Tweak, simple_reg, t_ink_collection


class SwitchHistoryTests(unittest.TestCase):
    def setUp(self):
        self.path = 'Software\\TLTHistoryTest-' + uuid.uuid4().hex
        self.enterContext(patch.object(history, 'STORE', self.path + '\\Records'))
        self.enterContext(patch.object(main, 'is_admin', return_value=True))
        self.addCleanup(self.remove_test_keys)

    def remove_test_keys(self):
        for suffix in (r'\InputPersonalization\TrainedDataStore', r'\InputPersonalization',
                       r'\Personalization\Settings', r'\Personalization', r'\Records', ''):
            try:
                winreg.DeleteKeyEx(HKCU, self.path + suffix, winreg.KEY_WOW64_64KEY)
            except FileNotFoundError:
                pass

    def app(self, triple=None):
        api = main.Api.__new__(main.Api)
        api._history = history
        t = Tweak('sample', 'Example', '', 'System', *(triple or simple_reg(HKCU, self.path, 'S', 1, 0)))
        api._tweaks = lambda: {'sample': t}
        api._applied = set()
        return api, t

    def test_restore_absence_after_reopen_and_reject_stale_click(self):
        app, _ = self.app()
        self.assertTrue(app.toggle('sample', True)['ok'])
        app, tweak = self.app()
        row, = app.saved_tweaks()
        self.assertFalse(app.restore_saved_tweak('sample', 'expired')['ok'])
        self.assertEqual(history.snapshot(tweak), [1])
        self.assertTrue(app.restore_saved_tweak('sample', row['id'])['ok'])
        self.assertEqual(history.snapshot(tweak), [None])
        self.assertFalse(app.restore_saved_tweak('sample', row['id'])['ok'])
        self.assertEqual(app.saved_tweaks(), [])

    def test_undo_preserves_string_type_and_rejects_invalid_history(self):
        triple = simple_reg(HKCU, self.path, 'MenuShowDelay', '20', '400', winreg.REG_SZ)
        app, tweak = self.app(triple)
        field = tweak.history_fields[0][:3]
        tweak_undo.restore_value(*field, ('350', winreg.REG_SZ))
        self.assertTrue(app.toggle('sample', True)['ok'])
        row, = self.app(triple)[0].saved_tweaks()
        self.assertTrue(app.restore_saved_tweak('sample', row['id'])['ok'])
        self.assertEqual(tweak_undo.read_value(*field), ('350', winreg.REG_SZ))
        for invalid in ([1], ['x' * 20], ['1\0'], ['400', '2']):
            self.assertFalse(history._valid(invalid, tweak.history_fields))

    def test_later_change_or_different_location_prevents_undo(self):
        app, tweak = self.app()
        app.toggle('sample', True)
        row, = app.saved_tweaks()
        other, _ = self.app(simple_reg(HKCU, self.path, 'Different', 1, 0))
        self.assertEqual(other.saved_tweaks(), [])
        tweak_undo.restore_value(*tweak.history_fields[0], (42, winreg.REG_DWORD))
        self.assertFalse(app.restore_saved_tweak('sample', row['id'])['ok'])
        self.assertEqual(history.snapshot(tweak), [42])

    def test_multi_value_failure_returns_to_post_change_values(self):
        app, tweak = self.app(t_ink_collection(self.path))
        tweak_undo.restore_value(*tweak.history_fields[0], (7, winreg.REG_DWORD))
        app.toggle('sample', True)
        row, = app.saved_tweaks()
        original = tweak_undo.restore_value
        def write(*args):
            if args[2] == 'RestrictImplicitTextCollection' and args[3] is None:
                raise OSError('Locked setting')
            original(*args)
        with patch.object(tweak_undo, 'restore_value', side_effect=write):
            self.assertFalse(app.restore_saved_tweak('sample', row['id'])['ok'])
        self.assertEqual(history.snapshot(tweak), [1, 1, 0, 0])
        self.assertTrue(app.restore_saved_tweak('sample', row['id'])['ok'])
        self.assertEqual(history.snapshot(tweak), [7, None, None, None])

    def test_session_revert_discards_its_saved_actions(self):
        app, tweak = self.app()
        app.toggle('sample', True)
        app.toggle('sample', False)
        rows = app.saved_tweaks()
        self.assertEqual(len(rows), 1)
        restored = set(tweak.undo.records)
        self.assertEqual(tweak.undo.restore(), {})
        history.forget_session([tweak], restored)
        self.assertIsNone(tweak_undo.read_value(HKCU, history.STORE, 'sample'))
