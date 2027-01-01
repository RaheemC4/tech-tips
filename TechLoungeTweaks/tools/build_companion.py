"""Compile the native .NET Framework companion without bundling another runtime."""
import json
import os
from pathlib import Path
import runpy
import subprocess

APP = Path(__file__).resolve().parents[1]
REFERENCES = ['System.dll', 'System.Core.dll', 'System.Drawing.dll', 'System.Windows.Forms.dll',
              'System.Runtime.dll', 'System.Runtime.WindowsRuntime.dll',
              *[str(Path(os.environ['WINDIR']) / 'System32/WinMetadata' / f'Windows.{part}.winmd')
                for part in ('Foundation', 'Data', 'UI')],
              'System.Web.Extensions.dll', 'System.IO.Compression.dll', 'System.IO.Compression.FileSystem.dll', 'Microsoft.CSharp.dll']


ART = ['/resource:' + str(APP / 'src/companion/orbit-alpine.jpg') + ',Alpine',
       '/resource:' + str(APP / 'src/installer/mark.png') + ',Mark',
       *['/resource:' + str(APP / f'src/companion/Orbit{weight}.ttf') + ',' + weight
         for weight in ('Medium', 'SemiBold', 'Bold')]]
SHARED = APP / 'src/installer/MountainArt.cs'


def build(destination, checks=False):
    compiler = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    target = Path(destination) / ('CompanionChecks.exe' if checks else 'TechLounge.exe')
    target.parent.mkdir(parents=True, exist_ok=True)
    sources = sorted((APP / 'src/companion').glob('*.cs'))
    sources.append(SHARED)
    options = ART.copy()
    helper = runpy.run_path(str(APP / 'tools/build_memory.py'))['build']()
    options.append('/resource:' + str(helper) + ',DwmHelper')
    drivers = runpy.run_path(str(APP / 'src/drivers.py'))
    queries = [[pattern, drivers['nvidia_lookup'](series, family)]
               for pattern, series, family in drivers['NV_SERIES']]
    lookup = APP / 'src/build/nvidia-lookups.json'
    lookup.parent.mkdir(parents=True, exist_ok=True)
    lookup.write_text(json.dumps(queries), encoding='utf-8')
    options.append('/resource:' + str(lookup) + ',NvidiaLookups')
    if checks:
        sources.extend([APP / 'tools/CompanionChecks.cs', APP / 'src/memory/DwmCheck.cs', APP / 'src/memory/IdleSafety.cs'])
        options.append('/reference:System.Runtime.Serialization.dll')
        options.append('/main:TechLounge.CompanionChecks')
    subprocess.run([str(compiler), '/nologo', '/target:winexe', '/platform:x64', '/optimize+', *options,
                    '/out:' + str(target), '/win32icon:' + str(APP / 'src/app.ico'),
                    *['/reference:' + r for r in REFERENCES],
                    *map(str, sources)], check=True)
    return target


if __name__ == '__main__':
    import sys
    build(sys.argv[1])
