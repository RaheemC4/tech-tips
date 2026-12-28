
"""Portable fixtures for hardware parsing, state transitions and privacy boundaries."""
import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import hardware_inspector as hw
import hardware_reports as reports
import hardware_session as session
import hardware_access as access
import hardware_win as win


def report(*rows,at=1000,warnings=()):
    return dict(rows=list(rows),time=at,warnings=list(warnings),ms=17)


def drive(**kwargs):
    return hw.row('disk-private','Storage','Sample drive','USB',**kwargs)


class InspectorTests(unittest.TestCase):
    def test_pcie_faster_slower_equal_idle_and_unknown(self):
        for gen,width,kind,expected in ((3,4,'SCSIAdapter','slow'),(4,2,'SCSIAdapter','slow'),
            (4,4,'SCSIAdapter','full'),(5,4,'SCSIAdapter','info'),(0,4,'SCSIAdapter','info'),
            (1,1,'Display','info'),(2,4,'Net','info'),(4,3,'System','info')):
            r=hw.row('test','PCIe','Drive',kind)
            hw.pcie(dict(gen=gen,lanes=width,maxgen=4,maxlanes=4,kind=kind),r)
            self.assertEqual(r['state'],expected,(gen,width,kind))
            if kind=='Display':
                self.assertIn('idle',r['note'])

    def test_supplier_limits_are_not_reported_as_throughput(self):
        for speed,flags,link,maximum,state in [(2,0,'480 Mbps','','info'),(2,10,'480 Mbps','10 Gbps+','slow'),
                (2,3,'5 Gbps','5 Gbps','full'),(2,11,'5 Gbps','10 Gbps+','slow'),
                (2,15,'10 Gbps+','10 Gbps+','info'),(1,0,'12 Mbps','','info')]:
            r=hw.row('test','USB','Drive','DiskDrive')
            hw.usb(dict(port=1,speed=speed,flags=flags,ma=800,typec=True),r)
            self.assertEqual((r['link'],r['maximum'],r['state']),(link,maximum,state))
            self.assertEqual(r['details']['Requested power'],'800 mA (configuration limit)')
            self.assertEqual(r['details']['Connector'],'USB-C')

    def test_hub_match_and_hidden_internal_port(self):
        devices=[{'instance':'USB\\ROOT','description':'Hub'},
                 {'instance':'USB\\VID_1234\\SECRET','label':'Webcam','driverKey':'Key','parent':'usb\\root'}]
        ports=[dict(hub='USB\\ROOT',port=1,status=1,speed=2,flags=2,driverKey='key'),
               dict(hub='USB\\ROOT',port=2,status=0,external=False),
               dict(hub='USB\\ROOT',port=3,status=0,external=True),
               dict(hub='USB\\ROOT',port=4,status=2)]
        root,webcam,free,problem=hw.nodes(devices,ports)
        self.assertEqual((webcam['parent'],webcam['link'],webcam['state']),(root['id'],'480 Mbps','slow'))
        self.assertEqual((free['state'],problem['state']),('free','issue'))
        self.assertNotIn('SECRET',json.dumps(webcam))

    def test_model_codes_exclude_instance_revision_and_serial(self):
        for key,code in [(r'PCI\VEN_8086&DEV_100E&SUBSYS_OTHER\SECRET','VEN_8086&DEV_100E'),
                         (r'USB\VID_046D&PID_C52B\SECRET','VID_046D&PID_C52B'),
                         (r'HID\VID_ABCD&PID_0001&MI_00\SECRET','VID_ABCD&PID_0001'),
                         (r'USB\VID_ABCD&PID_12345\SECRET',''),(r'BTH\DEV_ABCDEF012345','')]:
            item=hw.nodes([dict(instance=key)],[])[0]
            self.assertEqual(item['details'].get('Product code',''),code)
            self.assertNotIn('SECRET',json.dumps(item))
        self.assertEqual(hw.model_code(r'USB\VID_123&PID_AAAA'),'')
        self.assertEqual(hw.model_code(r'PCI\VEN_1234&DEV_ABCD-EXTRA'),'')

    def test_missing_disabled_and_problem_devices(self):
        items=hw.nodes([dict(instance=f'ROOT\\{i}',problem=i) for i in (0,22,24,28,43,45)],[])
        self.assertEqual([x['state'] for x in items],['info','info','info','driver','issue','info'])
        self.assertFalse(items[3].get('hidden'))

    def test_panel_placement_and_link_source(self):
        panel=b'\x01'+bytes(7)+(33).to_bytes(4,'little')+bytes(4)
        item=hw.nodes([{'instance':r'PCI\VEN_8086&DEV_A70D&SUBSYS_0','panel':panel}],[])[0]
        self.assertEqual(item['details'],{'Panel':'Front','Lane source':'CPU','Product code':'VEN_8086&DEV_A70D'})
        self.assertNotIn('Lane source',hw.nodes([{'instance':r'PCI\VEN_ABCD&DEV_A70D&SUBSYS_0'}],[])[0]['details'])

    def test_sata_identify_words(self):
        for status,expected in [(0,None),(2,(1.5,6)),(4,(3,6)),(6,(6,6)),(8,None),(65535,None)]:
            self.assertEqual(win.sata_rates(14,status),expected)
        self.assertIsNone(win.sata_rates(65535,2))
        self.assertIsNone(win.sata_rates(6,6))

    def test_refresh_at_active_resolution_and_rounding(self):
        modes=[[3840,2160,120],[1920,1080,240]]
        for current,expected in [(1,'info'),(118,'slow'),(119,'full'),(120,'full'),(121,'info')]:
            with patch.object(win,'screens',return_value=[('id','Test','HDMI',[3840,2160,current],modes)]):
                screen,=hw.displays()
                self.assertEqual((screen['maximum'],screen['state']),('120 Hz',expected))
                self.assertNotIn('240',screen['details']['Rates'])

    def test_memory_below_equal_and_above(self):
        for configured,expected in [(0,'info'),(4799,'slow'),(4800,'full'),(4801,'info'),(65535,'info')]:
            stick=dict(DeviceLocator='A2',BankLabel='Bank A',Capacity=16*1024**3,Manufacturer='Example',
                       PartNumber='Model',Speed=4800,ConfiguredClockSpeed=configured,SMBIOSMemoryType=34)
            with patch.object(hw.sysinfo,'read_wmi',side_effect=[[stick],[{'MemoryDevices':2}]]):
                module,slot=hw.memory()
            self.assertEqual((module['state'],slot['state']),(expected,'free'))
            if configured==4800:
                self.assertEqual(module['details']['Clock'],'2400 MHz')
                self.assertIn('XMP',module['note'])

    def test_network_down_half_and_full_duplex(self):
        adapter=dict(InterfaceGuid='guid',InterfaceType=6,InterfaceDescription='Test',Name='Ethernet',
            HardwareInterface=True,InterfaceOperationalStatus=1,TransmitLinkSpeed=10**9,ReceiveLinkSpeed=10**9,
            MediaDuplexState=2,MaxSpeed=10**9)
        with patch.object(hw.sysinfo,'read_wmi',return_value=[adapter,dict(adapter,MediaDuplexState=1),
                dict(adapter,InterfaceOperationalStatus=2),dict(adapter,MaxSpeed=None),dict(adapter,HardwareInterface=False)]):
            full,half,down,unknown=hw.network()
        self.assertEqual((full['state'],half['state'],down['link'],unknown['state']),('full','slow','Offline','info'))
        self.assertEqual(full['link'],'1 Gbps')
        self.assertEqual(hw.rate(2**64-1),'')

    def test_driver_access_denied_is_partial(self):
        disk=dict(DeviceId='1',FriendlyName='Example',BusType=17,Size=3000,MediaType=4,HealthStatus=1)
        warnings=[]
        with patch.object(hw.sysinfo,'read_wmi',side_effect=[[],[disk],PermissionError()]):
            item,=hw.storage([],warnings)
        self.assertEqual((item['state'],item['details']['Health']),('issue','Warning'))
        self.assertNotIn('Wear',item['details'])
        self.assertTrue(warnings)

    def test_all_providers_failing_is_not_good_health(self):
        with patch.object(hw.device_inventory,'devices',side_effect=OSError()),patch.object(win,'usb_links',side_effect=OSError()),\
                patch.object(hw.sysinfo,'read_wmi',side_effect=OSError()),patch.object(win,'screens',side_effect=OSError()),\
                patch.object(win,'bluetooth',side_effect=OSError()):
            data=hw.scan()
        self.assertEqual(data['rows'],[])
        self.assertGreaterEqual(len(data['warnings']),7)

    def test_bluetooth_devices_exclude_addresses(self):
        with patch.object(win,'bluetooth',return_value=[('010203040506','Headset',True,True),('000000000001','Pad',False,True)]):
            r,=hw.paired([dict(instance='BTHENUM\\DEV_010203040506',battery=0)])
            self.assertEqual(r['details']['Battery'],'0%')
            self.assertNotIn('010203040506',json.dumps(r))
            self.assertEqual(next(hw.paired([],True))['name'],'Pad')


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.path=self.dir/'history.json'
        p=patch.object(reports,'local_file',return_value=self.path)
        p.start()
        self.addCleanup(p.stop)

    def test_dropouts_and_boundaries(self):
        for delta,count in ((59,1),(60,1),(61,0)):
            data=reports.load(self.dir/'missing')
            reports.update(data,report(drive()),'Scan')
            reports.update(data,report(at=1001),'Scan')
            reports.update(data,report(drive(),at=1001+delta),'Scan')
            self.assertEqual(sum(e['event']=='Possible dropout' for e in data['events']),count)
            self.assertIn('Connected',[e['event'] for e in data['events']])

    def test_partial_scan_never_disconnects_a_drive(self):
        reports.record(report(drive()))
        events,_=reports.record(report(at=1002,warnings=['Storage details incomplete. Check Windows permissions or refresh.']))
        self.assertFalse(any(e['event']=='Disconnected' for e in events))
        self.assertIn(drive()['id'],reports.load(self.path)['last'])

    def test_speed_errors_and_deduplication(self):
        item=hw.row('link','Network','Cable','Ethernet','1 Gbps')
        item['errors']=2
        reports.record(report(item))
        events,alerts=reports.record(report(dict(item,link='100 Mbps',errors=3),at=1002))
        self.assertEqual(alerts,['Cable'])
        self.assertIn('1 Gbps → 100 Mbps',[e['detail'] for e in events])
        self.assertEqual(reports.record(report(dict(item,link='100 Mbps',errors=3),at=1003))[1],[])

    def test_tray_collects_dashboard_alerts_once(self):
        with patch.object(reports,'preferences',return_value={'monitor':True}):
            reports.record(report(drive(state='slow')),'Device change')
        self.assertTrue(reports.record(report(drive(state='slow'),at=1001),'Tray')[1])
        self.assertFalse(reports.record(report(drive(state='slow'),at=1002),'Tray')[1])

    def test_successful_eject_does_not_imply_dropout(self):
        now=int(time.time())
        reports.record(report(drive(),at=now))
        reports.note_eject(drive())
        reports.record(report(at=now+1))
        events,_=reports.record(report(drive(),at=now+5))
        self.assertNotIn('Possible dropout',[e['event'] for e in events])

    def test_days_and_count_bounds(self):
        now=5000000
        events=[dict(time=now-reports.DAYS+i,event='Scan',name='Test',id='',detail=str(i)) for i in (-1,0,1)]
        data={'last':{},'events':events}
        reports.update(data,report(at=now),'Manual')
        self.assertEqual([x['detail'] for x in data['events']],['1','0 devices'])
        for count in (1998,1999,2000):
            data={'last':{},'events':[events[-1]]*count}
            reports.update(data,report(at=now),'Manual')
            self.assertEqual(len(data['events']),min(count+1,2000))

    def test_rename_and_corrupt_cache(self):
        self.path.write_text('{bad json')
        reports.record(report(drive()))
        for length in (63,64,65):
            if length>64:
                with self.assertRaises(ValueError):reports.rename(drive()['id'],'a'*length)
            else:
                reports.rename(drive()['id'],'a'*length)
                d=drive()
                reports.record(report(d))
                self.assertEqual(d['alias'],'a'*length)
        reports.rename(drive()['id'],'')
        self.assertEqual(reports.load(self.path)['aliases'],{})

    def test_share_rejects_unsafe_labels_and_ignores_bad_files(self):
        for name in ('','..','a/b','a:b','x'*49):
            with self.assertRaises(ValueError):reports.share(report(drive()),name,self.dir)
        for name in ('Desk','Work','x'*48):
            reports.share(report(drive(state='issue' if name=='Work' else 'info')),name,self.dir)
        (self.dir/'tlt-junk.json').write_text('not a report')
        (self.dir/'tlt-oversize.json').write_bytes(b'x'*4097)
        (self.dir/'tlt-fake.json').write_text(json.dumps(dict(reports.fleet_summary(report(),'Fake'),issues=-1)))
        fleet=reports.fleet(self.dir)
        self.assertEqual((len(fleet),fleet[0]['name']),(3,'Work'))
        self.assertNotIn('Sample drive',json.dumps(fleet))
        self.assertNotIn('Sample drive',''.join(f.read_text() for f in self.dir.glob('tlt-*.json')))

    def test_exports_hide_internal_target_and_escape_formulas(self):
        item=dict(drive(),name='=DANGEROUS()',_target='NEVER SEND',note='a|b <img>')
        for fmt in ('json','csv','md'):
            self.assertNotIn('NEVER SEND',reports.export(report(item),fmt))
        self.assertEqual(list(csv.reader(io.StringIO(reports.export(report(item),'csv'))))[1][0],"'=DANGEROUS()")
        self.assertIn(r'a\|b &lt;img&gt;',reports.export(report(item),'md'))
        with self.assertRaises(ValueError):reports.export(report(item),'exe')


