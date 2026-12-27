"""Curated DWORD settings from NvApiDriverSettings.h and NVPI Revamped 7.3.2.
Driver storage, hardware support and actual in-game use are separate things.
"""
BINARY = {0: 'Off', 1: 'On'}
MODEL = {0: 'Game choice', 0xffffff: 'Recommended',
         **{i: 'Preset ' + letter for i, letter in enumerate('ABCDEFGHIJKLMNO', 1)}}
SCALE = {0: 'Performance', 1: 'Balanced', 2: 'Quality', 3: 'Game choice', 4: 'DLAA',
         5: 'Ultra Performance', 6: 'Custom'}
SYNC = {0: 'Off', 1: 'Fullscreen only', 2: 'Windowed and fullscreen'}
RATE = {0: 'Game choice', **{n: f'{n+1}×' for n in range(1, 6)}}
BIAS = {i & 0xffffffff: f'{i / 8:g}' for i in range(-24, 25)}
CONTROLS, META = {}, {}


def add(key, sid, label, choices=BINARY, *, bounds=None, note='', scope='both', inspector=False):
    CONTROLS[key] = sid, label, choices
    META[key] = dict(group=group, bounds=bounds, note=note, scope=scope, inspector=inspector)


group = 'Frame pacing'
add('limit', 0x10835002, 'Max frame rate', None, bounds=(20, 1000), note='FPS · 0 disables the cap')
add('panelLimit', 0x1083500A, 'Control Panel frame rate', None, bounds=(20,1000), inspector=True,
    note='Follows Max frame rate to keep both driver fields consistent.')
add('background', 0x10835005, 'Background frame rate', None, bounds=(20, 200), inspector=True,
    note='FPS when unfocused · 0 disables the cap')
add('latency', 0x0005F543, 'Low latency mode', {0:'Off',1:'On',2:'Ultra'}, inspector=True,
    note='Uses the queue and Ultra switches below. In-game Reflex takes priority.')
add('queue', 0x007BA09E, 'Maximum pre-rendered frames', {0:'Application controlled', **{i:str(i) for i in range(1,5)}})
add('ull', 0x10835000, 'Ultra low latency', inspector=True)
add('power', 0x1057EB71, 'Power management', {0:'Normal',1:'Maximum performance',2:'Driver controlled',5:'Optimal power'})
add('refresh', 0x0064B541, 'Preferred refresh rate', {0:'Application controlled',1:'Highest available'})
add('sync', 0x00A879CF, 'Vertical sync', {0x60925292:'Application controlled',0x08416747:'Off',
    0x47814940:'On',0x18888888:'Fast',0x32610244:'Half refresh',0x71271021:'Third refresh',0x13245256:'Quarter refresh'})
add('tear', 0x005A375C, 'V-Sync tear control', {0x96861077:'Standard',0x99941284:'Adaptive'},
    note='Adaptive needs fixed refresh and V-Sync on or half refresh.')
add('gsync', 0x1194F158, 'G-SYNC mode', SYNC, scope='global')
add('request', 0x1094F1F7, 'Requested VRR mode', SYNC, scope='global')
add('monitor', 0x10A879CF, 'Monitor technology', {0:'Allow G-SYNC',1:'Force off',4:'Fixed refresh'})
add('indicator', 0x10029538, 'G-SYNC indicator', inspector=True, scope='global')
add('idle', 0x10835016, 'Idle frame rate', None, bounds=(5,200), note='FPS · 0 disables the cap')
add('timeout', 0x10835017, 'Idle timeout', None, bounds=(1,600), note='Seconds · 0 uses the default')

group = 'Performance'
add('rebar', 0x000BFA21, 'Resizable BAR', {0:'Off',1:'Auto',2:'On'}, inspector=True, scope='game',
    note='Requires firmware and GPU support. Benchmark each game first.')
add('cache', 0x00198FFF, 'Shader disk cache')
add('cacheSize', 0x00AC8497, 'Shader cache size', {0:'Off',512:'512 MB',
    **{n*1024:f'{n} GB' for n in (1,4,5,8,10,16,100)},0xffffffff:'Unlimited'}, scope='global')
add('compile', 0x00D74EF6, 'Offline shader compiler', {0x07184358:'Off',0x64318112:'On'},
    scope='global', note='Driver compiler policy. Use NVIDIA app for Compile Now.')
add('precompile', 0x00EAD189, 'Shader pre-compilation', {0:'Off',1:'Low',2:'Medium',3:'High'}, inspector=True, scope='global')
add('present', 0x20D690F8, 'Vulkan / OpenGL presentation', {0:'Native',1:'Layered on DXGI',2:'Auto'})
add('thread', 0x20C1221E, 'Threaded optimisation', {0:'Auto',1:'On',2:'Off'})
add('triple', 0x20FDD1F9, 'OpenGL triple buffering')
add('glcache', 0x208F3F2E, 'OpenGL shader cache', inspector=True)
add('cuda', 0x10ECECC9, 'CUDA memory fallback', {0:'Default',1:'Prefer GPU memory only',2:'Prefer system fallback'}, inspector=True)

group = 'DLSS & motion'
add('stream', 0x10E41E06, 'Streamline override')
for key, name, switch, model, mode, scale in (
        ('sr','Super Resolution',0x10E41E01,0x10E41DF3,0x10AFB768,0x10E41DF5),
        ('rr','Ray Reconstruction',0x10E41E02,0x10E41DF7,0x10BD9423,0x10C7D4A2)):
    add(key, switch, 'DLSS ' + name + ' override')
    add(key+'Model', model, name + ' model', MODEL)
    add(key+'Mode', mode, name + ' quality', SCALE)
    add(key+'Scale', scale, name + ' scale', None, bounds=(33,100), note='33–100% with Custom · 0 resets')
