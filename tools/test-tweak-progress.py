"""Exercise production bulk methods without importing Windows-changing modules."""
import ast
from pathlib import Path
import threading
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
tree = ast.parse((ROOT / 'TechLoungeTweaks/src/main.py').read_text(encoding='utf-8-sig'))
api = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Api')
methods = []
for method in api.body:
    if isinstance(method, ast.FunctionDef) and method.name in ('_bulk_targets', 'bulk', 'bulk_tweaks', '_read_tweak', '_save_tray_count'):
        if method.name != '_read_tweak':
            method.decorator_list = []
        methods.append(method)
namespace = {'tweak_undo': types.SimpleNamespace(LOCK=threading.RLock())}
fixture_class = ast.ClassDef(name='BulkFixture', bases=[], keywords=[], body=methods, decorator_list=[])
exec(compile(ast.fix_missing_locations(ast.Module(body=[fixture_class], type_ignores=[])), '<production bulk methods>', 'exec'), namespace)


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.api = namespace['BulkFixture']()
        self.forgotten = set()
        self.api._history = types.SimpleNamespace(
            forget_session=lambda tweaks, restored: self.forgotten.update(restored))
        self.values = {'first': False, 'second': False, 'other': False}
        self.trace = []
        self.records = []
        self.restarts = []
        self.reasons = []
        def record(label, states, restart=False, reasons=()):
            self.records.append((label, states))
            self.restarts.append(restart)
            self.reasons.append(list(reasons))
        self.api._record = record
        self.api._applied = set()
        self.api.RECOMMENDED_KEYS = {'first', 'second'}
        self.tweaks = {key: types.SimpleNamespace(name=key.title(), category='Privacy' if key != 'other' else 'Graphics',
            check=lambda key=key: self.values[key]) for key in self.values}
        self.api._tweaks = lambda: self.tweaks
        self.api._emit = lambda event, data: self.trace.append((event, data))

        def toggle(key, want):
            self.trace.append(('write', key))
            self.values[key] = want
            return {'ok': True, 'applied': want}
        self.api._toggle = toggle

    def test_review_respects_skipped_choices(self):
        self.values['other'] = True
        result = self.api.bulk_tweaks('recommended', False, 4, ['first'])
        self.assertTrue(result['ok'])
        self.assertEqual(self.values, {'first': True, 'second': False, 'other': True})
        self.assertEqual(result['skipped'], ['other', 'second'])
        self.assertFalse(self.api.bulk_tweaks('recommended', False, 5, ['other'])['ok'])
        self.assertFalse(self.api.bulk_tweaks('recommended', False, 5, [[]])['ok'])

    def test_each_readback_arrives_before_next_write(self):
        result = self.api.bulk('Privacy', True, 42)
        self.assertTrue(result['ok'])
        self.assertEqual(self.records, [('Tweaks · 2 of 2 verified', {'first': True, 'second': True})])
        self.assertEqual(self.trace[:4], [
            ('tweak_progress', {'operation': 42, 'key': 'first', 'phase': 'working', 'completed': 0, 'total': 2}),
            ('write', 'first'),
            ('tweak_progress', {'operation': 42, 'key': 'first', 'phase': 'verified', 'applied': True,
                'message': '', 'completed': 1, 'total': 2}),
            ('tweak_progress', {'operation': 42, 'key': 'second', 'phase': 'working', 'completed': 1, 'total': 2})])
        self.assertFalse(self.values['other'])

    def test_failed_change_is_not_reported_applied(self):
        self.api._toggle = lambda key, want: {'ok': False, 'applied': False, 'message': 'Policy blocked it'}
        result = self.api.bulk('Privacy', True, 7)
        self.assertFalse(result['ok'])
        self.assertEqual(set(result['failed']), {'first', 'second'})
        self.assertEqual(self.trace[1][1]['phase'], 'failed')
        self.assertIs(self.trace[1][1]['applied'], False)

    def test_final_readback_remains_authoritative(self):
        self.api._toggle = lambda key, want: {'ok': True, 'applied': True}
        result = self.api.bulk('Privacy', True, 9)
        self.assertFalse(result['ok'])
        self.assertIs(result['applied']['first'], False)
        self.assertEqual(self.records, [('Tweaks · 0 of 2 verified', {'first': False, 'second': False})])

    def test_restart_notice_only_for_a_verified_change_that_needs_it(self):
        self.tweaks['first'].needs_restart = True
        self.api.bulk('Graphics', True, 1)
        self.api.bulk('Privacy', True, 2)
        self.api.bulk('Privacy', True, 3)
        self.api._toggle = lambda key, want: {'ok': False, 'applied': True}
        self.api.bulk('Privacy', False, 4)
        self.assertEqual(self.restarts, [False, True, False, False])
        self.assertEqual(self.reasons, [[], ['First'], [], []])

    def test_undo_preserves_unrelated_restart_checks(self):
        self.api._applied = {'first', 'other'}
        self.values['other'] = True
        records = {('external', 'first'): True}
        undo = types.SimpleNamespace(records=records, restore=lambda: records.clear() or {})
        for tweak in self.tweaks.values():
            tweak.undo = undo
        self.assertTrue(self.api.bulk_tweaks('revert')['ok'])
        self.assertEqual(self.forgotten, {('external', 'first')})
        self.assertEqual(self.records, [('Restored this session’s tweaks', {'first': False})])

    def test_invalid_identifiers_do_not_write(self):
        for identifier in (True, 0, -1, 2147483648, '42'):
            self.assertFalse(self.api.bulk('Privacy', True, identifier)['ok'])
        self.assertEqual(self.trace, [])

    def test_recommended_and_legacy_calls_keep_scope(self):
        unrelated_reads = []
        self.tweaks['other'].check = lambda: unrelated_reads.append('other') or False
        result = self.api.bulk_tweaks('recommended', False, 12)
        self.assertTrue(result['ok'])
        self.assertEqual(result['skipped'], ['other'])
        self.assertFalse(self.values['other'])
        self.assertNotIn('other', result['applied'])
        self.assertEqual(unrelated_reads, [])
        self.assertTrue(self.api.bulk('Privacy', False)['ok'])
        self.assertFalse(self.api.bulk_tweaks('all', False, 13)['ok'])


if __name__ == '__main__':
    unittest.main()
