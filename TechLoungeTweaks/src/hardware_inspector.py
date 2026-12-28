
"""Local, display-safe inventory. Never hand PnP instance paths to WebView or reports."""
import hashlib
import os
from pathlib import Path
import re
import time

import device_inventory
import hardware_win as win
import sysinfo


def token(value):
    return hashlib.sha256(value.upper().encode('utf-8')).hexdigest()[:24]


def label(value):
    return ' '.join(str(value or '').split())[:180]


def row(key, bus, name, kind, link='', maximum='', state='info', note='', **details):
    return dict(id=token(key), bus=bus, name=label(name) or 'Unknown device', kind=kind,
                link=link, maximum=maximum, state=state, note=note,
                details={k:label(v) for k,v in details.items() if v is not None and str(v).strip()})


def rate(bps):
    if not bps or not 0 < bps < 2**63:
        return ''
    return f'{bps/1e9:g} Gbps' if bps >= 10**9 else f'{bps/1e6:g} Mbps'


def pcie(r, item):
    g, w, mg, mw = (r.get(k) for k in ('gen','lanes','maxgen','maxlanes'))
    def valid(gen, width):
        return gen in range(1, 8) and width in (1,2,4,8,12,16,32)
    if valid(g,w):
        item['link'] = f'Gen {g} ×{w}'
        item['mbps'] = [0,2500,5000,8000,16000,32000,64000,128000][g] * w
    if valid(mg,mw):
        item['maximum'] = f'Gen {mg} ×{mw}'
    if not item['link'] or not item['maximum']:
        return
    item['details']['Capability'] = 'Device maximum. The slot and upstream link may impose a lower limit.'
    if g == mg and w == mw:
        item['state'] = 'full'
    elif g > mg or w > mw:
        item['note'] = 'Windows reported inconsistent link properties. Check again after a rescan.'
    elif r.get('kind') in ('Display','Net'):
        item['note'] = 'This link can slow down at idle. Scan again under load before checking the slot.'
    else:
        item.update(state='slow',note='Below the device maximum. Check the slot generation and shared lanes in the board manual.')


def usb(port, item):
    flags = port.get('flags',0)
    speed = 4 if flags & 4 else 3 if flags & 1 else port['speed']
    capable = 4 if flags & 8 else 3 if flags & 2 else None
    names = {0:'1.5 Mbps',1:'12 Mbps',2:'480 Mbps',3:'5 Gbps',4:'10 Gbps+'}
    item.update(link=names.get(speed,''),maximum=names.get(capable,''),
                mbps={0:1.5,1:12,2:480,3:5000,4:10000}.get(speed))
    item['details']['Hub port'] = str(port['port'])
    if port.get('typec'):
        item['details']['Connector']='USB-C'
    if port.get('external') is False:
        item['details']['Access']='Internal hub port'
    if port.get('ma') is not None:
        item['details']['Requested power'] = f"{port['ma']} mA (configuration limit)"
    if capable and speed in names and speed < capable:
        item.update(state='slow',note='This device supports a faster link. Try a direct SuperSpeed port and a data cable rated for that speed.')
    elif capable and speed == capable:
        if speed == 3:
            item['state'] = 'full'
        else:
            item['note'] = 'Windows confirms SuperSpeedPlus. The exact lane count is unavailable.'


def model_code(instance):
    """Only the vendor and product pair. Exclude revision, instance and serial."""
    match=re.match(r'^(?:USB|HID)\\(VID_[0-9A-F]{4}&PID_[0-9A-F]{4})(?:[&\\]|$)',instance)
    if not match:
        match=re.match(r'^PCI\\(VEN_[0-9A-F]{4}&DEV_[0-9A-F]{4})(?:[&\\]|$)',instance)
    return match[1] if match else ''


