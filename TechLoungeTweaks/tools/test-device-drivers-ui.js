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
        {group:'Audio',name:'Audio processor',provider:'Example',version:'3.0',inf:'oem42.inf',removeKey:'remove-once',rollbackKey:'restore-once'},
        {group:'Network',name:'Wireless adapter',provider:'Example Network',version:'27.2.0'},
        {group:'Storage',name:'Storage controller',provider:'Generic',version:'1.0.0',problem:24},
        {group:'Accessories',name:'Keyboard',provider:'Example Devices',version:'11.0',date:'unknown'},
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
        if (name==='refresh_driver_sources') return new Promise(resolve => window.finishOnline = resolve);
        if (name==='finish_driver_refresh') return window.fresh;
        if (name==='cancel_driver_scan') {
          finishScan({cancelled:true,message:'Driver check cancelled.'});
          return true;
        }
        if (name==='install_device_driver') return new Promise(resolve => window.finishInstall = resolve);
        if (name==='backup_device_driver') return {ok:true,backup:'Saved backup'};
        if (name==='export_driver_list') return {ok:true,path:'List.csv'};
        if (name==='uninstall_device_driver') return {ok:true,message:'Driver uninstalled.',backup:'Test backup'};
        if (name==='rollback_device_driver') return {ok:true,message:'Restored driver 2.9.',backup:'Test backup'};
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
      assert.deepEqual((await calls('scan_device_drivers')).at(-1),['scan_device_drivers',false]);
      await page.evaluate(r => finishScan(r || {ok:true,offers}), result);
      await page.waitForSelector('#driverScan:not(.drv-working)');
    };
    const filter = value => page.selectOption('#driverCategory',value);
    const choose = label => page.getByRole('menuitem',{name:label,exact:true}).click();
    await page.waitForSelector('.drv-rows');
    assert.deepEqual(await calls('scan_device_drivers'), [['scan_device_drivers',true]]);
    assert.equal(await text('#driverHeadline'),'Checking for drivers');
    await page.evaluate(()=>py_job({key:'device-drivers',state:'running',line:'Finishing the Windows Update check',
      driverPreview:[{name:'Adapter preview',installed:'1.1',version:'1.2',provider:'Intel',catalogId:'new'}]}));
    assert.match(await text('#driverOffers'),/Adapter preview/);
    assert.equal(await page.locator('#driverOffers :is(input,button)').count(),0);
    assert(await page.isHidden('#drvBatch'));
    assert.equal(await text('#driverTotal'),'40 devices');
    assert.equal(await page.locator('.drv-rows summary').count(),12);
    assert.match(await page.locator('.drv-rows summary').first().textContent(),/18 Jan 2026/);
    assert.match(await page.locator('.drv-rows summary').filter({hasText:'Keyboard'}).textContent(),/Unavailable/);
    await click('#driverTable>.btn');
    assert.equal(await page.locator('.drv-rows summary').count(),36);
    await click('#driverTable>.btn');
    assert.equal(await page.locator('.drv-rows summary').count(),39);
    await filter('Network');
    assert.match(await text('#driverTable'),/Wireless adapter/);
    assert.equal(await text('#driverTotal'),'2 devices');
    await page.fill('#driverSearch','nvidia');
    await click('.drv-empty button');
    await page.fill('#driverSearch','560.94');
    await click('.drv-rows summary');
    assert.match(await text('.drv-extra'),/32.0.15.6094/);
    await page.fill('#driverSearch','');
    await click('#showGraphics');
    await click('[data-vendor="1"]');
    assert.deepEqual(await calls('open_url'),[['open_url','https://example.invalid/intel']]);
    await click('[data-dl="0"]');
    assert.deepEqual(await calls('download_driver'),[['download_driver','https://example.invalid/driver.exe','NVIDIA',0]]);
    await click('#drvList .btn:text-is("Cancel")');
    assert.deepEqual(await calls('cancel_download'),[['cancel_download','driver:0']]);
    await page.evaluate(()=>py_job({key:'driver:0',state:'done',result:{ok:true}}));
    await click('#showGraphics');
    await click('#driverTools');
    await click('#drvBooster');
    assert.deepEqual(await calls('updates_launch'),[['updates_launch','driverbooster']]);
    await page.evaluate(()=>{show('Settings');show('Drivers');});
    assert.equal((await calls('scan_device_drivers')).length,1);
    assert.equal((await calls('device_inventory')).length,1);
    assert.equal((await calls('check_drivers')).length,1);
    assert.match(await text('#driverScan'),/Cancel check/);
    await click('#driverScan');
    assert.equal(await text('#driverHeadline'),'Check cancelled');
    await page.evaluate(()=>{show('Settings');show('Drivers');});
    assert.equal((await calls('scan_device_drivers')).length,1);
    await scan({ok:false,message:'Check your connection.'});
    assert.equal(await text('#driverSummary'),'Check your connection.');
    await scan({ok:true,offers:[]});
    assert.equal(await text('#driverHeadline'),'No driver updates found');
    await page.evaluate(()=>{
      show('Settings');
      const now=performance.now.bind(performance);
      performance.now=()=>now()+31000;
      try { show('Drivers'); } finally { delete performance.now; }
    });
    assert.deepEqual((await calls('scan_device_drivers')).at(-1),['scan_device_drivers',true]);
    await page.evaluate(()=>finishScan({ok:true,offers:[],recentWindows:true}));
    await page.waitForSelector('#driverScan:not(.drv-working)');
    assert.match(await text('#driverSummary'),/recent Windows Update/);
    await scan({ok:true,offers:[],catalogPartial:true});
    assert.equal(await text('#driverHeadline'),'Check incomplete');
    assert.match(await text('#driverSummary'),/incomplete/);
    const catalogId = '27228977-8b86-426f-9d2a-697e9da8e369';
    await scan({ok:true,offers:[],catalog:[{catalogId,name:'Bluetooth',provider:'Intel',version:'24.80.0.2',
      installed:'24.40.11.1',date:'2026-09-01'}]});
    assert.equal(await text('#driverHeadline'),'1 suggestion to review');
    assert.match(await text('#driverOffers'),/Review only/);
    await click('[data-offer]');
    assert.match(await text('.drv-dialog'),/24\.80\.0\.2/);
    assert.equal(await text('#drvConfirm'),'View on Microsoft');
    await click('#drvConfirm');
    assert.deepEqual((await calls('open_url')).at(-1),['open_url','https://www.catalog.update.microsoft.com/ScopedViewInline.aspx?updateid='+catalogId]);
    assert.deepEqual(await calls('install_device_driver'),[]);
    const models=['graphics','ethernet','gpio','mei'].map(reference=>({reference,provider:'Intel',
      name:'Model '+reference,version:'2.0.0.0',installed:'1.0.0.0',date:'2026-08-02'}));
    await scan({ok:true,offers:[],catalog:[{catalogId,name:'Bluetooth'},{catalogId,name:'Wi-Fi'}],references:models});
    assert.equal(await text('#driverHeadline'),'6 suggestions to review');
    assert(await page.locator('#drvBatch').isHidden());
    assert.equal(await text('.drv-section h3'),'Review only · 6');
    assert.match(await text('#driverSummary'),/2 from the catalog · 4 model comparisons/);
    assert.equal(await page.locator('#driverOffers article').count(),6);
    await click('[data-offer="2"]');
    assert.match(await text('.drv-dialog'),/Reference version/);
    assert.equal(await text('#drvConfirm'),'View Intel support');
    await click('#drvConfirm');
    assert.match((await calls('open_url')).at(-1)[1],/^https:\/\/www\.intel\.com\//);
    assert.deepEqual(await calls('install_device_driver'),[]);
    await scan({ok:true,offers:[{reason:'multiple',title:'USB'}, {reason:'graphics',title:'Display'}]});
    await click('[data-offer="0"]');
    assert.deepEqual(await calls('driver_utility'),[['driver_utility','windows']]);
    await click('[data-offer="1"]');
    assert(await page.locator('#drvList').isVisible());
    await scan();
    assert.equal(await page.locator('#driverOffers img').count(),0);
    await click('[data-options]');
    await click('[data-options]');
    assert(await page.locator('#drvMenu').isHidden());
    await page.focus('[data-options]');
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('ArrowDown');
    assert.equal(await page.evaluate(()=>document.activeElement.innerText),'Roll back in Windows');
    await page.keyboard.press('Escape');
    assert(await page.locator('[data-options]').evaluate(el=>el===document.activeElement && el.getAttribute('aria-expanded')==='false'));
    await click('[data-options]');
    await choose('Roll back in Windows');
    assert.match(await text('.drv-dialog'),/back up version 3.0/);
    assert.equal(await text('#drvManager'),'Open Device Manager');
    await click('#drvCancel');
    await click('[data-options]');
    await choose('Details');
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
    assert.equal(await page.locator('#modal.show:not(.closing)').count(),0);
    assert.deepEqual(await calls('install_device_driver'),[['install_device_driver',['once']]]);
    assert(await page.locator('#driverScan').isDisabled());
    await page.evaluate(()=>{
      show('Settings');
      py_job({key:'device-drivers',state:'running',line:'Installing the driver'});
      show('Drivers');
    });
    assert.equal(await text('#driverSummary'),'Installing the driver');
    assert.equal(await text('#drvCount'),'0 of 1 installed');
    assert.equal(await page.locator('[data-pick],[data-offer]').count(),0);
    await page.evaluate(()=>finishInstall({ok:true,reboot:true,driverProgress:[{download:'downloaded',install:'installed'}]}));
    assert.equal(await text('#drvCount'),'1 of 1 installed');
    assert.equal(await text('#driverHeadline'),'Restart needed');
    assert.equal(await page.locator('[data-offer]').count(),0);
    await click('#driverScan');
    assert.equal(await text('#drvCount'),'1 of 1 installed');
    await click('#driverScan');
    assert.equal(await text('#drvCount'),'1 of 1 installed');
    await page.evaluate(()=>{window.unavailable=true;});
    await click('#reloadDevices');
    await page.waitForSelector('#drvRetry');
    await page.evaluate(()=>window.unavailable=false);
    await click('#drvRetry');
    await page.waitForSelector('.drv-rows');
    const sample={ok:true,offers:['Audio processor','USB microphone','Wireless adapter'].map((name,i)=>
      ({name,provider:'Example',key:'temporary'+i,release:'update'+i+'/1',title:name+' (4.1)',installed:'3.0'})),
      references:models.slice(0,1)};
    await scan({ok:true,offers:sample.offers.map((o,i)=>({...o,deviceGroup:i===2?1:0}))});
    assert(await page.locator('#drvBatch').isDisabled());
    assert.match(await text('#drvSelected'),/one version per device/);
    await click('[data-pick="0"]');
    assert(!await page.locator('#drvBatch').isDisabled());
    await click('[data-pick="0"]');
    await scan({...sample,offers:sample.offers.slice(0,2),refresh:'pending'});
    assert.match(await text('#driverSummary'),/Checking online/);
    assert(!await page.isDisabled('#drvBatch'));
    await click('[data-pick="1"]');
    await page.evaluate(result=>{window.fresh=result;finishOnline(true);},sample);
    await page.waitForFunction(()=>H('driverHeadline').textContent==='3 updates available');
    assert.equal(await text('#drvSelected'),'1 of 3 selected');
    assert(!await page.isChecked('[data-pick="1"]'));
    assert(!await page.isChecked('[data-pick="2"]'));
    await click('[data-pick="2"]');
    await click('[data-pick="1"]');
    await scan({...sample,refresh:'outdated'});
    await scan(sample);
    await page.evaluate(()=>finishOnline(true));
    assert.deepEqual(await calls('finish_driver_refresh'),[['finish_driver_refresh','pending']]);
    assert.equal(await text('#driverHeadline'),'3 updates available');
    assert.equal(await text('.drv-section h3'),'Review only · 1');
    assert.equal(await text('#drvSelected'),'3 of 3 selected');
    await click('[data-pick="1"]');
    const original=await page.locator('#driverOffers article').first().elementHandle();
    await click('#driverScan');
    assert(await original.evaluate(el=>el.isConnected));
    assert.equal(await text('#drvSelected'),'2 of 3 selected');
    assert(await page.locator('#drvBatch').isDisabled());
    assert(await page.locator('[data-offer="1"]').isDisabled());
    await page.evaluate(()=>py_job({key:'device-drivers',state:'running',line:'Finishing',
      driverPreview:[{name:'Early result',provider:'Intel',version:'2.0'}]}));
    assert(await original.evaluate(el=>el.isConnected));
    assert.doesNotMatch(await text('#driverOffers'),/Early result/);
    await click('#driverScan');
    assert.equal(await page.locator('#driverOffers article').count(),4);
    assert(await page.locator('[data-offer="0"]').isDisabled());
    await scan({ok:false,message:'Offline.'});
    assert.equal(await page.locator('#driverOffers article').count(),4);
    assert(await page.isDisabled('#drvBatch'));
    await scan({...sample,offers:sample.offers.map((o,i)=>({...o,key:'fresh'+i}))});
    assert.equal(await text('#drvSelected'),'2 of 3 selected');
    assert(!await page.locator('[data-pick="1"]').isChecked());
    assert(!await page.isDisabled('#drvBatch'));
    await click('[data-pick="1"]');
    assert.equal(await text('#driverTotal'),'39 devices');
    assert.equal(await page.locator('[data-pick="3"]').count(),0);
    await click('[data-options="3"]');
    await choose('Ignore this version');
    await click('[data-pick="1"]');
    await click('[data-pick="2"]');
    assert(await page.locator('#drvAll').evaluate(el=>el.indeterminate));
    await click('#drvBatchMore');
    await choose('Ignore selected');
    assert.equal(await page.locator('[data-pick]').count(),2);
    assert(!await page.evaluate(()=>localStorage.getItem('tl-ignored-drivers-v1').includes('temporary')));
    await scan({...sample,offers:sample.offers.map((o,i)=>({...o,key:'new'+i}))});
    assert.equal(await page.locator('[data-pick]').count(),2);
    await click('#showIgnored');
    await click('[data-restore="0"]');
    assert.equal(await page.locator('[data-restore]').count(),1);
    await click('#restoreAll');
    await click('#showIgnored');
    assert.equal(await text('#drvSelected'),'1 of 3 selected');
    await click('#drvAll');
    assert.equal(await text('#drvSelected'),'3 of 3 selected');
    await click('#drvAll');
    assert(await page.isDisabled('#drvBatch'));
    assert.equal((await calls('install_device_driver')).length,1);
    await click('#drvAll');
    await click('[data-pick="1"]');
    assert.equal(await text('#drvBatch'),'Update selected');
    await click('#drvBatch');
    assert.deepEqual((await calls('install_device_driver')).at(-1),['install_device_driver',['new0','new2']]);
    await page.evaluate(()=>finishInstall({ok:true,message:'2 of 2 installed.'}));
    await filter('Audio');
    await click('.drv-rows summary');
    await click('[data-remove]');
    assert.match(await text('.drv-dialog'),/back up/);
    await click('#drvCancel');
    assert.deepEqual(await calls('uninstall_device_driver'),[]);
    await click('[data-remove]');
    await click('#drvConfirm');
    assert.deepEqual(await calls('uninstall_device_driver'),[['uninstall_device_driver','remove-once']]);
    assert.equal(await text('#driverHeadline'),'Driver uninstalled');
    await scan(sample);
    await page.evaluate(()=>{H('drvBatch').click();H('drvBatch').click();});
    assert.equal((await calls('install_device_driver')).length,3);
    assert.equal(await page.locator('#drvQueue article').count(),3);
    assert(await page.isHidden('#drvBatch'));
    assert.deepEqual((await calls('install_device_driver')).at(-1),
      ['install_device_driver',['temporary0','temporary1','temporary2']]);
    const stages = () => page.locator('#drvQueue article').evaluateAll(rows=>rows.map(r=>
      [...r.querySelectorAll('.drv-stage')].map(cell=>cell.innerText.trim())));
    const update = (step,rows) => page.evaluate(([step,rows])=>py_job({
      key:'device-drivers',state:'running',line:'Updating drivers',driverStep:step,driverProgress:rows
    }),[step,rows]);
    const waiting={download:'waiting',install:'waiting'};
    const ready={download:'downloaded',install:'waiting'};
    const done={download:'downloaded',install:'installed'};
    assert.deepEqual(await stages(),Array(3).fill(['Waiting','Waiting']));
    await update(1,[{...ready,reused:true},waiting,{download:'downloading',percent:37,install:'waiting'}]);
    assert.deepEqual(await stages(),[['Already downloaded','Waiting'],['Waiting','Waiting'],['Downloading 37%','Waiting']]);
    const meter = page.getByRole('progressbar');
    assert.equal(await meter.getAttribute('aria-valuenow'),'37');
    const bar = await meter.elementHandle();
    await update(2,[ready,waiting,{download:'downloading',percent:68,install:'waiting'}]);
    await update(1,[ready,waiting,{download:'downloading',percent:37,install:'waiting'}]);
    assert.equal(await bar.evaluate(el=>el.isConnected && el.getAttribute('aria-valuenow')),'68');
    await page.evaluate(()=>show('Settings'));
    await update(3,[ready,{...ready,install:'installing'},done]);
    await page.evaluate(()=>show('Drivers'));
    assert.deepEqual(await stages(),[['Downloaded','Waiting'],['Downloaded','Installing'],['Downloaded','Installed']]);
    assert.equal(await text('#drvCount'),'1 of 3 installed');
    assert.equal(await meter.getAttribute('aria-valuenow'),null);
    await page.emulateMedia({reducedMotion:'reduce'});
    assert.equal(await meter.evaluate(el=>el.getAnimations({subtree:true}).length),0);
    const failed = [done,{...ready,install:'failed',detail:'Close the open app and retry.'},done];
    await page.evaluate(rows=>finishInstall({ok:false,reboot:true,message:'2 of 3 installed.',
      retryKeys:[null,'new-retry',null],driverProgress:rows}),failed);
    assert.deepEqual(await stages(),[['Downloaded','Installed'],['Downloaded','Failed'],['Downloaded','Installed']]);
    assert.equal(await text('#drvQueue .drv-reason'),'Close the open app and retry.');
    assert.equal(await meter.count(),0);
    assert.equal(await text('#driverHeadline'),'Restart needed');
    await update(4,[ready,ready,done]);
    assert.equal(await text('#drvCount'),'2 of 3 installed');
    await click('#driverScan');
    assert(await page.locator('#drvRetryFailed').isHidden());
    await click('#driverScan');
    assert.equal(await text('#drvCount'),'2 of 3 installed');
    const scans=(await calls('scan_device_drivers')).length;
    await click('#drvRetryFailed');
    assert.deepEqual((await calls('install_device_driver')).at(-1),['install_device_driver',['new-retry']]);
    assert.equal(await text('#drvCount'),'2 of 3 installed');
    assert.equal(await page.locator('.drv-reason').count(),0);
    await update(1,[{...ready,reused:true,install:'installing'}]);
    assert.deepEqual(await stages(),[['Downloaded','Installed'],['Already downloaded','Installing'],['Downloaded','Installed']]);
    await page.evaluate(row=>finishInstall({ok:true,driverProgress:[row]}),done);
    assert.equal((await calls('scan_device_drivers')).length,scans);
    assert.equal(await text('#drvCount'),'3 of 3 installed');
    assert.equal(await text('#driverHeadline'),'Restart needed');
    assert(await page.locator('#drvRetryFailed').isHidden());
    assert.equal(await meter.count(),0);
    for (const width of [940, 1060, 1440]) {
      await page.setViewportSize({width,height:680});
      await filter('Audio');
      assert.equal(await page.locator('#driverTable').evaluate(t=>t.getAnimations().length),0);
      assert.deepEqual(await page.evaluate(()=>['scroll','deviceDrivers','driverTable'].filter(id=>{
        const el = H(id);
        return el.scrollWidth>el.clientWidth+1;
      })),[]);
      await filter('All');
    }
    await scan({ok:true,offers:[
      {...sample.offers[0],installedInf:'oem42.inf'},
      {...sample.offers[2],installed:'27.2.0',installedInf:'example.inf'}]});
    assert.equal(await text('#driverTotal'),'38 devices');
    assert.equal(await page.locator('.drv-rows summary:has-text("Wireless adapter")').count(),1);
    await click('[data-options="0"]');
    await choose('Back up driver');
    assert.deepEqual(await calls('backup_device_driver'),[['backup_device_driver','temporary0']]);
    assert.match(await text('#driverBackup'),/Saved backup/);
    await click('[data-options="0"]');
    await choose('Export driver list');
    assert.deepEqual(await calls('export_driver_list'),[['export_driver_list']]);
    assert.match(await text('#driverBackup'),/List.csv/);
    await click('[data-options="0"]');
    await choose('Uninstall driver');
    await click('#drvCancel');
    assert.equal((await calls('uninstall_device_driver')).length,1);
    await page.fill('#driverSearch','wireless');
    assert.equal(await text('#drvBatch'),'Update selected');
    await click('#drvBatch');
    assert.deepEqual((await calls('install_device_driver')).at(-1),['install_device_driver',['temporary2']]);
    await page.evaluate(()=>finishInstall({ok:true}));
    const intelBatch={ok:true,offers:[],catalog:[{key:'m',catalogId:'c',name:'Wireless',package:'catalog',version:'1.2'}],
      references:[{key:'i',reference:'ethernet',name:'Ethernet',package:'intel',version:'1.1'},
        {key:'g',reference:'graphics',name:'Intel graphics',package:'intel',version:'32.0.101.7095'},
        {reference:'gpio',name:'Suggestion',version:'2.2'}]};
    await scan(intelBatch);
    assert.equal(await page.isChecked('#drvAll'),true);
    assert(await page.locator('#drvQueue').isHidden());
    assert.equal(await text('#drvBatch'),'Update all');
    const before = (await calls('install_device_driver')).length;
    await click('#drvEthernetTerms');
    await click('#drvGraphicsTerms');
    const urls = (await calls('open_url')).slice(-2).map(c=>c[1]);
    assert.match(urls[0], /intel\.com\/content\/www\/us\/en\/download\/727998\//);
    assert.match(urls[1], /intel\.com\/content\/www\/us\/en\/download\/864990\//);
    assert.equal((await calls('install_device_driver')).length,before);
    await click('#drvBatch');
    assert.equal(await page.locator('#modal.show:not(.closing)').count(),0);
    assert.deepEqual((await calls('install_device_driver')).slice(before),[['install_device_driver',['m','i','g']]]);
    await update(1,[ready,ready,{download:'retrying',install:'waiting'}]);
    assert.deepEqual((await stages())[2],['Retrying','Waiting']);
    assert.equal(await meter.getAttribute('aria-valuenow'),null);
    await update(2,[done,done,{...ready,install:'confirming'}]);
    assert.equal(await text('#drvCount'),'2 of 3 installed');
    assert.equal(await meter.count(),1);
    await page.evaluate(rows=>finishInstall({ok:false,message:'2 of 3 installed.',
      driverProgress:rows}),[done,done,{...ready,install:'unconfirmed',
      detail:'Windows could not read this device after setup. Check its status in Device Manager.'}]);
    assert.deepEqual(await stages(),[['Downloaded','Installed'],['Downloaded','Installed'],['Downloaded','Not confirmed']]);
    assert.match(await text('#drvQueue .drv-reason'),/Device Manager/);
    assert(await page.locator('#drvRetryFailed').isHidden());
    assert.equal(await meter.count(),0);
    assert.equal((await calls('install_device_driver')).length,before+1);
    await scan(intelBatch);
    await click('#drvBatch');
    await page.evaluate(rows=>finishInstall({ok:false,retryKeys:['again',null,null],driverProgress:rows}),
      [{download:'failed',install:'failed'},done,{...ready,install:'unconfirmed'}]);
    await click('#drvRetryFailed');
    assert.deepEqual((await calls('install_device_driver')).at(-1),['install_device_driver',['again']]);
    await page.evaluate(row=>finishInstall({ok:true,driverProgress:[row]}),done);
    assert.equal(await text('#drvCount'),'2 of 3 installed');
    assert.equal(await text('#driverHeadline'),'Check the installation');
    assert(await page.locator('#drvRetryFailed').isHidden());
    intelBatch.catalog[0].resume=true;
    await scan({...intelBatch,recovery:{confirmed:1}});
    assert.equal(await text('#drvBatch'),'Resume updates');
    assert.equal(await page.locator('[data-pick]:checked').count(),1);
    assert.match(await text('#driverSummary'),/1 driver now installed · 1 ready to resume/);
    await click('#drvBatch');
    assert.deepEqual((await calls('install_device_driver')).at(-1),['install_device_driver',['m']]);
    await page.evaluate(row=>finishInstall({ok:true,driverProgress:[row]}),done);
    await filter('Audio');
    await click('.drv-rows summary');
    await click('[data-rollback]');
    await click('#drvCancel');
    assert.deepEqual(await calls('rollback_device_driver'),[]);
    await click('[data-rollback]');
    await click('#drvRestore');
    assert.deepEqual(await calls('rollback_device_driver'),[['rollback_device_driver','restore-once']]);
    assert.equal(await text('#driverHeadline'),'Driver restored');
    assert.deepEqual(errors,[]);
    console.log('Drivers UI passed. Simulated scans, ignore and restore, single and batch installs, uninstall, vendor actions, layout and navigation.');
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1;});
