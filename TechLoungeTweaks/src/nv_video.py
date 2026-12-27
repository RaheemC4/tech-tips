"""RTX Video settings on NVIDIA display-class keys. Undocumented driver values.
Mapping reference: github.com/marcmy/RTX-Video-Tuner. Never change binary data.
"""
import hashlib
import json
import re
import threading
import winreg as w

ROOT = r'SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
LOG = r'Software\TechLoungeTweaks\VideoUndo'
LOCK = threading.RLock()


def _open(path, access=w.KEY_READ):
    return w.OpenKey(w.HKEY_LOCAL_MACHINE, path, 0, access | w.KEY_WOW64_64KEY)


def _get(key, name):
    try:
        value, kind = w.QueryValueEx(key, name)
        if kind != w.REG_DWORD:
            raise ValueError('Unrecognised driver data. Change video settings in NVIDIA app.')
        return value
    except FileNotFoundError:
        return None


def _adapter():
    candidates = []
    with _open(ROOT) as root:
        for i in range(w.QueryInfoKey(root)[0]):
            name = w.EnumKey(root, i)
            if not re.fullmatch('[0-9]{4}', name):
                continue
            try:
                with _open(ROOT+'\\'+name) as key:
                    title = w.QueryValueEx(key,'DriverDesc')[0]
                    hardware = w.QueryValueEx(key,'MatchingDeviceId')[0]
                    if 'NVIDIA' in title and hardware.lower().startswith('pci\\ven_10de'):
                        candidates.append((name, title, w.QueryValueEx(key,'DriverVersion')[0]))
            except OSError:
                continue
    if len(candidates) != 1:
        raise ValueError('Choose RTX Video in NVIDIA app on systems without a single NVIDIA display adapter.')
    return candidates[0]


def _catalog(key):
    fields = {
        'Global_VAL_SuperResolution': ('Video Super Resolution',{0:'Off',1:'Quality 1',2:'Quality 2',3:'Quality 3',4:'Quality 4',5:'Auto'}),
        'Global_VAL_SuperResolution_Auto': ('Automatic GPU priority',{0:'Level 0',1:'Level 1',2:'Level 2'}),
        'Global_VAL_TrueHDR': ('RTX Video HDR',{0:'Off',5:'On'}),
        'Global_VAL_RTXVideoFlags': ('Activity indicator',{0:'Off',257:'On'})}
    # One adapter only. Use the connected NVIDIA output bit, never a guessed port.
    import nv_display
    connected = {'SUB0_DFP'+str(d['port']): d['name'] for d in nv_display.displays() if d['port'] is not None}
    for prefix in sorted(connected):
        for letter,label,low,high in [('P','Peak nits',400,4000),('M','Middle grey',10,100),
                                       ('S','Saturation',0,200),('C','Contrast',0,200)]:
            fields[prefix+'_VAL_TrueHDR_'+letter] = (connected[prefix]+' · '+label, [low, high])
    return fields


def _read(key, fields):
    return {k:[_get(key,'_User_'+keyname) for keyname in (k,k.replace('_VAL_','_XEN_'))] for k in fields}


def _revision(adapter, values):
    return hashlib.sha256(json.dumps([adapter,values],sort_keys=True).encode()).hexdigest()


def _undo(adapter, values):
    try:
        with _open(LOG) as key:
            data = json.loads(w.QueryValueEx(key,adapter[0])[0])
        if data['adapter'] == list(adapter):
            return {k:v for k,v in data['before'].items() if k in values and data['after'][k] == values[k]}
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        pass
    return {}


def status():
    with LOCK:
        adapter = _adapter()
        with _open(ROOT+'\\'+adapter[0]) as key:
            fields = _catalog(key)
            values = _read(key,fields)
        return dict(adapter=adapter[1], revision=_revision(adapter,values), undo=list(_undo(adapter,values)),
                    fields={k:dict(label=label, options=opts, value=values[k][0]) for k,(label,opts) in fields.items()})


def _store(key, pairs):
    for k, pair in pairs.items():
        for field, value in zip((k,k.replace('_VAL_','_XEN_')),pair):
            name = '_User_'+field
            if value is None:
                if _get(key,name) is not None:
                    w.DeleteValue(key,name)
            else:
                w.SetValueEx(key,name,0,w.REG_DWORD,value)


def apply(revision, edits, undo=False):
    if not isinstance(edits,dict) or type(undo) is not bool:
        raise ValueError('Invalid RTX Video request.')
    with LOCK:
        adapter = _adapter()
        with _open(ROOT+'\\'+adapter[0],w.KEY_READ|w.KEY_SET_VALUE) as key:
            fields = _catalog(key)
            values = _read(key,fields)
            if _revision(adapter,values) != revision:
                raise ValueError('Video settings changed. Reload first.')
            targets = _undo(adapter,values) if undo else {}
            if not undo:
                for k,value in edits.items():
                    if k not in fields or type(value) is not int:
                        raise ValueError('Invalid video control.')
                    opts = fields[k][1]
                    if not (value in opts if isinstance(opts,dict) else opts[0] <= value <= opts[1]):
                        raise ValueError('Video setting out of range.')
                    targets[k] = [value,0x80000001]
            before = {k:values[k] for k in targets}
            if not before or before == targets:
                raise ValueError('No matching changes.')
            with w.CreateKeyEx(w.HKEY_LOCAL_MACHINE,LOG,0,w.KEY_SET_VALUE|w.KEY_WOW64_64KEY) as log:
                w.SetValueEx(log,adapter[0],0,w.REG_SZ,json.dumps(dict(adapter=adapter,before=before,after=targets)))
            try:
                _store(key,targets)
                if _read(key,targets) != targets:
                    raise OSError('Driver values changed during verification.')
            except OSError:
                for k, pair in _read(key,before).items():
                    if all(v in (before[k][i],targets[k][i]) for i,v in enumerate(pair)):
                        _store(key,{k:before[k]})
                raise
            return 'Video preferences verified. Restart playback. The driver may cache values until sign-in.'
