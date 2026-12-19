const {chromium}=require(process.env.PW || 'playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const path=require('node:path');

async function checkRecommended(page,applied){
  await page.evaluate(count=>{
    STATE.tweaks=Lunar.keys.map((key,i)=>({
      key,category:'Performance',name:'Disable Ink & Typing Collection',applied:i<count
    }));
    Lunar.status();
  },applied);
  await page.locator('#bulkRow .recommended').click();
  const dialog=page.locator('#recommendDialog');
  const fit=await dialog.evaluate(d=>{
    const r=d.getBoundingClientRect();
    const inside=r.x>=0 && r.y>=0 && r.right<=innerWidth && r.bottom<=innerHeight;
    const elements=[...d.querySelectorAll('button,h2,li,p')];
    const clipped=elements.filter(el=>{
      const b=el.getBoundingClientRect();
      return !b.height || b.x<r.x || b.y<r.y || b.right>r.right || b.bottom>r.bottom;
    });
    return {inside,clipped:clipped.map(el=>el.innerText),width:d.scrollWidth-d.clientWidth,
      height:d.scrollHeight-d.clientHeight,items:d.querySelectorAll('li').length,buttons:d.querySelectorAll('button').length};
  });
  assert.deepEqual(fit,{inside:true,clipped:[],width:0,height:0,items:applied===11?0:5,buttons:applied===11?2:3},
    JSON.stringify({viewport:page.viewportSize(),applied,fit}));
  await page.keyboard.press('Escape');
  assert(await dialog.isHidden());
}

async function checkPages(page){
  await page.keyboard.press('Control+k');
  const matches=page.locator('#searchDialog .view-pager');
  await matches.waitFor({state:'visible'});
  await page.keyboard.press('PageDown');
  assert.match(await matches.innerText(),/^2 \/ /);
  assert(await page.evaluate(()=>{
    const row=document.activeElement;
    return row.matches('#matches [data-match]') && row.getBoundingClientRect().top>=H('matches').getBoundingClientRect().top;
  }),'The search result focused by Page Down must be on screen');
  await page.keyboard.press('Escape');
  await page.evaluate(()=>{
    STATE.tweaks=Array.from({length:25},(_,i)=>({
      key:'example'+i,name:'Switch '+i,category:'Performance',icon:'bolt',desc:'Test setting',applied:false
    }));
    show('Performance');
  });
  const pager=page.locator('#pagehead .view-pager');
  await pager.waitFor({state:'visible'});
  const next=pager.getByRole('button',{name:'Next page'});
  const seen=new Set();
  for(let i=0;i<26;i++){
    const names=await page.evaluate(()=>{
      const view=H('scroll'), rect=view.getBoundingClientRect();
      const bottom=rect.bottom-parseFloat(view.style.getPropertyValue('--page-trim'));
      return [...view.querySelectorAll('#tweakGrid [data-sw]')].filter(el=>{
        const b=el.getBoundingClientRect();
        return b.top>=rect.top && b.bottom<=bottom && b.right<=rect.right &&
          document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)?.closest('[data-sw]')===el;
      }).map(el=>el.dataset.sw);
    });
    names.forEach(name=>seen.add(name));
    if(await next.isDisabled())break;
    await next.click();
  }
  assert.equal(seen.size,25,'Each switch must be reachable in full by paging');
  const last=page.locator('#tweakGrid [data-sw]').last();
  await last.focus();
  await page.setViewportSize({width:1000,height:650});
  await page.waitForTimeout(100);
  await page.waitForFunction(()=>{
    const el=H('tweakGrid').querySelector('[data-sw="example24"]'), b=el.getBoundingClientRect();
    return document.activeElement===el && document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)?.closest('[data-sw]')===el;
  });
  const current=()=>pager.locator('[role="status"]').evaluate(el=>parseInt(el.textContent,10));
  const afterResize=await current();
  await page.keyboard.press('PageUp');
  assert.equal(await current(),afterResize-1);
  await page.keyboard.press('PageDown');
  assert.equal(await current(),afterResize);
  const view=page.locator('#scroll');
  const top=await view.evaluate(el=>el.scrollTop);
  await page.mouse.move(600,310);
  await page.mouse.wheel(0,-600);
  await page.waitForTimeout(100);
  assert.equal(await view.evaluate(el=>el.scrollTop),top,'Wheel must not leave rows partially visible');
}

(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME});
  try{
    const errors=[];
    for(const scale of [1,1.25,1.5,2]){
      const page=await browser.newPage({deviceScaleFactor:scale,reducedMotion:'reduce'});
      page.on('pageerror',e=>errors.push(e.message));
      await page.addInitScript(()=>{
        window.resizeCalls=[];
        window.pywebview={api:{
          init:async()=>{
            if(document.readyState!=='complete')await new Promise(r=>window.addEventListener('load',r,{once:true}));
            return {tweaks:[],categories:['Performance'],admin:true,specs:{CPU:'Example CPU'},scanning:false};
          },
          reveal:async()=>true,
          start_resize:async edge=>{resizeCalls.push(edge);return true;}
        }};
      });
      await page.goto(pathToFileURL(path.resolve(__dirname,'../src/web/index.html')).href);
      await page.waitForFunction(()=>document.body.classList.contains('launch-ready'),null,{timeout:5000});
      for(const [width,height] of [[1380,900],[1366,768],[940,640],[940,526],[768,531],[768,512],[640,420],[640,360]]){
        await page.setViewportSize({width,height});
        await page.waitForTimeout(70);
        for(const sel of ['#shell','#body','#main','#scroll','#navlist']){
          const d=await page.locator(sel).evaluate(e=>({w:e.clientWidth,sw:e.scrollWidth,h:e.clientHeight,sh:e.scrollHeight}));
          assert(d.sw<=d.w+1,`${sel} horizontal overflow at ${width}: ${JSON.stringify(d)}`);
          if(sel==='#navlist')assert(d.sh<=d.h+1,`Sidebar overflow ${width} × ${height}`);
        }
        for(const applied of [0,10,11])await checkRecommended(page,applied);
      }
      await checkPages(page);
      const edges=['n','s','e','w','ne','nw','se','sw'];
      for(const edge of edges)await page.locator('.resize-'+edge).dispatchEvent('pointerdown',{button:0});
      assert.deepEqual(await page.evaluate(()=>resizeCalls),edges);
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log('PASS: eight viewports, four display scales, all Recommended states, paging, keyboard focus and eight resize grips.');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
