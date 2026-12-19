"""Optional personal Speedtest CLI. The app distribution contains no Ookla binary."""

import ctypes
import hashlib
import http.client
import io
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import urllib.request
import zipfile

VERSION = "1.3.0"
OPT_IN = "ookla-" + VERSION  # Shared with the companion. A new client needs a new opt-in.
URL = f"https://install.speedtest.net/app/cli/ookla-speedtest-{VERSION}-win64.zip"
ZIP_HASH = "6607af8f02d293e735b96d0eb25275f990bd28e8a847a3719d72decc9bf8f10f"
EXE_HASH = "dda7a5f1283b1cd535645412a1b2fe36abc7d95e6d671553e741dd370a06c939"
MAX_ARCHIVE = 2_000_000
SETTINGS = r"Software\TechLoungeTweaks"


def preference(enable=None):
    """First use preselects Speedtest.net. Only an explicit start or choice saves it."""
    try:
        import winreg
        if type(enable) is bool:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, SETTINGS) as key:
                winreg.SetValueEx(key, "SpeedTestNetwork", 0, winreg.REG_SZ,
                                  OPT_IN if enable else "builtin")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SETTINGS) as key:
            choice = winreg.QueryValueEx(key, "SpeedTestNetwork")[0]
            if choice == OPT_IN:
                return "ookla"
            return "builtin" if choice == "builtin" else "first"
    except FileNotFoundError:
        if enable is not None:
            raise
        return "first"
    except (ImportError, OSError):
        if enable is not None:
            raise
        return "builtin"


def _valid_id(value):
    return type(value) is int and 0 < value <= 2147483647


def _selection(value):
    if value == {}:
        return {}
    if not isinstance(value, dict) or not _valid_id(value.get("id")):
        raise ValueError("Enter a positive Speedtest.net server ID.")
    label = value.get("label", "")
    return {"id": value["id"], "label": " ".join(label.split())[:96] if isinstance(label, str) else ""}


def server_choice(change=None):
    """An empty record means Auto. The tray reads the same single registry value."""
    import winreg
    if change is not None:
        selected = _selection(change)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, SETTINGS) as key:
            winreg.SetValueEx(key, "SpeedTestServer", 0, winreg.REG_SZ, json.dumps(selected))
        return selected
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SETTINGS) as key:
            raw = winreg.QueryValueEx(key, "SpeedTestServer")[0]
        return _selection(json.loads(raw)) if isinstance(raw, str) and len(raw) <= 1024 else {}
    except (OSError, ValueError):
        return {}


def _client():
    # Treat the per-user cache as untrusted, even on subsequent launches.
    cache = Path(os.environ["LOCALAPPDATA"]) / "TechLoungeTweaks" / ("speedtest-" + ZIP_HASH + ".zip")
    try:
        with cache.open("rb") as stream:
            archive = stream.read(MAX_ARCHIVE)
    except OSError:
        archive = b""
    if hashlib.sha256(archive).hexdigest() != ZIP_HASH:
        with urllib.request.urlopen(URL, timeout=10) as response:
            archive = response.read(MAX_ARCHIVE)
        if hashlib.sha256(archive).hexdigest() != ZIP_HASH:
            raise OSError("Unrecognised Speedtest archive")
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            tmp = tempfile.NamedTemporaryFile(dir=cache.parent, delete=False)
            try:
                with tmp:
                    tmp.write(archive)
                os.replace(tmp.name, cache)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        except OSError:
            pass  # A read-only profile can still run the verified client.
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        binary = package.read("speedtest.exe")
    if hashlib.sha256(binary).hexdigest() != EXE_HASH:
        raise OSError("Unrecognised Speedtest client")
    return binary


