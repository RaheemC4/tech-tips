const {chromium}=require(process.env.PW || 'playwright');
const {pathToFileURL}=require('url');
const path=require('path');
const assert=require('assert');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try {
  const page=await browser.newPage({viewport:{width:1320,height:832}});
  const errors=[];page.on('pageerror',e=>(errors.push(e.message),console.error(e.message)));
  await page.addInitScript(()=>{
   window.cleanCalls=0;
   window.pywebview={api:{init:async()=>{if(document.readyState!=='complete')await new Promise(resolve=>window.addEventListener('load',resolve,{once:true}));return {tweaks:[],categories:['Performance','Graphics','GPU','Networking','Power','Advanced','System','Privacy','Explorer & UI'],admin:true,specs:{CPU:'Intel Core i9-14900K',Graphics:'NVIDIA GeForce RTX 5090',Memory:'32 GB @ 4000 MT/s',Motherboard:'Micro-Star International Co., Ltd. MPG Z690 EDGE WIFI DDR4 (MS-7D31)',Windows:'Microsoft Windows 11 Pro (build 26300)',Storage:'CT2000MX500SSD1'},scanning:true};},
    clean_scan:async()=>({disk:{used:100,total:200,usedH:'100 GB',totalH:'200 GB',freeH:'100 GB'},items:Array.from({length:9},(_,i)=>({id:'test'+i,name:'Cleanup category '+i,desc:'Files used by Windows and apps. Locked files are skipped.',files:45,bytes:100,human:'100 B',default:true}))}),
    memory_management:async enabled=>({available:true,automatic:window.guardOverride||
      ((window.automaticMemory=enabled??window.automaticMemory??true)?'on':'off'),standby:true,
      last:{usedBeforeBytes:5000000000,usedAfterBytes:5200000000,beforeBytes:3000000000,afterBytes:2800000000,appsSkipped:2}}),
    clear_standby:async confirmed=>{window.standbyRequest=confirmed;return {ok:true};},
    scan_caches:async()=>{window.cacheScans=(window.cacheScans||0)+1;return {items:[
     {id:'edge',group:'Browsers',name:'Edge',bytes:120,files:6,blocked:'Close Edge, then rescan.'},
     {id:'discord',group:'Apps',name:'Discord',bytes:40,files:2},
     {id:'directx',group:'Graphics',name:'DirectX shader cache',bytes:260,files:10}
    ]}},
    folder_compression:async(action,value,option)=>{
      (window.folderCalls??=[]).push([action,value,option]);
      const item={id:'abc',path:'D:\\Games\\Winter & <night>',files:2,saved:'40 MB'};
      if(action==='status')return {ok:true,system:window.testState||'On',ticket:'token',drive:'C:',history:[]};
      if(action==='savings')return new Promise(resolve=>window.finishMeasurement=resolve);
      if(action==='compact')return new Promise(resolve=>window.finishWindows=()=>resolve(
        {ok:true,system:window.testState=option?'On':'Off',ticket:'next',drive:'C:'}));
      const examples=[{name:'World\\Alpine & <img>.bin',size:'120 MB'},{name:'Settings\\video.ini',size:'5 MB'}];
      if(action==='browse')return {ok:true,...item,examples,size:'125 MB',token:'review1',skipped:2,media:1,compressed:0,history:[]};
      if(action==='files'){
        const items=examples.filter(f=>f.name.toLowerCase().includes(option.search.toLowerCase()));
        return {ok:true,items,total:items.length};
      }
      if(action==='review')return {ok:true,...item,files:0,compressed:2,owned:true,token:'review2',skipped:0,history:[item]};
      if(action==='apply')return new Promise(resolve=>window.finishFolder=()=>resolve({ok:true,...item,
        undo:option==='uncompress',status:option==='uncompress'?'complete':'stopped',history:option==='uncompress'?[]:[item]}));
      if(action==='stop')return {ok:true};
    },
    clean_caches:ids=>{window.cleanedCaches=ids;return {ok:true,freed:'300 B',skipped:0};},
    clean_run:ids=>{cleanCalls++;window.sentIds=ids;return new Promise(resolve=>window.finishClean=resolve);},
    defender_status:async()=>({present:true,active:true,items:[]}),
    nvprofile_status:async()=>({nvidia:true,tool:true,profile:true,applied:true}),nvprofile_ready:async()=>true,
    nvprofile_settings:async()=>Array.from({length:39},(_,i)=>({name:'NVIDIA setting '+i,current:'Driver default',target:'Highest available'}))}};
  });
  await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
  await page.waitForFunction(()=>document.body.classList.contains('launch-ready'));
  await page.evaluate(()=>show('Disk Cleanup'));
  await page.waitForSelector('[data-cl]');
  assert(await page.locator('.clean-list').evaluate(e=>e.getBoundingClientRect().height<560));
  const first=page.locator('[data-cl="test0"]');
  await page.evaluate(()=>{
    window.initialList=H('cleanList');
    const input=initialList.querySelector('input');
    input.click(); input.click();
    show('Disk Cleanup');
  });
  assert(await page.evaluate(()=>initialList===H('cleanList')),'Reselecting the page must not replay the entrance');
  assert(await first.isChecked());
  await page.locator('.clean-copy').first().click();
  assert(!await first.isChecked());
  assert.strictEqual(await page.locator('#cleanRun').innerText(),'Clean up 800 B');
  await first.press('Space');
  assert(await first.isChecked());
  await first.press('Space');
  await page.evaluate(()=>{show('Home');show('Disk Cleanup');});
  await page.click('#cleanRescan');
  assert(!await first.isChecked(),'Keep exclusions by category across navigation and rescans');
  await page.locator('#cleanRun').click();
  assert.deepStrictEqual(await page.evaluate(()=>sentIds),Array.from({length:8},(_,i)=>'test'+(i+1)));
  assert(await page.locator('#cleanRun').isDisabled());
  assert.strictEqual(await page.locator('#cleanRun').getAttribute('aria-busy'),'true');
  assert((await page.locator('#cleanStatus').innerText()).includes('Cleaning selected'));
  await page.evaluate(()=>{runClean();});assert.strictEqual(await page.evaluate(()=>cleanCalls),1);
  await page.evaluate(()=>{document.getElementById('scroll').scrollTop=300;py_cleanlog({name:'Your temp files',freed:'100 B',skipped:2});});
  const position=await page.locator('#cleanStatus').boundingBox();assert(position.y>0&&position.y<250,'Progress stays at top while scrolling');
  await page.evaluate(()=>show('Home'));
  await page.evaluate(()=>show('Disk Cleanup'));
  assert(await page.locator('#cleanRun').isDisabled());
  assert((await page.locator('#cleanStatus').innerText()).includes('Your temp files'));
  await page.evaluate(()=>{show('Home');finishClean({ok:true,freed:'100 B',skipped:2});});
  await page.waitForTimeout(1300);assert.strictEqual(await page.locator('#ptitle').innerText(),'Overview');
  assert.match(await page.locator('#bulkStatus').innerText(),/Disk cleanup.*100 B.*2 skipped/);
  await page.evaluate(()=>{regularClean.stamp=Date.now()-61000;return scanCleanup();});
  await page.evaluate(()=>show('Disk Cleanup'));await page.waitForSelector('[data-cl]');
  assert.strictEqual(await page.locator('#cleanTotal').innerText(),'Freed 100 B');
  assert((await page.locator('#cleanStatus').innerText()).includes('2 files'));
  assert(!await first.isChecked());
  await page.click('#cleanRun');
  await page.evaluate(()=>{show('More tools');py_cleanprogress({name:'Delivery Optimization',fraction:0.5});});
  assert.equal(await page.locator('[data-nav="Disk Cleanup"] span').innerText(),'Cleaning…');
  await page.evaluate(()=>show('Disk Cleanup'));
  assert.match(await page.locator('#cleanStatus').innerText(),/Delivery Optimization/);
  await page.evaluate(()=>finishClean({ok:true,freed:'0 B',skipped:10,kept:['test1'],notice:'Windows kept 4.1 GB of Delivery Optimization data.'}));
  await page.waitForFunction(()=>!regularClean.pending && !regularClean.running);
  assert.equal(await page.locator('#cleanTotal').innerText(),'No space freed');
  assert.match(await page.locator('#cleanStatus').innerText(),/Windows kept 4.1 GB/);
  assert(!await page.locator('[data-cl="test1"]').isChecked());
  assert.equal(await page.locator('#cleanRun').innerText(),'Clean up 700 B');
  await page.locator('[data-cl="test1"]').check();
  await page.locator('#cleanRun').click();await page.evaluate(()=>finishClean({ok:false,message:'Test error'}));
  await page.waitForFunction(()=>document.getElementById('cleanStatus')?.textContent==='Test error');
  assert(!(await page.locator('#cleanRun').isDisabled()));
  await page.evaluate(async()=>{
    window.pywebview.api.clean_scan=async()=>({disk:{used:100,total:200},items:[
      {id:'recycle',name:'Recycle Bin',files:1,bytes:400,default:false},
      {id:'test0',name:'Temporary files',files:2,bytes:100,default:true},
      {id:'empty',name:'Empty folder',files:0,bytes:0,default:true}
    ]});
    await scanCleanup(true);
  });
  const recycle=page.locator('[data-cl="recycle"]');
  assert.equal(await page.locator('[data-cl]').count(),2);
  assert(!await first.isChecked()&&!await recycle.isChecked(),'Keep choices by identity across reordered scans');
  assert(await page.locator('#cleanRun').isDisabled());
  assert.equal(await page.locator('.clean-size span').first().innerText(),'1 file');
  await page.emulateMedia({reducedMotion:'reduce'});
  await recycle.press('Space');
  await page.click('#cleanEmpty summary');
  assert(await page.locator('.clean-empty').isVisible());
  assert.equal(await page.evaluate(()=>H('cleanup').getAnimations({subtree:true}).length),0);
  const beforeBin = await page.evaluate(()=>cleanCalls);
  await page.click('#cleanRun');
  await page.waitForSelector('#confirmActionNo');
  assert(await page.evaluate(()=>document.activeElement.id==='confirmActionNo'));
  await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(()=>cleanCalls),beforeBin);
  assert(await recycle.isChecked());
  await page.click('#cleanRun');
  await page.click('#confirmActionYes');
  assert.deepStrictEqual(await page.evaluate(()=>sentIds),['recycle']);
  await page.evaluate(()=>finishClean({ok:true,freed:'0 B',skipped:1}));
  await page.waitForFunction(()=>H('cleanStatus').textContent.startsWith('Skipped 1 file '));
  assert(!await recycle.isChecked(),'Never reuse destructive opt-ins after cleanup');
  await first.check();
  await page.click('#cleanRun');
  await page.evaluate(()=>finishClean({ok:true,freed:'100 B',skipped:0}));
  await page.waitForFunction(()=>H('cleanStatus').textContent.startsWith('All selected'));
  assert.equal(await page.evaluate(()=>window.cacheScans),undefined);
  assert.equal(await page.locator('#tempShortcut,#memoryShortcut').count(),0);
  await page.click('#memoryOptions');
  const auto=page.locator('#idleMemory');
  assert(await auto.isChecked());
  assert.match(await page.innerText('#memoryLast'),/In use 5 GB → 5.2 GB.*Available 3 GB → 2.8 GB.*−200 MB.*skipped 2/);
  await auto.uncheck();
  assert(await page.evaluate(()=>!automaticMemory));
  await auto.check();
  assert(await page.evaluate(()=>automaticMemory));
  await page.click('#clearStandby');
  await page.click('#confirmActionNo');
  assert.equal(await page.evaluate(()=>window.standbyRequest),undefined);
  await page.click('#clearStandby');
  await page.click('#confirmActionYes');
  assert(await page.evaluate(()=>standbyRequest===true));
  await page.click('#memoryOptions');
  await page.evaluate(()=>window.guardOverride='external');
  await page.click('#memoryOptions');
  await page.waitForSelector('#idleMemory:disabled');
  assert.match(await page.innerText('#idleHint'),/separate DWM task/);
  await page.evaluate(()=>window.guardOverride=null);
  await page.click('#memoryOptions');
  await page.click('#cleanAdvanced');
  await page.waitForSelector('[data-cl=directx]');
  assert.equal(await page.locator('#cleanTotal').innerText(),'300 B available');
  assert(await page.locator('[data-cl=edge]').isDisabled());
  assert.equal(await page.locator('[data-cl]:checked').count(),0);
  assert(await page.locator('#cleanRun').isDisabled());
  await page.check('[data-cl=discord]');
  await page.check('[data-cl=directx]');
  assert.equal(await page.locator('#cleanRun').innerText(),'Clean up 300 B');
  await page.click('#cleanRun');
  assert(await page.locator('#confirmActionNo:focus').count());
  assert((await page.locator('#modal').innerText()).includes('stutter'));
  await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(()=>window.cleanedCaches),undefined);
  await page.click('#cleanRun');await page.click('#confirmActionYes');
  await page.waitForFunction(()=>window.cacheScans===2 && !H('cleanRescan').disabled);
  assert.deepStrictEqual(await page.evaluate(()=>cleanedCaches),['discord','directx']);
  assert.equal(await page.locator('[data-cl]:checked').count(),0);
  await page.click('#cleanStandard');
  assert(await first.isChecked());
  assert.equal(await page.locator('[data-cl=directx]').count(),0);
  assert.equal(await page.evaluate(()=>window.folderCalls),undefined);
  async function findTask(term){
    await page.keyboard.press('Control+k');await page.fill('#query',term);await page.press('#query','Enter');
  }
  await findTask('compact os');
  await page.waitForSelector('#compactDisable',{timeout:3000});
  assert.equal(await page.locator('#folderTitle').innerText(),'Windows is compressed');
  assert.equal(await page.locator('.folder-methods').count(),0);
  assert(await page.locator('#compactRefresh').isDisabled());
  assert(await page.locator('#folderBrowse').isEnabled());
  await page.evaluate(()=>{py_folderprogress({savings:'token',files:1123});show('Home');show('Disk Cleanup');});
  assert.match(await page.locator('#savingsProgress').innerText(),/1,?123 files checked/);
  await page.focus('#compactDisable');
  await page.evaluate(()=>finishMeasurement({ok:true,normal:8*1024**3,used:5*1024**3,files:5500,skipped:2}));
  await page.waitForSelector('.savings-comparison');
  assert.equal(await page.locator('#folderTitle').innerText(),'About 3.0 GB saved');
  assert.match(await page.locator('#windowsSavings').innerText(),/5.0 GB[\s\S]*8.0 GB[\s\S]*couldn’t be checked/);
  assert(await page.locator('#compactDisable:focus').count());
  await page.click('#cleanStandard');await page.click('#cleanCompression');
  assert.equal(await page.locator('#folderTitle').innerText(),'About 3.0 GB saved');
  await page.click('#compactDisable');await page.waitForSelector('#confirmActionNo:focus');
  await page.keyboard.press('Escape');
  assert.deepEqual(await page.evaluate(()=>folderCalls.map(c=>c[0])),['status','savings']);
  await page.click('#compactDisable');await page.click('#confirmActionYes');
  await page.waitForSelector('#folderProgress');
  assert(await page.locator('#folderBrowse').isDisabled());
  assert.equal(await page.locator('#folderStop').count(),0);
  await page.evaluate(()=>{show('Home');show('Disk Cleanup');});
  assert(await page.locator('#cleanAdvanced').isDisabled());
  await page.evaluate(()=>finishWindows());
  await page.click('#compactEnable');
  await page.waitForSelector('#folderProgress');
  await page.evaluate(()=>finishWindows());
  await page.waitForSelector('#compactDisable');
  assert.deepEqual(await page.evaluate(()=>folderCalls.slice(2).map(c=>c[0])),['compact','compact','savings']);
  assert.deepEqual(await page.evaluate(()=>folderCalls.slice(2,4)),[['compact','token',false],['compact','next',true]]);
  await page.evaluate(()=>finishMeasurement({ok:false}));
  await page.waitForSelector('#compactRefresh:enabled');
  assert.match(await page.locator('#windowsSavings').innerText(),/unavailable/);
  assert.doesNotMatch(await page.locator('#folderTitle').innerText(),/saved/);
  await page.evaluate(()=>{window.testState='Unknown';});
  await page.click('#compactRefresh');
  assert.equal(await page.locator('#compactEnable,#compactDisable').count(),0);
  await page.evaluate(()=>{window.folderCalls=[];window.testState='On';});
  await page.click('#compactRefresh');
  await page.waitForSelector('#compactDisable');
  await page.click('#folderBrowse');
  await page.waitForSelector('#folderCompress');
  await page.evaluate(()=>finishMeasurement({ok:true,normal:8*1024**3,used:4*1024**3,files:100,skipped:0}));
  assert.equal(await page.locator('#folderTitle').innerText(),'2 files to compress');
  assert.match(await page.locator('#folderNote').innerText(),/125 MB.*subfolders/);
  assert.match(await page.locator('.folder-exclusions').innerText(),/1 file skipped by your settings.*1 item skipped/);
  assert.equal(await page.locator('.folder-scope img').count(),0);
  await page.click('#folderFiles');
  await page.waitForSelector('#folderItems li');
  assert.equal(await page.locator('#folderItems bdi').first().innerText(),'World\\Alpine & <img>.bin');
  await page.fill('#folderFilter','settings');
  await page.waitForFunction(()=>H('folderItems').children.length===1);
  assert.equal(await page.locator('#folderItems bdi').innerText(),'Settings\\video.ini');
  await page.keyboard.press('Escape');
  await page.waitForSelector('#folderFiles:focus');
  assert((await page.locator('#folderSummary .clean-kicker').innerText()).includes('<night>'));
  assert(await page.locator('#folderSkip').isChecked());
  const methods=page.getByRole('radiogroup',{name:'What matters most?'});
  assert.equal(await methods.getByRole('radio').count(),4);
  assert(await methods.getByRole('radio',{name:/Balanced.*Recommended/}).isChecked());
  for (const name of ['Fastest','Maximum savings','Extra savings','Balanced']) {
    await methods.getByText(name,{exact:true}).click();
    assert(await methods.getByRole('radio',{name:new RegExp(name)}).isChecked());
  }
  await page.click('.folder-advice summary');
  assert.match(await page.locator('.folder-advice').innerText(),/When should I skip this[\s\S]*Fast drive[\s\S]*Hard drive/);
  await page.locator('.folder-tip:not(.folder-advice) summary').click();
  const guide=await page.locator('#folderPanel').innerText();
  assert.match(guide,/Undo compression/);
  assert.doesNotMatch(guide,/NVMe|CPU|virtual machines|NTFS|XPRESS|LZX|Compact OS/i);
  await page.click('#folderCompress');await page.waitForSelector('#confirmActionNo:focus');
  await page.keyboard.press('Escape');
  assert.deepEqual(await page.evaluate(()=>folderCalls.map(c=>c[0])),['status','savings','browse','files','files']);
  await page.click('#folderCompress');await page.click('#confirmActionYes');
  await page.waitForSelector('#folderStop');
  await page.evaluate(()=>{show('Home');py_folderprogress({done:1,total:2,saved:'15 MB'});show('Disk Cleanup');});
  assert((await page.locator('#folderNote').innerText()).includes('1 of 2 files'));
  assert((await page.locator('#cleanAdvanced').isDisabled()));
  await page.click('#folderStop');assert(await page.locator('#folderStop').isDisabled());
  await page.evaluate(()=>finishFolder());
  await page.click('[data-folder-review]');
  assert.equal(await page.locator('#folderTitle').innerText(),'40 MB saved');
  await page.click('#folderRestoreFiles');await page.waitForSelector('#folderItems li');
  assert.equal(await page.evaluate(()=>folderCalls.at(-1)[2].undo),true);
  await page.click('#folderDone');
  await page.click('#folderUndo');await page.click('#confirmActionYes');
  await page.evaluate(()=>finishFolder());
  await page.waitForFunction(()=>H('folderTitle').textContent==='Restored 2 files');
  assert.deepEqual(await page.evaluate(()=>folderCalls.filter(c=>c[0]==='apply')),
    [['apply','review1','XPRESS8K'],['apply','review2','uncompress']]);
  await page.click('#folderBack');await page.waitForSelector('#compactDisable');
  assert.equal(await page.locator('#folderTitle').innerText(),'About 4.0 GB saved');
  assert.equal(await page.evaluate(()=>folderCalls.filter(c=>c[0]==='savings').length),1);
  await findTask('shader cache');await page.waitForSelector('[data-cl=directx]');
  await page.evaluate(()=>show('Home'));
  await page.click('[data-target="Disk Cleanup"]');
  assert.equal(await page.locator('#cleanStandard').getAttribute('aria-pressed'),'true');
  await findTask('reduce memory');
  await page.waitForSelector('#memoryOptions:focus');
  assert(await page.evaluate(()=>H('memoryPanel').open));
  await page.emulateMedia({reducedMotion:'no-preference'});
  await page.evaluate(()=>show('NVIDIA Profile'));await page.waitForSelector('.nvrow');
  assert(await page.locator('.nvrow').first().evaluate(e=>e.getBoundingClientRect().height<=40));
  await page.evaluate(()=>show('Networking'));
  assert(await page.locator('#connRows').evaluate(e=>e.getBoundingClientRect().height<110));
  await page.evaluate(()=>show('Disk Cleanup'));await page.waitForSelector('[data-cl]');
  for(const width of [940,1320]){
   await page.setViewportSize({width,height:832});
   await page.evaluate(()=>{show('Networking');});
   assert(await page.locator('[data-nav="Home"]').isVisible());
   assert.strictEqual(await page.locator('[data-navgroup-toggle="GENERAL"]').count(),0);
   assert(await page.locator('#scroll').evaluate(e=>e.scrollWidth===e.clientWidth));
   await page.evaluate(()=>show('NVIDIA Profile'));await page.waitForSelector('.nvrow');
   assert(await page.locator('#scroll').evaluate(e=>e.scrollWidth===e.clientWidth));
  }
  await page.evaluate(()=>show('Home'));
  await page.keyboard.press('Tab');
  await page.locator('[data-nav="Home"]').focus();
  assert.strictEqual(await page.locator('[data-nav="Home"]').evaluate(e=>getComputedStyle(e).outlineOffset),'-3px');
  await page.keyboard.press('Tab');
  assert.strictEqual(await page.evaluate(()=>document.activeElement.dataset.nav),'Tweaks');
  await page.keyboard.press('Enter');
  assert.strictEqual(await page.locator('[data-filter="All"]').getAttribute('aria-pressed'),'true');
  await page.keyboard.press('Tab');
  assert.strictEqual(await page.evaluate(()=>document.activeElement.dataset.nav),'Presets');
  await page.locator('#themebtn').focus();await page.keyboard.press('Enter');
  assert(await page.evaluate(()=>document.activeElement.matches('.tsw')));
  await page.keyboard.press('Tab');await page.keyboard.press('Enter');
  assert.strictEqual(await page.evaluate(()=>document.activeElement.id),'themebtn');
  assert.strictEqual(await page.locator('#themebtn').getAttribute('aria-expanded'),'false');
  await page.evaluate(()=>show('NVIDIA Profile'));await page.waitForSelector('#nvTgl:not(:disabled)');
  await page.locator('#nvTgl').focus();await page.keyboard.press('Space');
  assert.strictEqual(await page.evaluate(()=>document.activeElement.id),'nvNo');
  assert(await page.locator('#shell').evaluate(e=>e.inert));
  await page.keyboard.press('Tab');assert.strictEqual(await page.evaluate(()=>document.activeElement.id),'nvYes');
  await page.keyboard.press('Shift+Tab');assert.strictEqual(await page.evaluate(()=>document.activeElement.id),'nvNo');
  await page.keyboard.press('Escape');
  assert.strictEqual(await page.evaluate(()=>document.activeElement.id),'nvTgl');
  assert(!(await page.locator('#shell').evaluate(e=>e.inert)));
  await page.evaluate(()=>show('Defender'));await page.waitForSelector('#defTgl:not(:disabled)');
  await page.locator('#defTgl').focus();await page.keyboard.press('Enter');
  assert.strictEqual(await page.evaluate(()=>document.activeElement.id),'defNo');
  await page.keyboard.press('Escape');
  async function checkHelpIcons(count) {
   const icons=page.locator('.info[data-t]:visible');
   assert.strictEqual(await icons.count(),count);
   assert(await icons.evaluateAll(items=>items.every(item=>{
    const box=item.getBoundingClientRect(), ring=item.querySelector('svg circle')?.getBoundingClientRect();
    return ring && ring.width>box.width/2 && ring.width<=box.width && Math.abs(ring.width-ring.height)<0.1 &&
      Math.abs(ring.left+ring.right-box.left-box.right)<0.5 &&
      Math.abs(ring.top+ring.bottom-box.top-box.bottom)<0.5;
   })), 'Each help icon must be round, centred and fit inside its button');
  }
  await page.evaluate(()=>show('Networking'));
  await page.locator('#page-generic .info').first().focus();assert(await page.locator('#tip').evaluate(e=>e.classList.contains('show')));
  await page.keyboard.press('Escape');assert(!(await page.locator('#tip').evaluate(e=>e.classList.contains('show'))));
  for(const [grade,ms,value,width] of [['A+',4,6,'100%'],['A',5,5,'83.3333%'],['B',30,4,'66.6667%'],['C',60,3,'50%'],['D',200,2,'33.3333%'],['F',400,1,'16.6667%']]) {
   await page.evaluate(({grade,ms})=>paintNetResult({grade,increase_ms:ms,verdict:'Test',idle_ms:7,loaded_ms:ms+7}),{grade,ms});
   assert.strictEqual(await page.locator('#gradeMeter').getAttribute('aria-valuenow'),String(value));
   assert.strictEqual(await page.locator('#gradeBar').evaluate(e=>e.style.width),width);
  }
  assert((await page.locator('.grade-legend').innerText()).includes('Added latency (ms)'));
  await page.evaluate(()=>paintNetResult({grade:'A',activities:[['Web browsing',true]]}));
  await checkHelpIcons(6);
  await page.setViewportSize({width:1320,height:832});
  await page.evaluate(()=>show('Home'));
  // Measure the settled layout, not the page entrance's temporary translateY.
  await page.evaluate(async()=>{await document.fonts.ready;await Promise.all(document.getElementById('page-home').getAnimations().map(animation=>animation.finished.catch(()=>{})));});
  assert(await page.locator('.statgrid').evaluate(e=>e.getBoundingClientRect().height<215));
  await checkHelpIcons(1);
  for (const viewport of [{width:1280,height:800},{width:1320,height:832},{width:1370,height:856}]) {
    await page.setViewportSize(viewport);
    const fit = await page.locator('#scroll').evaluate(e=>({height:e.clientHeight,content:e.scrollHeight}));
    assert(fit.content<=fit.height+1,`Home must fit without scrolling at ${JSON.stringify(viewport)}: ${JSON.stringify(fit)}`);
    assert(await page.locator('#quickRow').evaluate(e=>e.getBoundingClientRect().bottom <= document.getElementById('scroll').getBoundingClientRect().bottom));
    assert.strictEqual(await page.locator('#quickRow button').count(),4);
  }
  await page.evaluate(()=>document.getElementById('scoreNum').textContent='96');
  const score = await page.locator('.ringwrap').evaluate(e=>{
    const ring=e.getBoundingClientRect(),value=e.querySelector('.val').getBoundingClientRect(),number=e.querySelector('b');
    return {width:ring.width,cx:ring.x+ring.width/2,valueCx:value.x+value.width/2,spacing:getComputedStyle(number).letterSpacing,size:parseFloat(getComputedStyle(number).fontSize)};
  });
  assert(score.width>=122&&score.width<=160);assert(score.size>=38&&score.size<=54);assert(['normal','0px'].includes(score.spacing));
  assert(Math.abs(score.cx-score.valueCx)<1);
  if(process.env.SCREENSHOT) {await page.waitForTimeout(1100);await page.evaluate(()=>{document.getElementById('scoreNum').textContent='96';document.getElementById('ring').style.strokeDashoffset='19.6';document.getElementById('scoreNote').textContent='Just about everything is applied.';});await page.screenshot({path:process.env.SCREENSHOT});}
  assert.deepStrictEqual(errors,[]);
  console.log('PASS: compact cleanup/NVIDIA/network layouts, immediate and sticky cleanup progress, duplicate guard, completion/error recovery, navigation safety, permanently visible Home, keyboard focus/activation/dialog return, compact Home, and all six grade meter levels.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
