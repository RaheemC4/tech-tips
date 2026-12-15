"""One-shot readings. No service, kernel driver or monitor is started."""
import csv
from contextlib import contextmanager
import ctypes as ct
import os
from pathlib import Path
import re
import struct
import subprocess
import time


def _temperature(value):
    try:
        degrees = float(value)
        if 0 < degrees <= 150:
            return round(degrees)
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def _windows_graphics():
    """Query the display driver through Windows, including non-NVIDIA cards."""
    # Windows SDK d3dkmthk.h, D3DKMTEnumAdapters2 and D3DKMTQueryAdapterInfo.
    uint = ct.c_uint32

    class Adapter(ct.Structure):
        _fields_ = [('handle', uint), ('luid', uint * 2), ('sources', uint), ('precise', uint)]

    class Adapters(ct.Structure):
        _fields_ = [('count', uint), ('items', ct.POINTER(Adapter))]

    class Query(ct.Structure):
        _fields_ = [('handle', uint), ('kind', uint), ('data', ct.c_void_p), ('size', uint)]

    class Perf(ct.Structure):
        _fields_ = [('index', uint), ('counters', ct.c_uint64 * 5), ('fan', uint),
                    ('power', uint), ('temperature', uint), ('state', ct.c_ubyte)]

    gdi = ct.WinDLL('gdi32')
    adapters = (Adapter * 32)()
    request = Adapters(len(adapters), adapters)
    if gdi.D3DKMTEnumAdapters2(ct.byref(request)):
        return []
    cards = []
    try:
        for i, adapter in enumerate(adapters[:request.count]):
            def query(kind, data):
                info = Query(adapter.handle, kind, ct.addressof(data), ct.sizeof(data))
                return gdi.D3DKMTQueryAdapterInfo(ct.byref(info)) == 0
            perf = Perf()
            if query(62, perf) and (temp := _temperature(perf.temperature / 10)) is not None:
                name = ct.create_unicode_buffer(4096)
                label = name.value.strip() if query(65, name) else ''
                cards.append((label or f'Graphics card {i+1}', temp))
    finally:
        for adapter in adapters[:request.count]:
            gdi.D3DKMTCloseAdapter(ct.byref(uint(adapter.handle)))
    return cards


def _windows_cpu():
    # Firmware often exposes anonymous zones (TZ00, THRM). Those can
    # describe a board or case. Only use a zone explicitly named for the CPU.
    from sysinfo import read_wmi
    try:
        zones = read_wmi('MSAcpi_ThermalZoneTemperature', 'InstanceName,CurrentTemperature,Active', r'root\wmi')
    except Exception:
        return None
    values = []
    for zone in zones:
        name = str(zone.get('InstanceName') or '').split('\\')[-1]
        if zone.get('Active') and re.fullmatch(r'(?:CPU|PROC)\d*(?:_\d+)?', name, re.I):
            raw = zone.get('CurrentTemperature')
            if isinstance(raw, (int, float)) and (t := _temperature(raw / 10 - 273.15)) is not None:
                values.append(t)
    return max(values, default=None)


def _sensor_size(header):
    if len(header) < 32:
        return 0
    signature, version, start, count, stride, stamp = struct.unpack_from('<6I', header)
    if (signature != 0x4D41484D or version != 0x20000 or start != 32
            or not 0 < count <= 2048 or not 1324 <= stride <= 4096 or not -1 <= time.time()-stamp <= 15):
        return 0
    return start + count * stride


def _shared_cpu(data):
    if not data or _sensor_size(data) != len(data):
        return None
    start, _, stride = struct.unpack_from('<3I', data, 8)
    for offset in range(start, len(data), stride):
        # MSI SDK MAHM_SHARED_MEMORY_ENTRY. Exclude indexed per-core readings.
        value, index, source = struct.unpack_from('<f12xII', data, offset + 1300)
        if (index == 0xffffffff and source == 0x80 and data.startswith(b'CPU temperature\0', offset)
                and data.startswith(b'\xb0C\0', offset+260)):
            return _temperature(value)
    return None


def _afterburner():
    kernel = ct.WinDLL('kernel32')
    kernel.OpenFileMappingW.restype = kernel.MapViewOfFile.restype = ct.c_void_p
    handle = ct.c_void_p(kernel.OpenFileMappingW(4, False, 'MAHMSharedMemory'))
    if not handle:
        return None

    def copy(size):
        view = ct.c_void_p(kernel.MapViewOfFile(handle, 4, 0, 0, ct.c_size_t(size)))
        if not view:
            return b''
        try:
            return ct.string_at(view, size)
        finally:
            kernel.UnmapViewOfFile(view)
    try:
        size = _sensor_size(copy(32))
        return _shared_cpu(copy(size)) if size else None
    finally:
        kernel.CloseHandle(handle)


