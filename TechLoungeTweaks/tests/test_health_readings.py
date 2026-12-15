"""Temperature readings must come from actual supported providers."""
from pathlib import Path
import subprocess
import struct
import time
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import health_readings as health


class ReadingTests(unittest.TestCase):
    def test_usage_combines_processes_per_engine_and_ignores_missing_counters(self):
        samples = [('pid_1_luid_a_phys_0_eng_0', 27), ('pid_2_luid_a_phys_0_eng_0', 19),
                   ('pid_3_luid_a_phys_0_eng_1', 31), ('pid_4_luid_b_phys_0_eng_0', 43)]
        self.assertEqual(health._busiest_engine(samples), 46)
        self.assertIsNone(health._busiest_engine([('invalid', 10), ('pid_1_luid_a', float('nan'))]))

    def setUp(self):
        self.graphics = self.enterContext(patch.object(health, '_windows_graphics', return_value=[]))
        self.optional = self.enterContext(patch.object(health, '_afterburner', return_value=None))

    def test_windows_only_without_extra_software(self):
        self.graphics.return_value = [('AMD Radeon', 41)]
        def read(table, *args):
            if table.startswith('Sensor'):
                return []
            return [dict(InstanceName=r'ACPI\ThermalZone\TZ00_0', Active=True, CurrentTemperature=3010),
                    dict(InstanceName=r'ACPI\ThermalZone\CPU0_0', Active=True, CurrentTemperature=3172)]
        with patch('sysinfo.read_wmi', side_effect=read), patch.object(health, '_nvidia') as fallback:
            data = health.read()
            self.assertEqual(data['temperatures'], [dict(name='AMD Radeon', degrees=41),
                                                    dict(name='Processor', degrees=44)])
            self.assertEqual(data['processorSource'], 'Windows CPU sensor')
            self.optional.assert_not_called()
            fallback.assert_not_called()
        with patch('sysinfo.read_wmi', return_value=read('zones')[:1]):
            self.assertIsNone(health._windows_cpu())

    def test_optional_shared_memory_must_be_fresh_valid_and_not_a_core(self):
        data = bytearray(32+1324)
        struct.pack_into('<6I', data, 0, 0x4D41484D, 0x20000, 32, 1, 1324, int(time.time()))
        struct.pack_into('<260s260s', data, 32, b'CPU temperature', b'\xb0C')
        struct.pack_into('<f12xII', data, 32+1300, 43, 0xffffffff, 128)
        self.assertEqual(health._shared_cpu(data), 43)
        self.assertIsNone(health._shared_cpu(data[:-1]))
        for offset in (0, 8, 12, 16, 20, 32+1316, 32+1320):
            broken = data.copy()
            struct.pack_into('<I', broken, offset, 0)
            self.assertIsNone(health._shared_cpu(broken))

    def test_unavailable_sensors_do_not_hide_memory(self):
        with patch.object(health, '_nvidia', side_effect=subprocess.TimeoutExpired('tool', 4)), \
                patch('sysinfo.read_wmi', side_effect=OSError):
            data = health.read()
            self.assertEqual(data['temperatures'], [])
            self.assertGreater(data['total'], 0)

    def test_filters_unrelated_and_duplicate_readings(self):
        sensors = [
            dict(Name='CPU Package', Identifier='/intelcpu/0/temperature/2', Value=48.3),
            dict(Name='GPU Core', Identifier='/gpu-nvidia/0/temperature/0', Value=99),
            dict(Name='GPU Core', Identifier='/gpu-amd/0/temperature/0', Value=44),
            dict(Name='CPU Package', Identifier='/intelcpu/0/temperature/0', Value='nan'),
            dict(Name='Temperature', Identifier='/motherboard/0/temperature/0', Value=61)]
        with patch.object(Path, 'is_file', return_value=True), \
                patch('sysinfo.read_wmi', return_value=sensors), \
                patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 0, 'Example graphics, 36.7\nSecond card, N/A\n')) as command:
            self.assertEqual(health.read()['temperatures'], [
                dict(name='Example graphics', degrees=37), dict(name='Processor', degrees=48),
                dict(name='Graphics card', degrees=44)])
            self.assertLessEqual(command.call_args.kwargs['timeout'], 4)
