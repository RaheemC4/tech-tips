"""Small x64 binding to NVIDIA's public Driver Settings API (nvapi.h, pack 4)."""
import ctypes as c
import functools
from contextlib import contextmanager

U32, Handle = c.c_uint32, c.c_void_p
Text = c.c_wchar * 2048


class Application(c.Structure):
    _fields_ = [('version', U32), ('predefined', U32), ('name', Text),
                ('friendly', Text), ('launcher', Text)]


class Profile(c.Structure):
    _fields_ = [('version', U32), ('name', Text), ('support', U32),
                ('predefined', U32), ('apps', U32), ('settings', U32)]


class Setting(c.Structure):
    _pack_ = 4
    _fields_ = [('version', U32), ('name', Text), ('id', U32), ('type', U32),
                ('location', U32), ('predefined', U32), ('valid', U32),
                ('factory', c.c_byte * 4100), ('value', U32), ('padding', c.c_byte * 4096)]


def struct(kind):
    return kind(version=c.sizeof(kind) | (1 << 16))


@functools.lru_cache(maxsize=1)
def interface():
    # System32 only, never the app folder or the working directory.
    dll = c.CDLL('nvapi64.dll', winmode=0x800)
    query = dll.nvapi_QueryInterface
    query.argtypes, query.restype = (U32,), Handle
    init = query(0x0150e828)
    if not init or c.CFUNCTYPE(c.c_int)(init)() != 0:
        raise OSError('NVIDIA driver unavailable.')
    return query


def call(op, *args, missing=None):
    address = interface()(op)
    if not address:
        raise OSError('Update the NVIDIA driver to use this control.')
    fn = c.CFUNCTYPE(c.c_int, *(type(x) for x in args))(address)
    status = fn(*args)
    if status and status != missing:
        raise OSError(f'NVIDIA rejected the operation ({status}). Reload the profile and check driver support.')
    return status == 0


@contextmanager
def session():
    handle = Handle()
    call(0x0694d52e, c.pointer(handle))
    try:
        call(0x375dbd6b, handle)
        yield Driver(handle)
    finally:
        call(0xdad9cff8, handle)


class Driver:
    def __init__(self, handle):
        self.handle = handle
        self.profile = Handle()

    def select(self, exe, create=False):
        h, p = self.handle, self.profile
        info = struct(Profile)
        app = struct(Application)
        if exe and call(0xeee566b2, h, c.c_wchar_p(exe), c.pointer(p), c.pointer(app), missing=-166):
            if app.name.casefold() != exe.casefold():
                raise OSError('Ambiguous NVIDIA application name.')
        elif exe and create:
            info.name = 'Tech Lounge - ' + exe
            call(0xcc176068, h, c.pointer(info), c.pointer(p))
            app.name = exe
            call(0x4347a9de, h, p, c.pointer(app))
        else:
            call(0xda8466a0, h, c.pointer(p))
            if exe:
                return None, 0
        call(0x61cd6fd6, h, p, c.pointer(info))
        return info.name, info.apps

    def read(self, sid):
        row = struct(Setting)
        if not call(0x73bf8338, self.handle, self.profile, U32(sid), c.pointer(row), missing=-160):
            # A known setting can have no explicit or inherited DWORD.
            if call(0xd61cbe6e, U32(sid), Text(), missing=-160):
                return None, False
            return None
        if row.type != 0:
            raise OSError('Unexpected NVIDIA setting type.')
        return row.value, not row.location and not row.predefined

    def write(self, sid, value):
        if value is None:
            call(0x53f0381e, self.handle, self.profile, U32(sid))
        else:
            row = struct(Setting)
            row.id, row.value = sid, value
            call(0x577dd202, self.handle, self.profile, c.pointer(row))

    def save(self):
        call(0xfcbc7e14, self.handle)
