"""Session-local notifications. No paths, commands or PIDs cross the privilege boundary."""
import ctypes
import threading
import time


def _open(name, access):
    # The WebView has loaded the CLR by the time we attach to the companion.
    from System.Security.Principal import WindowsIdentity
    with WindowsIdentity.GetCurrent() as identity:
        sid = identity.User.Value
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenEventW.restype = ctypes.c_void_p
    handle = kernel.OpenEventW(access, False, 'Local\\TechLounge' + name + '-' + sid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    return ctypes.c_void_p(handle)


def signal(name):
    handle = _open(name, 2)  # EVENT_MODIFY_STATE
    try:
        if not ctypes.windll.kernel32.SetEvent(handle):
            raise OSError('The tray did not receive the request.')
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def watch_exit(close, inspect=None):
    try:
        handle = _open('ExitWindows', 0x100000)  # SYNCHRONIZE
    except OSError:
        return False

    # Share the blocking exit wait. There is no polling or additional worker for navigation.
    handles = [handle]
    views = [None]
    if inspect is not None:
        for signal_name, view in (('InspectNow', 'Devices'), ('InspectHistory', 'History'),
                                  ('InspectSettings', 'Settings')):
            try:
                handles.append(_open(signal_name, 0x100000))
                views.append(view)
            except OSError:
                continue  # Older companion or a tray that is already shutting down.

    def listen():
        kernel = ctypes.windll.kernel32
        entries = (ctypes.c_void_p * len(handles))(*handles)
        try:
            while True:
                index = kernel.WaitForMultipleObjects(len(handles), entries, False, -1)
                if index < 0 or index >= len(handles):
                    break
                if index:
                    inspect(views[index])
                    continue
                close()
                # The manual-reset event is shared by all open app windows.
                while kernel.WaitForSingleObject(handle, 0) == 0:
                    time.sleep(.25)
        finally:
            for event in handles:
                kernel.CloseHandle(event)

    threading.Thread(target=listen, name='Tray exit', daemon=True).start()
    return True


def available(name):
    try:
        handle = _open(name, 2)
    except OSError:
        return False
    ctypes.windll.kernel32.CloseHandle(handle)
    return True


def wait_for_installer(installed):
    """Ask the standard-user tray to verify and install. Keep this UI usable on failure."""
    kernel = ctypes.windll.kernel32
    failed = _open('ApplyFailed', 0x100000)
    try:
        kernel.WaitForSingleObject(failed, 0)  # Drain a previous, abandoned attempt.
        signal('Apply')
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            target = installed()
            if target:
                return target
            if kernel.WaitForSingleObject(failed, 250) != 258:  # WAIT_TIMEOUT
                break
        return installed()
    finally:
        kernel.CloseHandle(failed)

