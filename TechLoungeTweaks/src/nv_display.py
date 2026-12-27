"""Active Windows displays. Only advertised modes and tested output colours.
One pending change, automatically reverted unless confirmed within 15 seconds.
"""
import ctypes as c
import hashlib
import threading
import time
import uuid

import psutil
import nv_driver as nv
from graphics_profiles import executable

user = c.windll.user32
U = c.c_uint32
LOCK = threading.RLock()
pending = None
automatic = None
last_error = ''


class Mode(c.Structure):
    # DEVMODEW display layout, including the display/printer union.
    _fields_ = [('name',c.c_wchar*32),('spec',c.c_uint16),('driver',c.c_uint16),
                ('size',c.c_uint16),('extra',c.c_uint16),('fields',U),('position',c.c_int*2),
                ('orientation',U),('fixed',U),('print',c.c_uint16*5),('form',c.c_wchar*32),
                ('dpi',c.c_uint16),('bits',U),('width',U),('height',U),('flags',U),
                ('hz',U),('rest',U*8)]


class Colour(c.Structure):
    _fields_ = [('version',U),('size',c.c_ushort),('cmd',c.c_ubyte),('pad',c.c_ubyte),
                ('format',c.c_ubyte),('matrix',c.c_ubyte),('range',c.c_ubyte),
                ('bpc',U),('policy',U),('depth',U)]


def _colour(device, cmd=1, values=None):
    target = U()
    nv.call(0xae457190, c.c_char_p(device.encode('ascii')), c.pointer(target))
    data = Colour(version=c.sizeof(Colour)|(5<<16),size=c.sizeof(Colour),cmd=cmd)
    if values:
        data.format,data.bpc,data.range,data.policy = values
        data.matrix = 255  # NV_COLOR_COLORIMETRY_AUTO
    nv.call(0x92f9d80d, target, c.pointer(data))
    return [data.format,data.bpc,data.range,data.policy]


def hdr_details(device):
    # NV_HDR_CAPABILITIES_V1 exposes display-reported luminance, not calibration.
    target, gpu, output = U(), nv.Handle(), U()
    nv.call(0xae457190,c.c_char_p(device.encode('ascii')),c.pointer(target))
    nv.call(0x112ba1a5,target,c.pointer(gpu),c.pointer(output))
    port = output.value.bit_length()-1 if output.value.bit_count() == 1 else None
    data = (U*9)()
    data[0] = 36 | (1<<16)
    try:
        nv.call(0x84f2a8df,target,c.cast(data,c.POINTER(U)))
    except OSError:
        return port,None
    return port,(data[7] & 65535) or None


def _modes(device):
    mode = Mode(size=c.sizeof(Mode))
    if not user.EnumDisplaySettingsW(device,-1,c.byref(mode)):
        raise OSError('Windows could not read the current mode.')
    current = [mode.width,mode.height,mode.hz]
    bits, rotation = mode.bits, mode.orientation
    choices = set()
    i = 0
    while i < 8192 and user.EnumDisplaySettingsW(device,i,c.byref(mode)):
        i += 1
        if (mode.bits == bits and mode.orientation == rotation and mode.hz > 1
                and not mode.flags & 2 and mode.width >= 800 and mode.height >= 600):
            choices.add((mode.width,mode.height,mode.hz))
    return current, [list(x) for x in sorted(choices,reverse=True)]


def _info(kind, adapter, length):
    packet = (U*length)(kind,length*4,*adapter)
    if user.DisplayConfigGetDeviceInfo(c.byref(packet)):
        return None
    return packet


def _vrr(device, enable=None):
    target = U()
    nv.call(0xae457190,c.c_char_p(device.encode('ascii')),c.pointer(target))
    info = (U*6)(24 | (1<<16))
    nv.call(0xdf8fda57,target,c.cast(info,c.POINTER(U)))
    if not info[1]&2:
        return None,False
    state = (U*10)(40 | (1<<16))
    nv.call(0xb73d1ee9,target,c.cast(state,c.POINTER(U)))
    if enable is not None:
        # Preserve the existing max interval and frame splitting bit.
        request = (U*10)(40 | (2<<16),0,(state[2]&2)|int(not enable))
        c.c_uint64.from_buffer(request,16).value = state[1]*1000
        nv.call(0x3eebba1d,target,c.cast(request,c.POINTER(U)))
    return not bool(state[2]&1), bool(info[1]&16)