def nodes(devices, ports):
    by_driver = {p['driverKey'].casefold():p for p in ports if p.get('driverKey')}
    by_port = {(p['hub'],p['port']):p for p in ports if p['status']==1}
    parent_names = {r['instance']:label(r.get('label') or r.get('name') or r.get('description')) for r in devices}
    result = []
    for r in devices:
        key, kind = r['instance'], r.get('kind') or 'Device'
        prefix = key.partition('\\')[0]
        bus = {'PCI':'PCIe','USB':'USB','HID':'HID','HDAUDIO':'Audio','DISPLAY':'Display'}.get(prefix, 'Windows')
        if prefix.startswith('BTH') or kind == 'Bluetooth' and prefix != 'USB':
            bus = 'Bluetooth'
        if kind in ('AudioEndpoint','MEDIA') and bus == 'Windows':
            bus = 'Audio'
        parent = (r.get('parent') or '').upper()
        name = r.get('label') or r.get('name') or r.get('description')
        if prefix=='PCI':
            name = r.get('name') or r.get('description') or name
        item = row(key,bus,name,kind, Driver=r.get('version'),Provider=r.get('provider'),
                   Package=r.get('inf'), Location=r.get('where'), Connected=parent_names.get(parent))
        code=model_code(key)
        if code:
            item['details']['Product code']=code
        item['parent'] = token(parent) if parent in parent_names else ''
        panel=r.get('panel')
        if isinstance(panel,bytes) and len(panel)>=16 and panel[0]&127 in (1,2):
            # ACPI _PLD, physical panel selector. Do not guess from the hub number.
            value=int.from_bytes(panel[8:12],'little')
            side={0:'Top',1:'Bottom',2:'Left',3:'Right',4:'Front',5:'Back'}.get((value>>3)&7)
            if side and value&1:
                item['details']['Panel']=side
        if prefix=='PCI':
            ident=key.split('&',2)
            if ident[0]=='PCI\\VEN_8086' and len(ident)>1:
                if ident[1] in ('DEV_A70D','DEV_A74D','DEV_460D','DEV_464D'):
                    item['details']['Lane source']='CPU'
                elif re.fullmatch(r'DEV_7AB[0-9A-F]',ident[1]):
                    item['details']['Lane source']='Chipset (shared uplink)'
            pcie(r,item)
        if prefix=='USB':
            port = by_driver.get(r.get('driverKey','').casefold()) or by_port.get((parent,r.get('port')))
            if port:
                usb(port,item)
        battery = r.get('battery')
        if type(battery) is int and 0 <= battery <= 100:
            item['details']['Battery'] = f'{battery}%'
        problem = r.get('problem')
        if problem:
            item['details']['Windows problem code'] = str(problem)
            if problem==22:
                item.update(state='info', note='Disabled in Windows.')
            elif problem in (24,45):
                item.update(state='info', note='Windows cannot currently find this device.')
            else:
                item.update(state='driver' if problem==28 else 'issue',
                            note='No driver is installed. Review Drivers.' if problem==28 else
                                 f'Windows reports code {problem}. Review the device in Device Manager.')
        if prefix in ('ROOT','SWD','ACPI','UEFI','STORAGE','SCSI','DISPLAY') or (
                prefix=='USB' and '&MI_' in key) or bus=='Windows' or kind in ('Volume','SoftwareComponent'):
            item['hidden'] = item['state'] not in ('driver','issue') and bus!='Audio'
        result.append(item)
    for p in ports:
        if p['status']==1 or (p['status']==0 and p.get('external') is False):
            continue
        empty = p['status']==0
        name = parent_names.get(p['hub']) or 'USB hub'
        item = row(p['hub'] + '#' + str(p['port']), 'USB', f"{name} · Port {p['port']}", 'Port',
                   state='free' if empty else 'issue',
                   note='Logical port. Two ports can share one socket.' if empty else
                        f"Hub reported connection status {p['status']}. Check the cable and available power.",
                   Protocol='SuperSpeed' if p.get('protocols',0)&4 else 'USB 2 or earlier' if p.get('protocols') else None)
        if p.get('typec'):
            item['details']['Connector']='USB-C'
        if p.get('companion'):
            item['details']['Companion port']=str(p['companion'])
        item['parent'] = token(p['hub'])
        result.append(item)
    return result


def displays():
    for key, name, connector, mode, choices in win.screens():
        w,h,hz = mode
        peak = max((r for x,y,r in choices if (x,y)==(w,h)), default=None)
        state, note = 'info', ''
        if peak and 1 < hz <= peak:
            if peak - hz > 1:
                state,note = 'slow','A higher rate is available at this resolution. Check Advanced display in Windows.'
            else:
                state='full'
        yield row(key,'Display',name,'Monitor',f'{hz} Hz' if hz>1 else '', f'{peak} Hz' if peak else '',
                  state,note,Resolution=f'{w} × {h}',Connector=connector,
                  Rates=', '.join(str(r) for x,y,r in choices if (x,y)==(w,h)))


