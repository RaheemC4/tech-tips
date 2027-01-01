"""On-demand companion work. No listener, service or background polling."""
import base64
import ctypes
import csv
import json
import re
import subprocess


def https_probe():
    """Bounded read-only release check through the real packaged worker pipe."""
    import ssl
    import urllib.request
    context = ssl.create_default_context()
    if context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname:
        raise RuntimeError('HTTPS verification must remain enabled.')
    request = urllib.request.Request('https://api.github.com/repos/RaheemC4/tech-tips',
                                     headers={'User-Agent': 'TechLoungeTweaks/1.0'})
    with urllib.request.urlopen(request, context=context, timeout=5) as response:
        data = response.read(65536)
        status = response.status
    if status not in (200, 206) or not data:
        raise RuntimeError('Verified HTTPS did not return data.')
    return {'ok': True, 'certificate_verification': True,
            'status': status, 'bytes_received': len(data)}

THEMES = ('blue', 'blurple', 'purple', 'red', 'green', 'cyan')
ULTIMATE = 'e9a42b02-d5df-448d-aa00-03f14749eb61'
MANAGED_ULTIMATE = 'c4b4b5f7-6c83-4b22-89d9-227f0831e32a'
GUID = r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'


def theme(value=None):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\TechLoungeTweaks') as key:
        if value is not None:
            if value not in THEMES:
                raise ValueError('Unknown theme')
            winreg.SetValueEx(key, 'Theme', 0, winreg.REG_SZ, value)
        try:
            saved = winreg.QueryValueEx(key, 'Theme')[0]
            return saved if saved in THEMES else None
        except FileNotFoundError:
            return None


def power(command):
    result = subprocess.run(['powercfg.exe', *command], capture_output=True,
                            text=True, errors='replace', creationflags=0x08000000, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stdout.strip() or result.stderr.strip() or 'Windows refused this power plan.')
    return result.stdout


def plans():
    result = []
    for line in power(['/list']).splitlines():
        match = re.search(GUID, line)
        if match:
            name = re.search(r'\((.*)\)', line)
            label = name.group(1) if name else match.group()
            if match.group().lower() == MANAGED_ULTIMATE:
                label = 'Ultimate Performance'
            result.append(dict(id=match.group().lower(), name=label,
                               active='*' in line))
    if not result:
        raise RuntimeError('Windows returned no power plans.')
    return result


def select_plan(value):
    available = plans()
    if value == 'ultimate':
        # Localised names are irrelevant: use a fixed, known destination GUID.
        target = next((p['id'] for p in available if p['id'] in (ULTIMATE, MANAGED_ULTIMATE) or
                       p['name'].casefold() == 'ultimate performance'), None)
        if target is None:
            power(['/duplicatescheme', ULTIMATE, MANAGED_ULTIMATE])
        value = target or MANAGED_ULTIMATE
    elif not any(p['id'] == value for p in available):
        raise ValueError('Choose a power plan available on this PC.')
    power(['/setactive', value])
    result = plans()
    if not any(p['id'] == value and p['active'] for p in result):
        raise RuntimeError('Windows did not activate the selected plan.')
    return {'plans': result, 'message': 'Power plan selected.'}


