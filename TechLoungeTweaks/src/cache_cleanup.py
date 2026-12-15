"""Optional per-user caches. Normal and tray scans never enter these trees."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import time

import cleanup


@dataclass(frozen=True)
class Cache:
    name: str
    group: str
    description: str
    processes: tuple
    paths: tuple


def _profiles(root):
    """Chromium stores cookies, passwords and history alongside Cache, never target the profile."""
    if cleanup._unsafe_path(root):
        return ()
    return tuple(p / "Cache" / "Cache_Data" for p in root.iterdir()
                 if p.name == "Default" or re.fullmatch(r"Profile [0-9]+", p.name))


def _catalogue():
    local = Path(cleanup.LOCAL)
    roaming = Path(os.environ.get("APPDATA", ""))
    if not all(p.is_absolute() and len(p.parts) > 1 and not p.drive.startswith("\\")
               for p in (local, roaming)):
        raise ValueError("Windows could not confirm your app folders.")
    items = {}
    browser_note = "Keeps your logins, history and bookmarks."
    for key, title, home, process in (
        ("chrome", "Google Chrome", "Google/Chrome", "chrome.exe"),
        ("edge", "Microsoft Edge", "Microsoft/Edge", "msedge.exe"),
        ("brave", "Brave", "BraveSoftware/Brave-Browser", "brave.exe"),
        ("vivaldi", "Vivaldi", "Vivaldi", "vivaldi.exe"),
    ):
        paths = _profiles(local / home / "User Data")
        if paths:
            items[key] = Cache(title, "Browsers", browser_note, (process,), paths)

    def add(key, name, group, description, processes, *paths):
        items[key] = Cache(name, group, description, processes, paths)

    firefox = local / "Mozilla/Firefox/Profiles"
    if not cleanup._unsafe_path(firefox):
        add("firefox", "Firefox", "Browsers", browser_note, ("firefox.exe",),
            *(profile / "cache2/entries" for profile in firefox.iterdir()))
    opera = local / "Opera Software"
    add("opera", "Opera", "Browsers", browser_note, ("opera.exe",),
        *(opera / version / folder / "Cache/Cache_Data" for version in ("Opera Stable", "Opera GX Stable")
          for folder in ("", "Default")))

    discord = roaming / "discord"
    add("discord", "Discord", "Apps", "Images and app files download again when needed.",
        ("discord.exe",), discord / "Cache/Cache_Data", discord / "Code Cache", discord / "GPUCache")
    add("steam", "Steam", "Apps", "Clears stored web content. Games and saves stay in place.",
        ("steam.exe", "steamwebhelper.exe"), local / "Steam/htmlcache/Cache/Cache_Data")

    epic = local / "EpicGamesLauncher/Saved"
    if not cleanup._unsafe_path(epic):
        add("epic", "Epic Games Launcher", "Apps", "Clears stored web content. Games and saves stay in place.",
            ("epicgameslauncher.exe", "epicwebhelper.exe"),
            *(path / "Cache/Cache_Data" for path in epic.iterdir() if re.fullmatch(r"webcache(?:_[0-9]+)?", path.name)))

    for key, name, folders in (
        ("directx", "DirectX", ("D3DSCache",)),
        ("nvidia", "NVIDIA", ("NVIDIA/DXCache", "NVIDIA/GLCache")),
        ("amd", "AMD", ("AMD/DxCache", "AMD/GLCache", "AMD/VkCache")),
        ("intel", "Intel", ("Intel/ShaderCache",)),
    ):
        add(key, name + " shader cache", "Graphics",
            "For troubleshooting. Games may stutter while shaders rebuild.", (),
            *(local / folder for folder in folders))

    packages = "Packages may need downloading again. Installed packages stay in place."
    add("npm", "npm", "Developer tools", packages, ("node.exe", "npm.exe"),
        local / "npm-cache/_cacache/content-v2", local / "npm-cache/_cacache/index-v5")
    add("pip", "pip", "Developer tools", packages, ("pip.exe", "pip3.exe", "python.exe", "pythonw.exe"),
        local / "pip/Cache/http-v2", local / "pip/Cache/http")
    add("nuget", "NuGet", "Developer tools", packages, ("nuget.exe", "dotnet.exe", "devenv.exe", "msbuild.exe"),
        local / "NuGet/v3-cache")
    return items


def _running():
    import psutil
    try:
        return {name.casefold() for proc in psutil.process_iter(["name"]) if (name := proc.info["name"])}
    except (OSError, psutil.Error) as exc:
        raise ValueError("Couldn’t check running apps. Rescan before cleaning.") from exc


def _blocker(item, running):
    for exe in item.processes:
        if exe in running:
            app = {"node.exe": "Node.js", "python.exe": "Python", "pythonw.exe": "Python",
                   "devenv.exe": "Visual Studio", "dotnet.exe": ".NET", "msbuild.exe": "MSBuild"}.get(exe, item.name)
            return f"Close {app}, including background tasks, then rescan."
    return ""


def _identity(path):
    if not path.is_dir() or cleanup._unsafe_path(path):
        return None
    info = path.stat()
    return info.st_dev, info.st_ino


def scan():
    started = time.time_ns()
    available = {}
    running = _running()
    rows = []
    for key, item in _catalogue().items():
        size = count = 0
        targets = {}
        for path in item.paths:
            identity = _identity(path)
            if identity is None:
                continue
            b, n = cleanup._dir_size(path)
            if b:
                size += b
                count += n
                targets[path] = identity
        if size:
            blocker = _blocker(item, running)
            if not blocker:
                available[key] = (item, targets)
            rows.append(dict(id=key, name=item.name, group=item.group, desc=item.description,
                             bytes=size, human=cleanup.human(size), files=count,
                             blocked=blocker, default=False))
    # Keep the reviewed folders in Python. The page receives no paths or deletion tickets.
    return {"items": rows}, (started, available)


def clean(selected, review, log=None):
    if not review:
        raise ValueError("Scan your caches before cleaning.")
    started, available = review
    if (not isinstance(selected, list) or not selected or
            any(not isinstance(k, str) or k not in available for k in selected)):
        raise ValueError("Choose available caches from the advanced scan.")
    items = [available[k] for k in dict.fromkeys(selected)]
    # Reject the whole request before starting if an app reopened since the scan.
    running = _running()
    for item, targets in items:
        if any(_identity(path) != identity for path, identity in targets.items()):
            raise ValueError("A cache folder changed. Rescan before cleaning.")
        reason = _blocker(item, running)
        if reason:
            raise ValueError(reason)

    freed = skipped = 0
    blocked = []
    for item, targets in items:
        size = missed = 0
        for path, identity in targets.items():
            if _identity(path) != identity:
                missed += 1
                continue
            if item.processes and _blocker(item, _running()):
                blocked.append(item.name)
                break
            b, n = cleanup._purge_dir(path, reviewed_at=started)
            size += b
            missed += n
        if log:
            log(item.name, size, missed)
        freed += size
        skipped += missed
    return dict(ok=True, freed=cleanup.human(freed), skipped=skipped, blocked=blocked)
