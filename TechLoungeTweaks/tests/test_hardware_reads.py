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
    def test_direct_disk_and_network_queries_show_only_mounted_and_active_items(self):
        disks = [{'Model': 'Example', 'Size': 2**40, 'Partitions': 3}]
        physical = [{'FriendlyName': 'Example', 'MediaType': 4, 'BusType': 17, 'HealthStatus': 0}]
        volumes = [{'DriveLetter': None}, {'DriveLetter': 'D', 'SizeRemaining': 5*2**30,
                    'FileSystemLabel': '', 'Size': 2**40, 'FileSystem': 'NTFS'}]
        up = dict(Name='Wi-Fi', InterfaceDescription='Adapter', InterfaceOperationalStatus=1,
                  NetworkAddresses=['00112233aAbB'], TransmitLinkSpeed=2500000000,
                  DriverVersionString='5.4.3.2', Hidden=False)
        with patch('sysinfo.read_wmi', side_effect=[physical, volumes, [
                up, dict(up, Hidden=True), dict(up, InterfaceOperationalStatus=2)]]), \
                patch('sysinfo.ps', side_effect=AssertionError('unexpected shell')):
            disk, volume = map(dict, sysinfo.storage(disks))
            self.assertEqual([disk[key] for key in ('Type','Bus','Health')], ['SSD','NVMe','Healthy'])
            self.assertEqual((volume['Volume'],volume['Free']), ('D:', '5.0 GB'))
            self.assertEqual(list(map(dict, sysinfo.network())), [{'Name':'Wi-Fi','Adapter':'Adapter',
                'MAC address':'00-11-22-33-AA-BB','Link speed':'2.5 Gbps','Driver':'5.4.3.2'}])

    def test_failed_storage_provider_keeps_the_available_fields(self):
        with patch('sysinfo.read_wmi', side_effect=[OSError(), [{'DriveLetter':'E','FileSystemLabel':'Work'}], OSError()]), \
                patch('sysinfo.ps', side_effect=[(0,'{"FriendlyName":"A","MediaType":"HDD","HealthStatus":"Warning"}'),
                                                (0,'{"Name":"Virtual","LinkSpeed":"1 Gbps"}')]):
            disk, volume = map(dict, sysinfo.storage([{'Model':'A'}]))
            self.assertEqual((disk['Health'], volume['Volume']), ('Warning', 'E:  Work'))
            self.assertEqual(dict(sysinfo.network()[0])['Link speed'], '1 Gbps')

    def test_firmware_query_isolates_unavailable_fields(self):
        data = {'Win32_BaseBoard':[{'Product':'Test board'}],
                'Win32_Processor':[{'Name':'CPU model','VirtualizationFirmwareEnabled':True}],
                'Win32_BIOS':[{'SMBIOSBIOSVersion':'v8','ReleaseDate':'20260106130506.0'}],
                'Win32_ComputerSystem':[{'TotalPhysicalMemory': 2**35}],
                'Win32_PhysicalMemory':[{'ConfiguredClockSpeed':6000,'Speed':5200}]}
        with patch('sysinfo.read_wmi', side_effect=lambda table,*args:data.get(table,[])), \
                patch('biosinfo.reg_get',return_value=2), patch('biosinfo.ps',return_value=(1,'unavailable')) as shell:
            result = dict(biosinfo.collect())
        self.assertEqual(shell.call_count, 1)
        self.assertEqual(result['BIOS version'],'v8 06/01/2026')
        self.assertEqual(result['Memory'],'32.0 GB @ 6000 MT/s')
        self.assertEqual(result['Virtualization (VT-x/SVM)'],'Enabled in firmware')
        self.assertEqual(result['Secure Boot'],'Unknown')
        self.assertEqual(result['TPM'],'Unknown')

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