def execute(action, payload, emit):
    if action == 'hardware-scan' and payload is None:
        from hardware_reports import background
        return background()
    if action == 'speed-servers':
        if payload is not None:
            raise ValueError('Server discovery does not accept custom addresses.')
        import speedtest_cli
        return speedtest_cli.list_servers()
    if action == 'https-probe':
        if payload is not None:
            raise ValueError('The HTTPS check accepts no custom address or payload.')
        return https_probe()
    if action == 'update-tools':
        from updates import UpdateManager
        manager = UpdateManager()
        manager._check(include_app=False)
        return manager.apply_all(background=False)
    if action == 'plans':
        return {'plans': plans()}
    if action == 'power':
        return select_plan(payload)
    if action == 'clear-temp':
        if payload is not None:
            raise ValueError('Temporary cleanup does not accept a path or selection.')
        import cleanup
        return cleanup.clear_temp()
    if action == 'scan':
        import cleanup
        return cleanup.summary()
    if action == 'clean':
        import cleanup
        def log(name, freed, skipped):
            emit({'event': 'cleanlog', 'data': {'name': name, 'freed': cleanup.human(freed), 'skipped': skipped}})
        return cleanup.clean_categories(payload, log)
    if action not in ('restore', 'connection', 'drivers'):
        raise ValueError('Unknown quick action')
    from main import Api
    api = Api.__new__(Api)
    api._window = None
    api._busy = set()
    api._emit = lambda name, data: emit({'event': name, 'data': data})
    if action == 'drivers' and payload is not None:
        # Re-resolve the selected GPU and version. Never accept a URL or
        # installer path from a command line.
        import drivers
        if not isinstance(payload, dict) or set(payload) != {'name', 'version'}:
            raise ValueError('Select an available driver update.')
        def label(text):
            emit({'data': {'label': text}})
        label('Checking the driver…')
        gpu = next((g for g in api.check_drivers().get('gpus', [])
                    if g['name'] == payload['name'] and g['status'] == 'update'
                    and g['latest'] == payload['version'] and g['url']), None)
        if not gpu:
            raise ValueError('The driver offer changed. Check for updates again.')
        last_percent = -1
        def progress(frac):
            nonlocal last_percent
            percent = int(100 * frac)
            if percent != last_percent:
                label(f'Downloading driver… {percent}%')
                last_percent = percent
        label('Downloading driver…')
        path = drivers.download(gpu['url'], gpu['vendor'], progress)
        drivers.open_installer(path, gpu['vendor'], status=label)
        return {'message': 'Driver installer opened.'}
    return {'restore': api.restore_point,
            'connection': api.nettest, 'drivers': api.check_drivers}[action]()


def finish_memory_update(action):
    """Use an already approved tray operation. Never request elevation for an update."""
    if action not in ('restore', 'power', 'clean') or not ctypes.windll.shell32.IsUserAnAdmin():
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\TechLoungeTweaks') as key:
            if winreg.QueryValueEx(key, 'MemorySetupPending')[0] != 1:
                return
        import temp_menu
        temp_menu.provision()
    except Exception:
        # An unsuccessful registration leaves the marker for the next eligible launch.
        # It must not turn a completed restore point, power change or cleanup into a failure.
        return


def entry(args):
    """Write results only to a randomly named local pipe owned by the tray.

    Elevated workers accept a small allowlist of actions, never script text or
    arbitrary output paths. The pipe carries results, not privileged commands.
    """
    if len(args) != 3 or not re.fullmatch(r'TLT-[a-f0-9]{32}', args[0]):
        return 2
    pipe_name, action, encoded = args
    if len(encoded) > 8192:
        return 2
    request = json.loads(base64.b64decode(encoded, validate=True))
    if not isinstance(request, dict) or set(request) != {'value', 'user_sid'}:
        return 2
    payload = request['value']
    path = '\\\\.\\pipe\\' + pipe_name
    ctypes.windll.kernel32.WaitNamedPipeW(path, 10000)
    with open(path, 'r+b' if action == 'readings' else 'wb', buffering=0) as stream:
        def emit(data):
            stream.write((json.dumps(data, allow_nan=False) + '\n').encode('utf-8'))
        if action == 'readings':
            # The visible Home tab owns the worker. A single byte requests a
            # new sample and closing the pipe ends the wait immediately.
            import health_readings
            try:
                while True:
                    reading = health_readings.snapshot(usage=False)
                    for item in reading.pop('temperatures'):
                        key = 'cpu' if item['name'] == 'Processor' else 'gpu'
                        reading.setdefault(key, item['degrees'])
                    emit({'data': reading})
                    if stream.read(1) != b'\x01':
                        break
            except OSError:
                pass  # The popup closed during a read or write.
            return 0
        try:
            if action in ('clean', 'clear-temp'):
                identity = subprocess.run(['whoami.exe', '/user', '/fo', 'csv', '/nh'], capture_output=True,
                                          text=True, creationflags=0x08000000, timeout=10, check=True)
                sid = next(csv.reader(identity.stdout.splitlines()))[1]
                if sid != request['user_sid']:
                    raise ValueError('Cleanup must run as the same Windows account that scanned the files.')
            result = execute(action, payload, emit)
            finish_memory_update(action)
            emit({'done': True, 'data': result})
        except Exception as exc:
            emit({'done': True, 'data': {'ok': False, 'error': str(exc)}})
    return 0
