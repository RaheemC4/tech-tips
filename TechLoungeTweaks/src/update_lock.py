"""Serialise writes to shared files across dashboard and tray processes."""
from contextlib import contextmanager
import os
import time


def update_lease(root):
    return file_lease(root / 'update.lock')


@contextmanager
def file_lease(path, timeout=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as stream:
        stream.seek(0, 2)
        if not stream.tell():
            stream.write(b'\0')
            stream.flush()
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            lock = lambda: msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            unlock = lambda: msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            lock = lambda: fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            unlock = lambda: fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
        deadline = time.monotonic() + timeout
        while True:
            try:
                lock()
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise RuntimeError('Another updater is running. Updates will retry automatically.') from exc
                time.sleep(0.01)
        try:
            yield
        finally:
            stream.seek(0)
            unlock()
