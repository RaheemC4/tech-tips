import json
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import companion_worker as worker


class CompanionWorkerTests(unittest.TestCase):
    def test_default_requires_a_visible_first_start_and_keeps_builtin_choice(self):
        import main
        import speedtest_cli
        registry = MagicMock()
        api = main.Api.__new__(main.Api)
        registry.QueryValueEx.side_effect = [FileNotFoundError(), FileNotFoundError(),
                                             (speedtest_cli.OPT_IN, 1), ('{"id":65375}', 1), ("builtin", 1)]
        with patch('nettest.run_test', return_value={'error':'fixture'}) as run, patch.dict(sys.modules, {'winreg': registry}):
            self.assertEqual(api.speed_network(), 'first')
            registry.SetValueEx.assert_not_called()
            api.nettest(True)
            self.assertIs(run.call_args.kwargs['use_ookla'], True)
            self.assertEqual(run.call_args.kwargs['server_id'], 65375)
            self.assertEqual(registry.SetValueEx.call_args.args[-1], speedtest_cli.OPT_IN)
            api.nettest(True)
            self.assertIs(run.call_args.kwargs['use_ookla'], False)
            self.assertIsNone(run.call_args.kwargs['server_id'])
            registry.SetValueEx.assert_called_once()

    def test_tray_and_dashboard_use_same_opt_in_and_remember_the_server(self):
        import main
        import speedtest_cli
        registry = MagicMock()
        registry.QueryValueEx.side_effect = [(speedtest_cli.OPT_IN, 1), ('{"id":65375}', 1)] * 2
        result = dict(download_mbps=810, upload_mbps=720, idle_ms=5, grade='A',
                      network='ookla', download_server='BeFibre · Belper', interface='private')
        with patch('nettest.run_test', return_value=result) as run, patch.dict(sys.modules, {'winreg': registry}):
            worker.execute('connection', None, lambda _: None)
            main.Api.__new__(main.Api).nettest()
            self.assertEqual([call.kwargs["use_ookla"] for call in run.call_args_list], [True, True])
            self.assertEqual([call.kwargs["server_id"] for call in run.call_args_list], [65375, 65375])
            saved = json.loads(registry.SetValueEx.call_args.args[-1])
            self.assertEqual(saved["download_server"], 'BeFibre · Belper')
            self.assertEqual(saved["upload_server"], saved["download_server"])
            self.assertNotIn("interface", saved)

    def test_tray_and_dashboard_share_only_the_latest_complete_speed_test(self):
        import main
        result = dict(download_mbps=812.3456, upload_mbps=94.2, idle_ms=8, grade='A+',
                      download_server='Example', activities=['extra details'])
        registry = MagicMock()
        with patch('nettest.run_test', return_value=result) as run, \
                patch.dict(sys.modules, {'winreg': registry}):
            def test():
                return worker.execute('connection', None, lambda _: None)

            self.assertEqual(test()['download_mbps'], 812.35)
            registry.CreateKey.assert_called_once_with(registry.HKEY_CURRENT_USER, r'Software\TechLoungeTweaks')
            _, name, _, kind, encoded = registry.SetValueEx.call_args.args
            self.assertEqual((name, kind), ('LastSpeedTest', registry.REG_SZ))
            saved = json.loads(encoded)
            self.assertGreater(saved.pop('tested_at_ms'), 0)
            self.assertEqual(saved, dict(download_mbps=812.35, upload_mbps=94.2, idle_ms=8, grade='A+'))
            for change in ({'upload_mbps': None}, {'download_mbps': 0}, {'idle_ms': -1},
                           {'grade': '-'}, {'idle_ms': float('nan')}, {'live_fields': ['grade']},
                           {'upload_error': 'Interrupted'}, {'error': 'Offline'}):
                run.return_value = dict(result, **change)
                test()
            self.assertEqual(registry.SetValueEx.call_count, 1)
            run.return_value = dict(result, download_mbps=450)
            main.Api.__new__(main.Api).nettest()
            self.assertEqual(registry.SetValueEx.call_count, 2)
            self.assertEqual(json.loads(registry.SetValueEx.call_args.args[-1])['download_mbps'], 450)
            registry.SetValueEx.side_effect = PermissionError()
            self.assertEqual(test()['download_mbps'], 450)

    def test_only_a_new_restore_point_advances_tray_history(self):
        for rc, output, created, ok in [
            (0, 'TLT_CREATED\n', True, True),
            (0, 'WARNING: A restore point has already been created within 1440 minutes.', False, True),
            (0, 'TLT_SKIPPED\n', False, True),
            (1, 'Access denied', False, False),
            (0, '', False, False),
        ]:
            with self.subTest(output=output), patch('main.run', return_value=(rc, output)), \
                    patch('main.Api._record') as record:
                result = worker.execute('restore', None, lambda _: None)
                self.assertEqual(result['ok'], ok)
                self.assertEqual(result['created'], created)
                if created:
                    record.assert_called_once_with('Created a Windows restore point')
                else:
                    record.assert_not_called()

    def test_scan_shares_the_desktop_summary_without_the_desktop_host(self):
        summary = {'items': [{'id': 'user_temp', 'bytes': 203}], 'disk': {'free': 17}}
        with patch('cleanup.summary', return_value=summary), \
                patch.dict(sys.modules, {'main': None, 'webview': None}):
            self.assertEqual(worker.execute('scan', None, lambda _: None), summary)

    def test_driver_uses_fresh_offer_and_opens_installer(self):
        gpu = dict(name='NVIDIA', vendor='NVIDIA', latest='1', status='update', url='https://us.download.nvidia.com/test.exe')
        data = {'name':'NVIDIA', 'version':'1'}
        events = []
        with patch('main.Api.check_drivers', return_value={'gpus':[gpu]}), \
                patch('drivers.download', return_value='test.exe') as download, patch('drivers.open_installer') as launch:
            for invalid in [dict(data, url='override'), dict(data, version='2')]:
                with self.assertRaises(ValueError):
                    worker.execute('drivers', invalid, events.append)
            download.assert_not_called()
            worker.execute('drivers', data, events.append)
            self.assertEqual(download.call_args.args[:2], (gpu['url'], 'NVIDIA'))
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(launch.call_args.args, ('test.exe', 'NVIDIA'))
            launch.call_args.kwargs['status']('Unpacking NVIDIA driver…')
            self.assertEqual(events[-1]['data']['label'], 'Unpacking NVIDIA driver…')

    def test_power_listing_preserves_local_names_and_active_state(self):
        text = 'Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced) *\n'
        with patch.object(worker, 'power', return_value=text):
            self.assertEqual(worker.plans(), [{'id': '381b4222-f694-41f0-9685-ff5bb260df2e', 'name': 'Balanced', 'active': True}])

    def test_missing_ultimate_is_created_then_activated_and_checked(self):
        with patch.object(worker, 'plans', side_effect=[[{'id': 'other', 'name': 'Balanced', 'active': True}],
                         [{'id': worker.MANAGED_ULTIMATE, 'name': 'Ultimate Performance', 'active': True}]]), patch.object(worker, 'power') as power:
            result = worker.select_plan('ultimate')
            self.assertEqual([c.args[0] for c in power.call_args_list], [
                ['/duplicatescheme', worker.ULTIMATE, worker.MANAGED_ULTIMATE], ['/setactive', worker.MANAGED_ULTIMATE]])
            self.assertTrue(result['plans'][0]['active'])

    def test_existing_ultimate_is_reused(self):
        available = [{'id': 'existing', 'name': 'Ultimate Performance', 'active': True}]
        with patch.object(worker, 'plans', return_value=available), patch.object(worker, 'power') as power:
            worker.select_plan('ultimate')
            power.assert_called_once_with(['/setactive', 'existing'])

    def test_unlisted_plan_is_rejected_without_executing(self):
        with patch.object(worker, 'plans', return_value=[{'id': 'known'}]), patch.object(worker, 'power') as power:
            with self.assertRaises(ValueError): worker.select_plan('bad & command')
            power.assert_not_called()

    def test_unknown_action_is_rejected(self):
        with self.assertRaises(ValueError): worker.execute('shell', 'anything', lambda _: None)

    def test_worker_rejects_arbitrary_output_paths(self):
        self.assertEqual(worker.entry([r'C:\arbitrary.txt', 'plans', 'bnVsbA==']), 2)


if __name__ == '__main__': unittest.main()
