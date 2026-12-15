const {chromium} = require(process.env.PW || 'playwright');
const {pathToFileURL} = require('url');
const path = require('path');
const assert = require('assert');
(async () => {
 const browser = await chromium.launch({executablePath:process.env.CHROME});
 try {
  const page = await browser.newPage({viewport:{width:940,height:640}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
  await page.evaluate(()=>{
   document.body.classList.remove('booting');H('bootlayer')?.remove();window.calls=[];
   window.updateFixture={busy:false,checking:false,checked:Date.now()/1000,message:'Checks finished.',items:[
    {id:'driverbooster',name:'IObit Driver Booster',installed:'13.5.1.400',local:true,launch:true},
    {id:'treesize',name:'TreeSize Professional',installed:'9.8.0.2301',local:true,launch:true},
    {id:'dlss',name:'DLSS Swapper',installed:'1.2.6.1',available:'1.2.6.1',launch:true},
    {id:'bcu',name:'Bulk Crap Uninstaller',installed:'6.2',available:'6.3',launch:true,action:'Update'},
    {id:'nvpi',name:'NVIDIA Profile Inspector',installed:'7.2.1',available:'7.2.1',launch:true},
    {id:'app',name:'TechLoungeTweaks',installed:'2026.09.10',available:'2026.09.10',status:'current'},
    {id:'mas',name:'Microsoft Activation Scripts',installed:'3.12'},
    {id:'win11debloat',name:'Win11Debloat',installed:'2026.08.24'},
    {id:'openmouse',name:'OpenMouse Desktop',installed:'1.8.0',available:'1.8.0',launch:true}
   ]};
   window.api=async(name,...args)=>{calls.push([name,...args]);return name==='updates_status'?structuredClone(updateFixture):{ok:true};};
   STATE.cats=[];buildNav();show('Extra Tools');
  });
  await page.locator('[data-extra-tool="nvpi"]').click();
  assert.match(await page.locator('[data-extra-tool="nvpi"]').innerText(), /^Opening(?:…|\.{3})$/);
  assert(await page.locator('[data-extra-tool="nvpi"]').isDisabled());
  await page.evaluate(()=>toolVisibility('nvpi',false));
  assert(await page.locator('#toolBackdrop').isHidden());
  await page.evaluate(()=>{toolVisibility('nvpi',true);toolVisibility('nvpi',false);});
  assert(await page.locator('[data-extra-tool="nvpi"]').isEnabled());
  const mouse=page.locator('[data-extra-tool="openmouse"]');
  assert.strictEqual(await mouse.innerText(),'Open');
  assert.strictEqual(await page.getByText('Open in browser',{exact:true}).count(),0);
  assert.deepStrictEqual(await page.evaluate(()=>calls.find(c=>c[0]==='updates_launch')),['updates_launch','nvpi']);
  for (const key of ['driverbooster','treesize','openmouse']) {
    await page.locator(`[data-extra-tool="${key}"]`).click();
    assert(await page.evaluate(k=>calls.some(c=>c[0]==='updates_launch' && c[1]===k),key));
    assert.strictEqual(await page.locator(`[data-extra-update="${key}"]`).count(),0);
  }
  assert.strictEqual(await page.getByRole('button',{name:'Install',exact:true}).count(),0);
  assert.strictEqual(await page.getByText('Keep your toolbox current').count(),0);
  assert.strictEqual(await page.locator('#updatesButtonLabel').innerText(),'1 tool update');
  await page.locator('#updatesButton').click();
  await page.locator('#updatesPanel').waitFor({state:'visible'});
  assert(await page.locator('#updatesPanel [data-tool="openmouse"]').isEnabled());
  assert((await page.locator('#updatesPanel').innerText()).includes('OpenMouse Desktop'));
  await page.evaluate(()=>{
    Object.assign(updateFixture.items.find(x=>x.id==='openmouse'),{available:'v1.9.0',action:'Update'});
    paintUpdates(updateFixture);
  });
  assert(await page.locator('#updatesPanel [data-update="openmouse"]').isEnabled());
  assert(await page.locator('[data-extra-update="openmouse"]').isEnabled());
  await page.evaluate(()=>{
    Object.assign(updateFixture.items.find(x=>x.id==='openmouse'),{available:'1.8.0',action:null});
    paintUpdates(updateFixture);
  });
  assert((await page.locator('#updateSummary').innerText()).includes('is up to date'));
  assert.strictEqual(await page.getByText('Win11Debloat',{exact:true}).count(),0);
  assert.strictEqual(await page.getByText('Microsoft Activation Scripts',{exact:true}).count(),0);
  assert(await page.locator('#updatesPanel .version-old').count()>0);
  assert(await page.locator('#updatesPanel .version-latest').count()>0);
  assert(await page.locator('#updateAll').isVisible());
  await page.locator('#updateAll').click();
  assert.deepStrictEqual(await page.evaluate(()=>calls.find(c=>c[0]==='updates_apply_all')),['updates_apply_all']);
  await page.locator('#updatesPanel [data-update="bcu"]').click();
  await page.waitForFunction(()=>calls.some(c=>c[0]==='updates_apply'));
  assert.deepStrictEqual(await page.evaluate(()=>calls.find(c=>c[0]==='updates_apply')),['updates_apply','bcu']);
  await page.locator('#updateCheck').click();
  assert.deepStrictEqual(await page.evaluate(()=>calls.find(c=>c[0]==='updates_check')),['updates_check']);
  await page.evaluate(()=>{updateFixture.busy=true;updateFixture.progress=.4;updateFixture.message='Downloading';paintUpdates(updateFixture);});
  assert(await page.locator('#updateCheck').isDisabled());
  assert(await page.locator('#updateAll').isDisabled());
  assert(await page.locator('#updatesPanel [data-update="bcu"]').isDisabled());
  assert(await page.locator('#updateCancel').isVisible());
  await page.locator('#updateCancel').click();
  await page.evaluate(()=>{closeUpdates();show('Home');show('Extra Tools');openUpdates();});
  await page.waitForFunction(()=>H('updateProgress').textContent.includes('40%'));
  await page.keyboard.press('Escape');
  assert.strictEqual(await page.locator('#updatesButton').getAttribute('aria-expanded'),'false');
  await page.locator('#updatesPanel').waitFor({state:'hidden'});
  await page.locator('#updatesButton').click();
  await page.waitForTimeout(100);
  assert(await page.evaluate(()=>getComputedStyle(H('updatesPanel')).opacity < 1));
  await page.locator('#updatesButton').click();
  assert(await page.evaluate(()=>H('updatesPanel').inert && !H('updatesPanel').hidden));
  await page.locator('#updatesButton').click();
  await page.waitForTimeout(400);
  assert(await page.locator('#updatesPanel').isVisible());
  await page.locator('#updatesButton').click();
  await page.locator('#updatesPanel').waitFor({state:'hidden'});
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.evaluate(()=>{openUpdates();closeUpdates();});
  assert(await page.locator('#updatesPanel').isHidden());
  await page.emulateMedia({reducedMotion:'no-preference'});
  await page.evaluate(()=>{updateFixture.busy=false;updateFixture.items.find(x=>x.id==='bcu').action=null;paintUpdates(updateFixture);});
  assert.strictEqual(await page.locator('#updatesButtonLabel').innerText(),'Updates');
  assert(await page.locator('#updateAll').isHidden());
  await page.evaluate(()=>{
   updateFixture.items.find(x=>x.id==='app').available='2026-09-10T18:26:44+00:00';
   updateFixture.items.find(x=>x.id==='app').status='unavailable';
   updateFixture.items.find(x=>x.id==='app').check_error=true;
   updateFixture.message='Checks finished.';paintUpdates(updateFixture);openUpdates();
  });
  assert.strictEqual(await page.locator('#updateDetails').count(),0);
  assert.strictEqual(await page.locator('#updateAppRow .version-latest').count(),0);
  assert(!(await page.locator('#updateAppRow').innerText()).includes('T18:'));
  const footer=await page.locator('#updateCheck').boundingBox(); assert(footer.y+footer.height<=640);
  await page.evaluate(()=>{closeUpdates();show('Home');show('Extra Tools');});
  await page.evaluate(()=>document.dispatchEvent(new MouseEvent('mouseup',{button:3,cancelable:true})));
  await page.waitForFunction(()=>STATE.page==='Home');
  await page.evaluate(()=>document.dispatchEvent(new MouseEvent('mouseup',{button:4,cancelable:true})));
  await page.waitForFunction(()=>STATE.page==='Extra Tools');
  await page.evaluate(()=>toolVisibility('dlss',true));
  await page.evaluate(()=>{toolVisibility('dlss',true);toolVisibility('nvpi',false);});
  assert.equal(await page.locator('#toolName').innerText(),'DLSS Swapper');
  await page.waitForFunction(()=>!H('toolBar').getAnimations().length);
  assert(await page.evaluate(()=>{
    const backdrop=getComputedStyle(H('toolBackdrop'));
    return backdrop.boxShadow==='none' && backdrop.backdropFilter==='none' &&
      !getComputedStyle(H('toolFrame')).boxShadow.includes('),') &&
      H('toolBar').getBoundingClientRect().bottom<=90;
  }));
  await page.locator('#toolBackdrop').click({position:{x:2,y:2}});
  assert.deepStrictEqual(await page.evaluate(()=>calls.find(c=>c[0]==='tools_hide')),['tools_hide','dlss']);
  await page.locator('#toolHide').click();
  assert.equal(await page.evaluate(()=>calls.filter(c=>c[0]==='tools_hide').length),2);
  await page.locator('#toolClose').click();
  assert.deepStrictEqual(await page.evaluate(()=>calls.find(c=>c[0]==='tools_close')),['tools_close','dlss']);
  await page.locator('#toolGrip').dispatchEvent('mousedown',{button:0});
  assert(await page.evaluate(()=>calls.some(c=>c[0]==='start_drag')));
  assert(!(await page.evaluate(()=>calls.some(c=>['close','minimize'].includes(c[0])))));
  await page.evaluate(()=>toolVisibility('dlss',false));
  assert(await page.locator('#toolBackdrop').isHidden());
  await page.evaluate(()=>{wireTheme();openUpdates();});
  await page.waitForFunction(()=>calls.some(c=>c[0]==='tools_overlay_regions' && c[1].length));
  await page.evaluate(()=>closeUpdates());
  await page.waitForFunction(()=>calls.filter(c=>c[0]==='tools_overlay_regions').at(-1)[1].length===0);
  await page.locator('#themebtn').click();
  await page.waitForFunction(()=>calls.filter(c=>c[0]==='tools_overlay_regions').at(-1)[1].length===1);
  assert(await page.locator('#themepop').isVisible());
  assert(await page.evaluate(()=>Number(getComputedStyle(H('themepop')).zIndex)>Number(getComputedStyle(H('toolBackdrop')).zIndex)));
  await page.locator('#themepop .tsw').first().click();
  await page.waitForFunction(()=>calls.filter(c=>c[0]==='tools_overlay_regions').at(-1)[1].length===0);
  await page.evaluate(async()=>{
    updateFixture.ready=true;
    await openUpdates();
    window.api=async method=>{
      if(method==='updates_restart')return new Promise(resolve=>window.finishRestart=resolve);
      return updateFixture;
    };
  });
  await page.click('#updateRestart');
  assert(await page.locator('#updateRestart').isDisabled());
  await page.evaluate(()=>finishRestart({ok:false,message:'Finish the current action.'}));
  await page.waitForSelector('#restartNote:not([hidden])');
  assert(await page.locator('#updateRestart').isEnabled());
  await page.click('#updateRestart');
  await page.evaluate(()=>finishRestart({ok:true}));
  assert(await page.locator('#restartNote').isHidden());
  assert.strictEqual(await page.locator('#errbar').count(),0);
  assert.deepStrictEqual(errors,[]);
  console.log('PASS: separate update panel, accurate app/tool labels, bundled Open actions including NVPI, hidden internal components, version colours, update actions, cancellation and navigation.');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
