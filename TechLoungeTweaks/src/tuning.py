"""Read-only evidence and conflict checks, plus settings shared with the tray."""
import ctypes
import json
import winreg

import graphics_profiles
import switch_history as history

ROOT = r'Software\TechLoungeTweaks'
APPS = ('OneDrive', 'Dropbox', 'GoogleDriveFS', 'qbittorrent', 'Syncthing', 'Everything')
COMPETITIVE = {'games_task', 'prio_sep', 'net_throttle', 'timer_coalescing', 'power_throttle', 'fse'}
MMCSS = 'https://learn.microsoft.com/en-us/windows/win32/procthread/multimedia-class-scheduler-service'
REVIEW = {
    'games_task': ('Retired', 'Microsoft reports that GPU and I/O priority are unused. High scheduling treats task priority as 2. Use Undo changes to reverse a saved edit.', MMCSS),
    'net_throttle': ('Partial evidence', 'SystemResponsiveness sets the CPU share for lower priority work. Check audio under load. A change in network latency is unproven.', MMCSS),
    'dynamic_tick': ('Debug option', 'Microsoft documents this boot option for debugging only. Avoid using it as a general gaming preset.',
                     'https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set'),
    'prio_sep': ('Workload dependent', 'Windows adjusts foreground priority dynamically. The value 38 does not establish a frame time benefit.',
                 'https://learn.microsoft.com/en-us/windows/win32/procthread/priority-boosts'),
    'hags': ('Hardware dependent', 'Requires compatible hardware and drivers. Restart and compare frame times in the same game.',
             'https://devblogs.microsoft.com/directx/hardware-accelerated-gpu-scheduling/'),
    'power_throttle': ('Trade-off', 'Exempting background work from throttling can raise power use. Check temperatures and frame times on battery and mains.'),
    'fse': ('Compatibility', 'Try this only for a fullscreen issue. Compare the same display mode and check switching between windows.'),
    'game_mode': ('Windows feature', 'Windows can prioritise a game. Check whether frame times improve in your workload.'),
    'nagle': ('Protocol dependent', 'TCP acknowledgement settings cannot improve UDP traffic. The result depends on the game protocol.'),
    'nic_offload': ('Hardware dependent', 'Disabling offloads shifts work to the CPU. Compare throughput and CPU use under load.'),
    'nv_preempt': ('Unproven', 'Driver support is not established by these registry entries. Compare frame times with the stock driver.'),
    'nv_write_combine': ('Unproven', 'A matching registry value does not establish that this NVIDIA driver honours the option.'),
    'timer_coalescing': ('Unproven', 'This registry value alone cannot confirm how Windows groups timer callbacks.'),
    'nv_pstate': ('Unproven', 'A registry match cannot confirm the GPU clock or power state.'),
    'mem_integrity': ('Security trade-off', 'Disabling kernel protection can prevent games with anti-cheat from starting.'),
    'mitigations': ('Security trade-off', 'Turning off processor protections reduces security. Avoid using this to tune a game.'),
}


def setting(name, default=''):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ROOT) as key:
            return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return default


def save(name, value):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ROOT) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def preferences():
    try:
        data = json.loads(setting('PlaySettings', '{}'))
        return validate(data)
    except (ValueError, TypeError, RecursionError):
        return validate({})


def validate(data):
    if not isinstance(data, dict):
        raise ValueError('Invalid preferences.')
    result = {}
    for key, default in (('monitor', True), ('defer', True)):
        value = data.get(key, default)
        if type(value) is not bool:
            raise ValueError('Choose on or off.')
        result[key] = value
    games, apps = data.get('games', []), data.get('apps', [])
    if not isinstance(games, list) or len(games) > 40 or not isinstance(apps, list) or len(apps) > len(APPS):
        raise ValueError('Choose up to 40 games.')
    if any(app not in APPS for app in apps):
        raise ValueError('Unknown background app.')
    result['games'] = sorted({graphics_profiles.executable(g) for g in games})
    result['apps'] = sorted(set(apps))
    if apps and not games:
        raise ValueError('Add a game before choosing background apps.')
    return result


def playing():
    config = preferences()
    if not config['defer']:
        return False
    state = ctypes.c_int()
    if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value == 3:
        return True
    if not config['games']:
        return False
    import psutil
    pid = ctypes.c_ulong()
    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = ctypes.c_void_p
    user.GetWindowThreadProcessId(ctypes.c_void_p(user.GetForegroundWindow()), ctypes.byref(pid))
    try:
        return bool(pid.value and psutil.Process(pid.value).name().lower() in config['games'])
    except psutil.Error:
        return False


def publish(tweaks):
    # The non-elevated companion only compares values. It never executes changes.
    rows = []
    for t in tweaks:
        stack, _ = history.inspect(t)
        if stack:
            for field, value in zip(t.history_fields, stack[0]['after']):
                rows.append(dict(key=t.key, machine=field[0] == winreg.HKEY_LOCAL_MACHINE,
                                 path=field[1], name=field[2], expected=value))
    save('WatchFields', json.dumps(rows))


def report(tweaks):
    rows = []
    for t in tweaks:
        stack, state = history.inspect(t)
        level, note, *url = REVIEW.get(t.key, ('Setting only', t.warning or
            'A matching value confirms configuration only. No performance gain has been measured.'))
        values = history.snapshot(t) if t.history_fields else None
        details = []
        if values is not None:
            for n, (field, value) in enumerate(zip(t.history_fields, values)):
                details.append(dict(name=field[2], current=value, expected=stack[0]['after'][n] if stack else None))
        can_restore = (state == 'matched' and t.key in COMPETITIVE
                       and stack[0].get('enabled', True) and t.check() and not t.error)
        rows.append(dict(key=t.key, name=t.name, level=level, note=note, url=url[0] if url else '',
                         state=state, fields=details, persistent=bool(t.history_fields),
                         restore=stack[0]['id'] if can_restore else None,
                         history=[{k: item[k] for k in ('time', 'before', 'after')} for item in stack]))
    return dict(rows=rows, config=preferences(), apps=APPS, playing=playing())