def memory():
    sticks = sysinfo.read_wmi('Win32_PhysicalMemory','DeviceLocator,BankLabel,Capacity,Manufacturer,PartNumber,Speed,ConfiguredClockSpeed,SMBIOSMemoryType')
    for i,r in enumerate(sticks):
        slot = r['DeviceLocator'] or r['BankLabel'] or f'Slot {i+1}'
        speed, rated = r['ConfiguredClockSpeed'], r['Speed']
        family = {24:'DDR3',26:'DDR4',30:'LPDDR4',34:'DDR5',35:'LPDDR5'}.get(r['SMBIOSMemoryType'],'RAM')
        def mt(v):
            return f'{v} MT/s' if v and 0 < v < 65535 else ''
        state, note = 'info',''
        if mt(speed) and mt(rated):
            if speed<rated:
                state, note = 'slow','Below the firmware rating. Check memory compatibility and XMP or EXPO support in the board manual.'
            elif speed==rated:
                state='full'
        if mt(speed) and speed <= {'DDR4':2133,'DDR5':4800}.get(family,0) and not note:
            note='This may be a base speed. Firmware may omit XMP or EXPO profiles. Compare the kit specification.'
        yield row(f'ram-{slot}-{i}','Memory', f'{sysinfo._gb(r["Capacity"],0)} {family} · {slot}',
                  'Module',mt(speed),mt(rated),state,note, Bank=r['BankLabel'],Maker=r['Manufacturer'],
                  Model=r['PartNumber'],Clock=f'{speed/2:g} MHz' if mt(speed) else '',
                  **{'Per 64-bit channel':f'{speed*8/1000:g} GB/s theoretical' if mt(speed) else ''})
    arrays = sysinfo.read_wmi('Win32_PhysicalMemoryArray','MemoryDevices')
    count = sum(a.get('MemoryDevices') or 0 for a in arrays)
    if len(sticks)<count<=128:
        for i in range(count-len(sticks)):
            yield row('unused-memory-'+str(i),'Memory',f'Unused memory slot {i+1}', 'Slot',state='free',
                      note=f'{len(sticks)} of {count} slots populated. Check the board manual for placement.')


def board():
    for r in sysinfo.read_wmi('Win32_BaseBoard','Product,Manufacturer'):
        yield row('mainboard','Board',r['Product'],'Motherboard', Maker=r['Manufacturer'])
    for r in sysinfo.read_wmi('Win32_Processor','Name,NumberOfCores,NumberOfLogicalProcessors'):
        yield row('cpu'+str(r['Name']),'Board',r['Name'],'Processor',Cores=r['NumberOfCores'],Threads=r['NumberOfLogicalProcessors'])
    for r in sysinfo.read_wmi('Win32_BIOS','Manufacturer,SMBIOSBIOSVersion,ReleaseDate'):
        yield row('bios','Board',r['Manufacturer'],'BIOS',r['SMBIOSBIOSVersion'] or '', Date=label(r['ReleaseDate'])[:8])
    for i,r in enumerate(sysinfo.read_wmi('Win32_SystemSlot','SlotDesignation,CurrentUsage,MaxDataWidth')):
        usage = r['CurrentUsage']
        yield row(f'slot-{i}','Board',r['SlotDesignation'] or f'Slot {i+1}', 'Slot',
                  {3:'Available',4:'In use',5:'Unavailable'}.get(usage,''),
                  state='free' if usage==3 else 'info',note='Slot designation and occupancy supplied by the motherboard firmware.')


