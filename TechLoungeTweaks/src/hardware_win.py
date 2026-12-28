
"""Read Windows link properties locally. No changes to hub, driver or power state."""
import ctypes as c
from ctypes import byref
from functools import cache
import struct
import threading
import uuid

import device_inventory as inventory

V, U, W = c.c_void_p, c.c_uint32, c.c_wchar_p
_PCI = '3ab22e31-8264-4b4e-9af5-a8d2d8e33e62'
_BUS = '4340a6c5-93fa-4706-972c-7b648008a5a7'
_BASE = {'parent': inventory._key(_BUS, 8),
         'label': inventory._key('540b947e-8b40-45bc-a8a2-6a0b894cbda2', 4),
         'where': inventory._key(inventory._DEVICE, 15),
         'panel': inventory._key('540b947e-8b40-45bc-a8a2-6a0b894cbda2', 9)}
_EXPRESS = {**_BASE, **{k: inventory._key(_PCI, i) for i, k in
                         enumerate(('gen', 'lanes', 'maxgen', 'maxlanes'), 9)}}
_USB = {**_BASE, 'driverKey': inventory._key(inventory._DEVICE, 11),
        'port': inventory._key(inventory._DEVICE, 30)}
_BT = {**_BASE, 'battery': inventory._key('104ea319-6ee2-4701-bd47-8ddbf425bbe5', 2)}


def extra_keys(key):
    if key.startswith('PCI\\'):
        return _EXPRESS
    if key.startswith('USB\\'):
        return _USB
    return _BT if key.startswith(('BTH', 'HID\\')) else _BASE


@cache
def dll(name):
    return c.WinDLL(name, use_last_error=True, winmode=0x800)


def bind(lib, name, result, *args):
    fn = getattr(dll(lib), name)
    fn.argtypes, fn.restype = args, result
    return fn


def guid(value):
    return c.create_string_buffer(uuid.UUID(value).bytes_le, 16)


def interfaces(kind):
    size = bind('cfgmgr32', 'CM_Get_Device_Interface_List_SizeW', U, V, V, W, U)
    read = bind('cfgmgr32', 'CM_Get_Device_Interface_ListW', U, V, W, V, U, U)
    n = U()
    for _ in range(3):
        if size(byref(n), kind, None, 0) or not 0 < n.value < 1048576:
            break
        buf = c.create_unicode_buffer(n.value)
        if not read(kind, None, buf, n, 0):
            return [p for p in buf[:].split('\0') if p]
    raise OSError('Device interfaces unavailable')


def _query(handle, function, length, data=b''):
    # FILE_DEVICE_USB, METHOD_BUFFERED, FILE_ANY_ACCESS. GET requests only.
    call = bind('kernel32', 'DeviceIoControl', c.c_int, V, U, V, U, V, U, V, V)
    buf, got = c.create_string_buffer(data, length), U()
    if not call(handle, (0x22 << 16) | (function << 2), buf, length if data else 0,
                buf, length, byref(got), None):
        raise c.WinError(c.get_last_error())
    return buf.raw[:got.value]


def usb_links():
    """One entry per logical port. USB2 and SuperSpeed can share a socket."""
    open_hub = bind('kernel32', 'CreateFileW', V, W, U, U, V, U, U, V)
    close = bind('kernel32', 'CloseHandle', c.c_int, V)
    find = bind('cfgmgr32', 'CM_Get_Device_Interface_PropertyW', U, W, V, V, V, V, U)
    instance = inventory._key('78c34fc8-104a-4aca-9ea4-524d52996e57', 256)
    result, incomplete = [], False
    for name in interfaces(guid('f18a0e88-c30c-11d0-8815-00a0c906bed8')):
        ident = c.create_unicode_buffer(1024)
        if find(name, byref(instance), byref(U()), ident, byref(U(c.sizeof(ident))), 0):
            incomplete = True
            continue
        h = open_hub(name, 0, 3, None, 3, 0, None)
        if h in (None, V(-1).value):
            incomplete = True
            continue
        try:
            count = struct.unpack_from('<H', _query(h, 277, 128), 4)[0]
            if not 0 < count <= 255:
                incomplete = True
                continue
            for port in range(1, count + 1):
                index = struct.pack('<I', port)
                try:
                    raw = _query(h, 274, 4096, index)
                    status = struct.unpack_from('<I', raw, 31)[0]
                except (OSError, struct.error):
                    incomplete = True
                    continue
                item = dict(hub=ident.value.upper(), port=port, status=status, speed=raw[23])
                result.append(item)
                try:
                    flags = _query(h, 279, 16, struct.pack('<III', port, 16, 4))
                    item['protocols'], item['flags'] = struct.unpack_from('<II', flags, 8)
                except (OSError, struct.error):
                    pass
                try:
                    connector = _query(h, 278, 4096, index)
                    props, _, companion = struct.unpack_from('<IHH', connector, 8)
                    item.update(external=bool(props & 1), typec=bool(props & 8), companion=companion)
                except (OSError, struct.error):
                    pass
                if status != 1:
                    continue
                try:
                    driver = _query(h, 264, 4096, index)
                    item['driverKey'] = driver[8:].decode('utf-16-le', 'replace').strip('\0')
                except OSError:
                    pass
                if raw[21] == 1 and raw[22]:
                    try:
                        # Only the active, single configuration. This is the requested
                        # current budget, never a live power measurement.
                        request = struct.pack('<IBBHHH', port, 128, 6, 0x200, 0, 9)
                        config = _query(h, 260, 21, request)[12:]
                        if len(config) == 9 and config[1] == 2 and config[5] == raw[22]:
                            item['ma'] = config[8] * (8 if item.get('flags', 0) & 1 else 2)
                    except OSError:
                        pass
        except (OSError, struct.error):
            incomplete = True
        finally:
            close(h)
    return result, incomplete


