/*  Regenerate every screenshot in docs/.
 *
 *  Run this after ANY change that alters the UI - especially adding a page to
 *  the sidebar, because that changes every screenshot, not just the new one.
 *
 *      node tools/make-screenshots.js
 *
 *  Needs playwright + the bundled chromium. It drives web/index.html directly
 *  with a stubbed bridge, so no Windows build is required.
 */
const { chromium } = require(process.env.PW ||
  '/home/claude/.npm-global/lib/node_modules/playwright');
const CHROME = process.env.CHROME || '/opt/pw-browsers/chromium';
const D = __dirname + '/../docs/';
const DEBLOAT = require('../src/debloat_catalog.json').items.map((item, index) => ({...item, supported:true, applied:index % 3 === 0}));
const PAGE = require('url').pathToFileURL(require('path').resolve(__dirname, '../src/web/index.html')).href;

const CAT={groups:['File tools','Chat & voice','Runtimes','Browsers','Game clients','Tuning tools'],winget:true,apps:[
 {id:'hatchzip',name:'HatchZip',group:'File tools',desc:'Extract ZIP, 7z and tar archives using less free space. Extraction consumes the source archive. Windows x64.',page:'https://github.com/xevrion/hatchzip/releases/latest',route:'direct',installable:true},
 {id:'shiftd',name:'Shiftd',group:'File tools',desc:'Offline file conversion, compression, image resizing and audio/video trimming, with a desktop app and Explorer right-click submenu. Windows x64. Downloads about 395 MB.',page:'https://github.com/RaheemC4/tech-tips/releases/tag/shiftd-1.0.0-20261011-r2',route:'direct',installable:true},
 {id:'afterburner',name:'MSI Afterburner',group:'Tuning tools',desc:'The standard GPU tuning + monitoring tool. Installed without RivaTuner (RTSS). Overclocking is done here in the real tool - this app never touches clocks itself.',page:'#',route:'winget',installable:true},
 {id:'discord',name:'Discord',group:'Chat & voice',desc:'The desktop client plus the latest OpenAsar nightly for a faster launch and snappier UI. Re-run this installer after a Discord update if it replaces OpenAsar.',page:'#',route:'winget',installable:true},
 {id:'discordptb',name:'Discord PTB',group:'Chat & voice',desc:'Public Test Build - runs alongside the normal client, gets features early.',page:'#',route:'winget',installable:true},
 {id:'vcredist',name:'Visual C++ Redistributables (all)',group:'Runtimes',desc:"Every VC++ runtime from 2005 to 2022, x86 and x64. Fixes most 'missing MSVCP140.dll' style errors.",page:'#',route:'direct',installable:true},
 {id:'directx',name:'DirectX Runtime (web installer)',group:'Runtimes',desc:'The legacy DirectX 9/10/11 runtime components many older games still need.',page:'#',route:'direct',installable:true},
 {id:'dotnet8',name:'.NET Desktop Runtime 8',group:'Runtimes',desc:'Runtime for modern .NET desktop apps.',page:'#',route:'winget',installable:true},
 {id:'webview2',name:'Microsoft Edge WebView2',group:'Browsers',desc:'The runtime this app itself needs, and plenty of others.',page:'#',route:'winget',installable:true},
 {id:'edge',name:'Microsoft Edge',group:'Browsers',desc:'Edge stable. Brings WebView2 with it.',page:'#',route:'winget',installable:true},
 {id:'brave',name:'Brave',group:'Browsers',desc:'Chromium based, ad and tracker blocking built in.',page:'#',route:'winget',installable:true},
 {id:'chrome',name:'Google Chrome',group:'Browsers',desc:'Chrome stable, 64-bit.',page:'#',route:'winget',installable:true},
 {id:'firefox',name:'Mozilla Firefox',group:'Browsers',desc:'Firefox stable, 64-bit.',page:'#',route:'winget',installable:true},
 {id:'operagx',name:'Opera GX',group:'Browsers',desc:'The gaming-flavoured Opera build, with CPU and RAM limiters.',page:'#',route:'winget',installable:true},
 {id:'vivaldi',name:'Vivaldi',group:'Browsers',desc:'Chromium based, heavily customisable.',page:'#',route:'winget',installable:true},
 {id:'steam',name:'Steam',group:'Game clients',desc:"Valve's client.",page:'#',route:'winget',installable:true},
 {id:'epic',name:'Epic Games Launcher',group:'Game clients',desc:"Epic's client, and the free weekly games.",page:'#',route:'winget',installable:true},
 {id:'ubisoft',name:'Ubisoft Connect',group:'Game clients',desc:"Ubisoft's client.",page:'#',route:'winget',installable:true},
 {id:'eaapp',name:'EA App',group:'Game clients',desc:'Replaces Origin.',page:'#',route:'winget',installable:true},
 {id:'gog',name:'GOG Galaxy 2.0',group:'Game clients',desc:"GOG's client, DRM free.",page:'#',route:'winget',installable:true},
 {id:'battlenet',name:'Battle.net',group:'Game clients',desc:"Blizzard's client.",page:'#',route:'winget',installable:true},
 {id:'rockstar',name:'Rockstar Games Launcher',group:'Game clients',desc:"Rockstar's client.",page:'#',route:'direct',installable:true},
 {id:'amazon',name:'Amazon Games',group:'Game clients',desc:"Amazon's client, and the Prime Gaming freebies.",page:'#',route:'direct',installable:true}]};
