
"""Inspector snapshots, bounded local history and opt-in report exchange."""
from collections import Counter
import csv
import io
import itertools
import json
import os
from pathlib import Path
import re
import tempfile
import time

from update_lock import file_lease

DAYS = 30*86400
LIMIT = 2000
ISSUES = ('issue','driver','slow')
STATES = (*ISSUES,'info','free','full')
SETTINGS = ('monitor','notify','mcp')


def preferences():
    import tuning
    return {k:tuning.setting('Hardware'+k,'0')=='1' for k in SETTINGS}


def save_preference(key, enabled):
    if key not in SETTINGS or type(enabled) is not bool:
        raise ValueError('Unknown inspector option.')
    import tuning
    tuning.save('Hardware'+key, '1' if enabled else '0')
    if key in ('monitor','notify'):
        import companion_signals
        try:
            companion_signals.signal('HardwareOptions')
        except (OSError,ImportError):
            return 'Saved. Start the tray companion to use background monitoring.'
    return 'Inspector preferences saved.'


def local_file():
    return Path(os.environ['LOCALAPPDATA'])/'TechLoungeTweaks'/'hardware.json'


def read_file(path, limit=4*1024*1024):
    try:
        if path.is_symlink() or not path.is_file():
            return {}
        with path.open('rb') as stream:
            raw=stream.read(limit+1)
        data=json.loads(raw) if len(raw)<=limit else {}
        return data if isinstance(data,dict) else {}
    except (ValueError,OSError,RecursionError):
        return {}