def screens():
    # Use the same Windows mode reader as the display preview, without NVAPI.
    import nv_display as display
    count, paths, _, _ = display._layout()
    for path in paths[:count]:
        source = display._info(1, path[:3], 21)
        target = display._info(2, path[5:8], 105)
        if source is None or target is None:
            continue
        name = c.wstring_at(c.addressof(target) + 36, 64).split('\0')[0]
        device = c.wstring_at(c.addressof(source) + 20, 32).split('\0')[0]
        current, choices = display._modes(device)
        connector = {0: 'VGA', 4: 'DVI', 5: 'HDMI', 6: 'Internal', 10: 'DisplayPort',
                     11: 'Embedded DisplayPort', 15: 'Miracast', 16: 'Indirect wired',
                     17: 'Indirect wireless', 18: 'DisplayPort over USB'}.get(path[9], 'Display')
        yield device, name or connector, connector, current, choices


def wifi(interface):
    """Query the existing association without scanning or reading the SSID."""
    wlan = 'wlanapi'
    handle = V()
    if bind(wlan, 'WlanOpenHandle', U, U, V, V, V)(2, None, byref(U()), byref(handle)):
        return {}
    query = bind(wlan, 'WlanQueryInterface', U, V, V, U, V, V, V, V)
    free = bind(wlan, 'WlanFreeMemory', None, V)
    def read(op):
        data, size = V(), U()
        if query(handle, guid(interface), op, None, byref(size), byref(data), None):
            return b''
        try:
            return c.string_at(data, min(1024, size.value))
        finally:
            free(data)
    try:
        info = {}
        channel = read(8)
        if len(channel) == 4:
            info['Channel'] = int.from_bytes(channel, 'little')
        # REALTIME_CONNECTION_QUALITY does not need the SSID, BSSID or a location prompt.
        data = read(19)
        if len(data) >= 24:
            phy, quality, rx, tx, multi, links = struct.unpack_from('<6I', data)
            if quality <= 100:
                info['Signal'] = f'{quality}%'
            info['Standard'] = {4:'802.11a',5:'802.11b',6:'802.11g',7:'Wi-Fi 4',
                                8:'Wi-Fi 5',10:'Wi-Fi 6 / 6E',11:'Wi-Fi 7'}.get(phy, 'Unreported')
            if rx and tx:
                info['Receive / send'] = f'{rx/1000:g} / {tx/1000:g} Mbps'
            if links and len(data)>=40:
                frequency,width,rssi=struct.unpack_from('<IIi',data,28)
                band='2.4' if 2400<=frequency<2500 else '5' if 4900<=frequency<5925 else '6' if 5925<=frequency<=7125 else None
                if band:
                    info['First band' if multi else 'Band']=band+' GHz'
                if -120<=rssi<=0:
                    info['Radio level']=f'{rssi} dBm'
                if width:
                    info['Channel width']=f'{width} MHz'
        return info
    finally:
        bind(wlan, 'WlanCloseHandle', U, V, V)(handle, None)