def _layout():
    # DISPLAYCONFIG_PATH_INFO is 72 bytes, MODE_INFO is 64 bytes.
    for _ in range(3):
        paths, modes = U(),U()
        if user.GetDisplayConfigBufferSizes(2,c.byref(paths),c.byref(modes)):
            raise OSError('Windows display settings unavailable.')
        arr, buf = ((U*18)*paths.value)(), ((U*16)*modes.value)()
        status = user.QueryDisplayConfig(2,c.byref(paths),arr,c.byref(modes),buf,None)
        if not status:
            break
        if status != 122:
            raise OSError('Windows could not read the active display layout.')
    else:
        raise OSError('Display layout is changing. Refresh in a moment.')
    if status:
        raise OSError('Display information unavailable in this session.')
    return paths.value,arr,modes.value,buf


def _scale(target, value, keep):
    count,arr,n,buf = _layout()
    matches = [p for p in arr[:count] if p[5:8] == target]
    if len(matches)!=1:
        raise ValueError('The selected output is no longer active.')
    # DISPLAYCONFIG_PATH_TARGET_INFO.scaling. Validate the same active paths
    # first, without permission for Windows to alter other supplied modes.
    matches[0][11] = value
    for flags in (0x40, 0x80 | (0x200 if keep else 0)):
        if user.SetDisplayConfig(count,arr,n,buf,flags|0x20):
            raise OSError('This scaling mode is unavailable on the selected output.')


def displays():
    count,arr,_,_ = _layout()
    result = []
    for path in arr[:count]:
        src, target = path[:3], path[5:8]
        source = _info(1,src,21)
        name = _info(2,target,105)
        if source is None or name is None:
            continue
        device = c.wstring_at(c.addressof(source)+20,32).split('\0')[0]
        title = c.wstring_at(c.addressof(name)+36,64).split('\0')[0] or device
        tag = hashlib.sha256(bytes(name)[164:]+bytes(source)+bytes(name)[:20]).hexdigest()
        advanced = _info(15,target,9)
        hdr = bool(advanced[5]&32) if advanced and advanced[5]&16 and not advanced[5]&8 else None
        try:
            colour = _colour(device)
        except OSError:
            colour = None
        try:
            port, peak = hdr_details(device)
        except OSError:
            port, peak = None,None
        try:
            adaptive, vrr = _vrr(device)
        except OSError:
            adaptive, vrr = None,None
        # Preferred timing from the display, independent of desktop rotation.
        timing = _info(3,target,20)
        native = [timing[5],timing[6]] if timing and timing[5] and timing[6] else None
        mode, choices = _modes(device)
        result.append(dict(id=tag, name=title, device=device, target=target, port=port, peak=peak, mode=mode, choices=choices,
                           scale=path[11], adaptive=adaptive,vrr=vrr,native=native,
                           colour=colour, hdr=hdr, active=bool(advanced and advanced[8]==2)))
    return result


def _find(tag):
    for display in displays():
        if display['id'] == tag:
            return display
    raise ValueError('The monitor changed. Refresh displays.')


def _write(display, field, value, keep=False):
    device = display['device']
    if field == 'mode':
        mode = Mode(size=c.sizeof(Mode), fields=0x580000)
        mode.width,mode.height,mode.hz = value
        for flags in (2, 1 if keep else 4):
            if user.ChangeDisplaySettingsExW(device,c.byref(mode),None,flags,None):
                raise OSError('Windows declined this resolution or refresh rate.')
    elif field == 'scale':
        _scale(display['target'],value,keep)
    elif field == 'adaptive':
        _vrr(device,value)
    elif field == 'hdr':
        data = (U*6)(16,24,*display['target'],int(value))
        if user.DisplayConfigSetDeviceInfo(c.byref(data)):
            raise OSError('Windows declined the HDR change.')
    elif field == 'colour':
        _colour(device,3,value)
        _colour(device,2,value)