def network():
    import psutil
    counts = psutil.net_io_counters(pernic=True, nowrap=False) or {}
    fields = ('Name,InterfaceDescription,HardwareInterface,InterfaceOperationalStatus,InterfaceGuid,'
              'InterfaceType,MediaDuplexState,MaxSpeed,TransmitLinkSpeed,ReceiveLinkSpeed')
    for r in sysinfo.read_wmi('MSFT_NetAdapter',fields,r'root\StandardCimv2'):
        if not r['HardwareInterface']:
            continue
        up = r['InterfaceOperationalStatus']==1
        wifi = r['InterfaceType']==71
        speed, peak = r['TransmitLinkSpeed'],r['MaxSpeed']
        key = r['InterfaceGuid']
        item = row(key,'Network',r['InterfaceDescription'],'Wi-Fi' if wifi else 'Ethernet' if r['InterfaceType']==6 else 'Adapter',
                   rate(speed) if up else 'Offline',rate(peak),Receive=rate(r['ReceiveLinkSpeed']) if up else '')
        if up:
            if rate(speed):
                item['mbps']=speed/1e6
            if wifi:
                item['details'].update(win.wifi(key))
                item['note']='Wireless rates adapt to signal strength and traffic.'
            elif r['InterfaceType']==6:
                duplex = r['MediaDuplexState']
                item['details']['Duplex']={1:'Half',2:'Full'}.get(duplex,'Unknown')
                if duplex==1 or rate(speed) and rate(peak) and speed<peak:
                    item.update(state='slow',note='Check the Ethernet cable, switch port and automatic negotiation.')
                elif rate(speed) and speed==peak:
                    item['state']='full'
                elif rate(speed) and speed<=100000000:
                    item['note']='If you expected gigabit, check the cable and switch. Windows did not confirm a higher rate.'
            counter = counts.get(r['Name'])
            if counter:
                item['errors']=counter.errin+counter.errout
                item['details']['Errors in / out']=f'{counter.errin} / {counter.errout}'
        yield item


def storage(devices, problems):
    parents = {r['instance']:r for r in devices}
    disks = {str(r['Index']):r for r in sysinfo.read_wmi('Win32_DiskDrive','Index,PNPDeviceID,Model,Size')}
    physical = sysinfo.read_wmi('MSFT_PhysicalDisk','DeviceId,FriendlyName,Size,BusType,HealthStatus,MediaType',sysinfo._STORAGE)
    try:
        counters = {str(r['DeviceId']):r for r in sysinfo.read_wmi('MSFT_StorageReliabilityCounter',
                    'DeviceId,Temperature,Wear,PowerOnHours',sysinfo._STORAGE)}
    except Exception:
        counters = {}
        problems.append('Drive wear and temperature need permission or driver support.')
    for disk in physical:
        number = str(disk['DeviceId'])
        match = disks.get(number,{})
        if abs((match.get('Size') or 0)-(disk['Size'] or 0)) > 16*1024*1024:
            match = {}
        node = (match.get('PNPDeviceID') or '').upper()
        bus = {7:'USB',8:'RAID',10:'SAS',11:'SATA',12:'SD',17:'NVMe'}.get(disk['BusType'],'Storage')
        health = {0:'Healthy',1:'Warning',2:'Unhealthy'}.get(disk['HealthStatus'],'Unknown')
        stats = counters.get(number,{})
        temp,wear,hours = (stats.get(k) for k in ('Temperature','Wear','PowerOnHours'))
        item = row('disk-'+(node or number),'Storage',disk['FriendlyName'] or match.get('Model'),bus,
                   state='issue' if health in ('Warning','Unhealthy') else 'info',
                   note='Back up important files and review drive health.' if health in ('Warning','Unhealthy') else '',
                   Health=health,Capacity=sysinfo._gb(disk['Size']),Media={3:'HDD',4:'SSD',5:'SCM'}.get(disk['MediaType']),
                   Temperature=f'{temp} °C' if temp and 0<temp<150 else None,
                   Wear=f'{wear}%' if wear is not None and 0<=wear<=100 else None,Hours=hours)
        if bus=='SATA' and match:
            negotiated=win.sata(number)
            if negotiated:
                current, maximum=negotiated
                item.update(link=f'{current:g} Gbps',maximum=f'{maximum:g} Gbps',mbps=current*1000)
                if item['state']=='info':
                    if current<maximum:
                        item.update(state='slow',note='Check the SATA cable, port generation and controller settings.')
                    else:
                        item['state']='full'
        for _ in range(15):
            node = (parents.get(node,{}).get('parent') or '').upper()
            if not node:
                break
            if node.startswith(('USB\\','PCI\\')):
                item['parent']=token(node)
                if bus=='NVMe' and parents.get(node,{}).get('gen'):
                    link = dict(link='',maximum='',details={})
                    pcie(parents[node],link)
                    item.update(link=link['link'],maximum=link['maximum'])
                    if 'mbps' in link:
                        item['mbps']=link['mbps']
                    if item['state']=='info':
                        item.update(state=link.get('state','info'),note=link.get('note',''))
                if bus=='USB' and node.startswith('USB\\') and '&MI_' not in node and 'VID_' in node:
                    item['eject']=True
                    item['_target']=node
                break
        yield item


