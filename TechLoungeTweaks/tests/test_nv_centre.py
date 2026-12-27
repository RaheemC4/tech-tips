from contextlib import nullcontext
import ctypes
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import graphics_profiles as gp
import nv_bench
import nv_controls as controls
import nv_display
import nv_video
import nvprofile
from test_tuning import TestDriver


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.driver = TestDriver()
        self.driver.name = 'Example'
        self.driver.data.update({0x10835002:(237,True),0x1083500a:(237,True),0x10308298:(0,False),
                                 0x00a879cf:(0x47814940,True),0x10e41df3:(12,True),0x10e41df7:(6,True)})
        self.enterContext(patch('nv_driver.session', side_effect=lambda:nullcontext(self.driver)))
        self.store = {}
        def receipt(exe, data=None):
            if data is not None:
                self.store[exe] = data
            return self.store.get(exe,{})
        self.enterContext(patch.object(gp,'_receipt',side_effect=receipt))

    def test_coupled_limits_and_review_approval(self):
        rev = gp.inspect('')['revision']
        edits = {'limit':230}
        reviewed = gp.review('',rev,edits)['changes']
        self.assertEqual(reviewed,{'limit':[237,230],'panelLimit':[237,230]})
        self.assertEqual(self.driver.commits,0)
        with self.assertRaises(ValueError):
            gp.apply('',rev,{'limit':235},approved=reviewed)
        with self.assertRaises(ValueError):
            gp.apply('',rev,{'limit':0,'panelLimit':237})
        self.assertEqual(self.driver.commits,0)
        self.assertEqual(gp.apply('',rev,edits,approved=reviewed),2)
        self.assertEqual(self.driver.data[0x1083500a],(230,True))
        self.assertEqual(self.driver.data[0x10e41df3],(12,True))

    def test_history_bound_and_external_change(self):
        for i in range(13):
            gp.apply('',gp.inspect('')['revision'],{'limit':i+30})
            self.assertEqual(len(gp.inspect('')['history']),min(i+1,12))
        self.driver.data[0x1083500a]=(200,True)
        snap = gp.inspect('')
        self.assertEqual(snap['undo'], ['limit'])
        gp.apply('',snap['revision'],{},True)
        self.assertEqual(self.driver.data[0x1083500a],(200,True))
        self.assertEqual(self.driver.data[0x10835002],(41,True))

    def test_legacy_receipt(self):
        self.store[''] = dict(profile='Base Profile',changes={'limit':[300,237]})
        self.assertEqual(gp.inspect('')['history'][0]['restore'],{'limit':300})

    def test_numeric_control_boundaries(self):
        for key,lo,hi in [('limit',20,1000),('target',60,500),('background',20,200),
                         ('peak',400,4000),('grey',10,100),('srScale',33,100),('rrScale',33,100),
                         ('contrast',0,200),('intensity',0,100)]:
            with self.subTest(key=key):
                for value in (lo-1,hi+1,True,lo+0.0):
                    self.assertFalse(controls.valid(key,value))
                for value in (lo,lo+1,hi-1,hi):
                    self.assertTrue(controls.valid(key,value))
        self.assertTrue(controls.valid('target',0x1000000))
        self.assertFalse(controls.valid('peak',0))
        self.assertEqual(len(set(row[0] for row in controls.CONTROLS.values())),len(controls.CONTROLS))

    def test_preview_all_and_no_risky_defaults(self):
        self.assertFalse({'latency','sync','limit','gsync','hdr','peak','fg','power','rebar'} & controls.BALANCED.keys())
        for key in controls.BALANCED:
            self.driver.data[controls.CONTROLS[key][0]]=(None,False)
        settings = nvprofile.scan_state()['settings']
        self.assertEqual(len(settings),10)
        self.assertEqual({r['key'] for r in settings},set(controls.BALANCED))
        self.assertEqual(self.driver.commits,0)

    def test_dynamic_warning(self):
        result = gp.review('',gp.inspect('')['revision'],{'fgMode':4})
        self.assertIn('V-Sync',result['warnings'][0])
        clean = gp.review('',gp.inspect('')['revision'],{'fgMode':4,'limit':0,'sync':0x08416747})
        self.assertFalse(any('V-Sync' in msg for msg in clean['warnings']))

    def test_portable_and_untrusted_nip(self):
        profile=gp.inspect('')
        data = nvprofile.export_nip(profile)
        parsed = nvprofile.import_nip(data,profile)
        self.assertEqual(parsed['edits']['limit'],237)
        self.assertEqual(parsed['edits']['srModel'],12)
        for raw in [data.decode('utf16').replace('<SettingValue>237','<SettingValue>0',1).encode('utf16'),
                    b'<!DOCTYPE foo><Profile/>',b'<Profile/>',b'x'*(4*1024*1024+1),
                    b'<ArrayOfProfile><Profile/><Profile/></ArrayOfProfile>']:
            with self.assertRaises(ValueError):
                nvprofile.import_nip(raw,profile)
        self.assertEqual(self.driver.commits,0)


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.d = dict(mode=[3840,2160,240],choices=[[3840,2160,240],[3840,2160,120]],hdr=False)
        self.enterContext(patch.object(nv_display,'_find',side_effect=lambda tag:dict(self.d)))
        self.write = self.enterContext(patch.object(nv_display,'_write',side_effect=lambda d,k,v,*args:self.d.update({k:v})))
        self.enterContext(patch('nv_display.threading.Timer'))
        self.enterContext(patch.object(nv_display,'pending',None))
        self.enterContext(patch.object(nv_display,'last_error',''))

    def test_15_second_deadline(self):
        for elapsed in [14.99,15,15.01]:
            self.d['hdr']=False
            with patch('nv_display.time.monotonic',side_effect=[100,100+elapsed]):
                token = nv_display.preview('1','hdr',False,True)
                nv_display.finish(token,True)
            self.assertEqual(self.d['hdr'],elapsed<15)

    def test_timeout_respects_later_changes(self):
        token=nv_display.preview('1','mode',self.d['mode'],[3840,2160,120])
        self.d['mode']=[1920,1080,60]
        nv_display._timeout(token)
        self.assertEqual(self.d['mode'],[1920,1080,60])
        self.assertEqual(self.write.call_count,1)

    def test_only_enumerated_modes(self):
        with self.assertRaises(ValueError):
            nv_display.preview('1','mode',self.d['mode'],[3840,2160,241])
        self.write.assert_not_called()
        token=nv_display.preview('1','mode',self.d['mode'],[3840,2160,120])
        nv_display._timeout(token)
        self.assertEqual(self.d['mode'],[3840,2160,240])
        self.assertEqual(ctypes.sizeof(nv_display.Mode),220)
        self.assertEqual(ctypes.sizeof(nv_display.Colour),24)

    def test_shutdown_restores_unconfirmed_change(self):
        nv_display.preview('1','hdr',False,True)
        nv_display.stop()
        self.assertFalse(self.d['hdr'])
        self.assertIsNone(nv_display.pending)


