"""Isolated registry and DRS tests. Never save to the installed driver."""
from contextlib import nullcontext
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch
import uuid
import winreg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import graphics_profiles as graphics
import main
import switch_history as history
import tuning
import tweak_undo
from tweaks_engine import Tweak, simple_reg, HKCU


class History(unittest.TestCase):
    def setUp(self):
        self.path = 'Software\\TLT-Checks-' + uuid.uuid4().hex
        self.enterContext(patch.object(history, 'STORE', self.path))
        self.enterContext(patch.object(tuning, 'ROOT', self.path))
        self.enterContext(patch.object(main, 'is_admin', return_value=True))
        self.addCleanup(self.clean)
        self.app = main.Api.__new__(main.Api)
        self.app._history = history
        self.app._applied = set()
        self.reopen()

    def clean(self):
        try:
            winreg.DeleteKeyEx(HKCU, self.path, winreg.KEY_WOW64_64KEY)
        except FileNotFoundError:
            pass

    def reopen(self):
        self.t = Tweak('prio_sep', 'Test', '', 'Performance', *simple_reg(HKCU, self.path, 'test', 1, 0))
        self.app._tweaks = lambda: {'prio_sep': self.t}

    def set_value(self, value):
        tweak_undo.restore_value(HKCU, self.path, 'test', (value, winreg.REG_DWORD))

    def change(self, want):
        result = self.app.toggle('prio_sep', want)
        self.assertTrue(result['ok'], result)
        return self.app.saved_tweaks()[0]

    def test_limit_and_chained_restore(self):
        for n in range(1, 14):
            row = self.change(n % 2 == 1)
            self.assertEqual(row['depth'], min(12, n))
        self.reopen()
        for i in range(12):
            row, = self.app.saved_tweaks()
            self.assertEqual(row['depth'], 12-i)
            self.assertTrue(self.app.restore_saved_tweak('prio_sep', row['id'])['ok'])
            self.assertEqual(history.snapshot(self.t), [i % 2])
        self.assertFalse(self.app.saved_tweaks())

    def test_legacy_record_survives_new_session_undo(self):
        first = self.change(True)
        saved = history.records(self.t)[0]
        del saved['session']
        tweak_undo.restore_value(HKCU, self.path, 'prio_sep', (json.dumps(saved), winreg.REG_SZ))
        self.reopen()
        self.change(False)
        self.assertTrue(self.app.bulk_tweaks('revert')['ok'])
        self.assertEqual(self.app.saved_tweaks()[0]['id'], first['id'])

    def test_competitive_rechecks_and_skips_external_edit(self):
        first = self.change(True)
        token = {'prio_sep': first['id']}
        self.assertTrue(self.app.restore_group(token, True)['ok'])
        self.assertEqual(history.snapshot(self.t), [None])
        first = self.change(True)
        self.set_value(17)
        self.assertEqual(self.app.restore_group({'prio_sep': first['id']}, True)['skipped'], ['prio_sep'])
        self.assertFalse(self.app.bulk_tweaks('revert')['ok'])
        self.assertEqual(history.snapshot(self.t), [17])
        row = tuning.report([self.t])['rows'][0]
        self.assertEqual(row['state'], 'conflict')
        self.assertEqual(row['fields'], [dict(name='test', current=17, expected=1)])
        self.assertIsNone(row['restore'])

    def test_history_must_commit_before_target(self):
        with patch.object(history, '_write', side_effect=PermissionError('read only')):
            self.assertFalse(self.app.toggle('prio_sep', True)['ok'])
        self.assertEqual(history.snapshot(self.t), [None])
        self.reopen()
        with patch('tweaks_engine._reg_set_direct') as write:
            def observed(*args):
                self.assertEqual(history.records(self.t)[0]['before'], [None])
                self.assertEqual(history.records(self.t)[0]['after'], [1])
                self.set_value(1)
            write.side_effect = observed
            self.change(True)

    def test_windows_pause_accepts_both_windows_date_formats(self):
        field = [(HKCU, self.path, 'PausedQualityDate', winreg.REG_SZ)]
        for value in ('2026-10-17 16:34:56', '2026-10-17T16:34:56Z'):
            self.assertTrue(history._valid([value], field))
        self.assertFalse(history._valid(['2026-10-17 16:34:56 trailing'], field))

    def test_tray_values_are_read_only_and_not_commands(self):
        self.change(True)
        tuning.publish([self.t])
        self.assertEqual(json.loads(tuning.setting('WatchFields')), [
            dict(key='prio_sep', machine=False, path=self.path, name='test', expected=1)])
        for n in [39, 40]:
            self.assertEqual(len(tuning.validate(dict(games=[f'g{i}.exe' for i in range(n)]))['games']), n)
        for bad in [dict(games=['a.exe']*41), dict(games=['a.exe'], apps=['Discord']),
                    dict(games=['a.exe'], apps=['obs64']), dict(games=['..\\game.exe']),
                    dict(apps=['Dropbox']), dict(monitor='yes')]:
            with self.assertRaises(ValueError):
                tuning.validate(bad)