def _nvidia():
    tool = Path(os.environ['SystemRoot']) / 'System32' / 'nvidia-smi.exe'
    if not tool.is_file():
        return []
    result = subprocess.run([str(tool), '--query-gpu=name,temperature.gpu', '--format=csv,noheader,nounits'],
                            capture_output=True, encoding='utf-8', errors='replace', timeout=4,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        return []
    return [(name.strip(), t) for name, val in csv.reader(result.stdout.splitlines())
            if (t := _temperature(val)) is not None]


def _monitors():
    from sysinfo import read_wmi
    for namespace in (r'root\LibreHardwareMonitor', r'root\OpenHardwareMonitor'):
        try:
            rows = read_wmi("Sensor WHERE SensorType = 'Temperature'", 'Name,Value,Identifier', namespace)
        except Exception:
            continue  # Optional providers normally do not exist.
        if rows:
            return rows
    return []


def read():
    import psutil
    readings = {}
    try:
        readings.update(_windows_graphics())
    except (OSError, AttributeError):
        pass
    use_nvidia = not readings
    try:
        if use_nvidia:
            readings.update(_nvidia())
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error):
        pass
    graphics = tuple(name.casefold() for name in readings)
    if use_nvidia and readings:
        graphics += ('nvidia',)
    source = ''
    for row in _monitors():
        name = str(row.get('Name') or '')
        sensor = str(row.get('Identifier') or '').lower()
        temperature = _temperature(row.get('Value'))
        if temperature is None:
            continue
        if 'cpu/' in sensor and name in ('CPU Package', 'CPU Package (Tctl/Tdie)', 'Core (Tctl/Tdie)'):
            readings['Processor'] = temperature
            source = 'Hardware monitor'
        elif name == 'GPU Core' and 'gpu-' in sensor and not any(
                brand in sensor and any(brand in label for label in graphics)
                for brand in ('nvidia', 'amd', 'intel')):
            readings['Graphics card'] = temperature
    if 'Processor' not in readings:
        for label, get in (('Windows CPU sensor', _windows_cpu), ('MSI Afterburner', _afterburner)):
            try:
                value = get()
            except (AttributeError, OSError):
                continue
            if value is not None:
                readings['Processor'] = value
                source = label
                break
    memory = psutil.virtual_memory()
    return dict(temperatures=[dict(name=name, degrees=value) for name, value in readings.items()],
                processorSource=source,
                ram=round(memory.percent),
                available=round(memory.available / 1024**3, 1), total=round(memory.total / 1024**3, 1))


def _busiest_engine(samples):
    # Windows reports each process separately. Combine processes on the same
    # engine, then take the busiest engine across adapters.
    totals = {}
    for name, value in samples:
        _, sep, engine = name.partition('_luid_')
        if sep and 0 <= value <= 100:
            totals[engine] = totals.get(engine, 0) + value
    return min(100, round(max(totals.values()))) if totals else None


@contextmanager
def _gpu_counter():
    """Sample the Windows GPU engine counters without a resident service."""
    query, counter = ct.c_void_p(), ct.c_void_p()
    try:
        pdh = ct.WinDLL('pdh.dll')
        if (pdh.PdhOpenQueryW(None, 0, ct.byref(query)) or
                pdh.PdhAddEnglishCounterW(query, r'\GPU Engine(*)\Utilization Percentage', 0, ct.byref(counter)) or
                pdh.PdhCollectQueryData(query)):
            counter = None
    except (OSError, AttributeError):
        counter = None
    try:
        yield (pdh, query, counter) if counter else None
    finally:
        if query:
            pdh.PdhCloseQuery(query)


def _gpu_percent(handle):
    class Item(ct.Structure):
        _fields_ = [('name', ct.c_wchar_p), ('status', ct.c_uint32), ('value', ct.c_double)]

    pdh, query, counter = handle
    if pdh.PdhCollectQueryData(query):
        return None
    size, count = ct.c_uint32(), ct.c_uint32()
    buffer = None
    for _ in range(3):
        code = pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ct.byref(size), ct.byref(count), buffer)
        if not code and buffer is not None and count.value * ct.sizeof(Item) <= len(buffer):
            items = (Item * count.value).from_buffer(buffer)
            return _busiest_engine((i.name, i.value) for i in items if i.status in (0, 1) and i.name)
        if code & 0xffffffff != 0x800007D2 or not 0 < size.value <= 16 * 1024**2:  # PDH_MORE_DATA
            return None
        buffer = ct.create_string_buffer(size.value)


def snapshot(*, usage=True):
    import cleanup
    import psutil
    if usage:
        with _gpu_counter() as counter:
            cpu = round(psutil.cpu_percent(interval=.25))
            gpu = _gpu_percent(counter) if counter else None
    data = read()
    if usage:
        data.update(cpu=cpu, gpu=gpu)
    data['cleanupEstimate'] = cleanup.last_estimate()
    return data