const SPECS={CPU:'Intel Core i9-14900K',Graphics:'NVIDIA GeForce RTX 5090',Memory:'32 GB @ 6000 MT/s',Motherboard:'MSI MPG Z690 EDGE WIFI',Windows:'Windows 11 Pro (build 26200)',Storage:'Samsung SSD 990 PRO 2TB'};
const NV=[['Power Management Mode','Prefer maximum performance','Prefer maximum performance'],['Low Latency Mode','On','On'],['Vertical Sync','On','Off'],['V-Sync Tear Control','Standard','Standard'],['Preferred Refresh Rate','Highest available','Highest available'],['G-SYNC','On (allowed)','Fixed refresh rate'],['G-SYNC Mode','Fullscreen & windowed','Off'],['Texture Filtering - Quality','High Performance','High Performance'],['Texture Filtering - Aniso Sample Optimization','On','On'],['Max Pre-Rendered Frames','1','1']];
const TW={Performance:[['Disable GameDVR','Turns off Xbox Game Bar background recording. One of the biggest free FPS wins on Windows 11.',1,null],['Enable Game Mode','Tells Windows to prioritise the running game and hold back background work.',1,null],['Disable Fullscreen Optimizations','Forces true exclusive fullscreen instead of the borderless compositor path.',1,null],['Disable Power Throttling','Stops Windows quietly downclocking background threads.',1,null],['Ultimate Performance Power Plan','Unlocks and activates the hidden Ultimate Performance plan.',1,null],['Foreground Priority Boost','Sets Win32PrioritySeparation so the focused app gets a longer CPU time slice.',0,null],['Gaming Task Priority','Raises the GPU and scheduling priority for the Games multimedia profile.',0,null],['Disable Memory Integrity','Turns off HVCI core isolation for 5-15% more CPU performance.',0,'Breaks Valorant, Vanguard and some anti-cheats']]};