def atomic(path, obj):
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        try:
            json.dump(obj,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
            f.close()
            os.replace(temp,path)
        finally:
            f.close()
            temp.unlink(missing_ok=True)


def load(path):
    data=read_file(path)
    return {k:data[k] if isinstance(data.get(k),t) else t()
            for k,t in [('last',dict),('events',list),('aliases',dict),('pending',int),('updated',int)]}


def rename(key,name):
    if not isinstance(name,str) or len(name)>64 or not isinstance(key,str) or not re.fullmatch('[a-f0-9]{24}',key):
        raise ValueError('Enter a name of up to 64 characters.')
    path=local_file()
    with file_lease(path.with_suffix('.lock'),2):
        data=load(path)
        aliases=data['aliases']
        if name.strip():
            aliases[key]=' '.join(name.split())
        else:
            aliases.pop(key,None)
        data['aliases']=dict(list(aliases.items())[-500:])
        atomic(path,data)


def visible(rows):
    return [r for r in rows if not r.get('hidden') and r['state']!='free']


def public(scan):
    """Drop private targeting data even for local exports and read-only clients."""
    return dict(time=scan['time'],ms=scan['ms'],warnings=scan['warnings'],
                rows=[{k:v for k,v in r.items() if not k.startswith('_')} for r in scan['rows']])


def update(data, report, source):
    now=report['time']
    events=[e for e in data['events'] if isinstance(e,dict) and type(e.get('time')) is int
            and 0<=now-e['time']<DAYS and all(isinstance(e.get(k),str) for k in ('id','event','name','detail'))]
    previous=data['last']
    # Preserve the last good baseline when Windows briefly loses a provider.
    current={}
    alerts=[]
    def add(kind, key, name, detail=''):
        events.append(dict(time=now,id=key,event=kind,name=name,detail=detail))
        if kind in ('Possible dropout','New issue'):
            alerts.append(name)
    missing=set()
    for warning in report['warnings']:
        if warning.startswith(('Device tree','Some USB','USB hub')):
            missing.update(['USB','PCIe','Audio','HID','Windows','Bluetooth'])
        elif 'details incomplete' in warning:
            missing.add(warning.split(' ')[0].removesuffix('s'))
    for r in visible(report['rows']):
        key=r['id']
        prior=previous.get(key)
        if not isinstance(prior,dict):
            prior={}
        if (type(r.get('errors')) is int and type(prior.get('errors')) is int
                and r['errors']>prior['errors'] and r['state'] not in ISSUES):
            r.update(state='issue',note='Network error counters increased since the previous scan. Check the cable, signal and switch port.')
        if not prior and (previous or data['events']):
            add('Connected',key,r['name'],r['link'])
            if r['bus']=='Storage':
                for e in reversed(events):
                    if now-e['time']>60:
                        break
                    if e['id']==key and e['event'] in ('Eject requested','Disconnected','Possible dropout'):
                        if e['event']=='Disconnected' and not any(x['id']==key and x['event']=='Eject requested'
                                and 0<=e['time']-x['time']<=60 for x in events):
                            add('Possible dropout',key,r['name'],'Reconnected within 60 seconds. This may have been intentional.')
                        break
        if prior.get('link') and r['link'] and prior['link']!=r['link']:
            add('Link changed',key,r['name'],f"{prior['link']} → {r['link']}")
        if r['state'] in ISSUES and prior.get('state')!=r['state']:
            add('New issue',key,r['name'],r['note'])
        current[key]={k:r[k] for k in ('name','link','state','bus','errors') if k in r}
    for key,old in previous.items():
        if key in current or not isinstance(old,dict):
            continue
        if old.get('bus') in missing or (old.get('bus')=='Storage' and 'USB' in missing):
            current[key]=old
        else:
            add('Disconnected',key,str(old.get('name','Device')))
    add('Scan','',source,f'{len(visible(report["rows"]))} devices')
    data.update(last=current,events=events[-LIMIT:],updated=now)
    return alerts


def record(scan,source='Manual'):
    path=local_file()
    try:
        with file_lease(path.with_suffix('.lock'),2):
            data=load(path)
            # A tray scan and a foreground hot-plug refresh can observe the same
            # change. Store a pending notification until the tray consumes it.
            if scan['time']-data['updated']>60:
                data['pending']=0
            alerts=update(data,scan,source)
            if source=='Tray':
                if data['pending']>0:
                    alerts.append('Dashboard changes')
                data['pending']=0
            elif source=='Device change' and alerts and preferences()['monitor']:
                data['pending']=1
            atomic(path,data)
    except (OSError,RuntimeError,ValueError,TypeError):
        scan['warnings'].append('Local history unavailable.')
        return [],[]
    for r in scan['rows']:
        alias=data['aliases'].get(r['id'])
        if isinstance(alias,str) and alias:
            r['alias']=alias[:64]
    return data['events'][::-1],alerts


def note_eject(item):
    path=local_file()
    try:
        with file_lease(path.with_suffix('.lock'),2):
            data=load(path)
            data['events'].append(dict(time=int(time.time()),event='Eject requested',id=item['id'],name=item['name'],detail=''))
            atomic(path,data)
    except (RuntimeError,OSError):
        pass


def export(report,fmt):
    report=public(report)
    if fmt=='json':
        return json.dumps(report,indent=2,ensure_ascii=False)
    fields=['Device','Connection','Kind','Current','Maximum','Status','Notes','Details']
    lines=[fields]
    for r in report['rows']:
        lines.append([r.get('alias',r['name']),r['bus'],r['kind'],r['link'],r['maximum'],r['state'],r['note'],
                      ' · '.join(f'{k} = {v}' for k,v in r['details'].items())])
    if fmt=='csv':
        result=io.StringIO(newline='')
        writer=csv.writer(result)
        for line in lines:
            writer.writerow([("'" if v.lstrip().startswith(('=','+','-','@')) or v.startswith(('\t','\r','\n')) else '')+v for v in line])
        return result.getvalue()
    if fmt=='md':
        import html
        def escape(v):
            return re.sub(r'([\\|\[\]*_~\x60])',r'\\\1',html.escape(' '.join(v.split())))
        lines.insert(1,['---']*len(fields))
        return '# Hardware inspector\n\n'+'\n'.join('| '+' | '.join(map(escape,line))+' |' for line in lines)+'\n'
    raise ValueError('Choose JSON, CSV or Markdown.')


def fleet_summary(report, name):
    if not isinstance(name,str) or not re.fullmatch(r'[\w .-]{1,48}',name) or not name.strip('. '):
        raise ValueError('Give this PC a short label using letters, numbers, spaces, hyphens or dots.')
    rows=visible(report['rows'])
    states=Counter(r['state'] for r in rows)
    return dict(schema=1,name=name.strip(),time=report['time'],devices=len(rows),
                issues=sum(states[k] for k in ISSUES),slow=states['slow'],drivers=states['driver'],
                incomplete=bool(report['warnings']))


def share(report,name,folder):
    from hardware_inspector import token
    summary=fleet_summary(report,name)
    path=folder/('tlt-'+token(summary['name'])+'.json')
    if path.exists() and read_file(path,4096).get('name')!=summary['name']:
        raise ValueError('That label conflicts with another file. Choose a different label.')
    atomic(path,summary)


def fleet(folder):
    result=[]
    for path in itertools.islice(folder.glob('tlt-*.json'),500):
        r=read_file(path,4096)
        if (r.get('schema')==1 and isinstance(r.get('name'),str) and len(r['name'])<=48
                and type(r.get('time')) is int and 0 < r['time']<=time.time()+300
                and all(type(r.get(k)) is int and 0<=r[k]<=100000 for k in ('devices','issues','slow','drivers'))
                and r['drivers']+r['slow']<=r['issues']<=r['devices']):
            result.append({k:r[k] for k in ('name','time','devices','issues','slow','drivers')} |
                          {'incomplete':r.get('incomplete') is True})
    return sorted(result,key=lambda r:(-r['issues'],-r['time']))


def background():
    import hardware_inspector
    if not preferences()['monitor']:
        return {'alerts':0,'issues':0}
    scan=hardware_inspector.scan()
    _,alerts=record(scan,'Tray')
    return dict(alerts=len(alerts),issues=sum(r['state'] in ISSUES for r in scan['rows']))