add('fg', 0x10E41E03, 'DLSS Frame Generation override')
add('fgModel', 0x10E41DF1, 'Frame Generation model', {0:'Game choice',0xfffffe:'Driver default',
    0xffffff:'Recommended',1:'A · Default',2:'B · Interface clarity',3:'C · Performance (beta)'})
add('fgMode', 0x10308298, 'Frame Generation mode', {0:'Game choice',1:'Off',2:'Fixed',4:'Dynamic'})
add('multiplier', 0x104D6667, 'Fixed multiplier', RATE)
add('maxMulti', 0x10562D0F, 'Dynamic maximum', RATE)
add('target', 0x10CF4125, 'Dynamic target FPS', None, bounds=(60,500), note='60–500 FPS · 0 uses the default')
add('motion', 0xB0D384C0, 'Smooth Motion', inspector=True,
    note='For supported games without active Frame Generation.')
add('motionApi', 0xB0CC0875, 'Smooth Motion APIs', {1:'DX12',2:'DX11',3:'DX11 and DX12',4:'Vulkan',7:'All three'}, inspector=True)

group = 'HDR & colour'
add('hdr', 0x00DD48FB, 'RTX HDR', inspector=True, note='SDR games only. Enable Windows HDR and turn off Auto HDR and native HDR.')
for key,sid,label,lo,hi,unit in [
    ('peak',0x00DD48FC,'Peak brightness',400,4000,'nits'),('grey',0x00DD48FD,'Middle grey',10,100,'nits'),
    ('contrast',0x00DD48FE,'Contrast',0,200,'100 is neutral'),('saturation',0x00DD48FF,'Saturation',0,200,'100 is neutral'),
    ('boost',0x00ABAB13,'Saturation boost',0,100,'%'),('intensity',0x00ABAB22,'Vibrance intensity',0,100,'%')]:
    add(key,sid,label,None,bounds=(lo,hi),note=f'{lo}–{hi} · {unit}',inspector=True)
add('vibrance', 0x00980880, 'RTX Dynamic Vibrance', inspector=True)
add('deband', 0x00432F84, 'RTX HDR driver debanding', {0:'Default',6:'None',10:'Medium',2:'Very high'},
    inspector=True,note='Non-default options also activate driver HDR.')

group = 'Image quality'
add('quality', 0x00CE2691, 'Texture filtering', {0xfffffff6:'High quality',0:'Quality',10:'Performance',20:'High performance'})
add('afMode', 0x10D2BB16, 'Anisotropic filtering', {0:'Application controlled',1:'Override'})
add('af', 0x101E61A9, 'Anisotropic level', {1:'Off',2:'2×',4:'4×',8:'8×',16:'16×'})
add('lod', 0x0019BB68, 'Negative LOD bias', {0:'Allow',1:'Clamp'})
add('bias', 0x00738E8F, 'DirectX LOD bias', BIAS)
add('sample', 0x00E73211, 'Anisotropic sample optimisation')
add('filter', 0x0084CD70, 'Anisotropic filter optimisation')
add('trilinear', 0x002ECAF2, 'Trilinear optimisation')
add('fxaa', 0x1074C972, 'Anti-aliasing · FXAA')
add('mfaa', 0x0098C1AC, 'Multi-frame AA · MFAA', inspector=True)
add('aa', 0x107EFC5B, 'Anti-aliasing mode', {0:'Application controlled',1:'Override',2:'Enhance'})
add('msaa', 0x10D773D2, 'Multisampling', {0:'Off',14:'2× MSAA',16:'4× MSAA',37:'8× MSAA'})
add('alpha', 0x10FC2D9C, 'Transparency multisampling', {0:'Off',4:'On'})
add('supersample', 0x10D48A85, 'Transparency supersampling', {0:'Off',20:'2×',36:'4×',52:'8×',24:'2× sparse grid',40:'4× sparse grid',56:'8× sparse grid'})
add('gamma', 0x107D639D, 'AA gamma correction', {0:'Off',2:'On'})
add('ambient', 0x00664339, 'Ambient occlusion', inspector=True)
add('ao', 0x00667329, 'Occlusion quality', {0:'Off',1:'Performance',2:'Quality',3:'High quality'}, inspector=True)
add('upscale', 0x10444444, 'NVIDIA quality upscaling', note='Driver upscaling preference for supported configurations.')
add('sharp', 0x00598928, 'Legacy image sharpening', inspector=True)
add('sharpen', 0x002ED8CD, 'Sharpness', None, bounds=(0,100), inspector=True)
add('grain', 0x002ED8CE, 'Ignore film grain', None, bounds=(0,100), inspector=True)

# No fixed display rate, GPU identifier, forced sync, HDR or DLSS in the portable preset.
BALANCED = dict(refresh=1, quality=0, thread=0, cache=1, present=2,
                afMode=0, aa=0, fxaa=0, sample=0, trilinear=1)
ZERO_OK = {'limit','panelLimit','background','idle','timeout','target','srScale','rrScale'}


def valid(key, value):
    if key not in CONTROLS or type(value) is not int:
        return False
    choices = CONTROLS[key][2]
    if choices:
        return value in choices
    lo, hi = META[key]['bounds']
    return lo <= value <= hi or (key in ZERO_OK and value == 0) or (key == 'target' and value == 0x1000000)