class TestDriver:
    __test__ = False
    def __init__(self):
        self.name = None
        self.data = {0x10835002: (120, False), 0x1057EB71: (5, False)}
        self.commits = 0

    def select(self, exe, create=False):
        if create:
            self.name = 'Tech Lounge - ' + exe
        return (self.name, int(bool(self.name))) if exe else ('Base Profile', 0)

    def read(self, sid):
        return self.data.get(sid)

    def write(self, sid, value):
        self.data[sid] = (value, True) if value is not None else (120, False)

    def save(self):
        self.commits += 1


class Graphics(unittest.TestCase):
    def setUp(self):
        self.driver = TestDriver()
        self.enterContext(patch('nv_driver.session', side_effect=lambda: nullcontext(self.driver)))
        self.receipts = {}
        def receipt(key, value=None):
            if value is not None:
                self.receipts[key] = value
            return self.receipts.get(key, {})
        self.enterContext(patch.object(graphics, '_receipt', side_effect=receipt))

    def test_create_inherit_and_undo_only_matching_values(self):
        exe = 'game.exe'
        before = graphics.inspect(exe)
        self.assertIsNone(before['name'])
        self.assertEqual(graphics.apply(exe, before['revision'], {'limit': 237, 'power': 1}), 2)
        self.assertEqual(self.driver.name, 'Tech Lounge - game.exe')
        self.driver.data[0x1057EB71] = (2, True)
        with self.assertRaises(ValueError):
            graphics.apply(exe, before['revision'], {'limit': 60})
        current = graphics.inspect(exe)
        self.assertEqual(current['undo'], ['limit'])
        graphics.apply(exe, current['revision'], {}, True)
        self.assertEqual(self.driver.data, {0x10835002: (120, False), 0x1057EB71: (2, True)})

    def test_cap_bounds_and_arbitrary_setting_rejection(self):
        for n in [-1, 1, 19, 1001, 20.0, False, '60']:
            with self.assertRaises(ValueError):
                graphics.apply('', graphics.inspect('')['revision'], {'limit': n})
        for edits in [{'power': 999}, {'0xdeadbeef': 1}, {'sr': 1}]:
            with self.assertRaises(ValueError):
                graphics.apply('', graphics.inspect('')['revision'], edits)
        self.assertEqual(self.driver.commits, 0)
        for n in [0, 20, 21, 999, 1000]:
            graphics.apply('', graphics.inspect('')['revision'], {'limit': n})
            self.assertEqual(self.driver.data[0x10835002], (n, True))

    def test_model_presets_use_nvidia_values(self):
        self.driver.data[0x10E41DF3] = (6, False)
        profile = graphics.inspect('game.exe')
        self.assertEqual(profile['rows']['srModel']['options'][6], 'Preset F')
        for value in (-1, 16, 0xfffffe, 0x1000000):
            with self.assertRaises(ValueError):
                graphics.apply('game.exe', profile['revision'], {'srModel': value})
        for value in (1, 15, 0xffffff, 0):
            profile = graphics.inspect('game.exe')
            graphics.apply('game.exe', profile['revision'], {'srModel': value})
            self.assertEqual(self.driver.data[0x10E41DF3], (value, True))

    def test_refused_save_and_readback_failure(self):
        before = graphics.inspect('')
        with patch.object(self.driver, 'save', side_effect=OSError('rejected')):
            with self.assertRaises(OSError):
                graphics.apply('', before['revision'], {'limit': 90})
        with patch.object(self.driver, 'write', return_value=None):
            with self.assertRaisesRegex(OSError, 'verified'):
                graphics.apply('', graphics.inspect('')['revision'], {'limit': 80})

