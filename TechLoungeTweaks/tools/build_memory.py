"""Embed one identical, locally compiled memory helper in setup, launcher and dashboard."""
import os
from pathlib import Path
import subprocess


def build(fresh=False):
    src = Path(__file__).resolve().parents[1] / "src"
    helper = src / "build/memory/DwmCheck.exe"
    sources = [src / "memory/IdleSafety.cs", src / "memory/DwmCheck.cs", src / "companion/MemoryNative.cs"]
    icon = src / "app.ico"
    if fresh or not helper.is_file() or any(p.stat().st_mtime_ns > helper.stat().st_mtime_ns for p in [*sources, icon]):
        helper.parent.mkdir(parents=True, exist_ok=True)
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:anycpu", "/optimize+",
                        "/reference:System.Runtime.Serialization.dll", "/win32icon:" + str(icon), "/out:" + str(helper),
                        *map(str, sources)], check=True)
    return helper
