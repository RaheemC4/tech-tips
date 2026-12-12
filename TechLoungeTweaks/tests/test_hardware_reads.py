"""Read-only performance paths must preserve values and Windows fallbacks."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import biosinfo
import drivers
import sysinfo
import tweaks_engine as engine


class HardwareReadTests(unittest.TestCase):
    def test_failed_query_falls_back_to_cim_and_keeps_driver_version(self):
        payload = '{"Name":"NVIDIA GeForce RTX 4060","DriverVersion":"32.0.15.0001"}'
        with patch('sysinfo.read_wmi', side_effect=OSError('provider unavailable')), \
                patch('sysinfo.ps', return_value=(0, payload)) as shell:
            self.assertEqual(drivers.detect_gpus(),
                             [('NVIDIA GeForce RTX 4060', '32.0.15.0001', 'NVIDIA')])
            self.assertIn('Get-CimInstance Win32_VideoController', shell.call_args.args[0])

    def test_board_vendor_is_checked_even_without_system_manufacturer(self):
        with patch('sysinfo.read_wmi', side_effect=[[], [{'Manufacturer': 'Dell'}]]), \
                patch('biosinfo._ps_val', return_value='yes'):
            self.assertEqual(biosinfo.vendor_support(), (True, 'Dell BIOS WMI', r'root\dcim\sysman'))

    def test_offloads_require_both_flags_and_retry_unsupported_providers(self):
        for a, b, expected in [(0, 0, True), (1, 0, False), (0, 1, False), (1, 1, False)]:
            rows = [{'ReceiveSegmentCoalescing': a, 'PacketCoalescingFilter': b}]
            with patch('sysinfo.read_wmi', return_value=rows), \
                    patch('tweaks_engine.ps', side_effect=AssertionError('unexpected shell')):
                self.assertEqual(engine._offloads_disabled(), expected)
        with patch('sysinfo.read_wmi', return_value=[]), \
                patch('tweaks_engine.ps', return_value=(0, 'Disabled\nDisabled\n')):
            self.assertTrue(engine._offloads_disabled())

    def test_usb_only_matches_the_hub_and_retries_ambiguous_results(self):
        hubs = [{'PNPDeviceID': r'USB\HUB_A'}]
        other = {'InstanceName': r'usb\hub_b_0', 'Enable': False}
        match = {'InstanceName': r'usb\hub_a_0', 'Enable': False}
        for devices, expected in [([other], False), ([match, other], True),
                                  ([dict(match, Enable=True)], False)]:
            with patch('sysinfo.read_wmi', side_effect=[hubs, devices]), \
                    patch('tweaks_engine.ps', side_effect=AssertionError('unexpected shell')):
                self.assertEqual(engine._usb_power_disabled(), expected)
        with patch('sysinfo.read_wmi', side_effect=[hubs, [match, match]]), \
                patch('tweaks_engine.ps', return_value=(0, 'TLON')) as shell:
            self.assertFalse(engine._usb_power_disabled())
            shell.assert_called_once()
