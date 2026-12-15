"""Bound file operations to one checked local Windows handle."""
from contextlib import contextmanager
import ctypes as c
import os
import stat

kernel = c.WinDLL("kernel32", use_last_error=True)
kernel.CreateFileW.argtypes = [c.c_wchar_p, c.c_uint, c.c_uint, c.c_void_p, c.c_uint, c.c_uint, c.c_void_p]
kernel.CreateFileW.restype = c.c_void_p
kernel.CloseHandle.argtypes = [c.c_void_p]
kernel.GetFinalPathNameByHandleW.argtypes = [c.c_void_p, c.c_wchar_p, c.c_uint, c.c_uint]
kernel.GetFinalPathNameByHandleW.restype = c.c_uint
for _name in ("GetFileInformationByHandleEx", "SetFileInformationByHandle"):
    getattr(kernel, _name).argtypes = [c.c_void_p, c.c_int, c.c_void_p, c.c_uint]


class BasicInfo(c.Structure):
    _fields_ = [("created", c.c_int64), ("accessed", c.c_int64), ("written", c.c_int64),
                ("changed", c.c_int64), ("attributes", c.c_uint)]

    def newer_than(self, stamp_ns):
        # ChangeTime includes renames. Creation and last-write times survive a move.
        return max(self.changed, self.written, self.created) > stamp_ns // 100 + 116444736000000000


class StandardInfo(c.Structure):
    _fields_ = [("allocated", c.c_int64), ("size", c.c_int64), ("links", c.c_uint),
                ("pending", c.c_byte), ("directory", c.c_byte)]


def info(handle, kind, struct):
    result = struct()
    if not kernel.GetFileInformationByHandleEx(handle, kind, c.byref(result), c.sizeof(result)):
        raise c.WinError(c.get_last_error())
    return result


@contextmanager
def checked_open(path, access, *, share=0, directory=False):
    """Check the resolved target, including ancestors, before using this same handle."""
    path = os.path.abspath(path)
    # OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, FILE_FLAG_BACKUP_SEMANTICS for directories.
    flags = 0x00200000 | (0x02000000 if directory else 0)
    handle = kernel.CreateFileW(path, access, share, None, 3, flags, None)
    if handle == c.c_void_p(-1).value:
        raise c.WinError(c.get_last_error())
    try:
        basic = info(handle, 0, BasicInfo)
        if (basic.attributes & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE)
                or bool(basic.attributes & stat.FILE_ATTRIBUTE_DIRECTORY) != directory):
            raise OSError("File type changed or is unavailable locally.")
        resolved = c.create_unicode_buffer(len(path) + 6)
        length = kernel.GetFinalPathNameByHandleW(handle, resolved, len(resolved), 0)
        if (not 0 < length < len(resolved) or
                os.path.normcase(resolved.value) != "\\\\?\\" + os.path.normcase(path)):
            raise OSError("The folder location changed.")
        yield handle, basic
    finally:
        kernel.CloseHandle(handle)
