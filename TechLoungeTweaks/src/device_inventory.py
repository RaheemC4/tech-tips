"""Read the Windows device tree on demand without starting WMI or a helper."""
import ctypes as c
import datetime
import time
import uuid
from collections import Counter
from ctypes import byref, POINTER
from functools import cache


class _Device(c.Structure):
    _fields_ = [('size', c.c_uint32), ('guid', c.c_ubyte * 16),
                ('devinst', c.c_uint32), ('reserved', c.c_void_p)]


class _Property(c.Structure):
    _fields_ = [('guid', c.c_ubyte * 16), ('pid', c.c_uint32)]


def _key(guid, pid):
    return _Property((c.c_ubyte * 16).from_buffer_copy(uuid.UUID(guid).bytes_le), pid)


# devpkey.h. Read the driver date as a FILETIME, independent of display locale.
_DEVICE = 'a45c254e-df1c-4efd-8020-67d146a850e0'
_DRIVER = 'a8b865dd-2e3d-4094-ad97-e593a70c75d6'
_KEYS = {
    'description': _key(_DEVICE, 2), 'hardware': _key(_DEVICE, 3), 'compatible': _key(_DEVICE, 4),
    'kind': _key(_DEVICE, 9), 'name': _key(_DEVICE, 14),
    'problem': _key('4340a6c5-93fa-4706-972c-7b648008a5a7', 3),
    'date': _key(_DRIVER, 2), 'version': _key(_DRIVER, 3),
    'inf': _key(_DRIVER, 5), 'provider': _key(_DRIVER, 9),
}
_CATEGORIES = {
    'Graphics': 'Display', 'Audio': 'MEDIA AudioEndpoint AudioProcessingObject MidiEndpoint',
    'Network': 'Net Bluetooth', 'Storage': 'HDC SCSIAdapter DiskDrive Volume VolumeSnapshot EhStorSilo',
    'Accessories': 'Mouse Keyboard USB USBDevice HIDClass Monitor PrintQueue Ports Camera Image',
}
_GROUP = {k.casefold(): group for group, kinds in _CATEGORIES.items() for k in kinds.split()}


@cache
def _api():
    lib = c.WinDLL('setupapi', use_last_error=True)
    handle, uint = c.c_void_p, c.c_uint32
    node, size = POINTER(_Device), POINTER(uint)
    for name, result, params in (
        ('SetupDiGetClassDevsW', handle, (handle, c.c_wchar_p, handle, uint)),
        ('SetupDiEnumDeviceInfo', c.c_int, (handle, uint, node)),
        ('SetupDiGetDevicePropertyW', c.c_int, (handle, node, POINTER(_Property), size, handle, uint, size, uint)),
        ('SetupDiGetDeviceInstanceIdW', c.c_int, (handle, node, c.c_wchar_p, uint, size)),
        ('SetupDiDestroyDeviceInfoList', c.c_int, (handle,)),
    ):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, params
    return lib


