
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require(process.env.PW||'playwright');
const path=require('path'),fs=require('fs');
const {pathToFileURL}=require('url');
const sample=require('./hardware-fixture');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME,headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1440,height:960},reducedMotion:'reduce'});
    page.setDefaultTimeout(6500);
    const errors=[];
    page.on('pageerror',e=>{errors.push(e.message);console.log(e.stack);});
    await page.addInitScript(data=>{
      window.reads=[];window.fixture=data;window.options={...data.options};
      window.pywebview={api:{
        init:async()=>({tweaks:[],categories:[],admin:true,specs:{},scanning:false}),
        maintenance_summary:async()=>({events:[],unknown:[],changed:[]}),
        hardware:async(action,key,value)=>{
          reads.push([action,key,value]);
          if(action==='refresh'&&window.delayOne)await new Promise(resolve=>{window.delayOne=false;window.resumeRead=resolve;});
          if(window.fail)return {error:'No hardware available'};
          if(action==='rename')return {alias:value,message:'Saved.'};
          if(action==='option'){options[key]=value;return {options,message:'Updated.'};}
          if(action==='leftovers')return {rows:[{...fixture.rows[0],name:'<img src=x onerror=alert(1)>',bus:'Remembered'}]};
          if(action==='fleet')return {fleet:[{time:fixture.time,issues:1,drivers:0,slow:1,devices:15,name:'Other PC'}]};
          if(action==='export')return {message:key+' exported'};
          return structuredClone(fixture);
        }
      }};
    },sample);
    await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
    await page.waitForFunction(()=>document.body.classList.contains('launch-ready'));
    const shot=async name=>{
      await page.waitForTimeout(110);
      if(process.env.HW_SHOTS)await page.screenshot({path:path.join(process.env.HW_SHOTS,name+'.png')});
    };
    const tab=x=>page.locator('[data-hwtab="'+x+'"]').click();
    const filter=x=>page.locator('[data-hwfilter="'+x+'"]').click();
    const text=sel=>page.locator(sel).innerText();
    const scan=async()=>{
      await page.evaluate(()=>show('More tools'));
      await page.click('[data-tool-page="Hardware Inspector"]');
      await page.waitForSelector('#hwQuery');
    };
    await scan();
    if(process.env.HW_FILM)await require(process.env.HW_FILM)(page,browser,sample);
    await shot('hardware');
    assert.match(await text('#hwDetail'),/480 Mbps/);
    assert.equal(await text('[data-hwfilter=slow] b'),'2');
    await page.selectOption('#hwBus','kind:Monitor');
    assert.equal(await page.locator('.hwRow').count(),1);
    assert.match(await text('#hwDetail'),/Studio display/);
    await page.selectOption('#hwBus','');
    await page.fill('#hwQuery','kind:monitor speed:>1');
    assert.equal(await page.locator('.hwRow').count(),0);
    await page.fill('#hwQuery','kind:monitor');
    assert.equal(await page.locator('.hwRow').count(),1);
    await filter('slow');assert.equal(await page.locator('.hwRow').count(),2);
    await page.fill('#hwQuery','bus:usb is:slow speed:<5g');
    assert.equal(await page.locator('.hwRow').count(),1);
    await page.fill('#hwQuery','speed:<480m');
    assert.equal(await page.locator('.hwRow').count(),0);
    await filter('devices');
    await page.selectOption('#hwMode','Cards');
    await shot('cards');
    await page.click('#hwPager button:last-child');
    assert.match(await text('#hwPager'),/7–12/);
    await page.selectOption('#hwMode','List');
    await page.fill('#hwQuery','Portable SSD');
    await page.click('#hwEdit');await page.fill('#hwValue','Drive <travel>');
    await page.click('#hwGo');await page.waitForFunction(()=>document.querySelector('#hwDetail h3')?.textContent==='Drive <travel>');
    await page.click('#hwLookup');await page.click('#hwCancel');
    await page.click('#hwExport');await page.selectOption('#hwValue','csv');await page.click('#hwGo');
    await page.waitForFunction(()=>document.querySelector('#hwStatus').textContent==='csv exported');
    await page.selectOption('#hwBus','Storage');
    await page.click('#hwEject');await page.keyboard.press('Escape');
    assert(!await page.evaluate(()=>reads.some(x=>['search','eject'].includes(x[0]))));
    await tab('Board');await shot('board');assert.match(await text('#hwList'),/Z790/);
    await page.click('[data-map=gpu]');assert.match(await text('#hwDetail'),/Intel Core/);
    await tab('Tree');await shot('tree');assert(await page.locator('.hwRow[style*="level:1"]').count());
    await page.keyboard.press('Alt+ArrowLeft');await page.waitForSelector('.hwMap');
    await page.keyboard.press('Alt+ArrowRight');await page.waitForSelector('.hwTree');
    await page.keyboard.press('Control+,');await page.waitForSelector('#hwSettings');
    await page.evaluate(()=>window.onPy('hardware_open','History'));await page.waitForSelector('#hwEventPager');
    await page.waitForFunction(()=>!document.getElementById('hwRefresh').disabled);
    await tab('Leftovers');await page.waitForSelector('#hwDetail h3');assert.equal(await page.locator('#hardware img').count(),0);
    assert.match(await text('#hwDetail'),/img src/);
    await tab('History');await shot('history');assert.match(await text('#hwContent'),/Link changed/);
    await filter('dropout');assert.equal(await page.locator('.hwLog article').count(),1);
    await tab('Fleet');await page.click('#hwFolder');assert.match(await text('#hwContent'),/Other PC/);
    await tab('Settings');assert(await page.isDisabled('[data-option-hw=notify]'));
    await page.check('[data-option-hw=monitor]');await page.waitForSelector('[data-option-hw=notify]:enabled');
    await page.check('[data-option-hw=mcp]');await shot('settings');
    await filter('free');assert.equal(await page.locator('.hwRow').count(),4);
    await filter('devices');await page.check('#hwSystem');
    assert.match(await text('#hwPager'),/of 18/);
    await page.evaluate(()=>{window.fail=true;});
    await page.keyboard.press('F5');await page.waitForFunction(()=>document.querySelector('#hwStatus').textContent==='No hardware available');
    await page.evaluate(()=>{window.fail=false;window.py_hardware_changed();});
    await page.waitForFunction(()=>document.querySelector('#hwStatus').textContent.includes('184 ms'));
    for(const width of [1280,1024,900,390]){
      await page.setViewportSize({width,height:844});await tab('Devices');await shot('hardware-'+width);
      const overflow=await page.evaluate(()=>[...document.querySelectorAll('#hardware, #hwContent, #hwDetail,.hwBar,.hwRow,.hwSplit,.hwLog,#hwMetrics,#hwMetrics button')].filter(el=>el.scrollWidth>el.clientWidth+2).map(el=>[el.id,el.className,el.scrollWidth,el.clientWidth]));
      assert.deepEqual(overflow,[],String(width)+' '+JSON.stringify(overflow));
    }
    await page.evaluate(()=>{window.delayOne=true;document.getElementById('hwRefresh').click();});
    await page.waitForFunction(()=>!!window.resumeRead);
    await page.evaluate(()=>{show('Home');show('Hardware Inspector');});
    assert.equal(await page.evaluate(()=>reads.at(-1)[0]),'refresh');
    await page.evaluate(()=>window.resumeRead());
    await page.waitForSelector('#hwQuery');
    assert.deepEqual(await page.evaluate(()=>reads.slice(-3).map(x=>x[0])),['refresh','leave','open']);
    await page.evaluate(()=>show('Home'));
    await page.waitForFunction(()=>reads.at(-1)[0]==='leave');
    assert.equal(await page.locator('#hardware').count(),0);
    await page.setViewportSize({width:1360,height:910});
    await page.keyboard.press('Control+k');
    await page.fill('#query','nvme');
    await page.locator('#matches button').filter({hasText:/Hardware inspector/i}).first().click();
    await page.waitForSelector('#hwQuery');
    await page.evaluate(()=>show('System Info'));
    await page.click('#inspectLinks');
    await page.waitForSelector('#hwQuery');
    await page.evaluate(()=>show('Home'));
    if(process.env.HW_LIVE){
      await page.evaluate(data=>{window.fixture=data;},JSON.parse(fs.readFileSync(process.env.HW_LIVE)));
      await page.setViewportSize({width:1360,height:910});
      await scan();await shot('live');
      assert.deepEqual(await page.locator('.hwRate').evaluateAll(es=>es.filter(x=>x.scrollHeight>x.clientHeight+2||x.clientWidth<40).map(x=>x.textContent)),[]);
      for(const name of ['Tree','Board','History','Devices'])await tab(name);
      assert((await page.locator('.hwRow').count())>0);
    }
    assert.deepEqual(errors,[]);
    console.log('PASS: hardware tools, readings, filters, selection, navigation, privacy, options, failure recovery, live refresh, 390–1440 px');
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exit(1);});
