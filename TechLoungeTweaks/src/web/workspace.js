'use strict';

// Lucide icons, see Lucide-LICENSE.txt.
Object.assign(ICONS, {
  'circuit':'<rect x="3" y="3" width="18" height="18" rx="3"/><rect x="7" y="7" width="5" height="5" rx="1"/><path d="M16 7v5M7 16h10"/>',
  'clock':'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  'layout-grid':'<rect width="7" height="7" x="3" y="3" rx="1" /><rect width="7" height="7" x="14" y="3" rx="1" /><rect width="7" height="7" x="14" y="14" rx="1" /><rect width="7" height="7" x="3" y="14" rx="1" />',
  'sliders-horizontal':'<path d="M10 5H3" /><path d="M12 19H3" /><path d="M14 3v4" /><path d="M16 17v4" /><path d="M21 12h-9" /><path d="M21 19h-5" /><path d="M21 5h-7" /><path d="M8 10v4" /><path d="M8 12H3" />',
  'layers':'<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z" /><path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12" /><path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17" />',
  'monitor':'<rect width="20" height="14" x="2" y="3" rx="2" /><line x1="8" x2="16" y1="21" y2="21" /><line x1="12" x2="12" y1="17" y2="21" />',
  'brush-cleaning':'<path d="m16 22-1-4" /><path d="M19 14a1 1 0 0 0 1-1v-1a2 2 0 0 0-2-2h-3a1 1 0 0 1-1-1V4a2 2 0 0 0-4 0v5a1 1 0 0 1-1 1H6a2 2 0 0 0-2 2v1a1 1 0 0 0 1 1" /><path d="M19 14H5l-1.973 6.767A1 1 0 0 0 4 22h16a1 1 0 0 0 .973-1.233z" /><path d="m8 22 1-4" />',
  'gauge':'<path d="m12 14 4-4" /><path d="M3.34 19a10 10 0 1 1 17.32 0" />',
  'boxes':'<path d="M2.97 12.92A2 2 0 0 0 2 14.63v3.24a2 2 0 0 0 .97 1.71l3 1.8a2 2 0 0 0 2.06 0L12 19v-5.5l-5-3z" /><path d="m7 16.5-4.74-2.85" /><path d="m7 16.5 5-3" /><path d="M7 16.5v5.17" /><path d="M12 13.5V19l3.97 2.38a2 2 0 0 0 2.06 0l3-1.8a2 2 0 0 0 .97-1.71v-3.24a2 2 0 0 0-.97-1.71L17 10.5z" /><path d="m17 16.5-5-3" /><path d="m17 16.5 4.74-2.85" /><path d="M17 16.5v5.17" /><path d="M7.97 4.42A2 2 0 0 0 7 6.13v4.37l5 3 5-3V6.13a2 2 0 0 0-.97-1.71l-3-1.8a2 2 0 0 0-2.06 0z" /><path d="M12 8 7.26 5.15" /><path d="m12 8 4.74-2.85" /><path d="M12 13.5V8" />',
  'history':'<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" /><path d="M3 3v5h5" /><path d="M12 7v5l4 2" />',
  'plus':'<path d="M5 12h14" /><path d="M12 5v14" />',
  'settings':'<path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915" /><circle cx="12" cy="12" r="3" />',
  'zap':'<path d="M15.914 4a1.5 1.5 0 0 0-2.474-1.561l-9 9A1.5 1.5 0 0 0 5.5 14h4.002a.5.5 0 0 1 .471.666L8.086 20a1.5 1.5 0 0 0 2.475 1.56l9-9A1.5 1.5 0 0 0 18.5 10h-3.997a.5.5 0 0 1-.472-.667z" />',
  'search':'<path d="m21 21-4.34-4.34" /><circle cx="11" cy="11" r="8" />',
  'bell':'<path d="M10.268 21a2 2 0 0 0 3.464 0" /><path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326" />',
  'arrow-up-right':'<path d="M7 7h10v10" /><path d="M7 17 17 7" />',
  'memory-stick':'<path d="M12 12v-2" /><path d="M12 18v-2" /><path d="M16 12v-2" /><path d="M16 18v-2" /><path d="M2 11h1.5" /><path d="M20 18v-2" /><path d="M20.5 11H22" /><path d="M4 18v-2" /><path d="M8 12v-2" /><path d="M8 18v-2" /><rect x="2" y="6" width="20" height="10" rx="2" />',
  'hard-drive':'<path d="M10 16h.01" /><path d="M2.212 11.577a2 2 0 0 0-.212.896V18a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-5.527a2 2 0 0 0-.212-.896L18.55 5.11A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" /><path d="M21.946 12.013H2.054" /><path d="M6 16h.01" />',
  'gamepad-2':'<line x1="6" x2="10" y1="11" y2="11" /><line x1="8" x2="8" y1="9" y2="13" /><line x1="15" x2="15.01" y1="12" y2="12" /><line x1="18" x2="18.01" y1="10" y2="10" /><path d="M17.32 5H6.68a4 4 0 0 0-3.978 3.59l-.017.152C2.604 9.416 2 14.456 2 16a3 3 0 0 0 3 3c1 0 1.5-.5 2-1l1.414-1.414A2 2 0 0 1 9.828 16h4.344a2 2 0 0 1 1.414.586L17 18c.5.5 1 1 2 1a3 3 0 0 0 3-3c0-1.545-.604-6.584-.685-7.258q-.01-.075-.017-.151A4 4 0 0 0 17.32 5" />',
  'mouse-pointer-2':'<path d="M13.97 15.76a3 3 0 0 1 1.8-1.8l5.71-2.08a1 1 0 0 0-.1-1.8l-17-7a1 1 0 0 0-1.3 1.3l7 17a1 1 0 0 0 1.86-.04z" />',
  'panels-top-left':'<rect width="18" height="18" x="3" y="3" rx="2" /><path d="M3 9h18" /><path d="M9 21V9" />',
  'app-window':'<rect x="2" y="4" width="20" height="16" rx="2" /><path d="M14 4v4" /><path d="M18 4v4" /><path d="M2 8h20" />',
  'refresh-cw':'<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" /><path d="M21 3v5h-5" /><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" /><path d="M8 16H3v5" />',
  'pin':'<path d="M12 17v5" /><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z" />',
  'chevron-right':'<path d="m9 18 6-6-6-6" />'
});

