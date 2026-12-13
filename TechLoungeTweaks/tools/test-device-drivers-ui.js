// Exercise the desktop shell without launching any real tools or Windows updates.
const {chromium} = require(process.env.PW || 'playwright');
const {pathToFileURL} = require('url');
const path = require('path');
const assert = require('assert').strict;

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME, headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1380,height:950}});
    page.setDefaultTimeout(4500);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
    await page.evaluate(() => {
      document.body.classList.remove('booting');
      H('bootlayer')?.remove();
      STATE.tweaks = [];
      STATE.cats = [];
      STATE.admin = true;
      window.calls = [];
      window.offers = [{key:'once',title:'Example Audio <img src=x> 4.2',provider:'Example',
        name:'Audio processor',installed:'3.0',date:'2026-01-28'}];
      const devices = [
        {group:'Graphics',name:'Example Graphics',provider:'NVIDIA',version:'32.0.15.6094',displayVersion:'560.94'},
        {group:'Audio',name:'Audio processor',provider:'Example',version:'3.0'},
        {group:'Network',name:'Wireless adapter',provider:'Example Network',version:'27.2.0'},
        {group:'Storage',name:'Storage controller',provider:'Generic',version:'1.0.0',problem:24},
        {group:'Accessories',name:'Keyboard',provider:'Example Devices',version:'11.0'},
        ...Array.from({length:34},(_,i) => ({group:'System',name:'System device '+(i+1),provider:'Windows',version:'10.0'}))
      ].map((r,i)=>({count:i===2?2:1,date:'2026-01-18',inf:'example.inf',kind:'Sample',...r}));
      window.api = async (name,...args) => {
        calls.push([name,...args]);
        if (name==='device_inventory') return window.unavailable ? null : {devices};
        if (name==='check_drivers') return {gpus:[
          {name:'Example Graphics',vendor:'NVIDIA',installed:'560.94',latest:'561.00',status:'update',
            url:'https://example.invalid/driver.exe',page:'https://example.invalid/nvidia'},
          {name:'Second adapter',vendor:'Intel',installed:'1.0',status:'unknown',page:'https://example.invalid/intel'}
        ]};
        if (name==='scan_device_drivers') return new Promise(resolve => window.finishScan = resolve);
        if (name==='cancel_driver_scan') {
          finishScan({cancelled:true,message:'Driver check cancelled.'});
          return true;
        }
        if (name==='install_device_driver') return new Promise(resolve => window.finishInstall = resolve);
        if (name==='download_driver') return {started:true};
        if (name==='active_jobs') return [];
        return null;
      };
      buildNav();
      show('Drivers');
    });
    const click = selector => page.locator(selector).click();
    const text = selector => page.locator(selector).innerText();
    const calls = method => page.evaluate(m => calls.filter(c=>c[0]===m),method);
    const scan = async result => {
      await click('#driverScan');
      await page.evaluate(r => finishScan(r || {ok:true,offers}), result);
      await page.waitForSelector('#driverScan:not(.drv-working)');
    };
    await page.waitForSelector('.drv-rows');
    assert.deepEqual(await calls('scan_device_drivers'), []);
    assert.equal(await text('#driverTotal'),'40 devices grouped by driver');
    assert.equal(await page.locator('.drv-rows summary').count(),12);
    await click('#driverTable>.btn');
    assert.equal(await page.locator('.drv-rows summary').count(),36);
    await click('#driverTable>.btn');
    assert.equal(await page.locator('.drv-rows summary').count(),39);
    await click('[data-group=Network]');
    assert.match(await text('#driverTable'),/Wireless adapter/);
    assert.equal(await text('#driverTotal'),'2 devices grouped by driver');
    await page.fill('#driverSearch','nvidia');
    await click('.drv-empty button');
    await page.fill('#driverSearch','560.94');
    await click('.drv-rows summary');
    assert.match(await text('.drv-extra'),/32.0.15.6094/);
    await page.fill('#driverSearch','');
    await click('[data-vendor="1"]');
    assert.deepEqual(await calls('open_url'),[['open_url','https://example.invalid/intel']]);
    await click('[data-dl="0"]');
    assert.deepEqual(await calls('download_driver'),[['download_driver','https://example.invalid/driver.exe','NVIDIA',0]]);
    await click('#drvList .btn:text-is("Cancel")');
    assert.deepEqual(await calls('cancel_download'),[['cancel_download','driver:0']]);
    await page.evaluate(()=>py_job({key:'driver:0',state:'done',result:{ok:true}}));
    await click('.drv-graphics summary');
    await click('#driverTools');
    await click('#drvBooster');
    assert.deepEqual(await calls('updates_launch'),[['updates_launch','driverbooster']]);
    await click('#driverScan');
    await page.evaluate(()=>{show('Settings');show('Drivers');});
    assert.match(await text('#driverScan'),/Cancel check/);
    await click('#driverScan');
    assert.equal(await text('#driverHeadline'),'Check cancelled');
    await scan({ok:false,message:'Check your connection.'});
    assert.equal(await text('#driverSummary'),'Check your connection.');
    await scan({ok:true,offers:[]});
    assert.equal(await text('#driverHeadline'),'No drivers offered');
    await scan({ok:true,offers:[{reason:'multiple',title:'USB'}, {reason:'graphics',title:'Display'}]});
    await click('[data-offer="0"]');
    assert.deepEqual(await calls('driver_utility'),[['driver_utility','windows']]);
    await click('[data-offer="1"]');
    assert(await page.locator('#drvList').isVisible());
    await scan();
    assert.equal(await page.locator('#driverOffers img').count(),0);
    await click('[data-offer]');
    assert.match(await text('#modal'),/28 Jan 2026/);
    await click('#drvCancel');
    assert.deepEqual(await calls('install_device_driver'),[]);
    await page.evaluate(()=>STATE.admin = false);
    await click('[data-offer]');
    await click('#drvConfirm');
    assert.equal((await calls('driver_utility')).length,2);
    assert.deepEqual(await calls('install_device_driver'),[]);
    await page.evaluate(()=>STATE.admin = true);
    await click('[data-offer]');
    await click('#drvConfirm');
    assert.deepEqual(await calls('install_device_driver'),[['install_device_driver','once']]);
    assert(await page.locator('#driverScan').isDisabled());
    await page.evaluate(()=>{
      show('Settings');
      py_job({key:'device-drivers',state:'running',line:'Installing the driver'});
      show('Drivers');
    });
    assert.equal(await text('#driverSummary'),'Installing the driver');
    await page.evaluate(()=>finishInstall({ok:true,reboot:true}));
    assert.equal(await text('#driverHeadline'),'Restart needed');
    assert.equal(await page.locator('[data-offer]').count(),0);
    await page.evaluate(()=>{window.unavailable=true;show('Drivers');});
    await page.waitForSelector('#drvRetry');
    await page.evaluate(()=>window.unavailable=false);
    await click('#drvRetry');
    await page.waitForSelector('.drv-rows');
    await page.emulateMedia({reducedMotion:'reduce'});
    for (const width of [940, 1060, 1440]) {
      await page.setViewportSize({width,height:680});
      await click('[data-group=Audio]');
      assert.equal(await page.locator('#driverTable').evaluate(t=>t.getAnimations().length),0);
      assert.deepEqual(await page.evaluate(()=>['scroll','deviceDrivers','driverTable'].filter(id=>{
        const el = H(id);
        return el.scrollWidth>el.clientWidth+1;
      })),[]);
      await click('[data-group=All]');
    }
    assert.deepEqual(errors,[]);
    console.log('Drivers UI passed. Simulated device search, scan, cancel, review, install, vendor and fallback actions, layout and navigation.');
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1;});