class AccessTests(unittest.TestCase):
    def test_tray_routes_and_exit_share_real_wait(self):
        import ctypes
        import companion_signals
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.CreateEventW.restype=ctypes.c_void_p
        done=threading.Event()
        received=[]
        delivered=threading.Event()
        events={}
        def make(name,access):
            self.assertEqual(access,0x100000)
            handle=ctypes.c_void_p(kernel.CreateEventW(None,False,False,None))
            self.assertTrue(handle.value)
            events[name]=handle
            return handle
        def inspect(view):
            received.append(view)
            delivered.set()
        def close():
            done.set()
            raise SystemExit  # End the isolated listener and release its handles.
        with patch.object(companion_signals,'_open',side_effect=make):
            self.assertTrue(companion_signals.watch_exit(close,inspect))
        for name in ('InspectNow','InspectHistory','InspectSettings'):
            delivered.clear()
            self.assertTrue(kernel.SetEvent(events[name]))
            self.assertTrue(delivered.wait(2))
        self.assertEqual(received,['Devices','History','Settings'])
        self.assertFalse(done.is_set())
        self.assertTrue(kernel.SetEvent(events['ExitWindows']))
        self.assertTrue(done.wait(2))

    def test_command_csv_has_no_phantom_device_and_exact_markdown(self):
        sample=report(drive())
        for fmt in ('csv','md','json'):
            out=io.BytesIO()
            with patch.object(access,'_pipe',return_value=out),patch.object(hw,'scan',return_value=sample):
                self.assertEqual(access.entry(['list',fmt]),0)
            text=out.getvalue().decode('utf8')
            self.assertTrue(text.endswith('\n'))
            if fmt=='csv':
                self.assertEqual([len(row) for row in csv.reader(io.StringIO(text))],[8,8])
            elif fmt=='md':
                self.assertEqual(text,reports.export(sample,'md'))
            else:
                self.assertEqual(json.loads(text),sample)

    def test_read_only_mcp(self):
        msgs=[dict(jsonrpc='2.0',id=1,method='initialize'),dict(jsonrpc='2.0',method='notifications/initialized'),
              dict(jsonrpc='2.0',id=2,method='tools/list'),dict(jsonrpc='2.0',id=3,method='tools/call',
                   params={'name':'hardware_issues','arguments':{}})]
        raw=b'bad\n'+b''.join(json.dumps(m).encode()+b'\n' for m in msgs)
        out=io.BytesIO()
        with patch.object(reports,'preferences',return_value={'mcp':True}),\
                patch.object(hw,'scan',return_value=report(drive(),dict(drive(state='issue'),_target='secret'))):
            access.serve(io.BytesIO(raw),out)
        error,init,tools,reply=map(json.loads,out.getvalue().splitlines())
        self.assertEqual(error['error']['code'],-32700)
        self.assertEqual(init['result']['protocolVersion'],'2025-06-18')
        self.assertEqual([x['name'] for x in tools['result']['tools']],['hardware_list','hardware_issues'])
        payload=json.loads(reply['result']['content'][0]['text'])
        self.assertEqual([r['state'] for r in payload['rows']],['issue'])
        self.assertNotIn('secret',str(payload))
        with patch.object(reports,'preferences',return_value={'mcp':False}):
            silent=io.BytesIO()
            access.serve(io.BytesIO(raw),silent)
            self.assertEqual(silent.getvalue(),b'')

    def test_mcp_rejects_writes_and_arbitrary_arguments(self):
        for params in ({'name':'eject'},{'name':'hardware_list','arguments':{'path':'other'}}):
            reply=access.rpc(dict(jsonrpc='2.0',id='a',method='tools/call',params=params))
            self.assertEqual(reply['error']['code'],-32602)

    def test_export_refuses_overwrite_and_cancel(self):
        class Host:
            _window=unittest.mock.Mock()
        state=session.Session()
        state.current=report(drive())
        with tempfile.TemporaryDirectory() as directory:
            dest=Path(directory)/'disk.json'
            Host._window.create_file_dialog.return_value=None
            self.assertEqual(state.run(Host,'export','json'),{})
            self.assertFalse(dest.exists())
            Host._window.create_file_dialog.return_value=[str(dest)]
            state.run(Host,'export','json')
            self.assertEqual(json.loads(dest.read_text())['rows'][0]['name'],'Sample drive')
            with self.assertRaises(FileExistsError):state.run(Host,'export','json')

    def test_eject_verifies_target_system_disk_and_enclosure_before_request(self):
        item=dict(drive(),_target='usb-handle',eject=True)
        with patch.object(win,'request_eject',side_effect=AssertionError('Unexpected Windows eject')):
            for rows in ([],[dict(item,id='changed')],[item,item]):
                with patch.object(hw,'scan',return_value=report(*rows)),self.assertRaises(ValueError):
                    session.eject(item)
            for boot,system,bus in ((True,False,7),(False,True,7),(False,False,17)):
                disk=dict(Number=1,BusType=bus,IsSystem=system,IsBoot=boot)
                with patch.object(hw,'scan',return_value=report(item)),\
                        patch.object(hw.sysinfo,'read_wmi',side_effect=[[disk],[dict(Index=1,PNPDeviceID='private')]]),\
                        self.assertRaises(ValueError):
                    session.eject(item)
        with patch.object(hw,'scan',return_value=report(item)),\
                patch.object(hw.sysinfo,'read_wmi',side_effect=[[dict(Number=1,BusType=7,IsSystem=False,IsBoot=False)],
                                                                [dict(Index=1,PNPDeviceID='private')]]),\
                patch.object(win,'request_eject',return_value='Windows accepted') as request,patch.object(reports,'note_eject'):
            self.assertEqual(session.eject(item),'Windows accepted')
            request.assert_called_once_with('usb-handle')

    def test_live_watch_coalesces_and_disposes(self):
        done=threading.Event()
        calls=[]
        watch=win.Watch(lambda:(calls.append(1),done.set()))
        try:
            for _ in range(30):watch._change()
            self.assertTrue(done.wait(3))
            self.assertEqual(calls,[1])
        finally:
            watch.close()
        watch.close()
        self.assertFalse(watch.handle.value)
        self.assertIsNone(watch.callback)
        self.assertIsNone(watch.timer)

    def test_bridge_caches_short_visits_but_refresh_rechecks(self):
        class Host:
            _emit=lambda *args:None
        state=session.Session()
        with patch.object(hw,'scan',side_effect=[report(drive()),report(drive(state='slow'))]),\
                patch.object(reports,'record',return_value=([],[])):
            try:
                first=state.run(Host,'open')
                state.run(Host,'leave')
                self.assertEqual(state.run(Host,'open')['revision'],first['revision'])
                current=state.run(Host,'refresh')
                self.assertEqual(current['rows'][0]['state'],'slow')
                self.assertEqual(current['revision'],2)
                with self.assertRaises(ValueError):state.run(Host,'eject',drive()['id'],1)
            finally:state.close()