// Route names stay stable for history, background jobs and saved links.
const sections = [
  ['Home','Overview','layout-grid'], ['Tweaks','Tweaks','sliders-horizontal'],
  ['Presets','Presets','layers'], ['System Info','System info','monitor'],
  ['Disk Cleanup','Disk cleanup','brush-cleaning'], ['Drivers','Drivers','cpu'],
  ['Networking','Speed test','gauge'], ['Install Apps','Apps','boxes'],
  ['System Restore','System restore','history'], ['More tools','More tools','plus'],
  ['Settings','Settings','settings']
];
const tools = [
  ['Extra Tools','Included tools','box','OpenMouse, Driver Booster, TreeSize and more'],
  ['Debloat & Customization','Debloat & Customization','sliders-horizontal','Choose Windows features and apps to remove'],
  ['Boot Optimizer','Boot Optimizer','zap','Preview startup and shutdown changes'],
  ['BIOS Info','BIOS Info','cpu','Check firmware, Secure Boot and TPM'],
  ['Hardware Inspector','Hardware inspector','circuit','Inspect USB, PCIe, drives and display links'],
  ['NVIDIA Profile','NVIDIA Control Centre','gpu','Game profiles, G-SYNC, DLSS, HDR and benchmarks'],
  ['Defender','Windows Defender','shield','Check protection and security settings'],
  ['Resources','Windows setup & repair','wrench','Windows edition, activation, file repair and disk checks'],
  ['Virtual Machines','Virtual Machines','monitor','Choose how Windows uses virtualisation']
];
const pageLabel = name => (sections.find(item=>item[0]===name) || tools.find(item=>item[0]===name))?.[1];
const filterFor = name => name==='Tweaks' ? 'All' : name==='Network tweaks' ? 'Networking' :
  name!=='Networking' && STATE.cats.includes(name) ? name : null;
