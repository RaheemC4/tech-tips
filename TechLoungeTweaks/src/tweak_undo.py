"""In-memory undo for changes made through the tweak engine in this session.

Capture before writing, fail closed if capture fails, and never invent a default
for undo. This is intentionally separate from Windows Defaults and system restore.
"""
import contextvars
import threading
import secrets
import winreg

LOCK = threading.RLock()
STAGE = contextvars.ContextVar("history_stage", default=None)
ACTIVE = contextvars.ContextVar('tweak_undo', default=None)


class SessionUndo:
    def __init__(self):
        self.records = {}
        self.session = secrets.token_hex(16)
        self.expected = {}
        self.created_keys = set()

    def refresh(self, key):
        restore = self.records.get(key)
        if hasattr(restore, 'read'):
            # If readback fails, never replay this snapshot unconditionally.
            self.expected[key] = object()
            self.expected[key] = restore.read()

    def check(self, key):
        restore = self.records.get(key)
        if key in self.expected and hasattr(restore, 'read') and restore.read() != self.expected[key]:
            raise OSError('Changed outside Tech Lounge. Kept the newer value.')

    def remember(self, key, capture):
        if key not in self.records:
            self.records[key] = capture()
            self.expected.pop(key, None)
            if hasattr(self.records[key], 'original'):
                self.expected[key] = self.records[key].original
        else:
            self.check(key)

    def restore(self):
        failures = {}
        with LOCK:
            for key, restore in reversed(list(self.records.items())):
                try:
                    self.check(key)
                    restore()
                except Exception as exc:
                    failures[str(key)] = str(exc)
                else:
                    del self.records[key]
                    self.expected.pop(key, None)
            if not self.records:
                self.created_keys.clear()
        return failures


def read_value(hive, path, name):
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            return winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return None


def restore_value(hive, path, name, previous):
    if previous is None:
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass
    else:
        with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
            winreg.SetValueEx(key, name, 0, previous[1], previous[0])
    if read_value(hive, path, name) != previous:
        raise OSError('The original registry value could not be restored.')


def capture_value(hive, path, name):
    previous = read_value(hive, path, name)
    missing = []
    cursor = path
    while cursor:
        try:
            with winreg.OpenKey(hive, cursor, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY):
                break
        except FileNotFoundError:
            missing.append(cursor)
            cursor = cursor.rpartition('\\')[0]

    session = ACTIVE.get()
    if session is not None:
        session.created_keys.update((hive, x.lower()) for x in missing)

    def restore():
        restore_value(hive, path, name, previous)
        for key_path in missing:
            try:
                # Delete only empty keys created by this session, never other values.
                with winreg.OpenKey(hive, key_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                    subkeys, values, _ = winreg.QueryInfoKey(key)
                if subkeys or values:
                    continue
                winreg.DeleteKeyEx(hive, key_path, winreg.KEY_WOW64_64KEY)
            except FileNotFoundError:
                pass
    restore.original = previous
    restore.read = lambda: read_value(hive, path, name)
    return restore


def record_value(hive, path, name):
    session = ACTIVE.get()
    if session is not None:
        session.remember(('registry', hive, path.lower(), name.lower()),
                         lambda: capture_value(hive, path, name))


def stage(hive, path, name, target):
    callback = STAGE.get()
    if callback:
        callback(hive, path, name, target)
    session = ACTIVE.get()
    if session is not None:
        session.expected[('registry', hive, path.lower(), name.lower())] = target


def record_tree(hive, path):
    """Capture every value before a tree delete, including empty keys."""
    session = ACTIVE.get()
    if session is None:
        return
    def visit(current):
        try:
            with winreg.OpenKey(hive, current, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                subcount, valcount, _ = winreg.QueryInfoKey(key)
                values = [winreg.EnumValue(key, i)[0] for i in range(valcount)]
                children = [winreg.EnumKey(key, i) for i in range(subcount)]
        except FileNotFoundError:
            return
        def restore_key():
            with winreg.CreateKeyEx(hive, current, 0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY):
                pass
        if (hive, current.lower()) not in session.created_keys:
            session.remember(('key', hive, current.lower()), lambda: restore_key)
        for name in values:
            record_value(hive, current, name)
            stage(hive, current, name, None)
        for child in children:
            visit(current + '\\' + child)
    visit(path)
