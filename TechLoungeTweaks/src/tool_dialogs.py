"""Keep a tool's native secondary windows together without embedding controls."""
import ctypes
from ctypes import wintypes as w
from dataclasses import dataclass


def fit_dialog(frame, rect, offset=None, resizable=False):
    """Anchor to the visible tool. Keep fixed-size prompts and their buttons intact."""
    left, top, right, bottom = frame
    width, height = rect[2] - rect[0], rect[3] - rect[1]
    if resizable:
        width = min(width, right - left)
        height = min(height, bottom - top)
    room_x, room_y = right - left - width, bottom - top - height
    if offset is None:
        x, y = rect[0] - left, rect[1] - top
        if not (0 <= x <= room_x and 0 <= y <= room_y):
            x, y = room_x // 2, room_y // 2
    else:
        x, y = offset
    x = min(max(0, x), room_x) if room_x >= 0 else room_x // 2
    y = max(0, min(y, room_y))
    return left + x, top + y, width, height


@dataclass
class Dialog:
    identity: tuple
    adopted: bool
    app_window: bool
    offset: tuple = None
    placed: tuple = None
    side_wizard: bool = False


class ToolDialogs:
    """Observe show/destroy and movement events on the existing window link thread."""
    def __init__(self, link, on_show):
        self.link = link
        self.user = link.user
        self.tool = link.tool
        self.on_show = on_show
        self.items = {}
        self.pid = self.identity(self.tool)[0]
        self.user.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]

    def identity(self, hwnd):
        pid = w.DWORD()
        thread = self.user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value, thread

    def owned(self, hwnd):
        for _ in range(32):
            hwnd = self.user.GetWindowLongPtrW(hwnd, -8)
            if hwnd == self.tool:
                return True
            if not hwnd:
                return False
        return False

    def discover(self):
        # Include startup dialogs that appeared before the host attached.
        @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        def visit(hwnd, unused):
            self.shown(hwnd)
            return True
        self.user.EnumWindows(visit, 0)

    def shown(self, hwnd):
        u = self.user
        if (hwnd in (self.tool, self.link.owner) or not u.IsWindowVisible(hwnd)
                or u.GetAncestor(hwnd, 2) != hwnd):
            return
        identity = self.identity(hwnd)
        owner = u.GetWindowLongPtrW(hwnd, -8)
        # Never collect other top-level apps (e.g. an uninstaller started
        # by BCU). A helper must already belong to the tool's owner chain.
        if not (self.owned(hwnd) if owner else identity[0] == self.pid):
            return
        style, ex = u.GetWindowLongPtrW(hwnd, -16), u.GetWindowLongPtrW(hwnd, -20)
        if style & 0x40000000 or ex & 0x08000000:  # child or no-activate
            return
        name = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(hwnd, name, len(name))
        if name.value.lower() in ('#32768', 'tooltips_class32', 'combolbox', 'ime', 'msctfime ui'):
            return
        title = ctypes.create_unicode_buffer(256)
        if name.value != '#32770' and not (style & 0x00C00000 or u.GetWindowTextW(hwnd, title, len(title))):
            return
        dialog = self.items.get(hwnd)
        if not dialog or dialog.identity != identity:
            if not owner:
                u.SetWindowLongPtrW(hwnd, -8, self.tool)
                if u.GetWindowLongPtrW(hwnd, -8) != self.tool:
                    return
            if ex & 0x00040000:
                u.SetWindowLongPtrW(hwnd, -20, ex & ~0x00040000)
            side_wizard = self.link.surface.key == 'treesize' and name.value == 'TWizardForm'
            self.items[hwnd] = Dialog(identity, not owner, bool(ex & 0x00040000), side_wizard=side_wizard)
        if self.on_show(hwnd):
            self.place(hwnd)

    def place(self, hwnd, moved=False):
        dialog = self.items.get(hwnd)
        if not dialog:
            return
        u = self.user
        if self.identity(hwnd) != dialog.identity or not self.owned(hwnd):
            self.items.pop(hwnd, None)
            return
        if (not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd)
                or u.IsIconic(self.link.owner) or u.IsIconic(self.tool)):
            return
        bounds, rect = self.link.rect(self.tool), self.link.rect(hwnd)
        if not bounds or not rect or rect[2] <= rect[0] or rect[3] <= rect[1]:
            return
        border, top, bottom = self.link.surface.crop
        frame = bounds[0]+border, bounds[1]+top, bounds[2]-border, bounds[3]-bottom
        if frame[2] <= frame[0] or frame[3] <= frame[1]:
            return
        if dialog.placed == (frame, rect):
            return  # Includes our own queued moves and publisher minimum sizes.
        offset = dialog.offset
        if moved and dialog.placed and dialog.placed[0] == frame:
            offset = rect[0]-frame[0], rect[1]-frame[1]
        resizable = bool(u.GetWindowLongPtrW(hwnd, -16) & 0x00040000)
        # TreeSize's First steps wizard pins itself outside the right edge in
        # WM_WINDOWPOSCHANGING. Suppress that adjustment for this form alone.
        flags = 0x0214 | (0x0400 if dialog.side_wizard else 0)
        dpi = u.GetDpiForWindow(hwnd)
        for attempt in range(2):
            x, y, width, height = fit_dialog(frame, rect, offset, resizable)
            if (x, y, x+width, y+height) == rect:
                break
            # No activation, z-order changes or recursion through a WinEvent hook.
            u.SetWindowPos(hwnd, None, x, y, width, height, flags)
            rect = self.link.rect(hwnd)
            if not rect:
                return
            # Crossing monitors can resize the dialog during SetWindowPos.
            # Refit once using its new dimensions without fighting minimum sizes.
            if attempt or dpi == u.GetDpiForWindow(hwnd) or self.link.rect(self.tool) != bounds:
                break
        dialog.offset = rect[0]-frame[0], rect[1]-frame[1]
        dialog.placed = frame, rect

    def follow(self):
        for hwnd in tuple(self.items):
            self.place(hwnd)

    def focus_target(self):
        # The main tool is itself owned. Windows records the last active
        # popup at the root owner, which may also host other tools.
        u = self.user
        last = u.GetLastActivePopup(self.link.owner)
        for hwnd in (last, *reversed(self.items)):
            if (hwnd in self.items and self.owned(hwnd)
                    and u.IsWindowVisible(hwnd) and u.IsWindowEnabled(hwnd)):
                return hwnd
        return self.tool

    def close(self):
        for hwnd, dialog in self.items.items():
            if self.identity(hwnd) != dialog.identity or not self.owned(hwnd):
                continue
            if dialog.app_window:
                ex = self.user.GetWindowLongPtrW(hwnd, -20)
                self.user.SetWindowLongPtrW(hwnd, -20, ex | 0x00040000)
            if dialog.adopted and self.user.GetWindowLongPtrW(hwnd, -8) == self.tool:
                self.user.SetWindowLongPtrW(hwnd, -8, 0)
        self.items.clear()

