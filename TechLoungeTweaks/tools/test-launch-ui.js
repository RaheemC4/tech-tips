const {chromium} = require(process.env.PW || 'playwright');
const {pathToFileURL} = require('url');
const path = require('path');
const assert = require('assert');
(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROME});
  try {
    for (const reducedMotion of ['no-preference', 'reduce']) {
      const page = await browser.newPage({viewport:{width:940,height:640}, reducedMotion});
      await page.addInitScript((openUpdateDetails) => {
        window.pywebview = {api:{clean_scan:async() => {
          window.cleanupStartedAfterHome=!!window.nativeReveal;
          return {disk:{used:1,total:2},items:[{id:'test',bytes:10}]};
        },reveal:() => { window.nativeReveal = {loader:getComputedStyle(document.getElementById("bootlayer")).display, title:document.getElementById("ptitle").textContent}; return true; },init:() => new Promise(resolve => {
          window.finishLaunch = () => resolve({tweaks:Lunar.keys.map(key=>({key,name:key==='game_mode'?'Game Mode':key,desc:'Test',category:'Performance',applied:true,locked:false,icon:'bolt'})),categories:["Performance"],admin:true,specs:{CPU:"Recent CPU"},scanning:true,open_updates:openUpdateDetails});
        })}};
      }, reducedMotion === 'reduce');
      await page.goto(pathToFileURL(path.resolve(__dirname, '../src/web/index.html')).href);
      await page.waitForFunction(() => typeof finishLaunch === 'function');
      assert(await page.locator('#bootlayer').isVisible());
      assert.strictEqual(await page.locator('#shell').evaluate(e => getComputedStyle(e).opacity), '0');
      await page.evaluate(() => {
        window.launchFrames = [];
        function sample() {
          if (document.body.classList.contains('launch-ready')) {
            const shell = getComputedStyle(document.getElementById('shell'));
            launchFrames.push([Number(shell.opacity),shell.transform]);
          }
          if (launchFrames.length < 40) requestAnimationFrame(sample);
        }
        requestAnimationFrame(sample);
        finishLaunch();
      });
      await page.waitForFunction(() => document.body.classList.contains('launch-ready'));
      // Home must be painted throughout the handoff, never an empty background.
      assert.strictEqual(await page.locator('#shell').evaluate(e => getComputedStyle(e).opacity), '1');
      await page.waitForFunction(() => window.nativeReveal && window.cleanupStartedAfterHome!==undefined);
      assert.strictEqual(await page.evaluate(()=>cleanupStartedAfterHome),true);
      assert.deepStrictEqual(await page.evaluate(() => nativeReveal), {loader:'none', title:'Overview'});
      assert(!(await page.locator('#bootlayer').isVisible()));
      assert.strictEqual(await page.locator('[data-nav]').count(), 11);
      assert.strictEqual(await page.locator('#ptitle').innerText(), 'Overview');
      if (reducedMotion === 'reduce') await page.waitForFunction(() => document.getElementById('updatesPanel')?.hidden === false);
      else assert(!(await page.locator('#updatesPanel').isVisible()));
      assert((await page.locator('#specs').innerText()).includes('Recent CPU'));
      await page.waitForFunction(() => document.getElementById('scoreNum').textContent === '100');
      assert.strictEqual(await page.locator('[data-pinned="game_mode"]').getAttribute('aria-checked'), 'true');
      await page.evaluate(() => py_scanned({tweaks:[{key:'game_mode',name:'Game Mode',desc:'Test',category:'Performance',applied:false,locked:false,icon:'bolt'}],categories:['Performance']}));
      await page.waitForFunction(() => document.getElementById('scoreNum').textContent === '0');
      await page.waitForFunction(() => launchFrames.length >= 10);
      assert((await page.evaluate(() => launchFrames)).every(([opacity,transform]) => opacity === 1 && transform === 'none'));
      assert.strictEqual(await page.locator('#shell').evaluate(e => getComputedStyle(e).opacity), '1');
      assert.strictEqual(await page.locator('#shell').evaluate(e => getComputedStyle(e).transform), 'none');
      if (reducedMotion === 'no-preference') await checkMaintenance(page);
      await page.close();
    }
    console.log('Stable launch, reduced motion, health checks and saved switch undo passed.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exit(1); });

async function checkMaintenance(page) {
  await page.evaluate(() => {
    window.actions=[]; window.sensors=0;window.devicesChecked=0;
    Object.assign(pywebview.api,{
      maintenance_summary:()=>({events:[{label:'Driver updates · 2 of 3 installed. Restart your PC before checking again.',time:1770000000}],
        restart:true,reasons:['Bluetooth','Game Mode'],unknown:[],changed:['game_mode'],previous:{game_mode:true},
        checked:true,compared:52,savedSupport:32,totalSwitches:52,bootKnown:true,devices:0,freeGB:50,lowSpace:false}),
      health_readings:()=>{
        ++window.sensors;
        return {cpu:7,gpu:19,ram:69,cleanupEstimate:'2.6 GB',available:10,total:32,temperatures:[{name:'Example graphics card',degrees:45}]};
      },
      health_devices:()=>({problems:[],missing:++window.devicesChecked===1?[]:['Example keyboard']}),
      saved_tweaks:()=>[{name:'Game Mode',key:'game_mode',id:'token',time:1770000000}],
      restore_saved_tweak:(key,token)=>{actions.push([key,token]);return {ok:true,applied:true,message:'Restored.'};}
    });
  });
  await page.evaluate(()=>syncReadings(true));
  await page.locator('#homeReadings').getByText('7%').waitFor();
  assert.match(await page.locator('#homeReadings').innerText(),/19%[\s\S]*45 °C[\s\S]*69%/);
  assert.strictEqual(await page.locator('#spaceAvailable').innerText(),'2.6 GB found');
  await page.click('#find');
  await page.waitForFunction(()=>H('searchDialog').open && document.body.classList.contains('resting') && !readingTimer);
  await page.keyboard.press('Escape');
  await page.waitForFunction(()=>!H('searchDialog').open && !!readingTimer);
  await page.click('#pcHealth');
  const body=page.locator('#careBody');
  await body.getByText('On before the restart. Now off.').waitFor();
  await body.getByText('Bluetooth, Game Mode').waitFor();
  await body.getByText('Windows reports no device problems.').waitFor();
  await body.getByText(/Windows isn’t sharing a CPU temperature/).waitFor();
  assert.doesNotMatch(await body.innerText(),/2 of 3 installed/);
  await page.waitForFunction(()=>sensors>=2);
  await page.setViewportSize({width:640,height:420});
  const pages=page.locator('#modal .view-pager');
  await pages.getByRole('button',{name:'Next page'}).click();
  assert.match(await pages.innerText(),/^2 \/ /);
  assert(await body.evaluate(el=>getComputedStyle(el).overflowY==='hidden' && el.scrollTop>0));
  await page.keyboard.press('PageUp');
  assert.match(await pages.innerText(),/^1 \/ /);
  assert(await page.locator('#careHistory').evaluate(el=>{
    const rect=el.getBoundingClientRect(), modal=el.closest('.maintenance').getBoundingClientRect();
    return rect.top>=modal.top && rect.bottom<=modal.bottom && rect.right<=modal.right &&
      document.elementFromPoint(rect.left+rect.width/2,rect.top+rect.height/2)===el;
  }),'History must stay fully visible while changing pages');
  await page.setViewportSize({width:940,height:640});
  await page.click('#careActivity');
  await body.getByText(/2 of 3 installed at the time/).waitFor();
  assert.doesNotMatch(await body.innerText(),/before checking again/);
  assert(await page.evaluate(()=>!readingTimer));
  await page.click('#careHistory');
  await body.getByText('Undo one tweak').waitFor();
  assert.doesNotMatch(await body.innerText(),/32 of 52|2 of 3/);
  await page.click('#careHealth');
  await body.getByText(/Windows can’t detect Example keyboard/).waitFor();
  await page.click('#careHistory');
  await body.getByText('Undo',{exact:true}).click();
  await page.click('#confirmActionNo');
  assert.deepStrictEqual(await page.evaluate(()=>actions),[]);
  await body.getByText('Undo one tweak').waitFor();
  await body.getByText('Undo',{exact:true}).click();
  await page.click('#confirmActionYes');
  await page.waitForFunction(()=>actions.length===1);
  assert.deepStrictEqual(await page.evaluate(()=>actions),[['game_mode','token']]);
  assert.strictEqual(await page.locator('[data-pinned="game_mode"]').getAttribute('aria-checked'), 'true');
  await page.evaluate(()=>{pywebview.api.saved_tweaks=()=>[];});
  await page.click('#pcHistory');
  await body.getByText('No tweaks to undo').waitFor();
  assert.strictEqual(await body.getByText('Undo',{exact:true}).count(),0);
  await page.keyboard.press('Escape');
  await page.click('#pcActivity');
  await body.getByText('Past activity').waitFor();
}
