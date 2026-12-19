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
      window.catalogReads=0;
      window.actions=[];
      window.pywebview = {api:{
        app_catalog:async()=>{
          catalogReads++;
          return {winget:true,groups:['File tools','Browsers','Game clients'],apps:[
            {id:'chrome',name:'Google Chrome',group:'Browsers',desc:'Browser',route:'winget',installable:true},
            {id:'steam',name:'Steam',group:'Game clients',desc:'Games',route:'winget'}]};
        },
        updates_status:async()=>({items:[{id:'openmouse',launch:true}],busy:false}),
        app_install:()=>actions.push('install'),
        updates_launch:()=>actions.push('launch'),
        clean_run:()=>actions.push('clean'),
        nettest:()=>actions.push('speed test'),
        scan_device_drivers:()=>{actions.push('scan');return {ok:true,offers:[]};},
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
    const sweep=async(selector,vertical=false)=>{
      const gaps=await page.evaluate(({selector,vertical})=>{
        const buttons=[...document.querySelector(selector).querySelectorAll('button')];
        const gaps=[];
        for(const [i,button] of buttons.entries()){
          if(!i)continue;
          const a=buttons[i-1].getBoundingClientRect(), b=button.getBoundingClientRect();
          if(vertical ? b.top-a.bottom>8 : b.top!==a.top)continue; // section break or new line
          for(let t=vertical?a.bottom:a.right;t<(vertical?b.top:b.left);t++){
            const x=vertical?b.left+b.width/2:t, y=vertical?t:b.top+b.height/2;
            if(document.elementFromPoint(x,y)?.closest('button')!==button)gaps.push([x,y]);
          }
        }
        return gaps;
      },{selector,vertical});
      assert.deepEqual(gaps,[],selector+' must give each gap to the next button');
    };
    await sweep('#navlist',true);
    const target=await nav('Tweaks').boundingBox();
    await page.mouse.click(target.x+42,target.y-1);
    assert.equal(await nav('Tweaks').getAttribute('aria-current'),'page');
    await nav('Home').click();
    assert(await page.evaluate(()=>{
      const link=document.querySelector('[data-nav="Settings"]');
      link.click();
      const el=H('page-settings'), running=el.getAnimations()[0];
      if(!running)return false;
      running.currentTime=80;
      link.click();
      enterPage(el);
      const preserved=el.getAnimations()[0]===running && running.currentTime>=80;
      show('Home');
      return preserved;
    }),'Repeat navigation must keep the page animation in progress');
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
    await page.waitForFunction(()=>H('spaceAvailable').textContent==='2.5 GB found');
    await page.click('[data-target="Disk Cleanup"]');
    assert.equal(await page.locator('#cleanTotal').innerText(),'2.5 GB found');
    assert.equal(await page.locator('#cleanRun').innerText(),'Clean up 1.5 GB');
    assert.equal(await page.evaluate(()=>scans),1);
    await page.click('#cleanRescan');
    await page.evaluate(()=>completeScan(null));
    await page.waitForFunction(()=>H('cleanTotal').textContent==='Scan unavailable');
    assert(!(await page.locator('#cleanRescan').isDisabled()));
    assert(await page.locator('#cleanRun').isDisabled());
    await page.click('#cleanRescan');
    await page.evaluate(()=>completeScan({items:[{id:'user_temp',bytes:0,default:true}],disk:{total:100,used:30}}));
    await page.waitForFunction(()=>H('cleanTotal').textContent==='Nothing to clean');
    assert(await page.locator('#cleanRun').isDisabled());
    assert.equal(await page.locator('[data-cl]').count(),0);
    assert.equal(await page.locator('#cleanEmpty summary').innerText(),'1 empty category');
    await nav('Tweaks').click();
    await page.waitForFunction(()=>H('page-tweaks').getAnimations().length===0);
    await sweep('#filters');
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
      const frame=()=>list.getAnimations()[0].effect.getKeyframes()[0];
      const x=style=>new DOMMatrixReadOnly(style.transform).m41;
      const forward=x(frame());
      list.getAnimations()[0].currentTime=60;
      const partial=x(getComputedStyle(list));
      const opacity=Number(getComputedStyle(list).opacity);
      pick('Performance');
      const resumed=x(frame());
      const resumedOpacity=Number(frame().opacity);
      const reverse=marker().getBoundingClientRect().x;
      list.getAnimations()[0].finish();
      pick('Privacy');
      list.getAnimations()[0].finish();
      pick('Networking');
      const back=x(frame());
      pick('Graphics');
      return {start,mid,end,forward,partial,opacity,resumed,resumedOpacity,back,reverse,count:list.getAnimations().length};
    });
    assert(motion.mid>motion.start&&motion.mid<motion.end,JSON.stringify(motion));
    assert(Math.abs(motion.reverse-motion.mid)<1,'Reversing should pick up from the moving highlight');
    assert(motion.forward>motion.partial&&motion.partial>0&&motion.back<0,JSON.stringify(motion));
    assert(Math.abs(motion.partial-motion.resumed)<.05&&Math.abs(motion.opacity-motion.resumedOpacity)<.01,
      'Switching categories mid-animation should preserve position and opacity');
    assert.equal(motion.count,1);
    assert.equal(await page.locator('#filterName').innerText(),'Graphics');
    assert.equal(await page.locator('[data-nav="Tweaks"]').getAttribute('aria-current'),'page');
    await page.locator('.tweak .pin').click();
    await nav('Home').click();
    await page.click('[data-pinned="vrr"]');
    await page.waitForFunction(()=>H('scoreNote').textContent==='0 of 11 on · 1 optional tweak on');
    const pin=page.locator('[data-pinned="vrr"]');
    assert.equal(await pin.getAttribute('aria-checked'),'true');
    assert.equal(await pin.getAttribute('aria-busy'),'true');
    await page.evaluate(()=>finishToggle());
    await page.waitForFunction(()=>document.querySelector('[data-pinned="vrr"]').getAttribute('aria-busy')==='false');
    await page.keyboard.press('Control+k');
    await page.locator('#matches button').filter({hasText:'Tweaks'}).click();
    await page.locator('#matches button').filter({hasText:'Privacy'}).click();
    assert.equal(await page.locator('#matches button').count(),1);
    assert.equal(await page.locator('#matchCount').innerText(),'Privacy');
    await page.click('#searchBack');
    await page.keyboard.press('Backspace');
    assert(await page.locator('#searchBack').isHidden());
    await page.mouse.click(40,100);
    assert(await page.locator('#searchDialog').isHidden());
    await page.keyboard.press('Control+k');
    await page.fill('#query','ink');
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(()=>document.activeElement.dataset.sw),'ink_collection');
    assert(await page.evaluate(()=>{
      const sw=document.activeElement, style=getComputedStyle(sw);
      const edge=sw.getBoundingClientRect().right+parseFloat(style.outlineOffset)+parseFloat(style.outlineWidth);
      if(!sw.matches(':focus-visible') || !parseFloat(style.outlineWidth))return false;
      for(let parent=sw.parentElement; parent; parent=parent.parentElement){
        const css=getComputedStyle(parent);
        if((css.overflowX!=='visible'||/paint|content|strict/.test(css.contain)) &&
           parent.getBoundingClientRect().right<edge)return false;
      }
      return true;
    }), 'The entire focus ring must fit inside every clipping ancestor');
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
    await page.click('#find');
    const search = async word=>page.fill('#query',word);
    await search('driver');
    await page.keyboard.press('Escape');
    assert(!await page.locator('#searchDialog').isVisible());
    assert(await page.locator('#find').evaluate(b=>document.activeElement===b));
    await page.click('#find');
    const top = page.locator('#matches button span').first();
    for(const [term,title] of Object.entries({
      'free up space':'Disk cleanup','empty recycle bin':'Disk cleanup','how to clean my pc':'Disk cleanup',
      'openmouse':'OpenMouse Desktop','uninstall apps':'Bulk Crap Uninstaller','driver booster':'IObit Driver Booster',
      'steam':'Steam','chrome':'Google Chrome','update app':'App updates','repair windows':'Windows setup & repair',
      'restore point':'System restore','change windows version':'Windows setup & repair','sfc':'System File Checker',
      'download speed':'Speed test','graphics driver':'Graphics drivers','change theme':'Settings','wi-fi':'Speed test',
      'bios':'BIOS Info','RAM':'Memory','ignored drivers':'Ignored drivers',
      'system health':'PC status','CPU temperature':'PC status','undo':'Undo changes','activity':'Activity',
      'update drivers':'Driver updates','bin':'Disk cleanup','how do i uninstall an app':'Bulk Crap Uninstaller'
    })){
      await search(term);
      assert.equal(await top.innerText(),title,term);
    }
    await search('Tweaks');await page.keyboard.press('Enter');
    await search('steam');await page.click('[data-everywhere]');
    await page.keyboard.press('Enter');
    assert(await page.locator('[data-app="steam"]:focus').isVisible());
    const open = async term=>{
      await page.click('#find');await search(term);await page.keyboard.press('Enter');
    };
    await open('chrome');
    assert(await page.locator('[data-app="chrome"]:focus').isVisible());
    assert.equal(await page.evaluate(()=>catalogReads),1);
    await open('openmouse');
    assert(await page.locator('.extra-tool:focus [data-extra-tool="openmouse"]').isVisible());
    await open('sfc');
    assert(await page.locator('.repair-list>div:focus [data-res="sfc"]').isVisible());
    await open('update app');
    assert(await page.locator('#updatesPanel').isVisible());
    await page.keyboard.press('Escape');
    await open('change theme');
    await page.click('#settingsUpdates');await page.click('#closeUpdates');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'settingsUpdates');
    await open('cpu');
    assert.equal(await page.innerText('#hardwareSection'),'CPU');
    await open('ssd');
    assert.equal(await page.innerText('#hardwareSection'),'Storage');
    await open('browsers');
    assert(await page.locator('[data-app-category="Browsers"][aria-pressed=true]').isVisible());
    await open('graphics driver');
    assert(await page.locator('#drvGraphics').isVisible());
    await open('ignored drivers');
    assert(await page.locator('#drvIgnored').isVisible());
    await open('download speed');
    assert(await page.locator('#netRun').isVisible());
    assert.deepEqual(await page.evaluate(()=>actions),['scan']);
    await page.evaluate(async()=>{
      const key='app:chrome';
      const pending=new Promise(resolve=>window.stale=resolve);
      window.pywebview.api.active_jobs=()=>pending;
      const restoring=restoreJobs();
      py_job({key,started:1,state:'done',result:{ok:true,message:'Finished <test>'}});
      stale([{key,started:1,state:'running',line:'Old progress'}]);
      await restoring;
      py_job({key,started:1,state:'running',line:'Late heartbeat'});
    });
    await open('chrome');
    assert.equal(await page.innerText('#appres_chrome span'),'Finished <test>');
    await page.evaluate(()=>window.pywebview.api.app_install=()=>({started:false,error:'Test refusal'}));
    await page.click('[data-inst="chrome"]');
    assert.match(await page.innerText('#appres_chrome'),/Test refusal/);
    assert(await page.locator('[data-inst="chrome"]').isVisible());
    assert.deepEqual(errors,[]);
    console.log('PASS: cleanup, motion, pins, task search, keyboard navigation, delayed results, installer status and startup failure.');
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exit(1);});
