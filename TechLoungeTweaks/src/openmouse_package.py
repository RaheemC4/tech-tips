"""Extract the publisher's desktop app without executing setup or installing Bridge."""
import ctypes
from ctypes import wintypes
import hashlib
import mmap
import re
import struct
import zlib

REPO = 'OpenMouse-Project/Desktop'
EXE = 'OpenMouse Desktop.exe'
SETUP = 'OpenMouseDesktopSetup.exe'
# gpui/installer/{build.rs,src/payload.rs} embeds raw Deflate streams for
# the app and debug symbols. Accept only the known, unambiguous EXE envelope.
_HEADER = b"couldn't decompress \xc0\x02: \xc0\x00"
_TRAILER = EXE.encode('ascii')
_MAX_APP = 192 * 1024 * 1024


def check_asset(tag, url):
    if not re.fullmatch(r'v\d+\.\d+\.\d+', tag) or url != f'https://github.com/{REPO}/releases/download/{tag}/{SETUP}':
        raise ValueError('Unexpected OpenMouse release or Windows asset.')


def check_identity(path, version):
    # Read native version resources as data. Never load or run the program.
    lib = ctypes.WinDLL('version.dll', winmode=0x800)
    size = lib.GetFileVersionInfoSizeW(str(path), None)
    if not 0 < size <= 1024 * 1024:
        raise ValueError('Missing OpenMouse version information.')
    block = ctypes.create_string_buffer(size)
    if not lib.GetFileVersionInfoW(str(path), 0, size, block):
        raise ValueError('Unreadable OpenMouse version information.')
    value, length = ctypes.c_void_p(), wintypes.UINT()
    def query(key):
        if not lib.VerQueryValueW(block, key, ctypes.byref(value), ctypes.byref(length)) or not value.value:
            raise ValueError('Missing OpenMouse product information.')
        return value.value
    translation = query(r'\VarFileInfo\Translation')
    if length.value < 4:
        raise ValueError('Invalid OpenMouse product metadata.')
    lang, charset = struct.unpack('<HH', ctypes.string_at(translation, 4))
    prefix = f'\\StringFileInfo\\{lang:04x}{charset:04x}\\'
    for key, expected in [('ProductName','OpenMouse Desktop'), ('CompanyName','OpenMouse Project'), ('ProductVersion',version)]:
        address = query(prefix + key)
        if length.value != len(expected)+1 or ctypes.wstring_at(address, len(expected)) != expected:
            raise ValueError('OpenMouse product or version differs from the release.')


def unpack(archive, destination, version, cancel):
    """Called only after the complete GitHub asset SHA-256 has been verified."""
    destination.mkdir(exist_ok=True)
    path = destination / EXE
    digest = hashlib.sha256()
    with archive.open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        start = data.find(_HEADER)
        if start < 0 or data.rfind(_HEADER) != start:
            raise ValueError('OpenMouse setup format changed. Keeping the current version.')
        data.seek(start + len(_HEADER))
        decoder = zlib.decompressobj(-zlib.MAX_WBITS)
        with path.open('xb') as out:
            while not decoder.eof:
                if cancel.is_set():
                    raise InterruptedError('Update cancelled.')
                chunk = decoder.unconsumed_tail or data.read(256 * 1024)
                if not chunk:
                    raise ValueError('Incomplete OpenMouse payload.')
                part = decoder.decompress(chunk, 1024 * 1024)
                if out.tell() + len(part) > _MAX_APP:
                    raise ValueError('OpenMouse app exceeds the extraction limit.')
                digest.update(part)
                out.write(part)
        if not (decoder.unused_data + data.read(len(_TRAILER))).startswith(_TRAILER):
            raise ValueError('Unexpected OpenMouse payload boundary.')
    with path.open('rb') as exe:
        header = exe.read(64)
        if len(header) < 64 or header[:2] != b'MZ':
            raise ValueError('OpenMouse application is missing.')
        exe.seek(int.from_bytes(header[60:], 'little'))
        if exe.read(6) != b'PE\0\0\x64\x86':
            raise ValueError('Expected the x64 OpenMouse application.')
    check_identity(path, version.lstrip('v'))
    return digest.hexdigest()

