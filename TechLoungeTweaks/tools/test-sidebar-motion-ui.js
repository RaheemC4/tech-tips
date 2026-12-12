const {chromium} = require(process.env.PW || 'playwright');
const {pathToFileURL} = require('url');
const path = require('path');
const assert = require('assert');
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME});
  try {
    const page = await browser.newPage({viewport:{width:1300,height:800},reducedMotion:'no-preference'});
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.addInitScript(() => {
      window.scans=0;
      window.reads=[];
      window.pywebview = {api:{
        sysinfo_sections:async()=>['CPU','Storage'],
        sysinfo_section:name=>new Promise(resolve=>reads.push({name,resolve})),
        refresh_all:async()=>true,
        init:async()=>({
          categories:['Performance','Graphics','Networking','Privacy'],
          tweaks:[['game_mode','Game Mode','Performance'],['vrr','Variable refresh rate','Graphics'],
            ['network','Connection tweaks','Networking'],['ink_collection','Disable Ink & Typing Collection','Privacy']]
            .map(([key,name,category])=>({key,name,category,applied:false,desc:'Fixture'})),
          admin:true,specs:{},scanning:false
        }),
        toggle:(key,applied)=>new Promise(resolve=>window.finishToggle=()=>resolve({ok:true,applied})),
        clean_scan:()=>{scans++; return new Promise(resolve=>window.completeScan=resolve);}
      }};
    });
    await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
    await page.waitForFunction(()=>document.body.classList.contains('launch-ready'));
    const nav=key=>page.locator('[data-nav="'+key+'"]');
    assert.equal(await page.locator('#spaceAvailable').innerText(),'Scanning…');
    await nav('Disk Cleanup').click();
    assert.equal(await page.locator('#cleanTotal').innerText(),'Scanning your PC…');
    assert(await page.locator('#cleanRescan').isDisabled());
    assert(await page.locator('#cleanRun').isDisabled());
    await page.evaluate(()=>{show('Home');show('Disk Cleanup');scanCleanup(true);show('Home');});
    assert.equal(await page.evaluate(()=>scans),1);
    await page.evaluate(()=>completeScan({items:[
      {id:'user_temp',name:'Temporary files',bytes:1610612736,default:true},
      {id:'recycle',name:'Recycle Bin',bytes:1073741824,default:false}
    ],disk:{total:100,used:30}}));
    await page.waitForFunction(()=>H('spaceAvailable').textContent==='1.5 GB available');
    await page.click('[data-target="Disk Cleanup"]');
    assert.equal(await page.locator('#cleanTotal').innerText(),'1.5 GB can be freed');
    assert.equal(await page.evaluate(()=>scans),1);
    await page.click('#cleanRescan');
    await page.evaluate(()=>completeScan(null));
    await page.waitForFunction(()=>H('cleanTotal').textContent==='Scan unavailable');
    assert(!(await page.locator('#cleanRescan').isDisabled()));
    assert(await page.locator('#cleanRun').isDisabled());
    await page.click('#cleanRescan');
    await page.evaluate(()=>completeScan({items:[{id:'user_temp',bytes:0,default:true}],disk:{total:100,used:30}}));
    await page.waitForFunction(()=>H('cleanTotal').textContent==='0 B can be freed');
    await nav('Tweaks').click();
    await page.waitForFunction(()=>H('page-tweaks').getAnimations().length===0);
    const motion=await page.evaluate(()=>{
      const pick=cat=>document.querySelector('[data-filter="'+cat+'"]').click();
      const marker=()=>document.querySelector('#filters [aria-pressed=true] i');
      const list=H('tweakGrid').parentElement;
      const start=marker().getBoundingClientRect().x;
      pick('Graphics');
      const a=marker().getAnimations()[0];
      a.pause(); a.currentTime=80;
      const mid=marker().getBoundingClientRect().x;
      const end=marker().parentElement.getBoundingClientRect().x;
      const forward=list.getAnimations()[0].effect.getKeyframes()[0].transform;
      pick('Performance');
      const back=list.getAnimations()[0].effect.getKeyframes()[0].transform;
      const reverse=marker().getBoundingClientRect().x;
      pick('Privacy');pick('Networking');pick('Graphics');
      return {start,mid,end,forward,back,reverse,count:list.getAnimations().length};
    });
    assert(motion.mid>motion.start&&motion.mid<motion.end,JSON.stringify(motion));
    assert(Math.abs(motion.reverse-motion.mid)<1,'Reversing should pick up from the moving highlight');
    assert(motion.forward.includes('15px')&&motion.back.includes('-15px'));
    assert.equal(motion.count,1);
    assert.equal(await page.locator('#filterName').innerText(),'Graphics');
    assert.equal(await page.locator('[data-nav="Tweaks"]').getAttribute('aria-current'),'page');
    await page.locator('.tweak .pin').click();
    await nav('Home').click();
    await page.click('[data-pinned="vrr"]');
    await page.waitForFunction(()=>H('scoreNote').textContent==='1 of 4 tweaks applied');
    const pin=page.locator('[data-pinned="vrr"]');
    assert.equal(await pin.getAttribute('aria-checked'),'true');
    assert.equal(await pin.getAttribute('aria-busy'),'true');
    await page.evaluate(()=>finishToggle());
    await page.waitForFunction(()=>document.querySelector('[data-pinned="vrr"]').getAttribute('aria-busy')==='false');
    await page.keyboard.press('Control+k');
    await page.locator('#matches button').filter({hasText:'Tweaks'}).click();
    await page.locator('#matches button').filter({hasText:'Privacy'}).click();
    assert.equal(await page.locator('#matches button').count(),1);
    await page.click('#searchBack');
    await page.keyboard.press('Backspace');
    assert(await page.locator('#searchBack').isHidden());
    await page.mouse.click(40,100);
    assert(await page.locator('#searchDialog').isHidden());
    await page.keyboard.press('Control+k');
    await page.fill('#query','ink');
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(()=>document.activeElement.dataset.sw),'ink_collection');
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.click('[data-filter="Networking"]');
    assert.equal(await page.locator('#filterName').innerText(),'Networking');
    assert.equal(await page.evaluate(()=>H('page-tweaks').getAnimations({subtree:true}).length),0);
    await nav('System Info').click();
    await page.click('[data-sec="Storage"]');
    await page.click('[data-sec="CPU"]');
    assert.deepEqual(await page.evaluate(()=>reads.map(read=>read.name)),['CPU','Storage']);
    await page.evaluate(()=>reads[0].resolve([[['Name','Current CPU']]]));
    await page.waitForFunction(()=>H('sysBody').textContent.includes('Current CPU'));
    await page.evaluate(()=>reads[1].resolve([[['Model','Late disk']]]));
    assert.match(await page.innerText('#sysBody'),/Current CPU/);
    await page.click('[data-sec="Storage"]');
    assert.match(await page.innerText('#sysBody'),/Late disk/);
    await page.evaluate(()=>refreshAll());
    await page.evaluate(()=>refreshAll());
    await page.evaluate(()=>reads[3].resolve([[['Model','New disk']]]));
    await page.evaluate(()=>reads[2].resolve([[['Model','Old disk']]]));
    assert.match(await page.innerText('#sysBody'),/New disk/);
    assert.deepEqual(errors,[]);
    console.log('PASS: shared cleanup, retry, empty result, directional tab motion, interruption, pins, search, focus, reduced motion and late hardware results.');
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exit(1);});
