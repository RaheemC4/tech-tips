const {chromium}=require(process.env.PW||'playwright');
const {pathToFileURL}=require('url');
const path=require('path');
const assert=require('assert');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try{
 const page=await browser.newPage({viewport:{width:1280,height:840},reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 await page.addInitScript(()=>{
   window.calls=[];
   const record={name:'Foreground Priority Boost',key:'prio_sep',level:'Workload dependent',
      state:'matched',note:'Windows adjusts foreground priority dynamically.',restore:'saved',persistent:true,
      fields:[{name:'Win32PrioritySeparation',current:38,expected:38}],history:[{time:1796555940,before:[2],after:[38]}]};
   window.pywebview={api:{
     init:async()=>({tweaks:[],categories:[],admin:true,specs:{},scanning:false}),
     nvprofile_status:async()=>({nvidia:true,tool:true,profile:true,state:'partial',matched:19,total:39}),
     nvprofile_settings:async()=>[],nvprofile_ready:async()=>true,
     graphics_read:async exe=>({name:exe?'Counter-strike 2':'Base Profile',exe,count:2,revision:'live',undo:[],rows:{
       limit:{label:'Max frame rate',value:237,custom:true},
       power:{label:'Power management',value:1,options:{0:'Adaptive',1:'Maximum performance'}},
       sync:{label:'Vertical sync',value:1,options:{0:'Off',1:'On'}},
       refresh:{label:'Preferred refresh rate',value:null,options:{0:'Application controlled',1:'Highest available'}},
       texture:{label:'Texture filtering',value:0,options:{0:'Quality',1:'Performance'}},
       fxaa:{label:'Anti-aliasing · FXAA',value:0,options:{0:'Off',1:'On'}},
       sr:{label:'DLSS Super Resolution override',value:0,options:{0:'Off',1:'On'}}
     }}),
     graphics_review:async(exe,rev,edits)=>({changes:{limit:[237,edits.limit]}}),
     graphics_edit:async(...args)=>{calls.push(args);return {ok:true,message:'Saved'};},
     maintenance_summary:async()=>({events:[],changed:[],unknown:[]}),
     tuning_report:async()=>({config:{monitor:true,defer:true,games:['cs2.exe'],apps:[]},apps:['OneDrive','Dropbox'],
       rows:[record,{...record,name:'Enable Game Mode',key:'game_mode',note:'Check game mode.',state:'conflict',restore:null,
         fields:[{name:'AutoGameModeEnabled',current:0,expected:1}],history:[{time:1796555940,before:[null],after:[1]}]}]}),
     save_play_settings:async(config)=>{calls.push(config);return {ok:true,config};}
   }};
 });
 await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
 await page.waitForFunction(()=>document.body.classList.contains('launch-ready'));
 const snap=async name=>{
   await page.waitForTimeout(400);
   if(process.env.TUNING_SHOTS)await page.screenshot({path:path.join(process.env.TUNING_SHOTS,name+'.png')});
   assert(await page.locator('#careBody').evaluate(e=>e.scrollWidth<=e.clientWidth+1),name+' overflow');
 };
 await page.evaluate(()=>show('NVIDIA Profile'));
 await page.click('#nvEditor');
 await page.fill('#gameExe','cs2.exe'); await page.click('#lookupGame');
 await page.waitForSelector('.profileScope:has-text("Counter-strike")');
 await snap('graphics');
 await page.fill('#drs-limit','19');
 await page.click('#graphicsApply');
 assert(await page.locator('#drs-limit').evaluate(e=>!e.validity.valid));
 await page.fill('#drs-limit','240');
 await page.click('#graphicsApply');
 await page.click('#confirmActionYes');
 await page.waitForSelector('#drs-limit');
 assert.deepStrictEqual(await page.evaluate(()=>calls[0]),['cs2.exe','live',{limit:240},false,{limit:[237,240]}]);
 await page.click('#careClose');
 await page.evaluate(()=>openMaintenance('monitor'));
 await snap('monitor');
 await page.click('#audit');
 await page.fill('#auditSearch','priority');
 assert.strictEqual(await page.locator('#evidence details').count(),1);
 await page.click('#evidence summary');
 assert((await page.innerText('#evidence')).includes('2 → 38'));
 await page.click('#auditBack');
 await page.locator('#gameConfig summary').focus();await page.keyboard.press('Enter');
 await page.locator('.backgroundApps input').first().focus();
 await page.keyboard.press('Space');
 await page.locator('#savePlay').focus();await page.keyboard.press('Enter');
 await page.waitForFunction(()=>calls.length===2);
 assert.deepStrictEqual(await page.evaluate(()=>calls[1]),{monitor:true,defer:true,games:['cs2.exe'],apps:['OneDrive']});
 await page.setViewportSize({width:390,height:844});
 await page.evaluate(()=>openMaintenance('monitor'));
 await snap('monitor-small');
 await page.evaluate(()=>openGraphics('cs2.exe'));
 await snap('graphics-small');
 assert.deepStrictEqual(errors,[]);
 console.log('PASS: game scope, validation, edit payload, monitor, audit and play preferences');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