def paired(devices, offline=False):
    for address,name,connected,bonded in win.bluetooth():
        if offline==connected:
            continue
        match=next((r for r in devices if r['instance'].startswith('BTH') and
                    'DEV_'+address in r['instance'] and 'battery' in r),None)
        details={'Pairing':'Paired' if bonded else 'Remembered'}
        if match and 0<=match['battery']<=100:
            details['Battery']=f"{match['battery']}%"
        yield row('radio-'+address,'Bluetooth',name,'Wireless device','Connected' if connected else 'Offline',
                  note='' if connected else 'Review paired devices in Windows Bluetooth settings.',**details)


def leftovers():
    all_rows = device_inventory.devices(include_disconnected=True)
    present = {r['instance'] for r in device_inventory.devices()}
    items = []
    for r in all_rows:
        key = r['instance']
        if key in present:
            continue
        bt = key.startswith('BTH')
        removable = key.startswith(('USB\\','HID\\','DISPLAY\\'))
        item = row(key, 'Bluetooth' if bt else 'Remembered', r.get('name') or r.get('description'),
                   r.get('kind','Device'), 'Offline',note='Keep devices you may reconnect. Review hidden devices in Device Manager.',
                   Package=r.get('inf'),Risk='Review' if bt or removable else 'Leave alone')
        items.append(item)
    try:
        items.extend(paired(all_rows,True))
    except OSError:
        pass
    used = {(r.get('inf') or '').lower() for r in all_rows}
    for path in Path(os.environ['WINDIR'],'INF').glob('oem*.inf'):
        if re.fullmatch(r'oem\d+\.inf',path.name,re.I) and path.name.lower() not in used:
            items.append(row(path.name,'Package',path.name,'Driver','No direct match',
                             note='May support recovery, an extension or a future device. Keep unless you recognise the package.',
                             Risk='Leave alone'))
    return items


def scan():
    start = time.monotonic()
    issues, rows = [], []
    try:
        devices = device_inventory.devices(extra_keys=win.extra_keys)
    except OSError:
        devices = []
        issues.append('Device tree changed or was inaccessible. Try scanning again.')
    try:
        ports, partial = win.usb_links()
        if partial:
            issues.append('Some USB ports were unavailable.')
    except OSError:
        ports=[]
        issues.append('USB hub details unavailable.')
    for name, read in [('Displays',displays),('Storage',lambda:storage(devices,issues)),('Memory',memory),
                       ('Network',network),('Board',board),('Bluetooth',lambda:paired(devices))]:
        try:
            rows.extend(read())
        except Exception:
            issues.append(name+' details incomplete. Check Windows permissions or refresh.')
    rows.extend(nodes(devices,ports))
    # A card and its upstream controller provide independent readings. Only label
    # a known limit when the upstream device explicitly reports a lower ceiling.
    lookup={r['id']:r for r in rows}
    for r in rows:
        parent=lookup.get(r.get('parent'))
        node=parent
        for _ in range(16):
            if not node:
                break
            if 'Lane source' in node['details']:
                r['details']['Lane source']=node['details']['Lane source']
                break
            node=lookup.get(node.get('parent'))
        if parent and r['bus']=='PCIe' and parent['bus']=='PCIe' and parent['maximum']:
            r['details']['Upstream maximum']=parent['maximum']
            if r['state']=='slow' and r['link']==parent['maximum']:
                r['note']='The upstream link matches the current rate. Check the slot and lane sharing.'
        if parent and parent['bus']=='USB' and r['bus']=='USB' and r['state']=='slow':
            if parent.get('mbps') and parent['mbps']<5000:
                r['note']='The upstream hub is running at USB 2 speeds or lower. Try a direct SuperSpeed port.'
            elif parent.get('mbps') and (r.get('mbps') or 0)<parent['mbps']:
                r['note']='The hub has a faster connection. Check the cable and the port between this device and the hub.'
        if parent and r['bus']=='Storage' and r['kind']=='USB' and parent['link']:
            r.update(link=parent['link'],maximum=parent['maximum'],mbps=parent.get('mbps'))
            r['details']['Connection']='USB enclosure link. See its port in Tree.'
            if parent['state']=='slow' and r['state']=='info':
                r['note']='The USB enclosure is below its reported capability. See its port in Tree.'
    return dict(rows=rows, warnings=issues, time=int(time.time()), ms=round((time.monotonic()-start)*1000))