// A consistent 52-switch fixture for Overview, filters, search and themes.
function dashboard() {
  const groups={
    Performance:['gamedvr','game_mode','fse','power_throttle','ultimate_power','prio_sep','games_task','mem_integrity'],
    Graphics:['hags','vrr','swap_effect','mouse_accel'],GPU:['nv_write_combine','nv_preempt','nv_pstate','nv_telemetry'],
    Networking:['nagle','net_throttle','nic_offload','firewall_notify'],Power:['dynamic_tick','timer_coalescing','usb_suspend','usb_power_mgmt'],
    Advanced:['mem_compression','page_combining','mitigations'],
    System:['sticky_keys','fast_shutdown','menu_delay','startup_delay','sysmain','diagtrack','pause_windows_updates'],
    Privacy:['telemetry','ceip','feedback','app_tracking','activity_history','error_reporting','ad_id','lang_header','typing_insights','speech_data','ink_collection'],
    'Explorer & UI':['dyn_search','bing_search','context_menu','snap_layout','lockscreen','widgets','cdm_ads']
  };
  const off=new Set(['prio_sep','games_task','mem_integrity','mouse_accel','nv_preempt','nic_offload','mitigations','pause_windows_updates',
    'ceip','feedback','typing_insights','speech_data','ink_collection','context_menu','cdm_ads']);
  const graphics=[['Hardware GPU scheduling','Let the graphics processor schedule its own work.'],
    ['Variable refresh rate','Match the display refresh rate to your frame rate in supported games.'],
    ['Windowed game optimisations','Reduce latency in compatible windowed games.'],
    ['Disable mouse acceleration','Use consistent pointer movement.']];
  const tweaks=Object.entries(groups).flatMap(([category,keys])=>keys.map((key,i)=>{
    const row=(category==='Graphics'?graphics:TW[category])?.[i];
    const name={pause_windows_updates:'Pause Windows Updates',context_menu:'Classic context menu'}[key]||row?.[0]||key.replaceAll('_',' ');
    const update=key==='pause_windows_updates';
    return {key,name,category,applied:!off.has(key),icon:'cpu',restart:key==='mem_integrity'||key==='hags',
      desc:update?'Pause feature and security updates until 31 December 2051. Included in Apply All only. Turn off to resume updates.':row?.[1]||'Adjust this Windows setting.',
      warning:update?'Security fixes are paused too. Resume updates here or in Windows Settings when you want to install them.':row?.[3]};
  }));
  return {cats:Object.keys(groups),tweaks};
}
function showDashboard({profile,specs}){
  Object.assign(STATE,profile);
  renderSpecs(specs);buildNav();show('Home');refreshCounts();buildQuick();wireBulk();wireTheme();
}
(async () => {
  const b = await chromium.launch({ executablePath: CHROME, ignoreDefaultArgs: ['--hide-scrollbars'] });
  const p = await b.newPage({ viewport: { width: 1440, height: 1050 },
                              deviceScaleFactor: 2 });
  // Document the standard frosted appearance independently of the capture PC's
  // accessibility settings. The app still honours those settings at runtime.
  const media = await p.context().newCDPSession(p);
  await media.send('Emulation.setEmulatedMedia', {features: [
    {name: 'prefers-reduced-transparency', value: 'no-preference'}
  ]});
  const boot = async () => {
    await p.goto(PAGE);
    await p.waitForTimeout(2600);
  };
  await boot();
   await p.evaluate(({NV,CAT,DEBLOAT})=>{document.body.classList.remove('booting','booting-slow');
  const bl=document.getElementById('bootlayer');if(bl)bl.remove();window.__gpu='nvidia';window.__CAT=CAT;
  window.api=async(n)=>{
    if(n==='device_inventory')return {devices:[
      ['Graphics','NVIDIA GeForce RTX 4080','NVIDIA','32.0.15.6094','2025-01-24',1,'560.94'],
      ['Audio','Audio processor','Example Audio','2.4.1','2025-11-09',1],
      ['Network','Wi-Fi 6 adapter','Example Wireless','23.10.0.1','2025-09-08',1],
      ['Storage','Standard NVM Express controller','Microsoft','10.0.26100.1','2006-06-21',2],
      ['Accessories','USB input device','Microsoft','10.0.26100.1','2006-06-21',6],
      ['System','PCI Express Root Port','Microsoft','10.0.26100.1','2006-06-21',8]
    ].map(([group,name,provider,version,date,count,displayVersion])=>({group,name,provider,version,date,count,displayVersion}))};
    if(n==='check_drivers')return {gpus:[{name:'NVIDIA GeForce RTX 4080',installed:'560.94',status:'current'}]};
    if(n==='scan_device_drivers')return {ok:true,offers:[{key:'sample',name:'Audio processor',
      title:'Audio driver (2.5.0)',provider:'Example Audio',date:'2026-01-15',installed:'2.4.1'}]};
    if(n==='debloat_status')return{ok:true,build:26200,items:DEBLOAT};
    if(n==='windows_status')return{ok:true,name:'Microsoft Windows 11 Pro',edition:'Professional',version:'25H2',build:'26200',activated:true};
    if(n==='windows_editions')return{ok:true,name:'Microsoft Windows 11 Pro',current:'Professional',targets:['Education','ProfessionalCountrySpecific','ProfessionalEducation','ProfessionalSingleLanguage','ProfessionalWorkstation','Enterprise','EducationN','EnterpriseN']};
    if(n==='defender_remover_machine')return{antivirus:false,security_app:false,security_registration_only:true,files:true,engine_running:false,recommended:'files',guidance:'Defender antivirus is absent. Remove its remaining folders next. Windows Security is checked separately.'};
    if(n==='defender_remover_status')return{running:false,phase:'idle',progress:0};
   if(n==='nvprofile_status')return window.__gpu==='amd'
     ?{tool:true,profile:true,nvidia:false,gpu_name:'AMD Radeon RX 7900 XTX',state:'unknown',checked:true}
     :{tool:true,profile:true,defaults:true,backup:true,applied:false,state:'off',matched:0,total:39,checked:true,nvidia:true,releases_url:'#',tool_names:['x'],profile_name:'p'};
   if(n==='nvprofile_settings')return NV.map(r=>({name:r[0],current:r[1],target:r[2]}));
   if(n==='nvprofile_ready')return true;
   if(n==='clean_scan')return {disk:{used:327.5,total:464.7,usedH:'327.5 GB',totalH:'464.7 GB',freeH:'137.2 GB'},items:[
     ['user_temp','Your temp files','Everything apps left in your temp folder.',299053875,'285.2 MB',45],
     ['win_temp','Windows temp files','System-wide scratch folder. Safe to empty.',116,'116 B',1],
     ['updates','Windows Update cache','Installers for updates that are already applied.',0,'0 B',0],
     ['delivery','Delivery Optimization','Peer-to-peer update chunks cached for other PCs.',1572864,'1.5 MB',3],
     ['dumps','Crash dumps','Memory dumps written when an app crashed.',0,'0 B',0],
     ['thumbs','Thumbnail cache','Explorer rebuilds these automatically.',0,'0 B',0],
     ['reports','Windows error reports','Reports already sent to Microsoft.',0,'0 B',0],
     ['prefetch','Prefetch data','Windows rebuilds this cache as you use apps.',0,'0 B',0],
     ['recycle','Recycle Bin','Files you have already moved to the Recycle Bin.',3355443,'3.2 MB',8]
   ].map(([id,name,desc,bytes,human,files],i)=>({id,name,desc,bytes,human,files,default:i<7}))};
   if(n==='defender_status' && window.removalPreview)return{present:false,active:false,tamper:false,items:[]};
   if(n==='defender_status')return{present:true,active:true,tamper:true,items:[['Real-time protection',1],['Behaviour monitoring',1],['On-access scanning',1],['Downloaded-file & web scanning',1],['Network inspection',1],['Tamper Protection',1]].map(i=>({label:i[0],on:!!i[1]}))};
   if(n==='app_catalog')return window.__CAT;
   if(n==='store_status')return{store:true,xbox:false,present:['Microsoft.WindowsStore']};
   if(n==='active_jobs')return[];
   return null;};},{NV,CAT,DEBLOAT});
 await p.evaluate(showDashboard,{profile:dashboard(),specs:SPECS});
 await p.waitForTimeout(1100);await p.screenshot({path:D+'home.png'});
 await p.evaluate(()=>openSearch());
 await p.locator('#matches button').filter({hasText:'Tweaks'}).click();
 await p.waitForTimeout(320);await p.screenshot({path:D+'search.png'});
 await p.keyboard.press('Escape');
 await p.locator('#bulkRow .recommended').click();
 await p.waitForTimeout(350);await p.screenshot({path:D+'recommended.png'});
 await p.locator('#recommendDialog .review-link').click();
 await p.waitForTimeout(350);await p.screenshot({path:D+'review.png'});
 await p.evaluate(()=>show('Debloat & Customization'));await p.waitForTimeout(500);await p.screenshot({path:D+'debloat.png'});
 await p.evaluate(()=>show('System'));await p.waitForTimeout(300);await p.locator('.card.tweak[data-key="pause_windows_updates"]').screenshot({path:D+'pause-windows-updates.png'});
 await p.evaluate(()=>show('Presets'));await p.waitForTimeout(450);await p.screenshot({path:D+'presets.png'});
 await p.evaluate(()=>show('Performance'));await p.waitForTimeout(700);await p.screenshot({path:D+'tweaks.png'});
 await p.evaluate(()=>show('Drivers'));
 await p.click('#driverScan');
 await p.waitForSelector('#driverOffers [data-offer]');
 await p.evaluate(()=>Promise.all(H('page-generic').getAnimations().map(a=>a.finished)));
 await p.screenshot({path:D+'drivers.png'});
 await p.evaluate(()=>show('NVIDIA Profile'));await p.waitForTimeout(1200);await p.screenshot({path:D+'nvidia.png'});
 await p.evaluate(()=>{window.__gpu='amd';show('NVIDIA Profile');});await p.waitForTimeout(1000);await p.screenshot({path:D+'nvidia-amd.png'});
 await p.evaluate(()=>{window.__gpu='nvidia';show('Defender');});await p.waitForTimeout(900);await p.screenshot({path:D+'defender.png'});
 await p.evaluate(async()=>{window.removalPreview=true;await refreshDefender();await openDefenderRemoval();});await p.waitForTimeout(300);await p.screenshot({path:D+'defender-removal.png'});
 await p.evaluate(async()=>{const previous=window.api;window.api=async(n,...args)=>n==='defender_remover_status'?{running:false,phase:'failed',progress:100,message:'Windows refused Windows Security removal. Review the operation log for the deployment error.',log_path:'C:\\Users\\Example\\AppData\\Local\\Temp\\TechLounge-removal-example\\operation.log'}:previous(n,...args);await pollRemoval();document.querySelector('.removal-log').open=true;});
 await p.screenshot({path:D+'defender-removal-log.png'});

 await p.evaluate(()=>closeModal());
 // Resources mid-scan, with a real percentage
 await p.evaluate(()=>show('Resources'));await p.waitForTimeout(700);
 await p.evaluate(()=>{window.py_job({key:'res:sfc',kind:'resource',label:'System File Checker',state:'running',progress:0.42,line:'Verification 42% complete.',result:null});});
 await p.waitForTimeout(600);await p.screenshot({path:D+'resources.png'});
 await p.evaluate(()=>chooseWindowsEdition());await p.waitForTimeout(300);
 await p.screenshot({path:D+'windows-editions.png'});
 await p.evaluate(()=>closeModal());
 await p.evaluate(()=>show('Install Apps'));await p.waitForTimeout(1400);
 await p.screenshot({path:D+'apps.png'});
 for (const size of [{width:1380,height:900},{width:940,height:640}]) {
  await p.setViewportSize(size);
  for (const winget of [true,false]) {
   await p.evaluate(async value => { APPCACHE = {...window.__CAT,winget:value}; await pageApps(); }, winget);
   for (const group of CAT.groups) {
    await p.locator('[data-app-category]').filter({hasText:group}).click();
    const layout = await p.evaluate(() => {
     const el=document.getElementById('scroll');
     return {overflow:el.scrollHeight-el.clientHeight, broken:[...document.querySelectorAll('.app-group:not([hidden]) img')].filter(i=>!i.complete || !i.naturalWidth).map(i=>i.src)};
    });
    if (layout.overflow > 1 || layout.broken.length) throw new Error(JSON.stringify({size,winget,group,layout}));
   }
  }
 }
 await p.setViewportSize({width:1440,height:1050});
 await p.evaluate(async()=>{APP_GROUP='Game clients';APPCACHE=window.__CAT;await pageApps();});
 await p.waitForTimeout(350);await p.screenshot({path:D+'apps-games.png'});
 for (const theme of ['blue','blurple','purple','red','green','cyan']) {
  await p.evaluate(t=>applyTheme(t),theme);
  for (const group of CAT.groups) {
   await p.locator('[data-app-category]').filter({hasText:group}).click();
   const failures = await p.evaluate(async()=> {
    const root=getComputedStyle(document.documentElement);
    const probe=document.createElement('span');document.body.append(probe);
    probe.style.color=root.getPropertyValue('--accent-3');const brandColour=getComputedStyle(probe).color;
    probe.style.color=root.getPropertyValue('--accent-3');const tileColour=getComputedStyle(probe).color;probe.remove();
    const errors=[];
    for(const icon of document.querySelectorAll('.app-icon')) {
     const style=getComputedStyle(icon);
     if(icon.classList.contains('app-brand-icon')) {
      const svg=icon.querySelector('svg');
      if(style.color!==brandColour || !svg || getComputedStyle(svg).fill!==brandColour) errors.push('Wrong brand colour or missing shape');
      if(icon.closest('.app-group:not([hidden])')) {
       if(!svg.hasAttribute('stroke') && style.maskImage==='none')errors.push('Brand mask missing');
       const bounds=svg && svg.getBBox();
       if(!bounds || bounds.width<=0 || bounds.height<=0) errors.push('Empty visible icon');
      }
     } else if(style.color!==tileColour) errors.push('Wrong tile colour');
    }
    return errors;
   });
   if(failures.length) throw new Error(JSON.stringify({theme,group,failures}));
  }
  await p.locator('[data-app-category="Game clients"]').click();
  if (theme==='purple') { await p.waitForTimeout(350);await p.screenshot({path:D+'apps-games-purple.png'}); }
 }
 await p.evaluate(()=>applyTheme('blue'));
 console.log('PASS: all app icon assets and live colours across six themes and every category.');

 await p.evaluate(async()=>{APP_GROUP='File tools';await pageApps();});
 await p.evaluate(()=>window.py_job({key:'app:shiftd',kind:'app',label:'Shiftd',state:'running',progress:0.63,line:'Downloading from the vendor…',elapsed:12,result:null}));
 await p.waitForTimeout(600);await p.screenshot({path:D+'apps-installing.png'});
 await p.locator('[data-app-category="Browsers"]').click();
 await p.locator('[data-app-category="File tools"]').click();
 if (!await p.locator('[data-cancelapp="shiftd"]').isVisible()) throw new Error('Running job lost on category change');
 await p.evaluate(()=>window.py_job({key:'app:shiftd',kind:'app',state:'done',result:{ok:true,message:'Install complete'}}));
 if (!await p.locator('#appres_shiftd').textContent().then(t=>t.includes('Install complete'))) throw new Error('Completion missing');

 
 await p.evaluate(()=>show('Disk Cleanup'));
 await p.waitForSelector('[data-cl]');
 if(await p.locator('[data-cl]').count()!==9)throw new Error('Cleanup fixture is incomplete');
 await p.waitForTimeout(700);await p.screenshot({path:D+'cleanup.png'});

  // ---- pages that need their own stubbed bridge ----
  await boot();
   await p.evaluate(()=>{document.body.classList.remove('booting');const bl=document.getElementById('bootlayer');if(bl)bl.remove();
  window.api=async(n)=>{if(n==='virt_status')return{vt_firmware:true,hypervisor_present:true,
    launchtype:'auto',hvci:true,vbs_status:2,vbs_running:true,secureboot:true,tpm:true,
    virtualbox:true,virtualbox_version:'7.1.4',mode:'gaming',blockers:[],reboot_required:false};
   if(n==='active_jobs')return[];return null;};
  const cats=['Performance','Graphics'];const out=[];for(const c of cats)for(let i=0;i<4;i++)out.push({key:c+i,name:c+i,desc:'x',category:c,applied:i<2,icon:'cpu'});
  out.unshift({key:'pause_windows_updates',name:'Pause Windows Updates',desc:'Pause feature and security updates until 31 December 2051. Included in Apply All only. Turn off to resume updates.',category:'System',applied:true,icon:'wrench',warning:'Security fixes are paused too. Resume updates here or in Windows Settings when you want to install them.'});
  STATE.cats=cats;STATE.tweaks=out;buildNav();show('Home');refreshCounts();});
 await p.waitForTimeout(400);
 await p.evaluate(()=>show('Virtual Machines'));await p.waitForTimeout(1200);
 await p.screenshot({path:D+'virt.png'});
 
  await boot();
   await p.evaluate(()=>{document.body.classList.remove('booting','booting-slow');
  const bl=document.getElementById('bootlayer');if(bl)bl.remove();
  window.api=async n=>n==='clean_scan'?{disk:{used:327.5,total:464.7},items:[{default:true,bytes:300626855}]}:null;});
 await p.evaluate(showDashboard,{profile:dashboard(),specs:SPECS});
 await p.waitForTimeout(700);

 // Networking with a completed test
 await p.evaluate(()=>{
 const descriptions=[
  ["Disable Nagle's Algorithm",'Stops Windows bundling small packets together, which cuts a few ms off latency in online games.'],
  ['Network Throttling Off','Removes the 10-packet-per-ms multimedia throttle and lowers the multimedia CPU reservation to 10% (0 causes audio crackle).'],
  ['Disable Network Offloads','Turns off Chimney, RSC and packet coalescing so packets are not batched by the network card.'],
  ['Disable Firewall Popups',"Stops the 'Windows Defender Firewall has blocked some features' prompt every time a new game launches."]];
 STATE.tweaks.filter(t=>t.category==='Networking').forEach((t,i)=>{t.name=descriptions[i][0];t.desc=descriptions[i][1];t.icon='net';});
 show('Networking');
 NET_JOB.running=true;
 py_netprogress({label:'Testing download',frac:.54});
 py_netlive({stage:'download',res:{idle_ms:7,download_mbps:1684,down_ms:18,grade:'A',live_fields:['download_mbps','grade']}});
 restoreNetView();
 });
 await p.waitForTimeout(600); await p.screenshot({path:D+'network-live.png'});
 await p.evaluate(()=>{NET_JOB.running=false;setTimeout(()=>{paintNetResult({grade:'A',verdict:'Great - stays responsive under load',
   download_mbps:1684,upload_mbps:141,idle_ms:7,loaded_ms:23,increase_ms:16,idle_jitter:1.1,jitter_ms:3.6,
   idle:{min:6,max:11,med:7,p25:6.5,p75:8,p95:10,jitter:1.1,n:24},
   down:{min:9,max:41,med:18,p25:13,p75:22,p95:30,jitter:3.6,n:44},
   up:{min:12,max:57,med:23,p25:17,p75:29,p95:44,jitter:3.2,n:44},
   activities:[['Web browsing',true],['Audio calls',true],['4K video streaming',true],['Video conferencing',true],['Low latency gaming',true]]});},400);});
 await p.waitForTimeout(1700);await p.screenshot({path:D+'network.png'});

 // System info
 await p.evaluate(()=>{STATE.page='System Info';markNavigation(STATE.page);pageShell('System Information',{crumb:'System › System Info',text:'What is actually inside this machine.'},
   `<div class="row" style="margin-bottom:12px"><button class="btn ghost">Re-read hardware</button>
     <span style="color:var(--faint);font-size:11.5px">Read once when the app opens.</span></div>
    <div class="row" style="margin-bottom:16px">${['CPU','Mainboard','Memory','Graphics','Storage','Network','Windows']
     .map((n,i)=>`<button class="btn ${i?'ghost':''}">${n}</button>`).join('')}</div>
    <div class="grid g3">${[
     [['Name','13th Gen Intel(R) Core(TM) i9-14900K'],['Cores','24'],['Logical processors','32'],['Max clock speed','5700 MHz'],['L3 cache','36 MB'],['Socket','LGA1700']],
     [['Model','MSI MPG Z690 EDGE WIFI'],['Manufacturer','Micro-Star International'],['BIOS','1.C0'],['BIOS date','2025-04-11'],['Chipset','Intel Z690'],['Secure Boot','On']],
     [['Total','32 GB'],['Speed','6000 MT/s'],['Slots used','2 of 4'],['Type','DDR5'],['Kit','G.Skill Trident Z5'],['XMP','Profile 1 active']],
    ].map(rows=>`<div class="card">${rows.map(([k,v])=>`<div style="padding:7px 0"><div class="label">${k}</div>
      <div style="font-weight:600;font-size:13px;margin-top:2px">${v}</div></div>`).join('')}</div>`).join('')}</div>`);});
 await p.waitForTimeout(700);await p.screenshot({path:D+'sysinfo.png'});

 // Theme picker open
 await p.evaluate(()=>{show('Home');wireTheme();document.getElementById('themebtn').click();});
 await p.waitForTimeout(700);await p.screenshot({path:D+'themes.png'});
 await p.evaluate(()=>{document.body.click();applyTheme('purple');show('Home');});
 await p.waitForTimeout(900);await p.screenshot({path:D+'theme-purple.png'});
 await p.evaluate(()=>applyTheme('blue'));
 
 // Representative update status; no live downloads in screenshots.
 await p.evaluate(()=>{
   updateLast={checking:false,busy:false,checked:Date.now()/1000,message:'Automatic updates are enabled. Available updates install in the background.',items:[
     {id:'openmouse',name:'OpenMouse Desktop',installed:'1.8.0',available:'1.8.0',launch:true},
     {id:'driverbooster',name:'IObit Driver Booster',installed:'13.5.1.400',local:true,launch:true},
    {id:'treesize',name:'TreeSize Professional',installed:'9.8.0.2301',local:true,launch:true},
    {id:'dlss',name:'DLSS Swapper',installed:'v1.2.6.1',available:'v1.2.6.1',launch:true,message:'Official stable release. Opens as a floating window above TechLoungeTweaks.'},
     {id:'bcu',name:'Bulk Crap Uninstaller',installed:'v6.2',available:'v6.3',action:'Update',launch:true,message:'Official stable release. Includes the .NET runtime.'},
     {id:'nvpi',name:'NVIDIA Profile Inspector',installed:'v7.2.1.0',available:'v7.2.1.0',launch:true},
     {id:'app',name:'TechLoungeTweaks',installed:'2026.09.10.194504',available:'2026.09.10.194504',status:'current'}
   ]};show('Extra Tools');
 });
 await p.waitForTimeout(500);await p.screenshot({path:D+'tools.png'});
 await p.evaluate(()=>{paintUpdates(updateLast);openUpdates();});
 await p.waitForTimeout(450);await p.screenshot({path:D+'updates.png'});
 await p.evaluate(()=>{updateLast.ready=true;updateLast.message='';
   Object.assign(updateLast.items.find(x=>x.id==='app'),{available:'2026.12.11.233121',status:'ready'});
   paintUpdates(updateLast);
 });
 await p.screenshot({path:D+'restart.png'});
  await b.close();
  console.log('screenshots written to docs/');
})();
