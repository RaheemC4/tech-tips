
"""Dashboard-only actions. The tray and stdio entry points cannot call this bridge."""
from pathlib import Path
import threading
import time

import hardware_inspector as inspector
import hardware_reports as reports
import hardware_win as win


def eject(item):
    target=item.get('_target')
    if not target or not item.get('eject'):
        raise ValueError('Choose one removable USB drive.')
    fresh=inspector.scan()
    matches=[r for r in fresh['rows'] if r.get('_target')==target]
    if len(matches)!=1 or matches[0]['id']!=item['id']:
        raise ValueError('The drive changed or shares its enclosure. Scan again.')
    rows=inspector.sysinfo.read_wmi('MSFT_Disk','Number,IsBoot,IsSystem,BusType',inspector.sysinfo._STORAGE)
    numbers=[r['Index'] for r in inspector.sysinfo.read_wmi('Win32_DiskDrive','Index,PNPDeviceID')
             if inspector.token('disk-'+(r['PNPDeviceID'] or ''))==item['id']]
    if len(numbers)!=1 or not any(r['Number']==numbers[0] and r['BusType']==7 and
                                  r['IsBoot'] is False and r['IsSystem'] is False for r in rows):
        raise ValueError('Windows could not verify a non-system USB drive.')
    message=win.request_eject(target)
    reports.note_eject(item)
    return message


def lookup(item,engine):
    import os
    import winreg
    from urllib.parse import quote
    urls={'Google':'https://www.google.com/search?q=', 'Bing':'https://www.bing.com/search?q=',
          'DuckDuckGo':'https://duckduckgo.com/?q='}
    code=item['details'].get('Product code','')
    if engine=='DeviceHunt' and code:
        bus='usb' if code.startswith('VID_') else 'pci'
        url=f'https://devicehunt.com/view/type/{bus}/vendor/{code[4:8]}/device/{code[-4:]}'
    elif engine in urls:
        query=' '.join(x for x in (item['name'],code) if x)
        url=urls[engine]+quote(query,safe='')
    else:
        raise ValueError('Choose a search provider.')
    # Let the registered URL handler open its own existing session.
    association=r'Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,association) as key:
        if not winreg.QueryValueEx(key,'ProgId')[0].lower().startswith('brave'):
            raise ValueError('Brave is not the default for HTTPS. Copy the device name to search manually.')
    os.startfile(url)
    return 'Opened the model search in Brave.'


class Session:
    def __init__(self):
        self.lock=threading.Lock()
        self.watch_lock=threading.Lock()
        self.current=None
        self.watch=None
        self.when=0
        self.generation=0

    def close(self):
        with self.watch_lock:
            if self.watch:
                self.watch.close()
                self.watch=None

    def run(self,host,action,key='',value=None):
        import webview
        if action=='leave':
            self.close()
            return {'ok':True}
        with self.lock:
            if action in ('open','refresh','changed'):
                with self.watch_lock:
                    if not self.watch and not getattr(host,'_close_in_progress',False):
                        try:
                            self.watch=win.Watch(lambda:host._emit('hardware_changed',{}))
                        except OSError:
                            pass
                if action!='open' or not self.current or time.monotonic()-self.when>=10:
                    self.current=inspector.scan()
                    self.events,_=reports.record(self.current,'Device change' if action=='changed' else 'Manual')
                    self.when=time.monotonic()
                    self.generation+=1
                return dict(reports.public(self.current),events=self.events,options=reports.preferences(),
                            live=bool(self.watch),revision=self.generation)
            if action=='leftovers':
                return {'rows':inspector.leftovers()}
            if action=='option':
                return {'message':reports.save_preference(key,value),'options':reports.preferences()}
            if not self.current:
                raise ValueError('Scan devices first.')
            if action=='export':
                if key not in ('json','csv','md'):
                    raise ValueError('Unknown export format.')
                paths=host._window.create_file_dialog(webview.FileDialog.SAVE,save_filename='Hardware.'+key,
                                                      file_types=(f'Hardware (*.{key})',))
                if not paths:
                    return {}
                path=Path(paths[0] if isinstance(paths,(list,tuple)) else paths)
                if path.suffix.lower()!='.'+key:
                    raise ValueError('Choose a new file of the selected type.')
                text=reports.export(self.current,key)
                with path.open('x',encoding='utf-8-sig' if key=='csv' else 'utf8',newline='') as stream:
                    stream.write(text)
                return {'message':'Report saved.'}
            if action in ('share','fleet'):
                paths=host._window.create_file_dialog(webview.FileDialog.FOLDER,allow_multiple=False)
                if not paths:
                    return {}
                folder=Path(paths[0] if isinstance(paths,(list,tuple)) else paths)
                if action=='share':
                    reports.share(self.current,key,folder)
                return {'fleet':reports.fleet(folder),'message':'Summary shared.' if action=='share' else 'Fleet refreshed.'}
            item=next((r for r in self.current['rows'] if r['id']==key),None)
            if not item:
                raise ValueError('This device changed. Rescan first.')
            if action=='rename':
                reports.rename(key,value)
                item['alias']=' '.join(value.split())
                return {'alias':item['alias'],'message':'Local name saved.'}
            if action=='search':
                return {'message':lookup(item,value)}
            if action=='eject' and type(value) is int and value==self.generation:
                result=eject(item)
                self.current=None
                return {'message':result}
            raise ValueError('The selection changed. Scan again.')