def _measure(emit, server_id=None, *, listing=False):
    if server_id is not None and not _valid_id(server_id):
        raise ValueError("Invalid Speedtest.net server ID.")
    # The dashboard runs elevated. Never launch an exe or load sibling DLLs
    # from the writable download cache. Use a fresh protected directory there.
    binary = _client()
    parent = os.environ["ProgramFiles"] if ctypes.windll.shell32.IsUserAnAdmin() else None
    with tempfile.TemporaryDirectory(prefix="TL-Speed-", dir=parent) as folder:
        exe = Path(folder) / "speedtest.exe"
        with exe.open("xb") as stream:
            stream.write(binary)
        args = [str(exe), "--format=json"]
        if listing:
            args.append("--servers")
        else:
            args += ["--progress=yes", "--progress-update-interval=250", "--accept-license", "--accept-gdpr"]
            if server_id is not None:
                args.append(f"--server-id={server_id}")
        env = dict(os.environ, PATH=os.path.join(os.environ["SystemRoot"], "System32"))
        with subprocess.Popen(args, cwd=folder, env=env, creationflags=subprocess.CREATE_NO_WINDOW,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as process:
            timeout = threading.Timer(12 if listing else 90, process.kill)
            timeout.start()
            try:
                for line in process.stdout:
                    event = json.loads(line)
                    if isinstance(event, dict):
                        emit(event)
                if process.wait():
                    raise OSError("Speedtest ended early")
            finally:
                timeout.cancel()
                if process.poll() is None:
                    process.kill()


def _number(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def _label(server):
    return " · ".join(" ".join(server[k].split())[:45] for k in ("name", "location")
                      if isinstance(server.get(k), str) and server[k].strip())


def list_servers():
    """List public IDs and names only. A failed lookup still allows entry by ID."""
    servers = {}

    def collect(event):
        for entry in event.get("servers", []):
            if isinstance(entry, dict) and _valid_id(entry.get("id")):
                label = _label(entry)
                if label:
                    servers[entry["id"]] = label

    try:
        _measure(collect, listing=True)
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, zipfile.BadZipFile):
        return {"servers": []}
    return {"servers": [{"id": key, "label": label} for key, label in servers.items()]}


def _read(event, result):
    """Keep only public server labels and measurements. Discard IPs and result links."""
    label = _label(event.get("server", {}))
    if label:
        result["download_server"] = result["upload_server"] = label
    ping = event.get("ping", {})
    if "latency" in ping:
        result["idle_ms"] = _number(ping["latency"])
        result["idle_jitter"] = _number(ping.get("jitter"))
    for phase, field in (("download", "down_ms"), ("upload", "up_ms")):
        if phase not in event:
            continue
        sample = event[phase]
        # All machine-readable formats use bytes per second.
        rate = _number(sample.get("bandwidth"))
        result[phase + "_mbps"] = rate / 125_000 if rate else None
        latency = sample.get("latency")
        result[field] = _number(latency.get("iqm") if isinstance(latency, dict) else latency)


def run(progress, on_live, server_id=None):
    """Return None for a pre-transfer failure. Never repeat a started transfer."""
    live = {}
    final = {}
    started = False
    labels = {"ping": "Measuring idle latency", "download": "Testing download", "upload": "Testing upload"}

    def event(data):
        nonlocal started
        phase = data.get("type")
        if server_id and (phase == "result" or "server" in data) and data.get("server", {}).get("id") != server_id:
            raise ValueError("Different server returned")
        if phase == "result":
            started = True
            _read(data, final)
            return
        if phase != "testStart" and phase not in labels:
            return
        if phase in ("download", "upload"):
            started = True
        _read(data, live)
        if phase == "testStart":
            return
        if on_live:
            field = "idle_ms" if phase == "ping" else phase + "_mbps"
            on_live("idle" if phase == "ping" else phase, dict(live, live_fields=[field]))
        if progress:
            progress(labels[phase], min(1, _number(data[phase].get("progress")) or 0))

    if progress:
        progress(f"Connecting to server #{server_id}" if server_id else "Finding a Speedtest.net server", 0)
    try:
        _measure(event, server_id)
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile):
        final.clear()
    if server_id and not final:
        return {"error": f"Couldn’t test server #{server_id}. Choose another server or Auto."}
    if not started:
        return None
    if not final.get("download_mbps") or not final.get("upload_mbps") or final.get("idle_ms") is None:
        return {"error": "Speedtest.net interrupted. Retry or choose built-in servers."}
    final["network"] = "ookla"
    return final
