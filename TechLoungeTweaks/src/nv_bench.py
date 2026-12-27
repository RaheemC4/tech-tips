"""Short opt-in PresentMon captures. Store statistics, never the raw trace."""
from collections import defaultdict
import csv
import io
import json
import math
import os
from pathlib import Path
import subprocess
import threading
import time
import uuid
import winreg

import psutil

import drivers
import graphics_profiles as graphics

LOCK = threading.Lock()
STORE = r'Software\TechLoungeTweaks\FrameRuns'
PROGRAMS = Path(os.environ.get('ProgramW6432',r'C:\Program Files'))/'NVIDIA Corporation'
PRESENT = PROGRAMS/'FrameViewSDK/bin/PresentMon_x64.exe'
APP = PROGRAMS/'NVIDIA app/CEF/NVIDIA app.exe'


def hardware():
    fields = 'name,driver_version,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,clocks.gr,clocks.mem,fan.speed,pcie.link.gen.current,pcie.link.width.current'
    tool = Path(os.environ['SystemRoot'])/'System32/nvidia-smi.exe'
    result = subprocess.run([str(tool),'--query-gpu='+fields,'--format=csv,noheader,nounits'],
                            capture_output=True,timeout=6,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise OSError('NVIDIA sensor readings unavailable.')
    return [dict(zip(fields.split(','), row)) for row in csv.reader(
            result.stdout.decode('utf-8','replace').splitlines(), skipinitialspace=True) if len(row)==12]


def _percentile(data, fraction):
    return data[math.ceil(fraction*len(data))-1]


def analyse(text, exe):
    # Choose the most active swap chain of the requested executable. Including
    # launchers or auxiliary UI chains would distort FPS and percentile lows.
    chains = defaultdict(list)
    reader = csv.DictReader(io.StringIO(text.lstrip('\ufeff')))
    for row in reader:
        if (row.get('Application') or '').lower() != exe:
            continue
        try:
            ms = float(row.get('MsBetweenPresents') or row.get('FrameTime') or row.get('CPUFrameTime'))
        except (TypeError, ValueError):
            continue
        if math.isfinite(ms) and 0.001 <= ms <= 60000:
            chains[(row.get('ProcessID'),row.get('SwapChainAddress'))].append(ms)
    times = max(chains.values(), key=len, default=[])
    if len(times)<120:
        raise ValueError('Fewer than 120 valid frames. Keep the selected game rendering and repeat.')
    ordered = sorted(times)
    count = len(times)
    interval = max(1,math.ceil(count/180))
    return dict(frames=count, fps=round(1000*count/sum(times),1),
                low=round(1000/_percentile(ordered,.99),1),
                tail=round(1000/_percentile(ordered,.999),1) if count>=1000 else None,
                p99=round(_percentile(ordered,.99),2), ms=round(sum(times)/count,2),
                graph=[round(max(times[i:i+interval]),2) for i in range(0,count,interval)])


def history(exe):
    name = graphics.executable(exe)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STORE) as key:
            records = json.loads(winreg.QueryValueEx(key,name)[0])
        return records[:12] if isinstance(records,list) else []
    except (FileNotFoundError,ValueError):
        return []


def record(exe, text, duration, revision, mode):
    stats = analyse(text,exe)
    stats.update(time=int(time.time()), seconds=duration, revision=revision, mode=mode)
    records = [stats] + history(exe)[:11]
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, STORE,0,winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key,exe,0,winreg.REG_SZ,json.dumps(records))
    return records


def capture(exe, seconds):
    exe = graphics.executable(exe)
    if type(seconds) is not int or seconds not in (15,30,60):
        raise ValueError('Choose 15, 30 or 60 seconds.')
    if not LOCK.acquire(False):
        raise ValueError('A capture is already running.')
    try:
        if not PRESENT.is_file():
            raise ValueError('Install NVIDIA FrameView SDK or import a PresentMon CSV.')
        if not any((p.info['name'] or '').lower()==exe for p in psutil.process_iter(['name'])):
            raise ValueError('Start the selected game first, then return to capture.')
        revision = graphics.inspect(exe)['revision']
        with drivers._verified(PRESENT,'NVIDIA'):
            result = subprocess.run([str(PRESENT),'--process_name',exe,'--output_stdout',
                '--v1_metrics','--no_console_stats','--no_track_input','--session_name','TLT-'+uuid.uuid4().hex,
                '--delay','5','--timed',str(seconds),'--terminate_after_timed'],
                timeout=seconds+25,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            raise OSError('FrameView could not start a trace. Check permissions or import a PresentMon CSV.')
        if revision != graphics.inspect(exe)['revision']:
            raise ValueError('The profile changed during capture. Repeat with stable settings.')
        return record(exe,result.stdout.decode('utf-8','replace'),seconds,revision,'Live')
    finally:
        LOCK.release()