class Frames(unittest.TestCase):
    def test_isolation_outliers_and_lows(self):
        file = 'Application,ProcessID,SwapChainAddress,MsBetweenPresents\n'
        file += 'other.exe,1,1,300\n'*1500+'game.exe,2,8,100\n'*10+'game.exe,2,9,NaN\n'
        file += 'game.exe,2,9,5\n'*988+'game.exe,2,9,15\n'*10+'game.exe,2,9,30\n'*2
        stats = nv_bench.analyse(file,'game.exe')
        self.assertEqual((stats['frames'],stats['p99'],stats['low'],stats['tail']),(1000,15,66.7,33.3))
        self.assertAlmostEqual(stats['fps'],194.2,places=1)
        self.assertLessEqual(len(stats['graph']),180)

    def test_samples_around_cutoffs(self):
        header='Application,CPUFrameTime\n'
        for count in (119,120,121,999,1000,1001):
            data=header+'sample.exe,10\n'*count
            if count<120:
                with self.assertRaises(ValueError):
                    nv_bench.analyse(data,'sample.exe')
            else:
                result=nv_bench.analyse(data,'sample.exe')
                self.assertEqual(result['tail'],100.0 if count>=1000 else None)

    def test_command_boundary(self):
        for seconds in [14,16,29,31,59,61,True]:
            with self.assertRaises(ValueError):
                nv_bench.capture('game.exe',seconds)
        with self.assertRaises(ValueError):
            nv_bench.capture('bad.exe --help',30)


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.values = {}
        self.adapter = ('0001', 'Test GPU', '1')
        self.peak = 'SUB0_DFP9_VAL_TrueHDR_P'
        self.flag = 'Global_VAL_TrueHDR'
        self.enterContext(patch.object(nv_video,'_adapter',return_value=self.adapter))
        self.enterContext(patch.object(nv_display,'displays',return_value=[dict(name='Test',port=9)]))
        self.enterContext(patch.object(nv_video,'_open',side_effect=lambda path,*args:nullcontext(path)))
        reg = self.enterContext(patch.object(nv_video,'w',wraps=nv_video.w))
        reg.REG_DWORD,reg.REG_SZ,reg.KEY_READ,reg.KEY_SET_VALUE,reg.KEY_WOW64_64KEY = 4,1,1,2,256
        reg.CreateKeyEx.side_effect = lambda _,path,*args:nullcontext(path)
        def query(key,name):
            if (key,name) not in self.values:
                raise FileNotFoundError
            return self.values[key,name]
        def write(key,name,_,kind,data):
            self.values[key,name] = (data,kind)
        reg.QueryValueEx.side_effect = query
        reg.SetValueEx.side_effect = write
        reg.DeleteValue.side_effect = lambda key,name:self.values.pop((key,name))
        self.reg = reg

    def test_guarded_undo(self):
        revision = nv_video.status()['revision']
        nv_video.apply(revision,{self.peak:700,self.flag:5})
        with self.assertRaises(ValueError):
            nv_video.apply(revision,{self.flag:0})
        key = nv_video.ROOT+'\\0001'
        self.values[key,'_User_'+self.peak] = (900,4)
        current = nv_video.status()
        self.assertEqual(current['undo'],[self.flag])
        nv_video.apply(current['revision'],{},True)
        fields = nv_video.status()['fields']
        self.assertEqual(fields[self.peak]['value'],900)
        self.assertIsNone(fields[self.flag]['value'])
        self.assertNotIn((key,'_User_Global_XEN_TrueHDR'), self.values)

    def test_video_bounds(self):
        revision = nv_video.status()['revision']
        for edit in ({self.peak:399},{self.peak:4001},{self.flag:1},{self.flag:False},{'SUB0_DFP8_VAL_TrueHDR_P':800}):
            with self.assertRaises(ValueError):
                nv_video.apply(revision,edit)
        self.assertEqual(self.values,{})
        for nits in [400,401,3999,4000]:
            nv_video.apply(nv_video.status()['revision'],{self.peak:nits})
            self.assertEqual(nv_video.status()['fields'][self.peak]['value'],nits)

    def test_failed_video_write_restores_pair(self):
        write = self.reg.SetValueEx.side_effect
        def partial(key,name,*args):
            if name == '_User_Global_XEN_TrueHDR':
                raise OSError('Write failed')
            write(key,name,*args)
        self.reg.SetValueEx.side_effect = partial
        with self.assertRaises(OSError):
            nv_video.apply(nv_video.status()['revision'],{self.flag:5})
        self.assertIsNone(nv_video.status()['fields'][self.flag]['value'])
        self.assertFalse(nv_video.status()['undo'])
