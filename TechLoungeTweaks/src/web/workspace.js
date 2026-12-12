'use strict';

// Lucide icons, see Lucide-LICENSE.txt.
Object.assign(ICONS, {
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
  ['Extra Tools','Extra tools','box'], ['Debloat & Customization','Debloat & Customization','sliders-horizontal'],
  ['Boot Optimizer','Boot Optimizer','zap'], ['BIOS Info','BIOS Info','cpu'],
  ['NVIDIA Profile','NVIDIA Profile','gpu'], ['Defender','Windows Defender','shield'],
  ['Resources','Resources','wrench'], ['Virtual Machines','Virtual Machines','monitor']
];
const pageLabel = name => sections.find(item=>item[0]===name)?.[1];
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
const arrival = {duration:260, easing:'cubic-bezier(.2,.82,.3,1)'};
function enterPage(element, direction=0) {
  element.getAnimations().forEach(animation=>animation.cancel());
  if(!motionAllowed()) return;
  const offset = direction ? `translateX(${direction*15}px)` : 'translateY(7px)';
  element.animate([{opacity:direction ? .36 : 0,transform:offset},{opacity:1,transform:'none'}],arrival);
}
function markNavigation(name) {
  const route = filterFor(name)!==null ? 'Tweaks' : tools.some(([key])=>key===name) ? 'More tools' : name;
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
    document.querySelectorAll('[data-nav]').forEach(b=>b.onclick=()=>show(b.dataset.nav));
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
  if(quiet)H('scroll').getAnimations({subtree:true}).forEach(a=>a.cancel());
}
try{document.body.classList.toggle('quiet',localStorage.getItem('tl-quiet')==='true');}catch{}
syncMotion();
reduceMotion.addEventListener('change',syncMotion);
function pageTools(){
  pageShell('More tools',{text:'',crumb:''},
    `<div class="surface tool-directory">${tools.map(([key,title,symbol])=>
      `<button data-tool-page="${textEscape(key)}">${svg(symbol)}${textEscape(title)}${svg('chevron-right')}</button>`).join('')}</div>`);
  H('page-generic').querySelectorAll('[data-tool-page]').forEach(b=>b.onclick=()=>show(b.dataset.toolPage));
}
const shortCuts = [
  ['System Restore','history','Restore point','Create a backup'],
  ['Disk Cleanup','brush-cleaning','Disk cleanup','Scanning…'],
  ['Drivers','cpu','Check drivers','Scan for updates'],
  ['Networking','gauge','Speed test','Test connection']
];
function buildQuick(){
  H('quickRow').innerHTML=shortCuts.map(([route,symbol,name,sub])=>
    `<button class="shortcut" data-target="${route}"><span class="tile">${svg(symbol)}</span>
      <span>${name}<small${route==='Disk Cleanup'?' id="spaceAvailable"':''}>${sub}</small></span>${svg('arrow-up-right')}</button>`).join('');
  for(const b of H('quickRow').children)b.onclick=()=>b.dataset.target==='Networking'?openConnectionTest():show(b.dataset.target);
  paintSpace();
}
function openConnectionTest(){
  show('Networking');
  if(!NET_JOB.running && !NET_JOB.result)runNetTest();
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
const pinned = new Set((()=>{
  try {
    const saved=JSON.parse(localStorage.getItem('tl-pins'));
    if(Array.isArray(saved))return saved.filter(k=>typeof k==='string').slice(0,6);
  } catch {}
  return ['game_mode','hags','mouse_accel','context_menu'];
})());
const tweakIcon = t=>({game_mode:'gamepad-2',gamedvr:'gamepad-2',hags:'gpu',mouse_accel:'mouse-pointer-2',
  context_menu:'panels-top-left',fse:'monitor',power_throttle:'power',ultimate_power:'zap',games_task:'gauge',
  mem_integrity:'shield',vrr:'monitor',swap_effect:'app-window',pause_windows_updates:'refresh-cw'})[t.key]||t.icon||'cpu';
function changePin(key,button){
  if(!pinned.delete(key)){
    if(pinned.size>=6)return banner('Unpin a tweak first. Overview holds six.');
    pinned.add(key);
  }
  try{localStorage.setItem('tl-pins',JSON.stringify([...pinned]));}catch{}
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
  H('applyCategory').hidden=H('undoCategory').hidden=category==='All';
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
function openSearch(){
  if(document.querySelector('dialog[open], #modal.show'))return;
  const page=([route,title,icon])=>({route,title,icon});
  const tweaks=STATE.tweaks.map(t=>({title:t.name,route:filterRoute(t.category),icon:tweakIcon(t),t}));
  const categoryIcons={Performance:'gauge',Graphics:'monitor',GPU:'gpu',Networking:'net',Power:'zap',
    Advanced:'wrench',System:'cpu',Privacy:'shield','Explorer & UI':'folder'};
  const categories=STATE.cats.map(title=>{
    const children=tweaks.filter(x=>x.t.category===title);
    return {title,icon:categoryIcons[title]||'sliders-horizontal',children};
  });
  const root=[
    {...page(sections[1]),children:[{...page(sections[1]),title:'All tweaks'},...categories]},
    {title:'Tools',icon:'wrench',children:[...sections.slice(4,-2).map(page),
      {...page(sections.at(-2)),children:tools.map(page)}]},
    ...[sections[0],sections[2],sections[3],sections.at(-1)].map(page)
  ];
  searchTrail=[];
  searchInto({title:'Search tweaks and tools',children:root});
  H('searchDialog').showModal();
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
  const term=query.value.trim().toLowerCase();
  const words=term.split(/\s+/);
  const results=[];
  function collect(items){
    for(const item of items){
      const text=[item.title,item.route,item.t?.category,item.t?.desc].join(' ').toLowerCase();
      if(!term || words.every(word=>text.includes(word)))results.push(item);
      if(term && item.children)collect(item.children);
    }
  }
  collect(scope.group.children);
  if(term)results.sort((a,b)=>Number(b.title.toLowerCase().startsWith(term))-Number(a.title.toLowerCase().startsWith(term)));
  list.innerHTML=results.map(({title,icon,children,t},i)=>
    `<button data-match="${i}">${svg(icon)}<span>${textEscape(title)}</span>${children?svg('chevron-right'):t && term?`<small>${textEscape(t.category)}</small>`:''}</button>`).join('')||
    '<p>No matches. Try a different name.</p>';
  list.scrollTop=direction===-1?scope.scroll:0;
  if(direction)enterPage(list,direction);
  list.onclick=e=>{
    const button=e.target.closest('button[data-match]');
    if(!button)return;
    const item=results[+button.dataset.match];
    if(item.children){
      scope.query=query.value;
      scope.scroll=list.scrollTop;
      searchInto(item);
      return;
    }
    H('searchDialog').close();
    show(item.route);
    if(item.t){
      const sw=H('tweakGrid').querySelector(`[data-sw="${CSS.escape(item.t.key)}"]`);
      sw?.scrollIntoView({block:'center',behavior:'instant'});
      sw?.focus({preventScroll:true});
    }
  };
}
H('searchDialog').onkeydown=e=>{
  if(e.isComposing)return;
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
