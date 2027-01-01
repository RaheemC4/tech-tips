/*  Regenerate dashboard screenshots in docs/.
 *
 *  Run this after ANY change that alters the UI - especially adding a page to
 *  the sidebar, because that changes every screenshot, not just the new one.
 *
 *      node tools/make-screenshots.js
 *
 *  Uses the release Python environment for descriptions and Playwright
 *  with a stubbed bridge. No Windows settings or drivers are changed.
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
 {id:'webview2',name:'Microsoft Edge WebView2',group:'Browsers',desc:'Required to display Tech Lounge.',page:'#',route:'winget',installable:true},
 {id:'edge',name:'Microsoft Edge',group:'Browsers',desc:'Includes the WebView2 runtime.',page:'#',route:'winget',installable:true},
 {id:'brave',name:'Brave',group:'Browsers',desc:'Blocks ads and trackers by default.',page:'#',route:'winget',installable:true},
 {id:'chrome',name:'Google Chrome',group:'Browsers',desc:'Chrome stable, 64-bit.',page:'#',route:'winget',installable:true},
 {id:'firefox',name:'Mozilla Firefox',group:'Browsers',desc:'Firefox stable, 64-bit.',page:'#',route:'winget',installable:true},
 {id:'operagx',name:'Opera GX',group:'Browsers',desc:'Set limits on CPU and memory use.',page:'#',route:'winget',installable:true},
 {id:'vivaldi',name:'Vivaldi',group:'Browsers',desc:'Customise tabs, menus and shortcuts.',page:'#',route:'winget',installable:true},
 {id:'steam',name:'Steam',group:'Game clients',desc:"Valve's client.",page:'#',route:'winget',installable:true},
 {id:'epic',name:'Epic Games Launcher',group:'Game clients',desc:"Includes weekly free games.",page:'#',route:'winget',installable:true},
 {id:'ubisoft',name:'Ubisoft Connect',group:'Game clients',desc:"Ubisoft's client.",page:'#',route:'winget',installable:true},
 {id:'eaapp',name:'EA App',group:'Game clients',desc:'Replaces Origin.',page:'#',route:'winget',installable:true},
 {id:'gog',name:'GOG Galaxy 2.0',group:'Game clients',desc:"GOG's client, DRM free.",page:'#',route:'winget',installable:true},
 {id:'battlenet',name:'Battle.net',group:'Game clients',desc:"Blizzard's client.",page:'#',route:'winget',installable:true},
 {id:'rockstar',name:'Rockstar Games Launcher',group:'Game clients',desc:"Rockstar's client.",page:'#',route:'direct',installable:true},
 {id:'amazon',name:'Amazon Games',group:'Game clients',desc:"Access your Prime Gaming library.",page:'#',route:'direct',installable:true}]};
const SPECS={CPU:'Intel Core i9-14900K',Graphics:'NVIDIA GeForce RTX 5090',Memory:'32 GB @ 6000 MT/s',Motherboard:'MSI MPG Z690 EDGE WIFI',Windows:'Windows 11 Pro (build 26200)',Storage:'Samsung SSD 990 PRO 2TB'};
const NV=[['Preferred refresh rate','Driver default','Highest available'],['Texture filtering','Quality','Quality'],['Threaded optimisation','Auto','Auto'],['Shader disk cache','On','On'],['Vulkan / OpenGL presentation','Driver default','Auto'],['Anisotropic filtering','Application controlled','Application controlled'],['Anti-aliasing mode','Override','Application controlled'],['Anti-aliasing · FXAA','Off','Off'],['Anisotropic sample optimisation','Driver default','Off'],['Trilinear optimisation','Driver default','On']];
const python=process.env.TLT_PYTHON || require('path').resolve(__dirname,'../.build-venv/Scripts/python.exe');
const profile=JSON.parse(require('child_process').execFileSync(python,['-B',require('path').join(__dirname,'screenshot_profile.py')],{windowsHide:true,encoding:'utf8'}));

function showDashboard({profile,specs}){
  Object.assign(STATE,profile);
  H('footAdmin').textContent='Administrator';
  H('footAdmin').style.color='var(--good)';
  document.body.classList.add('launch-ready');
  renderSpecs(specs);buildNav();show('Home');refreshCounts();buildQuick();wireBulk();wireTips();wireTheme();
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
  window.api=async(n,operation)=>{
    if(n==='device_inventory')return {devices:[
      ['Graphics','NVIDIA GeForce RTX 5090','NVIDIA','32.0.15.7602','2025-04-16',1,'576.02'],
      ['Audio','Audio processor','Example Audio','2.4.1','2025-11-09',1],
      ['Network','Wi-Fi 6 adapter','Example Wireless','23.10.0.1','2025-09-08',1],
      ['Storage','Standard NVM Express controller','Microsoft','10.0.26100.1','2006-06-21',2],
      ['Accessories','USB input device','Microsoft','10.0.26100.1','2006-06-21',6],
      ['System','PCI Express Root Port','Microsoft','10.0.26100.1','2006-06-21',8]
    ].map(([group,name,provider,version,date,count,displayVersion])=>({group,name,provider,version,date,count,displayVersion}))};
    if(n==='check_drivers')return {gpus:[{name:'NVIDIA GeForce RTX 5090',installed:'576.02',status:'current'}]};
    if(n==='maintenance_summary')return {events:[{label:'Disk cleanup · Freed 1.7 GB',time:1780248600}],
      checked:true,lowSpace:false,freeGB:140,devices:0,changed:[],unknown:[],compared:52,bootKnown:true};
    if(n==='saved_tweaks')return [{name:'Enable Game Mode',key:'game_mode',time:1796555940,id:'demo',depth:3}];
    if(n==='health_readings')return {cpu:8,gpu:14,ram:55,available:14.5,total:32,
      temperatures:[{name:'Processor',degrees:41},{name:'Graphics card',degrees:36}]};
    if(n==='health_devices')return {problems:[],missing:[]};
    if(n==='scan_device_drivers')return {ok:true,offers:[
      {key:'audio',name:'Audio processor',title:'Audio driver (2.5.0)',provider:'Example Audio',date:'2026-01-15',installed:'2.4.1'},
      {key:'wifi',catalogId:'sample-wifi',package:'catalog',version:'23.12.0.1',name:'Wi-Fi 6 adapter',title:'Wireless driver (23.12.0.1)',provider:'Example Wireless',date:'2026-01-20',installed:'23.10.0.1'},
      {reference:'graphics',name:'Integrated graphics',title:'Display driver',provider:'Example Graphics',date:'2026-01-19',installed:'32.0.101.7010',version:'32.0.101.7020'}
    ]};
    if(n==='sysinfo_sections')return ['CPU','Mainboard','Memory','Graphics','Storage','Network','Windows'];
    if(n==='sysinfo_section')return [[['Name','Intel(R) Core(TM) i9-14900K'],['Cores','24'],
      ['Logical processors','32'],['Max clock speed','6000 MHz'],['L3 cache','36 MB'],['Socket','LGA1700']]];
    if(n==='debloat_status')return{ok:true,build:26200,items:DEBLOAT};
    if(n==='windows_status')return{ok:true,name:'Microsoft Windows 11 Pro',edition:'Professional',version:'25H2',build:'26200',activated:true};
    if(n==='windows_editions')return{ok:true,name:'Microsoft Windows 11 Pro',current:'Professional',targets:['Education','ProfessionalCountrySpecific','ProfessionalEducation','ProfessionalSingleLanguage','ProfessionalWorkstation','Enterprise','EducationN','EnterpriseN']};
    if(n==='defender_remover_machine')return{antivirus:false,security_app:false,security_registration_only:true,files:true,engine_running:false,recommended:'files',guidance:'Defender antivirus is absent. Remove its remaining folders next. Windows Security is checked separately.'};
    if(n==='defender_remover_status')return{running:false,phase:'idle',progress:0};
   if(n==='nvprofile_status')return window.__gpu==='amd'
     ?{tool:true,profile:true,nvidia:false,gpu_name:'AMD Radeon RX 7900 XTX',state:'unknown',checked:true}
     :{tool:true,profile:true,defaults:true,backup:true,applied:false,state:'off',matched:5,total:10,checked:true,nvidia:true,releases_url:'#',tool_names:['x'],profile_name:'p'};
   if(n==='nvprofile_settings')return NV.map(r=>({name:r[0],current:r[1],target:r[2]}));
   if(n==='nvprofile_ready')return true;
   if(n==='memory_management')return {available:true,automatic:'on',standby:false};
   if(n==='folder_compression'){
     const history=[{id:'1',path:'D:\\Games\\Alpine',files:1264,saved:'2.4 GB'}];
     if(operation==='status')return {ok:true,system:'On',drive:'C:',ticket:'sample',history};
     if(operation==='savings')return {ok:true,files:38941,normal:19327352832,used:11274289152,skipped:0};
     if(operation==='browse')return {ok:true,path:'D:\\Games\\Orbit',files:842,skipped:31,media:23,size:'4.8 GB',compressed:0,
       examples:[{name:'Data\\World\\Alpine.bin',size:'684 MB'},{name:'Data\\Textures\\Terrain.dat',size:'352 MB'},
         {name:'Engine\\Orbit.dll',size:'96 MB'}],history};
   }
   if(n==='scan_caches')return {items:[
     ['chrome','Google Chrome','Browsers','Keeps your logins, history and bookmarks.',94581544,612],
     ['edge','Microsoft Edge','Browsers','Keeps your logins, history and bookmarks.',83047219,217],
     ['brave','Brave','Browsers','',390458163,871,'Close Brave, including background tasks, then rescan.'],
     ['discord','Discord','Apps','Images and app files download again when needed.',326736282,762],
     ['directx','DirectX shader cache','Graphics','For troubleshooting. Games may stutter while shaders rebuild.',409912525,1172],
     ['nvidia','NVIDIA shader cache','Graphics','For troubleshooting. Games may stutter while shaders rebuild.',14176672406,1801],
     ['nuget','NuGet','Developer tools','Packages may need downloading again. Installed packages stay in place.',485849113,567]
   ].map(([id,name,group,desc,bytes,files,blocked])=>({id,name,group,desc,bytes,files,blocked,default:false}))};
   if(n==='clean_scan')return {disk:{used:327.5,total:464.7,usedH:'327.5 GB',totalH:'464.7 GB',freeH:'137.2 GB'},items:[
     ['user_temp','Your temp files','Temporary files created by your apps.',70674022,'67.4 MB',34],
     ['windows_temp','Windows temp files','Temporary files created by Windows and installers.',118,'118 B',1],
     ['update_cache','Windows Update cache','Downloaded update files. Windows may download them again.',0,'0 B',0],
     ['delivery_cache','Delivery Optimization','Windows can clear downloaded updates it no longer needs.',4194304,'4.0 MB',3],
     ['crash_dumps','Crash dumps','Diagnostic files saved when apps crash.',0,'0 B',0],
     ['thumbnails','Thumbnail cache','File Explorer rebuilds these previews as you browse.',3145728,'3.0 MB',15],
     ['error_reports','Windows error reports','Reports saved by Windows after errors.',0,'0 B',0],
     ['prefetch','Prefetch data','Apps may open more slowly while Windows rebuilds this data.',20480,'20 KB',1],
     ['recycle','Recycle Bin','Permanently deletes everything in the Recycle Bin.',953050726,'908.9 MB',1]
   ].map(([id,name,desc,bytes,human,files],i)=>({id,name,desc,bytes,human,files,default:i<7}))};
   if(n==='defender_status' && window.removalPreview)return{present:false,active:false,tamper:false,items:[]};
   if(n==='defender_status')return{present:true,active:true,tamper:true,items:[['Real-time protection',1],['Behaviour monitoring',1],['On-access scanning',1],['Downloaded-file & web scanning',1],['Network inspection',1],['Tamper Protection',1]].map(i=>({label:i[0],on:!!i[1]}))};
   if(n==='app_catalog')return window.__CAT;
   if(n==='store_status')return{store:true,xbox:false,present:['Microsoft.WindowsStore']};
   if(n==='active_jobs')return[];
   return null;};},{NV,CAT,DEBLOAT});
 await p.evaluate(showDashboard,{profile,specs:SPECS});
 await p.waitForTimeout(1100);await p.screenshot({path:D+'home.png'});
 await p.click('#pcHealth');
 await p.waitForSelector('#careBody .care-line');
 await p.waitForTimeout(400);await p.screenshot({path:D+'pc-status.png'});
 await p.click('#careHistory');
 await p.waitForSelector('#careBody [data-care]');
 await p.waitForTimeout(350);await p.screenshot({path:D+'undo.png'});
 await p.click('#careClose');
 await p.waitForSelector('#modal',{state:'hidden'});
 await p.evaluate(()=>openSearch());
 await p.locator('#matches button').filter({hasText:'Tweaks'}).click();
 await p.waitForTimeout(320);await p.screenshot({path:D+'search.png'});
 await p.keyboard.press('Escape');
 await p.locator('#bulkRow .recommended').click();
 await p.waitForTimeout(350);await p.screenshot({path:D+'recommended.png'});
 await p.locator('#recommendDialog .review-link').click();
 await p.waitForTimeout(350);await p.screenshot({path:D+'review.png'});
 await p.evaluate(()=>show('Debloat & Customization'));await p.waitForTimeout(500);await p.screenshot({path:D+'debloat.png'});
 await p.evaluate(()=>show('System'));await p.waitForTimeout(300);
 const pauseRow=p.locator('.card.tweak[data-key="pause_windows_updates"]');
 await pauseRow.locator('[data-sw]').focus();
 await pauseRow.screenshot({path:D+'pause-windows-updates.png'});
 await p.evaluate(()=>show('Presets'));await p.waitForTimeout(450);await p.screenshot({path:D+'presets.png'});
 // System info
 await p.evaluate(()=>show('System Info'));
 await p.waitForSelector('#sysBody .spec-list');
 await p.waitForTimeout(700);await p.screenshot({path:D+'sysinfo.png'});

 await p.evaluate(()=>show('Performance'));await p.waitForTimeout(700);await p.screenshot({path:D+'tweaks.png'});
 await p.evaluate(()=>show('Drivers'));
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
 if(await p.locator('[data-cl],.clean-empty').count()!==9)throw new Error('Cleanup fixture is incomplete');
 await p.waitForTimeout(700);await p.screenshot({path:D+'cleanup.png'});
 await p.click('#cleanAdvanced');await p.waitForSelector('[data-cl="chrome"]');
 await p.waitForTimeout(400);await p.screenshot({path:D+'cleanup-advanced.png'});
 await p.click('#cleanCompression');await p.waitForSelector('#compactDisable');await p.waitForTimeout(400);
 await p.screenshot({path:D+'windows-compression.png'});
 await p.click('#folderBrowse');await p.waitForSelector('#folderCompress');
 await p.waitForTimeout(400);await p.screenshot({path:D+'compression.png'});
 await p.click('#cleanStandard');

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
 await p.evaluate(showDashboard,{profile,specs:SPECS});
 await p.waitForTimeout(700);

 // Networking with a completed test
 await p.evaluate(()=>{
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
  await p.evaluate(data=>{
   const read=window.api;
   window.api=(name,...args)=>name==='hardware'?Promise.resolve(data):read(name,...args);
   closeUpdates();document.activeElement?.blur();show('Hardware Inspector');
 },require('./hardware-fixture'));
 await p.waitForSelector('#hwDetail h3');
 await p.waitForTimeout(430);await p.screenshot({path:D+'hardware.png'});
 await p.click('[data-hwtab=History]');
 await p.waitForTimeout(350);await p.screenshot({path:D+'hardware-history.png'});
 await b.close();
 console.log('screenshots written to docs/');
})();
