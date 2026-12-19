const {chromium}=require(process.env.PW||'playwright');
const {pathToFileURL}=require('url');
const path=require('path');
const fs=require('fs');
const assert=require('assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try {
  const page=await browser.newPage({viewport:{width:1160,height:780}});
  await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
  await page.evaluate(()=>{
   document.body.classList.remove('booting');H('bootlayer')?.remove();
   STATE.cats=['Privacy'];STATE.tweaks=[
    {key:'telemetry',name:'Disable Telemetry',desc:'Use the lowest diagnostic level supported by Windows.',category:'Privacy',applied:false},
    {key:'ceip',name:'Disable Experience Program',desc:'Opt out of the customer experience programme.',category:'Privacy',applied:false}
   ];
   window.confirmAction=async()=>true;
   window.api=async(name,...args)=>{
    if(name==='bulk'){
     window.progressOperation=args[2];
     return await new Promise(resolve=>window.resolveProgressFixture=resolve);
    }
    if(name==='active_jobs')return [];
    return null;
   };
   buildNav();wireBulk();show('Privacy');
   window.progressFixture=applyCategory('Privacy',true);
  });
  await page.waitForFunction(()=>window.progressOperation>0);
  assert.equal(await page.locator('[data-key="ceip"] .badge').innerText(),'QUEUED');
  await page.evaluate(()=>{
   window.onPy('tweak_progress',{operation:progressOperation,key:'telemetry',phase:'verified',completed:1,total:2,applied:true});
   window.onPy('tweak_progress',{operation:progressOperation,key:'ceip',phase:'working',completed:1,total:2});
  });
  assert.equal(await page.locator('[data-key="telemetry"] .sw').getAttribute('aria-checked'),'true');
  await page.waitForFunction(()=>{
   const control=document.querySelector('[data-key="telemetry"] .sw');
   const thumb = getComputedStyle(control,'::after');
   const travel = control.clientWidth-parseFloat(thumb.width)-2*parseFloat(thumb.left);
   return travel>0 && Math.abs(new DOMMatrix(thumb.transform).m41-travel)<.1;
  });
  assert.equal(await page.locator('[data-key="ceip"] .badge').innerText(),'APPLYING…');
  assert.match(await page.locator('#psub').innerText(),/1 of 2 checked/);
  const folder=path.resolve(__dirname,'../docs');fs.mkdirSync(folder,{recursive:true});
  await page.screenshot({path:path.join(folder,'tweak-progress.png')});
  await page.evaluate(()=>{
   resolveProgressFixture({ok:true,applied:{telemetry:true,ceip:true},failed:[],errors:{}});
   return progressFixture;
  });
  assert.equal(await page.locator('[data-key="ceip"] .sw').getAttribute('aria-checked'),'true');
  assert.equal(await page.locator('[data-key="ceip"] .sw').isDisabled(),false);
  await page.setViewportSize({width:940,height:580});
  await page.evaluate(()=>{
   STATE.cats=['Power','System','Privacy','Explorer & UI'];
   STATE.tweaks=STATE.cats.flatMap(category=>Array.from({length:8},(_,i)=>({
    key:category==='System'&&!i?'pause_windows_updates':category+i,
    category,name:category+' '+i,desc:'An option with enough detail to force a page break.',applied:false
   })));
   window.calls=[];
   window.api=async(name,category,want,id)=>{
    if(name!=='bulk')return null;
    calls.push({category,want,id,keys:[...activeTweakBatch.keys]});
    return new Promise(resolve=>window.finishJob=ok=>resolve({ok,applied:Object.fromEntries(calls.at(-1).keys.map(key=>[key,ok]))}));
   };
   show('Power');
  });
  const apply=page.locator('#applyCategory');
  for(const category of ['Power','System','Privacy','Explorer & UI']){
   await page.locator('[data-filter="'+category+'"]').click();
   await page.waitForFunction(()=>!document.querySelector('#pagehead .view-pager').hidden);
   assert(await apply.isEnabled());
   assert(await apply.evaluate(el=>{const r=el.getBoundingClientRect();return r.top>0&&r.bottom<=innerHeight;}));
   if(category==='System'){
    await page.locator('#pagehead [aria-label="Next page"]').click();
    assert(await apply.isVisible());
    await page.locator('#pagehead [aria-label="Previous page"]').click();
   }
   await apply.click();
   assert(await apply.isDisabled());
   assert.equal(await page.evaluate(()=>calls.length),1);
  }
  assert.equal(await apply.innerText(),'Apply queued');
  await page.click('#undoCategory');
  assert(await apply.isEnabled());
  await page.evaluate(()=>finishJob(false));
  await page.waitForFunction(()=>calls.length===2);
  assert.equal(await page.evaluate(()=>calls[1].keys.length),7);
  assert(!(await page.evaluate(()=>calls[1].keys.includes('pause_windows_updates'))));
  await page.evaluate(()=>finishJob(true));
  await page.waitForFunction(()=>calls.length===3);
  await page.evaluate(()=>finishJob(true));
  await page.waitForFunction(()=>!BULK_BUSY);
  assert.deepEqual(await page.evaluate(()=>calls.map(c=>c.category)),['Power','System','Privacy']);
  assert.equal(await page.evaluate(()=>STATE.tweaks.find(t=>t.key==='pause_windows_updates').applied),false);
  assert.equal(await page.evaluate(()=>STATE.tweaks.filter(t=>t.applied).length),15);
  assert(await apply.isEnabled());
  console.log('PASS: actual browser UI receives bridge progress before the pending batch returns, shows verified/working states and unlocks after final readback. Capture uses inert test data.');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
