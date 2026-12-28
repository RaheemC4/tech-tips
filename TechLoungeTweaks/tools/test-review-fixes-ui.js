const {chromium}=require(process.env.PW||'playwright');
const {pathToFileURL}=require('url');
const path=require('path');
const assert=require('assert');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try {
 const page=await browser.newPage({viewport:{width:940,height:640}});
 await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
 await page.evaluate(()=>{
  document.body.classList.remove('booting');H('bootlayer')?.remove();
  STATE.cats=['Performance','Networking'];
  STATE.tweaks=[{key:'good',name:'Good',desc:'A setting',category:'Performance',applied:false},{key:'bad',name:'Bad',desc:'A setting',category:'Performance',applied:false},{key:'unknown',name:'Unknown',desc:'A setting',category:'Performance',applied:false},{key:'network',name:'Network',category:'Networking',applied:false}];
  window.calls=[];window.confirmAction=async()=>true;
  window.api=async(n,...args)=>{
   calls.push([n,...args]);
   if(n==='bulk'||n==='bulk_tweaks')return{ok:false,applied:{good:true,bad:false,unknown:null,network:false},errors:{bad:'Write refused',unknown:'Cannot verify'}};
   if(n==='nvprofile_status')return{nvidia:false};
   if(n==='active_jobs')return[];
   return null;
  };
  buildNav();wireBulk();show('Performance');
 });
 await page.evaluate(()=>applyAll(true));
 assert.strictEqual(await page.locator('[data-key="good"] .badge').innerText(),'APPLIED');
 assert.strictEqual(await page.locator('[data-key="bad"] .badge').innerText(),'NOT APPLIED');
 assert.strictEqual(await page.locator('[data-key="unknown"] .badge').innerText(),'UNKNOWN');
 await page.evaluate(()=>{show('Networking');return netBulk(true);});
 assert.strictEqual(await page.evaluate(()=>STATE.tweaks.find(t=>t.key==='network').applied),false);
 await page.evaluate(()=>{show('Home');return runBulk('revert');});
 assert.match(await page.locator('#bulkStatus').innerText(),/failures or unverified/);
 assert(!(await page.evaluate(()=>calls.some(c=>c[0]==='nvprofile_set'))));
 const names=await page.locator('[data-nav]').evaluateAll(es=>es.map(e=>e.dataset.nav));
 assert.deepStrictEqual(names,['Home','Tweaks','Presets','System Info','Disk Cleanup','Drivers','Networking','Install Apps','System Restore','More tools','Settings']);
 await page.click('[data-nav="More tools"]');
 assert.deepStrictEqual(await page.locator('[data-tool-page]').evaluateAll(es=>es.map(e=>e.dataset.toolPage)),
   ['Extra Tools','Debloat & Customization','Boot Optimizer','BIOS Info','Hardware Inspector','NVIDIA Profile','Defender','Resources','Virtual Machines']);
 assert(await page.locator('#navlist').evaluate(e=>e.scrollHeight<=e.clientHeight+1));
 await page.locator('[data-nav="Home"]').focus();await page.keyboard.press('Enter');
 assert.strictEqual(await page.locator('#ptitle').innerText(),'Overview');
 await page.evaluate(async()=>{
   await regularClean.pending;
   window.calls=[];
   window.api=async(n,...a)=>{
     calls.push([n,...a]);
     if(n==='clean_scan')return {disk:{total:100,used:25},items:[{id:'user_temp',name:'Temp',bytes:1,human:'1 B',default:true,desc:'Temp'}]};
     return {ok:false,message:'Rejected'};
   };
   show('Disk Cleanup'); await regularClean.pending;
 });
 await page.evaluate(()=>runClean());
 assert.deepStrictEqual(await page.evaluate(()=>calls.find(c=>c[0]==='clean_run')),['clean_run',['user_temp']]);
 await page.evaluate(()=>{
   window.netCalls=0;window.network='first';window.server={};window.lookups=0;
   window.api=async (name,firstStart)=>{
     if(name==='speed_network')return network;
     if(name==='speed_server'){
       if(firstStart)server=firstStart;
       return server;
     }
     if(name==='speed_servers'){
       lookups++;
       return {servers:[{id:65375,label:'BeFibre · Belper'},{id:321,label:'Other provider'}]};
     }
     if(name==='nettest'){
       if(firstStart===true)network='ookla';
       netCalls++;return new Promise(resolve=>window.finishNet=resolve);
     }
     return null;
   };
   return openConnectionTest();
 });
 assert.strictEqual(await page.evaluate(()=>netCalls),0);
 assert(await page.locator('#netFirst').isVisible());
 assert.match(await page.locator('#netServers').innerText(),/Speedtest.net/);
 assert.strictEqual(await page.locator('#netFirst [data-policy]').count(),3);
 await page.click('#netServers');
 assert.strictEqual(await page.evaluate(()=>lookups),0);
 await page.getByText('Find nearby servers',{exact:true}).click();
 await page.fill('#serverSearch','beLPer');
 await page.locator('.server-line').click();
 await page.waitForFunction(()=>H('netServers').innerText.includes('BeFibre'));
 assert.deepStrictEqual(await page.evaluate(()=>server),{id:65375,label:'BeFibre · Belper'});
 assert.strictEqual(await page.evaluate(()=>netCalls),0);
 assert.strictEqual(await page.evaluate(()=>network),'first');
 await page.click('#netServers');
 await page.fill('#serverSearch','65375 --host');
 assert.strictEqual(await page.getByText('Use server ID').count(),0);
 await page.fill('#serverSearch','12345');
 await page.getByText('Use server ID').click();
 await page.waitForFunction(()=>H('netServers').innerText.includes('#12345'));
 await page.click('#netServers');
 await page.click('#serverAuto');
 await page.waitForFunction(()=>H('netServers').innerText.includes('Auto'));
 assert.deepStrictEqual(await page.evaluate(()=>server),{});
 await page.click('#netRun');
 assert.strictEqual(await page.evaluate(()=>network),'ookla');
 assert(await page.locator('#netFirst').isHidden());
 assert(await page.locator('#netRun').isHidden());
 assert(await page.locator('#netServers').isHidden());
 await page.evaluate(()=>py_netlive({stage:'idle',res:{idle_ms:7,live_fields:['idle_ms']}}));
 assert.strictEqual(await page.locator('#lat0').innerText(),'7 ms');
 await page.evaluate(()=>py_netprogress({label:'Comparing servers',frac:0}));
 assert.match(await page.locator('#netStatus').innerText(),/Comparing servers/);
 await page.evaluate(()=>py_netlive({stage:'download',res:{idle_ms:7,download_server:'Clouvider London',download_mbps:350,down_ms:13,grade:'A',live_fields:['download_mbps','grade']}}));
 assert.strictEqual(await page.locator('#dl').innerText(),'350 Mbps');
 assert.strictEqual(await page.locator('#lat1').innerText(),'13 ms');
 assert.strictEqual(await page.locator('#grade').innerText(),'A');
 assert.strictEqual(await page.locator('#netMetrics').getAttribute('data-phase'),'download');
 assert(await page.evaluate(()=>{
   py_netprogress({label:'Testing download',frac:.6});
   const arc=H('netBar'), percent=H('netPercent').textContent;
   py_netprogress({label:'Measuring idle latency',frac:.9});
   show('Networking');
   return H('netBar')===arc && percent==='39%' && H('netPercent').textContent===percent &&
     H('netMetrics').dataset.phase==='download';
 }));
 assert.match(await page.locator('#netStatus').innerText(),/Testing download · Clouvider London/);
 await page.evaluate(()=>{
   show('Home');
   py_netlive({stage:'upload',res:{download_server:'Clouvider London',upload_server:'Cloudflare',live_fields:['upload_mbps']}});
   py_netprogress({label:'Testing upload',frac:.75});openConnectionTest();
 });
 assert.strictEqual(await page.evaluate(()=>netCalls),1);
 assert.match(await page.locator('#netStatus').innerText(),/Testing upload · Cloudflare/);
 await page.evaluate(()=>{show('Home');finishNet({download_mbps:482,upload_mbps:71,idle:{med:12},down:{med:24},up:{med:23},idle_ms:12,loaded_ms:24,idle_jitter:2,jitter_ms:3,grade:'A',verdict:'Good connection',increase_ms:12,activities:[]});});
 await page.waitForFunction(()=>!NET_JOB.running);
 await page.evaluate(()=>openConnectionTest());
 assert.strictEqual(await page.locator('#dl').innerText(),'482 Mbps');
 assert.strictEqual(await page.locator('#grade').innerText(),'A');
 assert.strictEqual(await page.evaluate(()=>netCalls),1);
 await page.evaluate(()=>{
   window.networkChoices=[];
   window.api=async(name,...args)=>{
     if(name==='speed_network'){
       if(args.length)networkChoices.push(args[0]);
       return networkChoices.at(-1)===true?'ookla':'builtin';
     }
     if(name==='nettest')netCalls++;
     return null;
   };
 });
 await page.click('#netServers');
 await page.click('#serverCancel');
 assert.deepStrictEqual(await page.evaluate(()=>networkChoices),[]);
 await page.click('#netServers');
 await page.click('#serverSwitch');
 await page.waitForFunction(()=>H('netServers').textContent.includes('Speedtest.net'));
 await page.evaluate(()=>paintNetResult({...NET_JOB.result,network:'ookla',download_server:'BeFibre · Belper'}));
 assert.match(await page.locator('#netStatus').innerText(),/BeFibre · Belper/);
 await page.click('#netServers');
 await page.click('#serverSwitch');
 assert.deepStrictEqual(await page.evaluate(()=>networkChoices),[true,false]);
 assert.strictEqual(await page.evaluate(()=>netCalls),1);
 await page.evaluate(async()=>{
   NET_JOB.result=null;
   show('Home');
   return openConnectionTest();
 });
 assert.strictEqual(await page.evaluate(()=>netCalls),2);
 assert(await page.locator('#netFirst').isHidden());
 await page.emulateMedia({reducedMotion:'no-preference'});
 const windowCalls=await page.evaluate(async()=>{
   const calls=[];window.api=async name=>{calls.push(name);return true;};
   await Promise.all([changeAppWindow('minimize'),changeAppWindow('minimize')]);
   await changeAppWindow('maximize');
   return calls;
 });
 assert.deepStrictEqual(windowCalls,['minimize','maximize']);
 await page.waitForFunction(()=>getComputedStyle(document.getElementById('main')).opacity==='1');
 await page.emulateMedia({reducedMotion:'reduce'});
 assert.strictEqual(await page.evaluate(()=>prepareWindowClose()),0);
 console.log('PASS: window transitions, reduced motion and duplicate-click guard.');
 console.log('PASS: bulk states, restore scope, cleanup boundaries, navigation and persistent connection results.');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
