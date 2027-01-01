"""Per-user desktop background command. Explorer supplies no cleanup paths."""
import json
import subprocess
import threading
from functools import lru_cache
from pathlib import Path
import sys
import winreg

VERB = r"Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp"
LABEL = "Clear temporary files"
MEMORY_VERB = VERB + ".Memory"


def configure(install, enabled=None, *, memory=False, user=None):
    verb = MEMORY_VERB if memory else VERB
    label = "Reduce Memory" if memory else LABEL
    flag = "--reduce-memory" if memory else "--clear-temp"
    if enabled is not None and not isinstance(enabled, bool):
        raise ValueError("Choose whether to show the desktop shortcut.")
    launcher = install / "TechLounge.exe"
    if not launcher.is_file() or not (install / "current.txt").is_file():
        return {"available": False, "enabled": False}
    command = f'"{launcher}" {flag}'
    if user is None:
        user = winreg.HKEY_CURRENT_USER
    if enabled is True:
        with winreg.CreateKey(user, verb) as key:
            winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, label)
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, f'"{launcher}",0')
            with winreg.CreateKey(key, "command") as action:
                winreg.SetValueEx(action, "", 0, winreg.REG_SZ, command)
    if enabled is False:
        for path in (verb + r"\command", verb):
            try:
                winreg.DeleteKey(user, path)
            except FileNotFoundError:
                pass
    try:
        with winreg.OpenKey(user, verb + r"\command") as key:
            active = winreg.QueryValueEx(key, "")[0] == command
    except FileNotFoundError:
        active = False
    return {"available": True, "enabled": active}


@lru_cache(maxsize=1)
def _helper():
    from _dwm_payload import PAYLOAD
    import clr
    from System import Array, Byte
    from System.Reflection import Assembly
    payload = Array[Byte](PAYLOAD)
    return Assembly.Load(payload).GetType("TechLoungeMemory.DwmCheck"), payload


def installed():
    folder = Path(sys.executable).parent
    if (getattr(sys, "frozen", False) and folder.parent.name == "versions"
            and sys.getwindowsversion().build >= 22000):
        return folder.parent.parent
    return None


_guard_lock = threading.Lock()


def provision():
    with _guard_lock:
        install = installed()
        if not install or (install / "current.txt").read_text().strip() != Path(sys.executable).parent.name:
            return  # A dashboard left open during an update must never downgrade the helper.
        helper, payload = _helper()
        from System import Array, Object
        helper.GetMethod("Install").Invoke(None, Array[Object]([payload]))


def shortcut(enabled=None, *, memory=False):
    install = installed()
    if not install:
        return {"available": False, "enabled": False}
    # Over-the-shoulder UAC can put the dashboard in another account's HKCU.
    helper, _ = _helper()
    sid = helper.GetMethod("ShellSid").Invoke(None, None)
    with winreg.OpenKey(winreg.HKEY_USERS, sid, 0, winreg.KEY_READ | winreg.KEY_WRITE) as user:
        with winreg.OpenKey(user, r"Software\TechLoungeTweaks") as settings:
            if Path(winreg.QueryValueEx(settings, "InstallRoot")[0]) != install:
                return {"available": False, "enabled": False}
        return configure(install, enabled, memory=memory, user=user)


def _receipt(raw):
    if not isinstance(raw, str) or len(raw) > 2048:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    fields = ("beforeBytes", "afterBytes", "usedBeforeBytes", "usedAfterBytes",
              "dwmExitCode", "appsTrimmed", "appsSkipped")
    return {key: value for key in fields if type(value := data.get(key)) is int and 0 <= value < 2**53}


def management(enabled=None):
    if enabled is not None and type(enabled) is not bool:
        raise ValueError("Choose whether to run automatic DWM checks.")
    if not installed():
        return {"available": False}
    with _guard_lock:
        helper, _ = _helper()
        from System import Array, Object
        sid = helper.GetMethod("ShellSid").Invoke(None, None)
        result = {"available": True, "automatic": "unavailable", "standby": False}
        try:
            with winreg.OpenKey(winreg.HKEY_USERS, sid + r"\Software\TechLoungeTweaks") as key:
                result["last"] = _receipt(winreg.QueryValueEx(key, "LastMemoryResult")[0])
        except FileNotFoundError:
            pass
        choice = "status" if enabled is None else "enable" if enabled else "disable"
        try:
            result["automatic"] = helper.GetMethod("Automatic").Invoke(None, Array[Object]([choice]))
        except Exception:
            if enabled is not None:
                raise
        try:
            result["standby"] = bool(helper.GetMethod("StandbyTool").Invoke(None, None))
        except Exception:
            pass  # An unsafe or inaccessible tool is never offered.
        return result


def clear_standby(confirmed):
    """Only an explicit advanced action can launch a separately installed Microsoft utility."""
    if confirmed is not True or not installed():
        return {"ok": False}
    import drivers
    with _guard_lock:
        helper, _ = _helper()
        tool = helper.GetMethod("StandbyTool").Invoke(None, None)
        if not tool:
            return {"ok": False}
        with drivers._verified(Path(tool), "Microsoft"):
            # Let RAMMap handle its own licence. Never accept it for the user.
            with subprocess.Popen([tool, "-Et"], cwd=Path(tool).parent) as process:
                return {"ok": process.wait() == 0}