def _restore(change):
    display = _find(change['id'])
    if display[change['field']] == change['after']:
        _write(display,change['field'],change['before'])
        if _find(change['id'])[change['field']] != change['before']:
            raise OSError('Check the restored output in Windows Display settings.')


def finish(token, keep=False):
    global pending, last_error
    with LOCK:
        if not pending or token != pending['token']:
            raise ValueError('Preview ended. Refresh displays.')
        change = pending
        pending = None
        try:
            if keep and time.monotonic() < change['expires']:
                d = _find(change['id'])
                if d[change['field']] != change['after']:
                    raise ValueError('Output changed outside the preview.')
                if change['field'] in ('mode','scale'):
                    try:
                        _write(d,change['field'],change['after'],True)
                    except OSError:
                        _restore(change)
                        raise
                return 'New display settings kept.'
            _restore(change)
            return 'Preview ended.'
        except (OSError,ValueError) as exc:
            last_error = str(exc)
            raise


def _timeout(token):
    try:
        finish(token)
    except (OSError,ValueError):
        pass


def preview(tag, field, before, value):
    global pending, last_error
    with LOCK:
        if pending or automatic:
            raise ValueError('End the current preview or automatic HDR session first.')
        d = _find(tag)
        if field not in ('mode','colour','hdr','scale','adaptive') or d[field] is None or d[field] != before or value == before:
            raise ValueError('Select a different supported setting and refresh if the display changed.')
        if field in ('hdr','adaptive'):
            valid = type(value) is bool
        elif field == 'scale':
            valid = type(value) is int and value in (1,2,3,4,128) and before in (1,2,3,4,5,128)
        else:
            valid = isinstance(value,list) and all(type(x) is int for x in value)
            if field == 'mode':
                valid = valid and value in d['choices']
            else:
                valid = (valid and len(value)==4 and value[0] in range(4) and value[1] in (2,3,4)
                         and value[2] in (0,1) and value[3]==0 and before[3] in (0,1))
        if not valid:
            raise ValueError('Unsupported display selection.')
        last_error = ''
        token = uuid.uuid4().hex
        _write(d,field,value)
        try:
            if _find(tag)[field] != value:
                raise OSError('Output did not match. Reverting the preview.')
        except (ValueError,OSError):
            _write(d,field,before)
            raise
        pending = dict(id=tag,token=token,field=field,before=d[field],after=value,expires=time.monotonic()+15)
        timer = threading.Timer(15,_timeout,(token,))
        timer.daemon = True
        timer.start()
        return token


def _game_loop(rule):
    global automatic, last_error
    while not rule['stop'].wait(2):
        with LOCK:
            if automatic is not rule:
                break
            try:
                running = any((p.info['name'] or '').lower()==rule['exe'] for p in psutil.process_iter(['name']))
                if running and not rule['running']:
                    d = _find(rule['id'])
                    rule.update(running=True,before=d['hdr'])
                    if d['hdr'] is None:
                        raise ValueError('HDR is unavailable.')
                    if d['hdr'] != rule['after']:
                        _write(d,'hdr',rule['after'])
                elif not running and rule['running']:
                    stop()
                    return
            except (OSError,ValueError,psutil.Error) as exc:
                last_error = str(exc)
                stop()
                return


def arm(tag, exe, enable):
    global automatic, last_error
    with LOCK:
        exe = executable(exe)
        if pending or automatic or type(enable) is not bool or _find(tag)['hdr'] is None:
            raise ValueError('Choose one HDR display and end other previews first.')
        last_error = ''
        automatic = dict(id=tag,exe=exe,field='hdr',after=enable,running=False,stop=threading.Event())
        threading.Thread(target=_game_loop,args=(automatic,),daemon=True).start()


def stop():
    global automatic
    with LOCK:
        if pending:
            finish(pending['token'])
        if automatic:
            rule,automatic = automatic,None
            rule['stop'].set()
            if rule['running'] and rule.get('before') is not None and rule['before'] != rule['after']:
                _restore(rule)


def status():
    with LOCK:
        return dict(displays=displays(),auto=automatic['exe'] if automatic else '',error=last_error)
