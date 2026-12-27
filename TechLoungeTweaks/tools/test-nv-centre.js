const assert=require('assert/strict');
const {chromium}=require(process.env.PW||'playwright');
const {pathToFileURL}=require('url');
const path=require('path');
const fs=require('fs');
const cp=require('child_process');
(async()=>{
  const live=process.env.NC_READINGS;
  const rows=JSON.parse(cp.execFileSync(process.env.NC_PYTHON||path.resolve(__dirname,'../.build-venv/Scripts/python.exe'),
    ['-B','-c',"import json,nv_controls as c;print(json.dumps({k:dict(label=r[1],value=None,options=r[2],zero=k in c.ZERO_OK,**c.META[k]) for k,r in c.CONTROLS.items()}))"],
    {cwd:path.resolve(__dirname,'../src'),encoding:'utf8'}));
  const sample={name:'Base Profile',count:0,exe:'',apps:[],revision:'test',rows,undo:[],history:[],balanced:{refresh:1,quality:0}};
  const readings=live?JSON.parse(fs.readFileSync(live,'utf8')):{
    globalData:sample,game:{...sample,exe:'cs2.exe',name:'Counter-strike 2',count:2,apps:['cs2.exe','csgos2.exe']},
    hardware:[{name:'NVIDIA GeForce RTX 5090',driver_version:'Example'}],
    video:{fields:{mode:{label:'RTX Video HDR',options:{0:'Off',5:'On'},value:0}},undo:[]},
    displays:{displays:[{id:'1',name:'OLED',mode:[3840,2160,240],choices:[[3840,2160,240],[3840,2160,120]],colour:[0,3,0,1],hdr:true,active:true,peak:700},
      {id:'2',name:'Second monitor',mode:[2560,1440,165],choices:[[2560,1440,165]]},
      ...[22,23,24,1002,1003,1004].map(hz=>({id:String(hz),name:'Test screen',mode:[1920,1080,hz]}))]}
  };
  const browser=await chromium.launch({executablePath:process.env.CHROME});
  try{
    const page=await browser.newPage({viewport:{width:1280,height:840},reducedMotion:'reduce'});
    const errors=[];page.on('pageerror',e=>errors.push(e.message));
    await page.addInitScript(data=>{
      window.writes=[];
      window.pywebview={api:{
        init:async()=>({tweaks:[],categories:[],admin:true,specs:{},scanning:false}),
        maintenance_summary:async()=>({events:[],changed:[],unknown:[]}),
        nvprofile_status:async()=>({nvidia:true,tool:true,profile:true,checked:true}),
        nvprofile_settings:async()=>data.overview?.settings||[],nvprofile_ready:async()=>true,
        graphics_read:async name=>name?data.game:data.globalData,
        graphics_review:async (name,rev,edits)=>({changes:{limit:[237,edits.limit],panelLimit:[237,edits.limit]}}),
        graphics_edit:async(...args)=>writes.push(args),
        graphics_tools:async (kind,args)=>{
          if(kind==='library')return {ok:true,result:[['cs2.exe','Counter-strike 2',true,false]]};
          if(kind==='runs')return {ok:true,result:[]};
          if(kind in data)return {ok:true,result:data[kind]};
          writes.push([kind,args]);return {ok:false,message:'Unexpected write'};
        }
      }};
    },readings);
    await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
    await page.waitForFunction(()=>document.body.classList.contains('launch-ready'));
    await page.evaluate(()=>show('NVIDIA Profile'));
    await page.waitForSelector('#nvEditor');
    const shot=async name=>{
      await page.waitForTimeout(130);
      if(process.env.NC_SHOTS)await page.screenshot({path:path.join(process.env.NC_SHOTS,name+'.png')});
    };
    await shot('centre-home');
    await page.click('#nvEditor');
    await page.waitForSelector('#drs-limit');
    for(const width of [1280,390]){
      await page.setViewportSize({width,height:844});
      const tabs=await page.locator('[data-nctab]').allTextContents();
      for(const [i,tab] of tabs.entries()){
        if(width===390)await page.selectOption('#ncMobile',tab);
        else await page.locator('[data-nctab]').nth(i).click();
        await shot('centre-'+width+'-'+i);
        if(i===0){
          assert.equal(await page.locator('#careBody').evaluate(el=>getComputedStyle(el).overflowY),'auto');
          await page.locator('#careBody').hover();
          await page.mouse.wheel(0,1150);
          await page.waitForFunction(()=>document.getElementById('careBody').scrollTop>0);
        }
        const overflow=await page.evaluate(()=>[...document.querySelectorAll('.ncCentre,#careBody,.ncLayout,.driverLine:not([hidden]) select,.driverLine:not([hidden]) input')].filter(el=>{
          if(!el.offsetWidth)return false;
          return el.matches('select,input')?el.offsetWidth<110:el.scrollWidth>el.clientWidth+2;
        }).map(el=>el.id||el.className));
        assert.deepEqual(overflow,[],tab+' overflow or inaccessible controls '+width+' '+overflow);
        if(i===5){
          assert(await page.locator('#ncRecipe').isVisible());
          const screens=readings.displays.displays;
          await page.selectOption('#ncRecipe','Smooth G-SYNC');
          for(const display of screens){
            await page.selectOption('#ncCapScreen',display.id);
            const hz=display.mode[2];
            const hint=await page.textContent('#ncCapHint');
            if(hz>=23&&hz<=1003)assert(hint.includes((hz-3)+' FPS'));
            else assert(hint.includes('unchanged'));
          }
          await page.selectOption('#ncCapScreen',screens[0].id);
          await page.selectOption('#ncRecipe','Balanced');
          assert(await page.locator('#ncCapScreen').isHidden());
        }
        if(i===8)assert(await page.locator('#ncMode').isVisible());
        if(i===9)assert(await page.locator('#ncFilmSave').isVisible());
        if(i===10)assert(await page.locator('#ncPoll').isVisible());
      }
    }
    await page.click('#ncGames');
    await page.locator('.ncGame button').last().click();
    await page.waitForSelector('.profileScope:has-text("cs2.exe")');
    await page.fill('#drs-limit','236');
    await page.click('#graphicsApply');
    await page.waitForSelector('#confirmActionYes');
    assert.match(await page.innerText('#careBody'),/Control Panel frame rate/);
    await page.click('#ncBack');
    assert.equal(await page.inputValue('#drs-limit'),'236');
    await page.click('#ncClear');
    await page.fill('#ncSearch','saturation');
    assert(await page.locator('#drs-saturation').isVisible());
    assert.deepEqual(await page.evaluate(()=>writes),[]);
    assert.deepEqual(errors,[]);
    console.log('PASS: all 11 Control Centre sections at both sizes, linked review, draft recovery, game load, search, zero writes');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