def request_eject(instance):
    """Request normal Windows safe removal. No force, dismount or fallback."""
    locate = bind('cfgmgr32', 'CM_Locate_DevNodeW', U, V, W, U)
    request = bind('cfgmgr32', 'CM_Request_Device_EjectW', U, U, V, V, U, U)
    node, veto = U(), U()
    if locate(byref(node), instance, 0):
        raise ValueError('Drive changed. Scan again.')
    if request(node, byref(veto), None, 0, 0):
        raise ValueError('Windows refused removal. Close open files and try again.')
    return 'Windows accepted the eject request.'


_CALLBACK = c.WINFUNCTYPE(U, V, V, U, V, U)


class Watch:
    """One short callback per PnP burst. Never run a device query in a callback."""
    def __init__(self, notify):
        self.lock = threading.Lock()
        self.notify = notify
        self.timer = None
        self.handle = V()
        self.callback = _CALLBACK(self._change)
        filt = (U * 104)(416, 2, 2)  # all device instances
        register = bind('cfgmgr32', 'CM_Register_Notification', U, V, V, _CALLBACK, V)
        if register(filt, None, self.callback, byref(self.handle)):
            raise OSError('Device notifications unavailable')

    def _change(self, *_):
        with self.lock:
            if self.notify and not self.timer:
                self.timer = threading.Timer(.65, self._fire)
                self.timer.daemon = True
                self.timer.start()
        return 0

    def _fire(self):
        with self.lock:
            self.timer = None
            notify = self.notify
        if notify:
            notify()

    def close(self):
        with self.lock:
            self.notify = None
            if self.timer:
                self.timer.cancel()
                self.timer=None
        if self.handle:
            if bind('cfgmgr32', 'CM_Unregister_Notification', U, V)(self.handle):
                raise OSError('Windows could not stop device notifications.')
            self.handle = V()
            # A ctypes bound callback keeps its owner (and lock handle) alive.
            self.callback = None


def bluetooth():
    """Read remembered classic devices only. Do not start a Bluetooth inquiry."""
    class Search(c.Structure):
        _fields_=[('size',U),('paired',U),('remembered',U),('unknown',U),('connected',U),
                  ('inquiry',U),('timeout',c.c_ubyte),('radio',V)]
    class Device(c.Structure):
        _fields_=[('size',U),('address',c.c_uint64),('kind',U),('connected',U),('remembered',U),
                  ('paired',U),('times',c.c_byte*32),('name',c.c_wchar*248)]
    params=Search(c.sizeof(Search),1,1,0,1,0)
    info=Device(c.sizeof(Device))
    first=bind('bthprops.cpl','BluetoothFindFirstDevice',V,V,V)
    next_device=bind('bthprops.cpl','BluetoothFindNextDevice',c.c_int,V,V)
    close=bind('bthprops.cpl','BluetoothFindDeviceClose',c.c_int,V)
    search=first(byref(params),byref(info))
    if not search:
        return
    try:
        while True:
            yield f'{info.address:012X}',info.name,bool(info.connected),bool(info.paired)
            if not next_device(search,byref(info)):
                break
    finally:
        close(search)


def sata(number):
    """StorageDeviceProtocolSpecificProperty, ATA IDENTIFY words 76 and 77 only."""
    if not number.isdecimal() or len(number)>5:
        return None
    open_disk=bind('kernel32','CreateFileW',V,W,U,U,V,U,U,V)
    handle=open_disk(r'\\.\PhysicalDrive'+number,0,3,None,3,0,None)
    if handle in (None,V(-1).value):
        return None
    try:
        query=bind('kernel32','DeviceIoControl',c.c_int,V,U,V,U,V,U,V,V)
        buf=c.create_string_buffer(struct.pack('<12I',50,0,2,1,0,0,40,512,0,0,0,0),560)
        got=U()
        if not query(handle,0x2d1400,buf,48,buf,len(buf),byref(got),None):
            return None
        _,_,protocol,kind,_,_,offset,length=struct.unpack_from('<8I',buf)
        if protocol!=2 or kind!=1 or offset<40 or length<512 or 8+offset+512>got.value:
            return None
        return sata_rates(*struct.unpack_from('<HH',buf,8+offset+152))
    finally:
        bind('kernel32','CloseHandle',c.c_int,V)(handle)


def sata_rates(capabilities,status):
    if capabilities in (0,65535) or status in (0,65535):
        return None
    current=(status>>1)&7
    maximum=(capabilities&14).bit_length()-1
    if 1<=current<=maximum<=3:
        return (1.5,3,6)[current-1], (1.5,3,6)[maximum-1]