def _decode(kind, raw):
    if kind in (18, 0x2012):  # STRING, STRING_LIST
        text = raw.decode('utf-16-le', errors='replace').rstrip('\0')
        return text if kind == 18 else [x.upper() for x in text.split('\0') if x]
    if kind == 0x1003:  # DEVPROP_TYPE_BINARY
        return raw
    if kind in (3, 17) and len(raw) == 1:  # BYTE or BOOLEAN
        return raw[0] if kind == 3 else bool(raw[0])
    if kind == 7 and len(raw) == 4:
        return int.from_bytes(raw, 'little')
    if kind == 16 and len(raw) == 8:
        ticks = int.from_bytes(raw, 'little')
        if 0 < ticks < 2650467744000000000:
            return str(datetime.date(1601, 1, 1) + datetime.timedelta(days=ticks // 864000000000))
    return None


def devices(*, include_disconnected=False, extra_keys=None):
    """Internal records only. Never export device instance or hardware IDs to the UI."""
    api = _api()
    # A disconnected device can still depend on a package being removed.
    handle = api.SetupDiGetClassDevsW(None, None, None, 0x04 if include_disconnected else 0x06)
    if handle in (None, c.c_void_p(-1).value):
        raise c.WinError(c.get_last_error())
    try:
        data = _Device(c.sizeof(_Device))
        ident = c.create_unicode_buffer(4096)
        buf = c.create_string_buffer(4096)
        size, kind = c.c_uint32(), c.c_uint32()
        results = []
        index = 0
        while api.SetupDiEnumDeviceInfo(handle, index, byref(data)):
            index += 1
            if not api.SetupDiGetDeviceInstanceIdW(handle, byref(data), ident, len(ident), byref(size)):
                raise c.WinError(c.get_last_error())
            key = ident.value.upper()
            if key == 'HTREE\\ROOT\\0':
                continue
            row = {'instance': key}
            keys = _KEYS if not extra_keys else {**_KEYS, **extra_keys(key)}
            for field, prop in keys.items():
                while not api.SetupDiGetDevicePropertyW(handle, byref(data), byref(prop), byref(kind),
                                                       buf, len(buf), byref(size), 0):
                    error = c.get_last_error()
                    if error == 122 and len(buf) < size.value <= 1048576:
                        buf = c.create_string_buffer(size.value)
                        continue
                    if field in _KEYS and error not in (1168, 13):  # optional or invalid property
                        raise c.WinError(error)
                    break
                else:
                    value = _decode(kind.value, buf[:size.value])
                    if value is not None:
                        row[field] = value
            results.append(row)
        if c.get_last_error() != 259:  # ERROR_NO_MORE_ITEMS
            raise c.WinError(c.get_last_error())
        return results
    finally:
        api.SetupDiDestroyDeviceInfoList(handle)


def rollback(instance):
    """Use Windows' own rollback choice and confirmation, never an arbitrary INF."""
    api = _api()
    handle = api.SetupDiGetClassDevsW(None, None, None, 0x06)
    if handle in (None, c.c_void_p(-1).value):
        raise c.WinError(c.get_last_error())
    try:
        info = _Device(c.sizeof(_Device))
        lookup = api.SetupDiOpenDeviceInfoW
        lookup.argtypes = [c.c_void_p, c.c_wchar_p, c.c_void_p, c.c_uint32, POINTER(_Device)]
        if not lookup(handle, instance, None, 0, byref(info)):
            raise c.WinError(c.get_last_error())
        revert = c.WinDLL('newdev', winmode=0x800, use_last_error=True).DiRollbackDriver
        revert.argtypes = [c.c_void_p, POINTER(_Device), c.c_void_p, c.c_uint32, POINTER(c.c_int)]
        reboot = c.c_int()
        if not revert(handle, byref(info), None, 0, byref(reboot)):
            error = c.get_last_error()
            if error == 259:  # ERROR_NO_MORE_ITEMS, no previous driver
                return None
            raise c.WinError(error)
        return bool(reboot.value)
    finally:
        api.SetupDiDestroyDeviceInfoList(handle)


def devices_for_update():
    """An adapter reset can briefly disrupt even an unrelated device read."""
    for delay in (.25, .75):
        try:
            return devices()
        except OSError:
            time.sleep(delay)
    return devices()


def device_name(row):
    return row.get('description') or row.get('name') or 'Unidentified device'


def grouped(rows):
    fields = ('kind', 'provider', 'version', 'date', 'inf', 'problem')
    counts = Counter((device_name(row), *(row.get(k) for k in fields)) for row in rows)
    result = []
    for (name, *values), count in counts.items():
        item = dict(zip(fields, values))
        kind = (item['kind'] or '').casefold()
        group = _GROUP.get(kind, 'Audio' if 'audio' in kind else 'System')
        result.append(dict(item, name=name, group=group, count=count))
    return sorted(result, key=lambda r: (r['group'] != 'Graphics', r['name'].casefold()))
