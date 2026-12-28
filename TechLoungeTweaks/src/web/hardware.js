
'use strict';

const Hardware=(()=>{
  const views=['Devices','Tree','Board','History','Leftovers','Fleet','Settings'];
  const issues=['issue','driver','slow'];
  const labels={issue:'Review',driver:'No driver',slow:'Below max',full:'At max',info:'Details',free:'Available'};
  const icons={USB:'zap',Display:'monitor',PCIe:'cpu',Storage:'hard-drive',Memory:'memory-stick',Board:'circuit',Network:'net',Bluetooth:'bluetooth',Audio:'audio',HID:'mouse-pointer-2'};
  let state, page, pending, queued=false, dirty=false;
  const escape=v=>textEscape(v);
  const call=(...args)=>api('hardware',...args);
  // Native calls run on separate threads. Keep watcher registration and teardown
  // ordered across a quick leave and reopen without blocking navigation.
  let lifecycle=Promise.resolve();
  function watch(action){
    const request=lifecycle.then(()=>call(action));
    lifecycle=request.then(()=>{},()=>{});
    return request;
  }
  const stamp=time=>new Date(time*1000).toLocaleString('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit'});
  const active=()=>page?.isConnected && STATE.page==='Hardware Inspector';
  const showStatus=s=>{if(active())H('hwStatus').textContent=s;};
  const name=r=>r.alias||r.name;
  const button=(id,text,icon='')=>`<button class="btn ghost" id="${id}">${icon?svg(icon):''}${text}</button>`;
  const tag=r=>`<span class="hwTag ${r.state==='info'?'hwInfoState':r.state}">${labels[r.state]||'Details'}</span>`;
  function open(view='Devices'){
    pageShell('Hardware inspector',{crumb:'More tools › Hardware inspector'},`
      <section id="hardware">
        <div class="hwHead"><div class="hwTabs segments" role="group" aria-label="Hardware views">
          ${views.map(v=>`<button data-hwtab="${v}">${v}</button>`).join('')}
        </div>${button('hwRefresh','Scan','refresh-cw')}</div>
        <div id="hwMetrics" class="surface" role="group" aria-label="Connection filters"></div>
        <div class="hwSub"><span id="hwStatus" role="status">Reading local hardware…</span><span id="hwLive"></span></div>
        <section id="hwContent"></section>
      </section>`);
    page=H('hardware');
    state={view:views.includes(view)?view:'Devices',filter:'devices',query:'',bus:'',system:false,mode:'List',picked:'',offset:0,historyOffset:0};
    page.querySelectorAll('[data-hwtab]').forEach(b=>b.onclick=()=>tab(b.dataset.hwtab));
    H('hwRefresh').onclick=()=>scan('refresh');
    scan('open');
  }
  function leave(){
    page?.remove();
    page=null;state=null;pending=null;queued=dirty=false;
    watch('leave');
  }
  async function scan(action){
    if(!active())return;
    if(pending===page){queued=true;return;}
    const at=page;
    pending=page;dirty=false;
    H('hwRefresh').disabled=true;
    showStatus('Reading local hardware…');
    const report=await watch(action);
    if(at!==page||!active())return;
    pending=null;
    H('hwRefresh').disabled=false;
    if(!Array.isArray(report?.rows)){
      showStatus(report?.error||'Couldn’t read hardware. Try Scan again.');
      return;
    }
    state.report=report;
    state.byId=new Map(report.rows.map(r=>[r.id,r]));
    state.offline=null;
    H('hwLive').innerHTML=report.live?'<i></i> Watching device changes':'Manual scans';
    showStatus(`${stamp(report.time)} · ${report.ms} ms${report.warnings.length?' · '+report.warnings.join(' '):''}`);
    if(['Devices','Tree','Board'].includes(state.view) && H('hwList')){
      connections();
      if(state.view==='Board'){
        const map=page.querySelector('.hwMap');
        const wasOpen=map.open;
        map.outerHTML=boardMap(report.rows);
        page.querySelector('.hwMap').open=wasOpen;
        wireMap(state);
      }
      metrics(); list();
    }else if(state.view==='Settings'&&H('hwSettings'))metrics();
    else if(state.view==='Fleet'&&H('hwFolder'))metrics();
    else render();
    if(queued){queued=false;scan('changed');}
  }
  function changed(){
    if(!active())return;
    if(document.hidden || H('shell').inert){dirty=true;return;}
    scan('changed');
  }
  document.addEventListener('focusin',()=>{if(dirty&&active()&&!H('shell').inert&&!document.hidden)changed();});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&dirty)changed();});
  document.addEventListener('keydown',e=>{
    if(!active()||H('shell').inert||document.querySelector('dialog[open], #modal.show'))return;
    if(e.key==='F5'){
      e.preventDefault();if(!e.repeat)scan('refresh');
    }else if(e.ctrlKey&&e.key===','){
      e.preventDefault();if(!e.repeat)tab('Settings');
    }
  });
  function tab(view,filter='devices',remember=true){
    if(!state.report||!views.includes(view))return;
    if(remember&&(state.view!==view||state.filter!==filter)){
      window.history.pushState({tlPage:'Hardware Inspector',hwView:view,hwFilter:filter},'');
    }
    Object.assign(state,{view,filter,picked:'',offset:0,query:'',bus:'',historyOffset:0});
    render();
  }
  function connections(){
    const input=H('hwBus');
    const rows=state.view==='Devices'?state.report.rows:source();
    input.replaceChildren(new Option('All connections',''));
    for(const [field,label] of [['bus','Connection'],['kind','Device type']]){
      const group=document.createElement('optgroup');
      group.label=label;
      for(const value of [...new Set(rows.map(r=>r[field]).filter(Boolean))].sort()){
        group.append(new Option(value,field==='kind'?'kind:'+value:value));
      }
      input.append(group);
    }
    input.value=state.bus;
    if(!input.value)input.value=state.bus='';
  }
  function metrics(){
    const rows=state.report.rows;
    const count=fn=>rows.filter(fn).length;
    const parts=[
      ['devices','Devices',count(r=>!r.hidden && r.state!=='free')],
      ['full','At maximum',count(r=>r.state==='full'&&!r.hidden)],
      ['slow','Slower links',count(r=>r.state==='slow')],
      ['driver','Missing drivers',count(r=>r.state==='driver')],
      ['issue','Other issues',count(r=>r.state==='issue')],
      ['free','Free ports & slots',count(r=>r.state==='free')],
      ['dropout','Possible dropouts',state.report.events.filter(e=>e.event==='Possible dropout').length]
    ];
    H('hwMetrics').innerHTML=parts.map(([id,label,n])=>`<button data-hwfilter="${id}" aria-pressed="${state.filter===id&&(state.view==='Devices'||id==='dropout')}" class="${n?id:''}"><b>${n}</b><span>${label}</span></button>`).join('');
    H('hwMetrics').querySelectorAll('button').forEach(b=>b.onclick=()=>{
      const f=b.dataset.hwfilter;
      tab(f==='dropout'?'History':'Devices',f);
    });
  }
  async function render(){
    const s=state,view=s.view;
    if(!pending)showStatus(`${stamp(s.report.time)} · ${s.report.ms} ms${s.report.warnings.length?' · '+s.report.warnings.join(' '):''}`);
    H('scroll').scrollTop=0;
    page.querySelectorAll('[data-hwtab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.hwtab===view));
    metrics();
    const box=H('hwContent');
    if(view==='Settings')return settings(box);
    if(view==='Fleet')return fleet(box);
    if(view==='History')return history(box);
    if(view==='Leftovers'&&!s.offline){
      box.innerHTML='<p role="status">Reading remembered devices and installed packages…</p>';
      const data=await call('leftovers');
      if(s!==state || s.view!==view)return;
      if(!Array.isArray(data?.rows)){box.textContent='Offline inventory unavailable. Select Leftovers to retry.';return;}
      s.offline=data.rows;
    }
    const board=view==='Board';
    box.innerHTML=`<div class="hwBar">
      <label class="hwSearch">${svg('search')}<input id="hwQuery" type="search" aria-label="Find hardware" placeholder="Find a device or try bus:usb is:slow" maxlength="160"></label>
      <select id="hwBus" aria-label="Connection or device type"></select>
      ${view==='Devices'?`<select id="hwMode" aria-label="Layout"><option>List</option><option>Cards</option></select>
        <label><input type="checkbox" id="hwSystem"> System nodes</label>`:''}
      ${button('hwExport','Export','arrow-up-right')}</div>
      ${board?boardMap(s.report.rows):''}
      ${view==='Leftovers'?'<p class="hwInfo">Disconnected devices and packages without a direct device match. Keep anything you may reconnect. Nothing is removed here.</p>':''}
      <div class="hwSplit"><div class="surface hwSheet"><div id="hwList"></div><div id="hwPager"></div></div>
      <aside id="hwDetail" class="surface"></aside></div>`;
    const change=()=>{s.offset=0;s.picked='';list();};
    H('hwQuery').value=s.query;
    H('hwQuery').oninput=e=>{s.query=e.target.value;change();};
    connections();
    H('hwBus').onchange=e=>{s.bus=e.target.value;change();};
    if(H('hwMode')){
      H('hwMode').value=s.mode;H('hwMode').onchange=e=>{s.mode=e.target.value;change();};
      H('hwSystem').checked=s.system;H('hwSystem').onchange=e=>{s.system=e.target.checked;change();};
    }
    H('hwExport').onclick=exportDialog;
    wireMap(s);
    list();
  }
  function wireMap(s){
    page.querySelectorAll('[data-map]').forEach(b=>b.onclick=()=>{
      const r=s.byId.get(b.dataset.map);
      if(!r)return;
      H('hwBus').value=s.bus='';
      H('hwQuery').value=s.query='';
      s.picked=r.id;
      const i=family(source()).findIndex(x=>x.id===r.id);
      s.offset=Math.floor(Math.max(0,i)/7)*7;
      list();
    });
  }
  function boardMap(rows){
    const bus=rows.filter(r=>r.bus==='PCIe'&&r.link&&r.kind!=='System');
    const ram=rows.filter(r=>r.bus==='Memory'&&r.kind==='Module');
    const group=(title,items)=>`<div><strong>${title}</strong>${items.map(r=>`<button data-map="${escape(r.id)}" title="${escape(name(r))}"><span>${escape(name(r))}</span><small>${escape(r.link||r.kind)}</small></button>`).join('')||'<small>Unreported</small>'}</div>`;
    return `<details class="hwMap surface" open><summary>Board overview · logical layout</summary><section>
        ${group('Processor & board',rows.filter(r=>r.bus==='Board'&&['Motherboard','Processor'].includes(r.kind)))}
        ${group('Memory',ram)}${group('PCIe links',bus)}</section>
        <p>Choose a part to trace its connection. Slot labels come from firmware. Positions here are schematic.</p></details>`;
  }
  function source(){
    const s=state;
    if(s.view==='Leftovers')return s.offline;
    if(s.view==='Board')return s.report.rows.filter(r=>['Board','Memory','PCIe','Storage'].includes(r.bus));
    if(s.view==='Tree')return s.report.rows;
    return s.report.rows.filter(r=>(s.system||!r.hidden) && (s.filter==='devices'?r.state!=='free':r.state===s.filter));
  }
  function matches(r,query){
    const searchable=[r.name,r.alias,r.bus,r.kind,r.link,r.maximum,...Object.values(r.details)].join(' ').toLowerCase();
    return query.toLowerCase().trim().split(/\s+/).every(word=>{
      if(word.startsWith('bus:'))return r.bus.toLowerCase()===word.slice(4);
      if(word.startsWith('kind:'))return r.kind.toLowerCase()===word.slice(5);
      if(word.startsWith('is:'))return word==='is:issue'?issues.includes(r.state):r.state===word.slice(3);
      const m=word.match(/^speed:([<>=])(\d+(?:\.\d+)?)([gm]?)$/);
      if(!m)return searchable.includes(word);
      const n=Number(m[2])*(m[3]==='g'?1000:1);
      return r.mbps!=null && (m[1]==='<'?r.mbps<n:m[1]==='>'?r.mbps>n:r.mbps===n);
    });
  }
  function family(rows){
    const ids=new Set(rows.map(r=>r.id)), children=new Map(),seen=new Set(),result=[];
    for(const r of rows){
      if(!children.has(r.parent))children.set(r.parent,[]);
      children.get(r.parent).push(r);
    }
    function add(r,depth){
      if(seen.has(r.id))return;
      seen.add(r.id);result.push({...r,depth});
      if(depth<32)for(const child of children.get(r.id)||[])add(child,depth+1);
    }
    rows.filter(r=>!ids.has(r.parent)).forEach(r=>add(r,0));
    rows.forEach(r=>add(r,0));
    return result;
  }
  function pager(el,n,step,key,draw){
    const s=state,first=s[key];
    el.className='hwPager';
    el.innerHTML=`<span>${n?first+1:0}–${Math.min(first+step,n)} of ${n}</span>
      <button class="btn ghost" aria-label="Previous results" ${first?'':'disabled'}>‹</button>
      <button class="btn ghost" aria-label="Next results" ${first+step<n?'':'disabled'}>›</button>`;
    el.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{s[key]+=i?step:-step;s.picked='';draw();});
  }
  function list(){
    const s=state;
    const tree=s.view==='Tree'||s.view==='Board';
    let rows=source().filter(r=>(!s.bus||s.bus===r.bus||s.bus==='kind:'+r.kind)&&matches(r,s.query));
    if(tree)rows=family(rows);
    else rows.sort((a,b)=>Number(issues.includes(b.state))-Number(issues.includes(a.state)) ||
      Number(!!b.link)-Number(!!a.link));
    const cards=s.mode==='Cards'&&s.view==='Devices';
    const step=cards?6:7;
    s.offset=Math.min(s.offset,Math.max(0,Math.floor((rows.length-1)/step)*step));
    const slice=rows.slice(s.offset,s.offset+step);
    const item=slice.find(r=>r.id===s.picked)||slice[0];
    s.picked=item?.id;
    const el=H('hwList');
    el.className=cards?'hwCards':tree?'hwTree':'';
    el.innerHTML=(slice.length&&!cards?`<div class="hwColumns"><span>${tree?'Connection path':'Device'}</span><span>Current</span><span>Maximum</span></div>`:'')+
      (slice.map((r,i)=>`<button class="hwRow" data-hwrow="${i}" aria-pressed="${item===r}" style="--level:${Math.min(4,r.depth||0)}">
       <span class="hwIdentity"><i>${svg(icons[r.bus]||'boxes')}</i><span><strong title="${escape(name(r))}">${escape(name(r))}</strong>
        <small>${escape(r.bus)} · ${escape(r.kind)}</small></span></span>
       <span class="hwRate ${r.state==='info'?'hwInfoState':r.state}">${escape(r.link)||'—'}</span><span class="hwMax">${escape(r.maximum)||'—'}</span>${cards?tag(r):''}</button>`).join('')||
       '<p class="hwBlank">No matches here. Try a different connection or filter.</p>');
    el.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
      s.picked=slice[i].id;
      el.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b));
      detail(slice[i]);
      if(matchMedia('(max-width:900px)').matches)H('hwDetail').focus({preventScroll:false});
    });
    pager(H('hwPager'),rows.length,step,'offset',list);
    detail(item);
  }
  function detail(r){
    const box=H('hwDetail');
    box.tabIndex=-1;
    if(!r){box.innerHTML='<h3>Device details</h3><p>Select a result to see the link and reported properties.</p>';return;}
    const parent=state.byId.get(r.parent);
    const editable=state.view!=='Leftovers'&&r.state!=='free';
    const props={...(r.alias?{Model:r.name}:{}),...r.details};
    const path=[];
    if(['Board','Tree'].includes(state.view)){
      const seen=new Set();
      for(let node=r;node&&!seen.has(node.id)&&path.length<16;node=state.byId.get(node.parent)){
        seen.add(node.id);path.unshift(node);
      }
    }
    if(parent&&path.length<2)props['Connected to']=name(parent);
    box.innerHTML=`<div class="hwDetailTop"><i>${svg(icons[r.bus]||'boxes')}</i>${tag(r)}</div>
      <h3>${escape(name(r))}</h3><p>${escape(r.bus)} · ${escape(r.kind)}</p>
      ${r.link||r.maximum?`<div class="hwCompare"><span>Current<b>${escape(r.link)||'Unknown'}</b></span>
      <span>Maximum<b>${escape(r.maximum)||'Unknown'}</b></span></div>`:''}
      ${r.note?`<p class="hwNote ${r.state==='info'?'hwInfoState':r.state}">${escape(r.note)}</p>`:''}
      ${path.length>1?`<div class="hwPath"><strong>Connection path</strong>${path.map(node=>`<span>${escape(name(node))}${node.link?`<small>${escape(node.link)}</small>`:''}</span>`).join('')}</div>`:''}
      <dl>${Object.entries(props).map(([k,v])=>`<div><dt>${escape(k)}</dt><dd>${escape(v)}</dd></div>`).join('')}</dl>
      <div class="hwActions">${editable?button('hwEdit','Rename')+button('hwLookup','Search online'):''}
      ${r.eject?button('hwEject','Safe eject'):''}${r.state==='driver'?button('hwDrivers','Drivers'):''}</div>`;
    if(editable){
      H('hwEdit').onclick=()=>rename(r);
      H('hwLookup').onclick=()=>lookup(r);
    }
    if(H('hwDrivers'))H('hwDrivers').onclick=()=>show('Drivers');
    if(H('hwEject'))H('hwEject').onclick=async()=>{
      const revision=state.report.revision;
      if(!await confirmAction('Eject '+name(r)+'?','Close all files on this USB drive first. Windows can refuse if the drive is busy.','Eject'))return;
      const result=await call('eject',r.id,revision);
      if(feedback(result))scan('refresh');
    };
  }
  function feedback(result){
    if(!active())return false;
    showStatus(result?.error||result?.message||(!result?'Could not complete this action.':'Cancelled.'));
    return !!result&&!result.error;
  }
  function dialog(title,body,action,run){
    showModal(`<div class="modal-card hwDialog"><h2>${title}</h2>${body}
      <div class="hwActions">${button('hwCancel','Cancel')}<button id="hwGo" class="btn">${action}</button></div></div>`);
    H('hwCancel').onclick=closeModal;
    H('hwGo').onclick=()=>{
      const value=H('hwValue').value;
      closeModal();run(value);
    };
    H('hwValue').focus();
  }
  function rename(r){
    dialog('Local device name',`<p>Leave blank to restore the original name.</p><input id="hwValue" maxlength="64" aria-label="Device name" value="${escape(r.alias||'')}">`,'Save',async value=>{
      const result=await call('rename',r.id,value);
      if(feedback(result)&&state.byId.has(r.id)){
        state.byId.get(r.id).alias=result.alias;
        if(H('hwList'))list();
      }
    });
  }
  function lookup(r){
    const code=r.details['Product code'];
    dialog('Search online',`<p>Brave will send the details below to the selected provider.${code?' DeviceHunt uses only the product code.':''}</p>
      <strong>${escape(r.name)}${code?' · '+escape(code):''}</strong>
      <select id="hwValue" aria-label="Search provider"><option>DuckDuckGo</option><option>Google</option><option>Bing</option>${code?'<option>DeviceHunt</option>':''}</select>`,
      'Search',async engine=>feedback(await call('search',r.id,engine)));
  }
  function exportDialog(){
    dialog('Export hardware',`<p>Save this PC’s entire current scan, including system nodes, model names and local nicknames. Review before sharing.</p>
      <select id="hwValue" aria-label="Report format"><option value="json">JSON</option><option value="csv">CSV</option><option value="md">Markdown</option></select>`,
      'Choose file',async fmt=>feedback(await call('export',fmt)));
  }
  function history(box){
    const s=state;
    const rows=s.report.events.filter(e=>s.filter!=='dropout'||e.event==='Possible dropout');
    s.historyOffset=Math.min(s.historyOffset,Math.max(0,Math.floor((rows.length-1)/9)*9));
    box.innerHTML=`<div class="hwBar"><h3>${s.filter==='dropout'?'Possible drive dropouts':'Connection history'}</h3><p>Last 30 days · up to 2,000 local events</p></div>
      <div class="surface hwLog">${rows.slice(s.historyOffset,s.historyOffset+9).map(e=>`<article>
      <time>${stamp(e.time)}</time><strong>${escape(e.event)}</strong><div>${escape(e.name)}<small>${escape(e.detail)}</small></div></article>`).join('')||
      '<p class="hwBlank">No events recorded in this view.</p>'}<div id="hwEventPager"></div></div>`;
    pager(H('hwEventPager'),rows.length,9,'historyOffset',()=>history(box));
  }
  function fleet(box){
    box.innerHTML=`<div class="hwBar"><h3>Shared summaries</h3>${button('hwFolder','Read folder') + button('hwShare','Share this scan')}</div>
      <p class="hwInfo">Choose a trusted folder. Sharing writes a PC label, scan time and counts. Repeat to update the same label. No automatic uploads.</p>
      <div class="surface hwLog">${state.fleet?.map(r=>`<article><time>${stamp(r.time)}</time><strong>${escape(r.name)}</strong>
        <div>${r.issues} to review · ${r.devices} devices<small>${r.slow} slower links · ${r.drivers} missing drivers${r.incomplete?' · Partial scan':''}</small></div></article>`).join('')||
        `<p class="hwBlank">${state.fleet?'No compatible reports found.':'Read a shared folder to compare PCs.'}</p>`}</div>`;
    async function read(action,label){
      const data=await call(action,label);
      if(feedback(data)&&data.fleet){
        state.fleet=data.fleet;
        if(state.view==='Fleet')fleet(box);
      }
    }
    H('hwFolder').onclick=()=>read('fleet','');
    H('hwShare').onclick=()=>dialog('Share a snapshot','<p>Use a distinct label for each PC. An earlier summary with the same label will be replaced.</p><input id="hwValue" aria-label="PC label" maxlength="48" placeholder="PC label">','Choose folder',label=>read('share',label));
  }
  function settings(box){
    const options=state.report.options;
    box.innerHTML=`<div id="hwSettings" class="surface hwLog">${[
      ['monitor','Watch in the tray','Scan after device changes while the companion runs. Game deferral follows Monitor preferences.'],
      ['notify','Notify me','Show a tray alert for new issues or possible drive dropouts. Requires tray monitoring.'],
      ['mcp','Read-only MCP','Allow local clients to launch the hardware reader over standard input and output. No network listener.']
    ].map(([k,title,body])=>`<label><span><strong>${title}</strong><small>${body}</small></span>
      <input type="checkbox" data-option-hw="${k}" ${options[k]?'checked':''} ${k==='notify'&&!options.monitor?'disabled':''}></label>`).join('')}</div>
      <p class="hwInfo">The open inspector listens for device changes. Local history records observed changes only. A reconnect may be intentional. No setting here changes drivers, clocks or power.</p>`;
    box.querySelectorAll('input').forEach(b=>b.onchange=async()=>{
      b.disabled=true;
      const result=await call('option',b.dataset.optionHw,b.checked);
      if(feedback(result))state.report.options=result.options;
      if(active()&&state.view==='Settings')settings(box);
    });
  }
  function restore(view='Devices',filter='devices'){
    if(!active())return;
    if(state.report)tab(view,filter,false);
    else if(views.includes(view))Object.assign(state,{view,filter});
  }
  function fromTray(view){
    if(!views.includes(view)||document.querySelector('dialog[open], #modal.show'))return;
    show('Hardware Inspector');
    if(state.report){
      tab(view);
      if(view!=='Settings')scan('refresh');
    }else restore(view);
  }
  return {open,leave,changed,matches,restore,fromTray};
})();
window.py_hardware_changed=Hardware.changed;
window.py_hardware_open=Hardware.fromTray;
