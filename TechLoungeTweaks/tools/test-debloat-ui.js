const { chromium } = require(process.env.PW || 'playwright');
const { pathToFileURL } = require('url');
const path = require('path');
const assert = require('assert');
const catalog = require('../src/debloat_catalog.json');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try{
  const page=await browser.newPage({viewport:{width:1380,height:900}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
  await page.evaluate(catalog=>{
   document.body.classList.remove('booting');H('bootlayer')?.remove();
   window.calls=[];
   window.api=async(name,...args)=>{
    window.calls.push([name,...args]);
    if(name==='debloat_status')return{ok:true,items:catalog.items.map(i=>({...i,applied:false,supported:i.id!=='StartAllAppsList'}))};
    if(name==='active_jobs')return[];
    if(name==='debloat_apply')return{ok:true,key:'debloat'};
    if(name==='job_state')return{key:'debloat',state:'done',result:{ok:true,message:'Finished test preset.'}};
    if(name==='bulk_tweaks')return{ok:true,applied:{bing_search:true,gamedvr:false,pause_windows_updates:args[0]==='all'}};
    if(name==='nvprofile_status')return{nvidia:false};
    return null;
   };
   STATE.tweaks=[{key:'bing_search',category:'Explorer & UI',applied:false},{key:'gamedvr',category:'Performance',applied:false},{key:'pause_windows_updates',name:'Pause Windows Updates',desc:'Pause updates',category:'System',applied:false}];
   STATE.cats=['Explorer & UI','Performance','System'];buildNav();wireBulk();show('Debloat & Customization');
  },catalog);
  await page.locator('[data-debloat-choice="ShowKnownFileExt"]').waitFor();
  assert(await page.locator('[data-debloat-choice="ShowKnownFileExt"]').isChecked());
  assert(!(await page.locator('[data-debloat-choice="HideGallery"]').isChecked()));
  assert(await page.locator('[data-debloat-choice="StartAllAppsList"]').isDisabled());
  assert.strictEqual(await page.locator('[data-debloat-choice="DisableBing"]').count(),0);
  await page.locator('#debloatRecommended').click();
  await page.locator('#confirmRecommended').click();
  await page.waitForFunction(()=>!BULK_BUSY);
  const tabCalls=await page.evaluate(()=>window.calls.filter(c=>['bulk_tweaks','debloat_apply','defender_set','nvprofile_set','virt_set'].includes(c[0])));
  assert(Number.isInteger(tabCalls[0][3]) && tabCalls[0][3]>0);
  const payloads=calls=>calls.map(c=>c[0]==='bulk_tweaks'?c.slice(0,3):c);
  assert.deepStrictEqual(tabCalls[0].slice(0,3),['bulk_tweaks','recommended',false]);
  assert.deepStrictEqual([...tabCalls[0][4]].sort(),catalog.existing_recommended.slice().sort());
  assert.deepStrictEqual(tabCalls[1].slice(0,2),['debloat_apply','selected']);
  assert.strictEqual(tabCalls[1][3],false);
  assert.strictEqual(tabCalls.length,2);
  assert.deepStrictEqual([...tabCalls[1][2]].sort(),catalog.items.filter(i=>i.recommended).map(i=>i.id).sort());
  await page.evaluate(()=>{window.calls=[];show('Home');});
  await page.locator('#bulkRow [data-bulk="recommended"]').click();
  await page.locator('#confirmRecommended').click();
  await page.waitForFunction(()=>!BULK_BUSY);
  const homeCalls=await page.evaluate(()=>window.calls.filter(c=>['bulk_tweaks','debloat_apply','defender_set','nvprofile_set','virt_set'].includes(c[0])));
  assert(Number.isInteger(homeCalls[0][3]) && homeCalls[0][3]>tabCalls[0][3]);
  assert.deepStrictEqual(payloads(homeCalls),payloads(tabCalls));
  await page.evaluate(()=>{window.calls=[];});
  await page.locator('#bulkRow .recommended').click();
  await page.locator('#recommendDialog .review-link').click();
  await page.locator('.disclosure').first().click();
  await page.locator('[data-option="telemetry"]').click();
  assert.strictEqual(await page.locator('[data-group="0"]').getAttribute('aria-checked'),'mixed');
  await page.locator('[data-group="5"]').click();
  await page.locator('[data-option="ClearStartOnce"]').click();
  assert.strictEqual(await page.evaluate(()=>calls.filter(c=>['bulk_tweaks','debloat_apply'].includes(c[0])).length),0);
  await page.locator('#applyReview').click();
  await page.waitForFunction(()=>!BULK_BUSY);
  const custom=await page.evaluate(()=>calls.filter(c=>['bulk_tweaks','debloat_apply'].includes(c[0])));
  assert.deepStrictEqual(custom[0][4],tabCalls[0][4].filter(k=>k!=='telemetry'));
  assert.deepStrictEqual(custom[1][2],tabCalls[1][2].filter(k=>!k.startsWith('app:')&&k!=='ClearStartOnce'));
  await page.evaluate(()=>{window.calls=[];show('Debloat & Customization');});
  await page.locator('[data-debloat-choice="ShowKnownFileExt"]').waitFor();
  await page.locator('[data-debloat-action="all"]').click();
  assert.strictEqual(await page.evaluate(()=>window.calls.filter(c=>c[0]==='debloat_apply').length),0);
  await page.getByRole('button',{name:'Cancel',exact:true}).click();
  assert.strictEqual(await page.evaluate(()=>window.calls.filter(c=>c[0]==='debloat_apply').length),0);
  await page.locator('[data-debloat-action="all"]').click();
  await page.locator('#confirmActionYes').click();
  await page.waitForFunction(()=>window.calls.some(c=>c[0]==='debloat_apply'));
  assert.strictEqual(await page.evaluate(()=>window.calls.find(c=>c[0]==='debloat_apply')[3]),true);
  await page.evaluate(()=>{show('Presets');window.calls=[];});
  await page.locator('[data-bulk="all"]').click();
  await page.getByRole('button',{name:'Cancel',exact:true}).click();
  assert.strictEqual(await page.evaluate(()=>window.calls.filter(c=>c[0]==='bulk_tweaks').length),0);
  for(const mode of ['recommended','all']) {
   await page.evaluate(()=>{STATE.tweaks.find(t=>t.key==='pause_windows_updates').applied=false;show('Home');window.calls=[];});
   if(mode==='all')await page.evaluate(()=>show('Presets'));
   await page.locator('[data-bulk="'+mode+'"]').first().click();
   if(mode==='all')await page.locator('#confirmActionYes').click();
   else await page.locator('#confirmRecommended').click();
   await page.waitForFunction(()=>calls.some(c=>c[0]==='bulk_tweaks')&&!BULK_BUSY);
   assert.strictEqual(await page.evaluate(()=>STATE.tweaks.find(t=>t.key==='pause_windows_updates').applied),mode==='all');
   await page.evaluate(()=>show('System'));
   assert.strictEqual(await page.locator('[data-sw="pause_windows_updates"]').evaluate(el=>el.classList.contains('on')),mode==='all');
   assert.strictEqual(await page.locator('[data-key="pause_windows_updates"] .badge').innerText(),mode==='all'?'APPLIED':'NOT APPLIED');
  }
  await page.setViewportSize({width:940,height:640});
  await page.evaluate(()=>show('Debloat & Customization'));
  await page.locator('[data-debloat-choice="ShowKnownFileExt"]').waitFor();
  assert(await page.locator('#debloatRecommended').isVisible());
  await page.evaluate(()=>{
    window.__booted=true;
    window.pywebview={api:{init(){}}};
    STATE.cats=['Privacy'];
    STATE.tweaks=[...Lunar.keys,'extra'].map(key=>({key,name:key,category:'Privacy',applied:true}));
    window.writes=[];
    window.api=async(name,key,value)=>{
      if(name==='debloat_status')return{ok:true,items:Lunar.options.map(id=>({id,applied:false,supported:true}))};
      if(name==='toggle'){
        writes.push(value);
        if(writes.length===1)await new Promise(resolve=>window.releaseFirst=resolve);
        return {ok:true,applied:value};
      }
      return null;
    };
    buildNav();show('Home');
  });
  await page.waitForSelector('.recommended[data-applied=true]');
  assert.strictEqual(await page.locator('.recommended').innerText(),'Recommended already applied');
  await page.evaluate(()=>{STATE.tweaks.at(-1).applied=false;refreshCounts();});
  assert.strictEqual(await page.locator('.recommended').getAttribute('data-applied'),'true');
  await page.evaluate(()=>{
    show('Privacy');setToggle('telemetry');
  });
  await page.waitForFunction(()=>!!window.releaseFirst);
  assert.strictEqual(await page.locator('[data-sw="telemetry"]').getAttribute('aria-checked'),'false');
  await page.evaluate(()=>{
    window.py_scanned({tweaks:STATE.tweaks.map(t=>({...t,applied:true}))});
    for(let i=0;i<9;++i)setToggle('telemetry');
  });
  assert.strictEqual(await page.locator('[data-sw="telemetry"]').getAttribute('aria-checked'),'true');
  assert.strictEqual(await page.locator('.recommended').getAttribute('data-applied'),'false');
  await page.evaluate(()=>releaseFirst());
  await page.waitForFunction(()=>Object.keys(INFLIGHT).length===0);
  assert.deepStrictEqual(await page.evaluate(()=>writes),[false,true]);
  assert.strictEqual(await page.locator('.recommended').getAttribute('data-applied'),'true');
  assert.deepStrictEqual(errors,[]);
  console.log('PASS: recommended parity, safe routes, exact preselection, build gating, Apply All confirmation, minimum size.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
