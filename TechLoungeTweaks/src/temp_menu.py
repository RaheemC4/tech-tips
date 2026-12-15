"""Per-user desktop background command. Explorer supplies no cleanup paths."""
import ctypes
from pathlib import Path
import sys
import winreg

VERB = r"Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp"
LABEL = "Clear temporary files"


def configure(install, enabled=None):
    if enabled is not None and not isinstance(enabled, bool):
        raise ValueError("Choose whether to show the desktop shortcut.")
    launcher = install / "TechLounge.exe"
    if not launcher.is_file() or not (install / "current.txt").is_file():
        return {"available": False, "enabled": False}
    command = f'"{launcher}" --clear-temp'
    user = winreg.HKEY_CURRENT_USER
    if enabled is True:
        with winreg.CreateKey(user, VERB) as key:
            winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, LABEL)
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, f'"{launcher}",0')
            with winreg.CreateKey(key, "command") as action:
                winreg.SetValueEx(action, "", 0, winreg.REG_SZ, command)
    if enabled is False:
        for path in (VERB + r"\command", VERB):
            try:
                winreg.DeleteKey(user, path)
            except FileNotFoundError:
                pass
    if enabled is not None:
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    try:
        with winreg.OpenKey(user, VERB + r"\command") as key:
            active = winreg.QueryValueEx(key, "")[0] == command
    except FileNotFoundError:
        active = False
    return {"available": True, "enabled": active}


def shortcut(enabled=None):
    folder = Path(sys.executable).parent
    if not getattr(sys, "frozen", False) or folder.parent.name != "versions":
        return {"available": False, "enabled": False}
    return configure(folder.parent.parent, enabled)