const filterRoute = category => category==='All' ? 'Tweaks' : category==='Networking' ? 'Network tweaks' : category;
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
// Mirror only the saved switch. Windows controls its own animation preference.
let trayMotionWrite = Promise.resolve();
function syncTrayMotion(){
  if(!window.pywebview?.api?.companion_motion)return;
  trayMotionWrite=trayMotionWrite.then(()=>api('companion_motion',document.body.classList.contains('quiet')));
}
const motionAllowed = () => !document.hidden && !reduceMotion.matches && !document.body.classList.contains('quiet');
const arrival = {duration:210, easing:'cubic-bezier(.2,.82,.3,1)'};
const arrivals = new WeakMap();
function enterPage(element, direction=0) {
  const previous=arrivals.get(element);
  const running=previous?.playState==='running';
  if (running && !direction && motionAllowed()) return;
  const start=running?getComputedStyle(element):null;
  const first=start?{opacity:start.opacity,transform:start.transform}:{
    opacity:direction ? .55 : .7,
    transform:direction ? `translateX(${direction*10}px)` : 'translateY(5px)'
  };
  previous?.cancel();
  if(!motionAllowed()) return;
  arrivals.set(element,element.animate([first,{opacity:1,transform:'none'}],arrival));
}
function markNavigation(name) {
  const child = tools.some(([key])=>key===name);
  H('toolBack').hidden=!child;
  const route = filterFor(name)!==null ? 'Tweaks' : child ? 'More tools' : name;
  for(const link of document.querySelectorAll('[data-nav]')){
    const active = link.dataset.nav===route;
    link.classList.toggle('active',active);
    if(active) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
}
function navItem([key,title,symbol]){
  return `<button class="nav" data-nav="${textEscape(key)}" title="${textEscape(title)}" aria-label="${textEscape(title)}">${svg(symbol)}<span>${textEscape(title)}</span></button>`;
}
function buildNav(){
  if(!H('navlist').children.length){
    H('navlist').innerHTML=sections.slice(0,4).map(navItem).join('')+'<div class="kicker">Tools</div>'+sections.slice(4,-1).map(navItem).join('');
    H('settingsLink').innerHTML=navItem(sections.at(-1));
    document.querySelectorAll('[data-nav]').forEach(b=>b.onclick=()=>{
      if (STATE.page!==b.dataset.nav) show(b.dataset.nav);
    });
    H('toolBack').innerHTML=svg('arrow');
    H('toolBack').onclick=()=>{
      const current=STATE.page;
      show('More tools');
      document.querySelector(`[data-tool-page="${current}"]`)?.focus();
    };
    H('find').innerHTML=svg('search')+'<span>Search tweaks and tools</span><kbd>Ctrl K</kbd>';
    H('updatesButton').insertAdjacentHTML('afterbegin',svg('bell'));
    H('dialIcon').innerHTML=svg('gauge');
    const presetIcons={recommended:'sliders-horizontal',all:'layers',defaults:'refresh-cw',revert:'history'};
    H('presetsList').querySelectorAll('[data-bulk]').forEach(b=>{
      b.insertAdjacentHTML('afterbegin',svg(presetIcons[b.dataset.bulk]));
      b.querySelector('.preset-action').insertAdjacentHTML('beforeend',svg('arrow'));
    });
    H('find').onclick=openSearch;
    H('query').oninput=()=>searchResults();
    H('searchIcon').innerHTML=svg('search');
    H('searchBack').innerHTML=svg('arrow');
    H('searchBack').onclick=searchBack;
    H('colours').innerHTML=THEMES.map(([name,from,to])=>
      `<button aria-label="${name} theme" title="${name}" data-colour="${name}" style="background:linear-gradient(135deg,${from},${to})">${svg('check')}</button>`).join('');
    for(const b of H('colours').children)b.onclick=()=>applyTheme(b.dataset.colour);
    syncTrayMotion();
    H('reduce').onclick=()=>{
      const quiet=document.body.classList.toggle('quiet');
      try { localStorage.setItem('tl-quiet',String(quiet)); } catch {}
      syncMotion();
      syncTrayMotion();
    };
  }
  markNavigation(STATE.page);
}
function syncMotion(){
  const quiet = reduceMotion.matches || document.body.classList.contains('quiet');
  H('reduce').disabled=reduceMotion.matches;
  H('reduce').classList.toggle('on',quiet);
  H('reduce').setAttribute('aria-checked',String(quiet));
  if(quiet)finishTransitions();
}
function finishTransitions(){
  // Finish pending close callbacks and leave looping indicators to CSS.
  for (const a of document.getAnimations()) {
    if (Number.isFinite(a.effect?.getComputedTiming().endTime) && a.playbackRate) a.finish();
  }
}
document.addEventListener('visibilitychange',()=>{ if(document.hidden)finishTransitions(); });
try{document.body.classList.toggle('quiet',localStorage.getItem('tl-quiet')==='true');}catch{}
syncMotion();
reduceMotion.addEventListener('change',syncMotion);
function pageTools(){
  pageShell('More tools',{text:'',crumb:''},
    `<div class="tool-directory">${tools.map(([key,title,symbol,detail])=>
      `<button data-tool-page="${textEscape(key)}"><span class="utility-icon">${svg(symbol)}</span>
      <span>${textEscape(title)}<small>${textEscape(detail)}</small></span>${svg('chevron-right')}</button>`).join('')}</div>`);
  H('page-generic').querySelectorAll('[data-tool-page]').forEach(b=>b.onclick=()=>show(b.dataset.toolPage));
}
const shortCuts = [
  ['System Restore','history','System restore','Create a point'],
  ['Disk Cleanup','brush-cleaning','Disk cleanup','Scanning…'],
  ['Drivers','cpu','Drivers','View updates'],
  ['Networking','gauge','Speed test','Start 30s test']
];
function buildQuick(){
  H('quickRow').innerHTML=shortCuts.map(([route,symbol,name,sub])=>
    `<button class="shortcut" data-target="${route}"><span class="tile">${svg(symbol)}</span>
      <span>${name}<small${route==='Disk Cleanup'?' id="spaceAvailable"':''}>${sub}</small></span>${svg('arrow-up-right')}</button>`).join('');
  for(const b of H('quickRow').children)b.onclick=()=>{
    if(b.dataset.target==='Networking')return openConnectionTest();
    if(b.dataset.target==='Disk Cleanup')return openCleanup();
    show(b.dataset.target);

  };
  paintSpace();
}
async function openConnectionTest(){
  show('Networking');
  const button=H('netRun');
  const {choice}=await NET_JOB.choiceReady;
  if(button?.isConnected && STATE.page==='Networking' && !NET_JOB.running && !NET_JOB.result &&
     (choice==='ookla' || choice==='builtin'))runNetTest();
}
function syncSpeedShortcut(){
  const label=H('quickRow').querySelector('[data-target="Networking"] small');
  if(label)label.textContent=NET_JOB.running?'View progress':NET_JOB.result?'View results':'Start 30s test';
}
function renderSpecs(specs){
  if(!specs || typeof specs!=='object')return;
  STATE.specs=specs;
  const labels={CPU:['cpu','Processor'],Graphics:['gpu','Graphics'],GPU:['gpu','Graphics'],Memory:['memory-stick','Memory'],
    Storage:['hard-drive','Storage'],Windows:['monitor','Operating system'],OS:['monitor','Operating system']};
  let entries=Object.entries(specs);
  if(entries.length>5)entries=entries.filter(([key])=>key!=='Motherboard');
  H('specs').innerHTML=entries.slice(0,5).map(([key,value])=>{
    const [symbol,label]=labels[key]||['info',key];
    return `<div class="specrow">${svg(symbol)}<span>${textEscape(label)}</span><b title="${textEscape(value)}">${textEscape(value)}</b></div>`;
  }).join('');
}
const pinned = new Set(['game_mode','hags','mouse_accel','context_menu']);
function restoreWorkspacePreferences(prefs){
  if(typeof prefs?.['tl-quiet']==='boolean'){
    document.body.classList.toggle('quiet',prefs['tl-quiet']);
    syncMotion();
  }
  const saved=dashboardList('tl-pins',prefs);
  if(saved){
    pinned.clear();
    saved.filter(k=>typeof k==='string').slice(0,6).forEach(k=>pinned.add(k));
  }
}
const tweakIcon = t=>({game_mode:'gamepad-2',gamedvr:'gamepad-2',hags:'gpu',mouse_accel:'mouse-pointer-2',
  context_menu:'panels-top-left',fse:'monitor',power_throttle:'power',ultimate_power:'zap',games_task:'gauge',
  mem_integrity:'shield',vrr:'monitor',swap_effect:'app-window',pause_windows_updates:'refresh-cw'})[t.key]||t.icon||'cpu';
function changePin(key,button){
  if(!pinned.delete(key)){
    if(pinned.size>=6)return banner('Unpin a tweak first. Overview holds six.');
    pinned.add(key);
  }
  try{localStorage.setItem('tl-pins',JSON.stringify([...pinned]));}catch{}
  shareDashboardList('tl-pins',[...pinned]);
  button.setAttribute('aria-pressed',String(pinned.has(key)));
  button.title=pinned.has(key)?'Unpin':'Pin to Overview';
  updateWorkspace();
}
function switchButton(t,attribute){
  return `<button class="sw${t.applied?' on':''}" ${attribute}="${textEscape(t.key)}" role="switch" aria-checked="${t.applied===true}" aria-label="${textEscape(t.name)}"></button>`;
}
function updateWorkspace(){
  const list=H('pins');
  const items=[...pinned].map(key=>STATE.tweaks.find(t=>t.key===key)).filter(Boolean);
  const signature=JSON.stringify(items.map(t=>[t.key,t.name]));
  if(list.dataset.items!==signature){
    list.dataset.items=signature;
    list.innerHTML=items.map(t=>`<div class="pin-row">${svg(tweakIcon(t))}<span>${textEscape(t.name)}</span>
      ${switchButton(t,'data-pinned')}</div>`).join('')||'<p>Pin a switch from Tweaks to see it here.</p>';
    list.querySelectorAll('[data-pinned]').forEach(b=>b.onclick=()=>setToggle(b.dataset.pinned));
  }
  for(const b of list.querySelectorAll('[data-pinned]')){
    const t=items.find(t=>t.key===b.dataset.pinned);
    b.disabled=BULK_BUSY;
    b.classList.toggle('on',!!t.applied);
    b.setAttribute('aria-checked',String(t.applied===true));
    b.setAttribute('aria-busy',String(!!INFLIGHT[t.key]));
    b.title=t.applied==null?'Status unknown. Rescan in Tweaks.':t.warning||t.name;
  }
  const category=filterFor(STATE.page);
  if(category!==null){
    const subset=category==='All'?STATE.tweaks:filterItems(category);
    H('catCount').textContent=`${subset.filter(t=>t.applied===true).length} of ${subset.length} applied`;
    const first=categoryQueue.keys().next().value;
    const current=category===first, queued=!current && categoryQueue.has(category);
    const apply=H('applyCategory'), undo=H('undoCategory');
    apply.hidden=undo.hidden=category==='All';
    apply.disabled=current || queued || (BULK_BUSY && !first) || !subset.length;
    undo.disabled=apply.disabled && !queued;
    H('categoryScan').disabled=BULK_BUSY || !!Object.keys(INFLIGHT).length;
    apply.textContent=current ? (categoryQueue.get(category)?'Applying…':'Reverting…') :
      queued ? (categoryQueue.get(category)?'Apply queued':'Revert queued') : 'Apply category';
    undo.textContent=queued?'Cancel queued':'Revert category';
    H('categoryStatus').textContent=first ? first+' in progress'+
      (categoryQueue.size>1?' · '+(categoryQueue.size-1)+' queued':'') :
      category==='System' ? 'Leaves Windows Update alone' : category==='All' ? '' : category;
  }
}
function filterItems(category){
  if(category!=='All')return STATE.tweaks.filter(t=>t.category===category);
  return [...STATE.tweaks].sort((a,b)=>STATE.cats.indexOf(a.category)-STATE.cats.indexOf(b.category));
}
// Keep each row for the lifetime of its tweak. A fresh scan replaces the
// objects, so old descriptions and warnings become eligible for collection.
const tweakRows = new WeakMap();
function renderTweaks(category,previous=null){
  const tabs=['All',...STATE.cats];
  const filters=H('filters');
  const signature=JSON.stringify(tabs);
  if(filters.dataset.tabs!==signature){
    filters.dataset.tabs=signature;
    filters.innerHTML=tabs.map(cat=>`<button data-filter="${textEscape(cat)}"><i></i>${textEscape(cat)}</button>`).join('');
    filters.querySelectorAll('button').forEach(b=>b.onclick=()=>{
      if(b.getAttribute('aria-pressed')!=='true')show(filterRoute(b.dataset.filter));
    });
  }
  const before=filters.querySelector('[aria-pressed="true"]');
  const source=before?.querySelector('i').getBoundingClientRect();
  for(const b of filters.children)b.setAttribute('aria-pressed',String(b.dataset.filter===category));
  const next=filters.querySelector('[aria-pressed="true"]');
  if(previous!==null && previous!==category && next && source && motionAllowed()){
    const fill=next.querySelector('i');
    filters.getAnimations({subtree:true}).filter(a=>a.effect.target.tagName==='I').forEach(a=>a.cancel());
    const rect=fill.getBoundingClientRect();
    fill.animate([{transform:`translate(${source.left-rect.left}px,${source.top-rect.top}px) scaleX(${source.width/rect.width})`},{transform:'none'}],arrival);
    enterPage(H('tweakGrid').parentElement,Math.sign(tabs.indexOf(category)-tabs.indexOf(previous)));
  }
  H('filterName').textContent=category==='All'?'All tweaks':category;
  const items=filterItems(category);
  const grid=H('tweakGrid');
  if(items.length)grid.replaceChildren(...items.map(tweakRow));
  else grid.innerHTML='<p>Checking your tweaks…</p>';
  updateWorkspace();
}
function tweakRow(t){
  let row=tweakRows.get(t);
  if(!row){
    row=document.createElement('div');
    row.className='card tweak';
    row.dataset.key=t.key;
    row.innerHTML=`${svg(tweakIcon(t))}
       <div class="tweak-copy"><h3>${textEscape(t.name)}</h3>
         <div class="desc">${textEscape(t.desc)}${t.restart?' Requires a restart.':''}</div>
         ${t.warning?`<div class="risk">${textEscape(t.warning)}</div>`:''}
         <span class="badge"></span>
       </div>
       <button class="pin" title="${pinned.has(t.key)?'Unpin':'Pin to Overview'}" aria-pressed="${pinned.has(t.key)}" aria-label="Pin ${textEscape(t.name)}">${svg('pin')}</button>
       ${switchButton(t,'data-sw')}`;
    row.querySelector('.pin').onclick=e=>changePin(row.dataset.key,e.currentTarget);
    row.querySelector('.sw').onclick=()=>setToggle(row.dataset.key);
    tweakRows.set(t,row);
  }
  paintTweakRow(t,row);
  return row;
}
// Browse a small set of destinations. Typing searches every descendant.
let searchTrail=[];
const taskWords = {
  Home:'home dashboard',
  Tweaks:'windows settings',
  'Disk Cleanup':'free up space clean junk files temporary temp empty recycle bin disk storage',
  'System Restore':'create save restore point backup undo roll back recover',
  'System Info':'computer specs hardware pc',
  'Install Apps':'install applications app downloads',
  Drivers:'driver device uninstall bluetooth network audio sound',
  Networking:'internet download upload speed wifi ping latency bufferbloat bandwidth network',
  Settings:'change theme colour color appearance accent reduce motion animations dark light',
  Resources:'resources repair windows setup change windows version edition activation activate mas',
  'Extra Tools':'extra tools utilities',
  'Boot Optimizer':'edit startup settings shutdown',
  'Hardware Inspector':'plugged hardware inspector usb nvme sata motherboard ports pcie lanes slow links ram memory monitor display hz refresh rate network drive health battery bluetooth dropouts device tree fleet',
  'BIOS Info':'firmware boot tpm'
};
function searchText(value){
  return value.toLowerCase().replace(/wi[- ]?fi/g,'wifi').replace(/\bturn off\b/g,'disable')
    .replace(/[^a-z0-9]+/g,' ').trim();
}
function matchScore(item,term,words){
  const name=searchText(item.title);
  if(name===term || item.aliases?.includes(term))return 6;
  const title=name.split(' ');
  if(words.every(w=>title.includes(w)))return 5;
  if(name.startsWith(term))return 4;
  if(words.every(w=>title.some(t=>t.startsWith(w))))return 3;
  const tokens=searchText([name,item.keywords,item.context].join(' ')).split(' ');
  if(words.every(w=>tokens.includes(w)))return item.t?1:2;
  return words.every(w=>tokens.some(t=>t.startsWith(w)))?1:0;
}
function openSearch(){
  if(document.querySelector('dialog[open], #modal.show'))return;
  const destination=([route,title,icon])=>({route,title,icon,keywords:taskWords[route]});
  const page=key=>destination(sections.find(row=>row[0]===key));
  const tweaks=STATE.tweaks.map(t=>({title:t.name,route:filterRoute(t.category),icon:tweakIcon(t),context:t.category,keywords:t.desc,t}));
  const categoryIcons={Performance:'gauge',Graphics:'monitor',GPU:'gpu',Networking:'net',Power:'zap',
    Advanced:'wrench',System:'cpu',Privacy:'shield','Explorer & UI':'folder'};
  const categories=STATE.cats.map(title=>({
    title,icon:categoryIcons[title]||'sliders-horizontal',children:tweaks.filter(x=>x.t.category===title)
  }));
  const included=EXTRA_TOOLS.map(tool=>({
    title:tool.name,route:'Extra Tools',icon:tool.icon,context:pageLabel('Extra Tools'),tool:tool.id,
    keywords:tool.id+' '+(tool.id==='bcu'?'uninstall installed apps remove programs':tool.id==='openmouse'?'open mouse sensitivity':tool.text)
  }));
  const repairs=RES.map(([id,title,desc,icon])=>({
    title,route:'Resources',icon,context:'Repair tools',repair:id,keywords:id+' '+desc
  }));
  const hardware=Object.entries({
    CPU:'processor',Mainboard:'motherboard',Memory:'ram',Graphics:'graphics card',
    Storage:'ssd hdd hard drive',Network:'network adapter',Windows:'operating system'
  }).map(([section,words])=>({...page('System Info'),title:section,context:'System info',keywords:words,aliases:[words],section}));
  const apps={...page('Install Apps'),aliases:['app'],children:[{...page('Install Apps'),title:'Browse apps'}]};
  const root={title:'Search tweaks and tools',more:hardware,children:[
    {...page('Tweaks'),children:[{...page('Tweaks'),title:'All tweaks'},...categories]},
    {title:'Tools',icon:'wrench',children:[
      {...page('Disk Cleanup'),aliases:['bin'],cleanup:'cleanStandard',more:[
        {title:'Advanced cleanup',route:'Disk Cleanup',context:'Disk cleanup',icon:'brush-cleaning',cleanup:'cleanAdvanced',
          keywords:'graphics shader browser caches clear cache Discord developer DirectX NVIDIA apps Chrome Edge'},
        {title:'Windows and folder compression',route:'Disk Cleanup',context:'Disk cleanup',icon:'folder',cleanup:'cleanCompression',
          keywords:'compact OS Windows compress folders LZX XPRESS4K undo uncompress decompress'},
        {title:'Reduce Memory and automatic DWM cleanup',route:'Disk Cleanup',context:'Disk cleanup',icon:'cpu',cleanup:'memoryOptions',
          keywords:'desktop right click idle automatic memory settings RAM working set available standby list result'}
      ]},...['Drivers','Networking','System Restore'].map(page),
      {...page('More tools'),children:tools.map(destination),more:[...included,...repairs]},
      {title:'Driver updates',route:'Drivers',icon:'cpu',view:'driverSearch',keywords:'wifi update drivers'},
      {title:'Graphics drivers',route:'Drivers',icon:'gpu',view:'showGraphics',keywords:'graphics driver nvidia amd intel gpu'},
      {title:'Ignored drivers',route:'Drivers',icon:'cpu',view:'showIgnored',keywords:'restore hidden ignored drivers'}
    ]},
    apps,...['Home','Presets','System Info','Settings'].map(page),
    {title:'PC status',route:'Home',icon:'shield',care:'health',aliases:['system health'],keywords:'health restart problems checks temperatures cpu gpu ram memory usage'},
    {title:'Undo changes',route:'Home',icon:'history',care:'history',keywords:'maintenance revert restore session changes tweaks'},
    {title:'Activity',route:'Home',icon:'clock',care:'activity',keywords:'history past actions driver updates cleanup'},
    {title:'App updates',icon:'refresh-cw',aliases:['update','updates'],keywords:'update app tools software tech lounge tweaks',updates:true}
  ]};
  function addApps(cat){
    apps.children.push(...cat.groups.map(group=>({title:group,route:'Install Apps',icon:'boxes',context:'Apps',group})));
    for (const app of cat.apps) apps.children.push({
      title:app.name,route:'Install Apps',icon:'box',context:app.group,keywords:'install '+app.id,group:app.group,app
    });
  }
  if(APPCACHE)addApps(APPCACHE);
  else getAppCatalog().then(cat=>{
    if(!cat || !H('searchDialog').open || searchTrail[0]?.group!==root)return;
    addApps(cat);
    if((searchTrail.at(-1).group===apps || H('query').value) && document.activeElement===H('query'))searchResults();
  });
  searchTrail=[];
  searchInto(root);
  H('searchDialog').showModal();
}
function focusSearchTarget(el){
  if(!el)return;
  el.tabIndex=-1;
  el.classList.add('search-target');
  el.scrollIntoView({block:'center',behavior:'instant'});
  el.focus({preventScroll:true});
}
function openMatch(item){
  H('searchDialog').close();
  if(item.updates)return openUpdates();
  if(item.care)return openMaintenance(item.care);
  if(item.cleanup)return openCleanup(item.cleanup);
  if(item.section){
    if(STATE.page==='System Info'){
      const tab=document.querySelector(`[data-sec="${item.section}"]`);
      if(tab){tab.click();tab.focus();}
      else if(!H('sysTabs').childElementCount)SYS_SEC=item.section;
      return;
    }
    SYS_SEC=item.section;
  }
  show(item.route);
  if(item.t){
    const sw=H('tweakGrid').querySelector(`[data-sw="${CSS.escape(item.t.key)}"]`);
    sw?.scrollIntoView({block:'center',behavior:'instant'});
    sw?.focus({preventScroll:true});
  }else if(item.group){
    const tab=document.querySelector(`[data-app-category="${CSS.escape(item.group)}"]`);
    tab?.click();
    if(item.app)focusSearchTarget(document.querySelector(`[data-app="${CSS.escape(item.app.id)}"]`));
    else tab?.focus();
  }else if(item.tool){
    focusSearchTarget(document.querySelector(`[data-extra-tool="${CSS.escape(item.tool)}"]`)?.closest('.extra-tool'));
  }else if(item.repair){
    focusSearchTarget(document.querySelector(`[data-res="${item.repair}"]`)?.closest('.repair-list>div'));
  }else if(item.view){
    const target=H(item.view);
    if (target.getAttribute('aria-expanded')==='false') target.click();
    target.focus();
    target.scrollIntoView({block:'nearest'});
  }
}
function searchInto(group){
  searchTrail.push({group,query:'',scroll:0});
  searchResults(searchTrail.length===1 ? 0 : 1);
}
function searchBack(){
  if(searchTrail.length<2)return;
  searchTrail.pop();
  searchResults(-1);
}
function searchResults(direction){
  const scope=searchTrail.at(-1), query=H('query'), list=H('matches');
  const nested=searchTrail.length>1;
  if(direction!==undefined){
    query.value=scope.query;
    query.placeholder=nested?'Search in '+scope.group.title:scope.group.title;
    query.setAttribute('aria-label',query.placeholder);
    H('searchBack').hidden=!nested;
    H('searchIcon').hidden=nested;
    query.focus({preventScroll:true});
  }
  const term=searchText(query.value);
  const words=term.split(' ').filter(word=>!['how','to','my','the','i','do','a','an','pc'].includes(word));
  if(term && !words.length)words.push(term);
  const results=[];
  function collect(group){
    const rows=group.children || [];
    for(const item of (term && group.more ? [...rows,...group.more] : rows)){
      if(!term)results.push(item);
      else{
        const score=matchScore(item,term,words);
        if(score)results.push({...item,score});
        if(item.children || item.more)collect(item);
      }
    }
  }
  collect(scope.group);
  if(term)results.sort((a,b)=>b.score-a.score);
  H('matchCount').textContent=term
    ? `${results.length} ${results.length===1?'result':'results'}`
    : nested?scope.group.title:'All sections';
  list.innerHTML=results.map(({title,icon,children,context},i)=>
    `<button data-match="${i}">${svg(icon)}<span>${textEscape(title)}</span>${children?svg('chevron-right'):context && term?`<small>${textEscape(context)}</small>`:''}</button>`).join('')||
    (nested?'<p>No matches in this section.</p><button data-everywhere>Search everywhere</button>':'<p>No matches. Try an app, a tool or a task like “free up space”.</p>');
  list.scrollTop=direction===-1?scope.scroll:0;
  if(direction)enterPage(list,direction);
  list.onclick=e=>{
    if(e.target.closest('[data-everywhere]')){
      searchTrail.length=1;
      searchTrail[0].query=query.value;
      searchTrail[0].scroll=0;
      searchResults(-1);
      return;
    }
    const button=e.target.closest('button[data-match]');
    if(!button)return;
    const item=results[+button.dataset.match];
    if(item.children){
      scope.query=query.value;
      scope.scroll=list.scrollTop;
      searchInto(item);
      return;
    }
    openMatch(item);
  };
}
H('searchDialog').onkeydown=e=>{
  if(e.isComposing)return;
  if(e.key==='Escape'){
    // A native search input consumes the first Escape when it has text.
    e.preventDefault();
    H('searchDialog').close();
    return;
  }
  if((e.key==='Backspace' && !H('query').value) || (e.key==='ArrowLeft' && e.altKey)){
    e.preventDefault();searchBack();return;
  }
  if(e.key==='Enter' && e.target===H('query')){e.preventDefault();H('matches').querySelector('button')?.click();}
  if(['ArrowDown','ArrowUp'].includes(e.key)){
    e.preventDefault();
    const rows=[H('query'),...H('matches').querySelectorAll('button')];
    rows[(rows.indexOf(e.target)+(e.key==='ArrowDown'?1:-1)+rows.length)%rows.length].focus();
  }
};
document.addEventListener('keydown',e=>{
  if(e.ctrlKey && e.key.toLowerCase()==='k'){e.preventDefault();openSearch();}
});
