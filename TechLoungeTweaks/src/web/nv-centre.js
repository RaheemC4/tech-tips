'use strict';
// The Control Centre holds a local draft. Only a fresh driver review can commit it.
async function openGraphics(exe='', section='Frame pacing', initial='') {
  const esc=textEscape;
  const tabs=['Frame pacing','Performance','DLSS & motion','HDR & colour','Image quality','Presets','Games','History','Display','Video','Benchmark'];
  let profile, page=section, serial=0, busy=false, games, sensors, screen, draft=new Map(), invalid=new Set(), selectedPreset=initial||'Balanced';
  const button=(id,label,primary=false)=>`<button type="button" class="btn ${primary?'':'ghost'}" id="${id}">${esc(label)}</button>`;
  const options=(entries,active)=>entries.map(([id,label])=>`<option value="${esc(id)}" ${String(active)===String(id)?'selected':''}>${esc(label)}</option>`).join('');
  const date=t=>t?new Date(t*1000).toLocaleString():'Previous edit';
  const val=(row,n)=>n==null?'Driver default':row?.options?.[n]??(n===16777216?'Maximum refresh':String(n));
  const end=()=>{if(!busy){serial++;closeModal();}};
  showModal(`<div class="modal-card maintenance graphics ncCentre">
    <div class="care-head"><h2>NVIDIA Control Centre</h2>${button('careClose','Done')}</div>
    <div id="driverTarget" class="tune-actions">${button('globalProfile','Global')}
      <input type="text" id="gameExe" placeholder="Game filename.exe" aria-label="Game filename">
      ${button('lookupGame','Load')}${button('browseGame','Browse')}</div>
    <div class="ncLayout"><nav class="ncNav" aria-label="Control Centre sections">
      ${tabs.map((tab,i)=>`<button data-nctab="${esc(tab)}">${svg(['gauge','cpu','layers','moon','sliders-horizontal','check','gpu','history','monitor','play','activity'][i])}${esc(tab)}</button>`).join('')}
    </nav><select aria-label="Control Centre section" id="ncMobile">${options(tabs.map(t=>[t,t]),page)}</select>
    <div id="careBody" tabindex="0"></div></div>
    <div class="tune-actions driverFooter"><span role="status" id="graphicsNote"></span>
      ${button('ncClear','Discard')}${button('graphicsUndo','Undo last edit')}${button('graphicsApply','Review',true)}</div></div>`,end);
  const body=H('careBody'), card=body.closest('.ncCentre'), input=H('gameExe'), note=H('graphicsNote');
  const apply=H('graphicsApply'), undo=H('graphicsUndo'), clear=H('ncClear');
  const active=(t=serial)=>t===serial&&body.isConnected&&!H('modal').inert;
  const tool=async(action,data={})=>{
    const r=await api('graphics_tools',action,data);
    if(!r?.ok)throw Error(r?.message||'The NVIDIA tool is unavailable.');
    return r.result;
  };
  function notify(msg){note.textContent=msg;}
  function update(msg=''){
    const stale=!profile||input.value.trim().toLowerCase()!==profile.exe;
    clear.disabled=busy||(!draft.size&&!invalid.size);
    undo.disabled=busy||stale||!profile?.undo?.length||draft.size>0;
    apply.disabled=busy||stale||(!draft.size&&!invalid.size);
    H('careClose').disabled=busy;
    notify(msg||(stale?'Load the profile to continue.':invalid.size?'Correct the highlighted values before review.':
      draft.size?draft.size+' pending · '+(profile.exe||'Global'):'No pending changes'));
  }
  function action(id,fn){
    H(id).onclick=async()=>{
      if(busy||!active())return;
      const ticket=serial;
      try{await fn(ticket);}catch(err){if(active(ticket))notify(err.message);}
    };
  }
  function lock(flag){
    busy=flag;
    for(const el of card.querySelectorAll('.ncLayout,#driverTarget'))el.inert=busy;
    update();
  }
  function canSwitch(){
    if(draft.size||invalid.size){notify('Review or discard pending changes before switching profiles.');return false;}
    return true;
  }
  action('careClose',end);
  action('globalProfile',()=>{if(canSwitch())return load('');});
  action('browseGame',async t=>{
    if(!canSwitch())return;
    const name=await api('select_game');
    if(active(t)&&typeof name==='string')await load(name);
  });
  action('lookupGame',()=>{if(canSwitch())return input.value.trim()?load(input.value.trim()):notify('Enter a game executable.');});
  input.onkeydown=e=>{if(e.key==='Enter')H('lookupGame').click();};
  input.oninput=()=>update();
  action('ncClear',()=>{draft.clear();invalid.clear();input.value=profile.exe;return draw();});
  action('graphicsApply',()=>review(false));
  action('graphicsUndo',()=>review(true));
  for(const b of card.querySelectorAll('[data-nctab]'))b.onclick=()=>go(b.dataset.nctab);
  H('ncMobile').onchange=e=>go(e.target.value);
  function go(tab){
    if(busy||!profile)return;
    if(invalid.size){notify('Correct or discard invalid values first.');H('ncMobile').value=page;return;}
    page=tab;
    draw();
  }
  async function load(name,msg=''){
    const ticket=++serial;
    input.value=name;profile=null;update('Reading NVIDIA settings…');
    body.textContent='Reading the driver profile…';
    const data=await api('graphics_read',name);
    if(!active(ticket))return;
    if(!data?.rows){body.textContent=data?.message||'NVIDIA driver unavailable.';return;}
    profile=data;draft.clear();invalid.clear();input.value=data.exe;
    await draw(msg);
  }
  function scope(){
    const title=profile.exe?(profile.name||'New game profile'):'Global settings';
    const detail=profile.exe?(profile.name?profile.exe+' · '+profile.count+(profile.count===1?' executable':' executables share this profile'):profile.exe+' · Created only on save'):
      'Applies where a game has no override.';
    return `<div class="profileScope"><strong>${esc(title)}</strong><p>${esc(detail)}</p>
      ${profile.apps?.length>1?`<p>${esc(profile.apps.join(' · '))}</p>`:''}</div>`;
  }
  function stage(key,n){
    const row=profile.rows[key];
    if(!row)return;
    if(n===null?!row.custom:row.custom&&n===row.value)draft.delete(key);
    else draft.set(key,n);
    invalid.delete(key);update();
  }
  async function draw(msg=''){
    const ticket=++serial;
    for(const b of card.querySelectorAll('[data-nctab]'))b.setAttribute('aria-current',String(page===b.dataset.nctab));
    H('ncMobile').value=page;
    body.innerHTML=scope()+'<div id="ncContent"></div>';body.scrollTop=0;
    const host=H('ncContent');
    update(msg);
    try{
      const render={Games:library,Presets:presets,History:history,Display:displays,Video:video,Benchmark:benchmark}[page]||settings;
      await render(host,ticket);
    }catch(e){if(active(ticket))host.textContent=e.message;}
  }
  function warnings(list){
    return (list||[]).map(x=>`<p class="ncWarn">${esc(x)}</p>`).join('');
  }
  function settings(host,t){
    const hints={
      'Frame pacing':'In-game Reflex takes priority over Ultra low latency. Adjust frame caps in one place.',
      'Performance':'Shader compilation and cache size are global. Compile Now is in NVIDIA app → Graphics → Global Settings → Shader Cache.',
      'DLSS & motion':'Enable the matching feature in a compatible game. Multi Frame Generation needs RTX 50 series support. Check active models in NVIDIA overlay → Statistics → DLSS.',
      'HDR & colour':'For SDR games, use RTX HDR with Windows HDR. Avoid stacking native HDR, Auto HDR and RTX HDR.',
      'Image quality':'Legacy overrides depend on the game and graphics API. DSR, DLDSR and Image Scaling are in NVIDIA app → Graphics → Global Settings.'};
    host.innerHTML=`<p>${esc(hints[page])}</p>${warnings(profile.warnings)}
      <div class="tune-actions"><input id="ncSearch" type="search" placeholder="Search all driver settings" aria-label="Search all driver settings">
      <label><input type="checkbox" id="ncModified"> Modified</label>
      ${['Performance','Image quality','DLSS & motion'].includes(page)?button('ncVendor','NVIDIA app'):''}</div>
      <div id="ncRows"></div><p id="ncEmpty" hidden>No matching controls for this profile.</p>
      <details class="ncSupport"><summary>Driver support</summary><p>Inspector settings use extended driver interfaces. Saving verifies stored values, not game support. ${profile.unavailable?.length?'Unavailable here · '+esc(profile.unavailable.join(', ')):''}</p></details>`;
    if(H('ncVendor'))action('ncVendor',()=>tool('app'));
    if(page==='DLSS & motion'){
      const info=document.createElement('p');info.className='ncAdvice';
      host.firstElementChild.after(info);
      tool('hardware').then(list=>{
        if(!active(t)||!info.isConnected)return;
        const rtx=list.map(r=>Number(r.name.match(/RTX (\d{2})\d{2}/)?.[1]||0));
        if(!rtx.length||rtx.includes(0))return;
        const series=Math.max(...rtx);
        info.textContent=list.map(r=>r.name.replace('NVIDIA GeForce ','')).join(' · ')+' · '+
          (series>=50?'Multi Frame Generation capable':series>=40?'Frame Generation capable. Multi Frame Generation requires a newer GPU.':'Super Resolution only. Frame Generation requires a newer GPU.')+
          ' · Confirm support in the game.';
      }).catch(()=>{});
    }
    const list=H('ncRows');
    for(const [key,row] of Object.entries(profile.rows)){
      const wrap=document.createElement('div');
      wrap.className='care-line driverLine';wrap.dataset.key=key;
      const source=row.source||(row.custom?'Custom':'Driver default');
      wrap.innerHTML=`<label for="drs-${key}">${esc(row.label)}<small>${esc(source)}${row.inspector?' · Inspector':''}${row.note?' · '+esc(row.note):''}</small></label>`;
      const field=document.createElement(row.options?'select':'input');
      field.id='drs-'+key;
      const current=draft.has(key)?draft.get(key):row.value;
      if(draft.has(key)&&current===null)field.disabled=true;
      if(row.options){
        const choices=Object.entries(row.options);
        if(key==='srModel'||key==='rrModel'){
          for(const pair of choices){
            const descriptions=key==='srModel'?{10:'Transformer',11:'Transformer',12:'4K Ultra Perf.',13:'Performance'}:{4:'Transformer',5:'Transformer',6:'Transformer 2'};
            if(descriptions[pair[0]])pair[1]+=' · '+descriptions[pair[0]];
          }
        }
        if(!(current in row.options))choices.unshift([current,current===null?'Driver default':'Current · '+current]);
        field.innerHTML=options(choices,current);
        if(!(current in row.options))field.options[0].disabled=true;
        if(key==='srModel'||key==='rrModel'){
          for(const opt of field.options){
            const n=Number(opt.value);
            if((key==='srModel'&&[7,8,9,14,15].includes(n))||(key==='rrModel'&&n>=7&&n<=15))opt.disabled=true;
          }
        }
      }else{
        const [lo,hi]=row.bounds||[20,1000];
        field.type='number';field.min=row.zero||key==='limit'?0:lo;field.max=hi;field.step=1;
        field.placeholder=current===16777216?'Max refresh':'Driver default';
        if(current!=null&&current!==16777216)field.value=current;
        field.title=lo+'–'+hi;
      }
      if(row.options)field.title=field.selectedOptions[0]?.textContent||'';
      const reset=document.createElement('button');
      reset.className='btn ghost';reset.setAttribute('aria-label','Reset '+row.label);
      function mark(){
        wrap.classList.toggle('edited',draft.has(key));
        reset.textContent=draft.has(key)||invalid.has(key)?'Keep':'Reset';
        reset.disabled=!row.custom&&!draft.has(key)&&!invalid.has(key);
      }
      field.oninput=()=>{
        if(row.options)field.title=field.selectedOptions[0]?.textContent||'';
        const n=Number(field.value),[lo,hi]=row.bounds||[20,1000];
        const ok=row.options||(field.value!==''&&Number.isInteger(n)&&((n>=lo&&n<=hi)||(!n&&(row.zero||key==='limit'))));
        field.setCustomValidity(ok?'':'Use '+lo+'–'+hi+(row.zero||key==='limit'?' or 0.':'.'));
        if(!ok){invalid.add(key);update();}else stage(key,n);
        mark();
      };
      reset.onclick=()=>{
        if(invalid.has(key)||draft.has(key)){draft.delete(key);invalid.delete(key);}
        else stage(key,null);
        const position=body.scrollTop,query=H('ncSearch').value,only=H('ncModified').checked;
        settings(host,t);H('ncSearch').value=query;H('ncModified').checked=only;H('ncSearch').oninput();
        body.scrollTop=position;update();
      };
      wrap.append(field,reset);mark();list.append(wrap);
    }
    function filter(){
      const term=H('ncSearch').value.toLowerCase().trim(),modified=H('ncModified').checked;
      let count=0;
      for(const el of list.children){
        const k=el.dataset.key,r=profile.rows[k];
        const match=term?(r.label+' '+(r.group||'')+' '+(r.note||'')).toLowerCase().includes(term):modified||!r.group||r.group===page;
        el.hidden=!match||(modified&&!r.custom&&!draft.has(k));
        if(!el.hidden)count++;
      }
      H('ncEmpty').hidden=count!==0;
    }
    H('ncSearch').oninput=H('ncModified').onchange=filter;filter();
    if(page==='HDR & colour'&&profile.rows.peak){
      const read=document.createElement('button');
      read.className='btn ghost';read.textContent='Read reported display brightness';
      read.onclick=async()=>{
        try{
          const {displays}=await tool('displays');
          if(!active(t)||!read.isConnected)return;
          const peaks=displays.filter(d=>d.peak).map(d=>d.name+' · '+d.peak+' nits');
          notify(peaks.join(' / ')||'No peak reported. Use a measured value.');
        }catch(e){if(active(t))notify(e.message);}
      };
      host.querySelector('.tune-actions').after(read);
    }
    if(page==='DLSS & motion'&&profile.rows.target){
      const max=document.createElement('button');max.className='btn ghost';max.textContent='Target display refresh rate';
      max.onclick=()=>{stage('target',16777216);draw('Maximum refresh staged. Review before saving.');};host.append(max);
    }
  }
  function picker(host,values,heading,protect=true){
    const rows=Object.entries(values).filter(([k,v])=>profile.rows[k]&&(v===null?profile.rows[k].custom:profile.rows[k].value!==v||!profile.rows[k].custom));
    host.innerHTML=`<h3>${esc(heading)}</h3><p>${rows.length?'Tick the values to stage. Review all linked changes before saving.':'No matching changes for this profile.'}</p>`+
      rows.map(([k,v])=>{
        const r=profile.rows[k];
        const linked={limit:['panelLimit'],panelLimit:['limit'],latency:['queue','ull'],gsync:['request']};
        const keep=r.custom||linked[k]?.some(x=>profile.rows[x]?.custom);
        return `<label class="care-line ncPick"><input type="checkbox" data-choice="${k}" ${!protect||!keep?'checked':''}>
          <span>${esc(r.label)}${keep?' · Custom':''}</span><strong>${esc(val(r,r.value))} → ${v===null?'Reset':esc(val(r,v))}</strong></label>`;
      }).join('')+(rows.length?button('ncStage','Stage selected',true):'');
    if(rows.length)action('ncStage',()=>{
      for(const checkbox of host.querySelectorAll('[data-choice]:checked')){
        const k=checkbox.dataset.choice;stage(k,values[k]);
      }
      update(draft.size?draft.size+' pending. Review when ready.':'No changes selected.');
    });
  }
  async function presets(host,t){
    let displays=[];
    try{displays=(await tool('displays')).displays||[];}catch{}
    if(!active(t))return;
    if(!displays.some(d=>d.id===screen))screen=displays[0]?.id;
    const recipes={
      'Balanced': profile.balanced||{},
      'Competitive': {latency:2,refresh:1,sync:0x08416747,motion:0,fgMode:1},
      'Smooth G-SYNC': {gsync:1,monitor:0,sync:0x47814940,tear:0x96861077,refresh:1},
      'Cinematic': {quality:0xfffffff6,afMode:1,af:16,sample:0,trilinear:0,lod:1},
      'Dynamic generation': {fg:1,fgMode:4,target:16777216,limit:0,sync:0x08416747,motion:0},
      'Power saving': {background:30,power:0,limit:60}};
    host.innerHTML=`<p>These are starting points. Custom values start unchecked.</p>
      <div class="tune-actions"><select aria-label="Preset" id="ncRecipe">${options(Object.keys(recipes).map(k=>[k,k]),selectedPreset)}</select>
      <select aria-label="Game display for frame cap" id="ncCapScreen">${options(displays.map(d=>[d.id,d.name+' · '+d.mode[2]+' Hz']),screen)}</select></div>
      <p id="ncCapHint"></p><div id="ncPlan"></div>`;
    const paint=()=>{
      const smooth=selectedPreset==='Smooth G-SYNC', values={...recipes[selectedPreset]};
      const rate=displays.find(d=>d.id===screen)?.mode[2];
      H('ncCapScreen').hidden=!smooth||!displays.length;
      H('ncCapHint').hidden=!smooth;
      H('ncCapHint').textContent='Check the game display. No supported refresh rate was detected, so the frame limit is unchanged.';
      if(smooth&&rate>=23&&rate<=1003){
        values.limit=rate-3;
        H('ncCapHint').textContent='Suggested cap · '+values.limit+' FPS, 3 below the selected refresh rate. Check the game display before staging.';
      }
      picker(H('ncPlan'),values,selectedPreset);
    };
    H('ncCapScreen').onchange=e=>{screen=e.target.value;paint();};
    H('ncRecipe').onchange=e=>{selectedPreset=e.target.value;paint();};paint();
  }

  async function library(host,t){
    host.textContent='Reading games and NVIDIA profiles…';
    games=games||await tool('library');
    if(!active(t))return;
    host.innerHTML=`<p>Search the driver library, running apps and Steam or Epic matches. Confirm the executable before saving. Shared profiles affect every listed application.</p>
      <div class="tune-actions"><input id="ncFind" type="search" placeholder="Game or executable" aria-label="Game or executable">
      <select id="ncFilter" aria-label="Profile filter"><option>All</option><option>Detected</option><option>Running</option><option>Favourites</option></select></div>
      <div id="ncMatches"></div><div id="ncCompare"></div>`;
    function find(){
      const query=H('ncFind').value.toLowerCase().trim(),filter=H('ncFilter').value;
      const items=games.filter(([exe,title,detected,running])=>(filter==='All'||(filter==='Detected'&&detected)||
        (filter==='Running'&&running)||(filter==='Favourites'&&localStorage.getItem('nc.fav.'+exe)))&&
        (exe+' '+title).toLowerCase().includes(query));
      const list=H('ncMatches');
      list.innerHTML=`<p>${items.length} results · Showing up to 50. Refine the search for more.</p>`;
      for(const [file,title,installed,running] of items.slice(0,50)){
        const line=document.createElement('div'), fav='nc.fav.'+file;
        line.className='care-line ncGame';
        line.innerHTML=`<button aria-label="Favourite ${esc(file)}" class="ncStar">${localStorage.getItem(fav)?'★':'☆'}</button>
          <div><strong>${esc(title)}</strong><p>${esc(file)}${running?' · Running':installed?' · Detected':''}</p></div>
          <button class="btn ghost">Compare</button><button class="btn">Load</button>`;
        const [star,compare,select]=line.querySelectorAll('button');
        star.onclick=()=>{if(localStorage.getItem(fav))localStorage.removeItem(fav);else localStorage.setItem(fav,'1');find();};
        select.onclick=()=>{if(canSwitch()){page='Frame pacing';load(file);}};
        compare.onclick=async()=>{
          const other=await api('graphics_read',file);
          if(!active(t))return;
          if(!other?.rows){notify(other?.message||'Profile unavailable.');return;}
          const custom=Object.fromEntries(Object.entries(other.rows).filter(([,r])=>r.custom).map(([k,r])=>[k,r.value]));
          picker(H('ncCompare'),custom,'Copy from '+file+' into '+(profile.exe||'Global'));
          H('ncCompare').scrollIntoView({block:'start'});
        };
        list.append(line);
      }
    }
    H('ncFind').oninput=H('ncFilter').onchange=find;find();
  }
  function history(host,t){
    const b=profile.baseline, ref={exe:profile.exe,revision:profile.revision};
    const entries=profile.history||[];
    host.innerHTML=`<p>Save a reference before a driver update. Compare it here after the update. Imports only stage supported values for the currently selected profile.</p>
      <div class="tune-actions">${button('ncBackup','Save reference')}${button('ncExport','Export .nip')}${button('ncImport','Import .nip')}${button('ncReset','Reset overrides')}</div>
      <div id="ncBase"></div><div id="ncRestore"></div><h3>Recent changes</h3>
      ${entries.length?'':'<p>Up to 12 edits are kept for this target.</p>'}
      ${entries.map((entry,i)=>`<div class="care-line"><div><strong>${esc(date(entry.time))}</strong>
       <p>${esc(Object.keys(entry.changes).map(k=>profile.rows[k]?.label||k).join(' · '))}</p></div>
       ${button('ncOld'+i,'Review')}</div>`).join('')}`;
    const plan=H('ncRestore');
    function checkpoint(base){
      if(!base)return;
      H('ncBase').innerHTML=`<p>Reference · ${esc(date(base.time))} · ${base.changed.length} changed</p>
        <p>${esc(base.changed.map(k=>profile.rows[k]?.label).join(' · '))}</p>`;
      if(base.changed.length)picker(plan,base.restore,'Restore reference');
    }
    checkpoint(b);
    action('ncBackup',async()=>{
      profile.baseline=await tool('baseline',ref);
      if(active(t)){plan.innerHTML='';checkpoint(profile.baseline);notify('Reference saved locally.');}
    });
    action('ncExport',async()=>{const msg=await tool('export',ref);if(active(t)&&msg)notify(msg);});
    action('ncImport',async()=>{
      const r=await tool('import',ref);
      if(active(t)&&r)picker(plan,r.edits,'Import '+r.name+' · '+r.skipped+' skipped');
    });
    action('ncReset',()=>picker(plan,Object.fromEntries(Object.keys(profile.rows).map(k=>[k,null])),'Reset supported overrides'));
    entries.forEach((entry,i)=>action('ncOld'+i,()=>{
      picker(plan,entry.restore,'Restore still-matching changes · '+date(entry.time),false);
      plan.scrollIntoView({block:'start'});
    }));
  }
  async function review(revert){
    const ticket=serial, edits=revert?{}:Object.fromEntries(draft);
    if(invalid.size){body.querySelector('input:invalid')?.reportValidity();return;}
    lock(true);notify('Checking the driver…');
    const result=await api('graphics_review',profile.exe,profile.revision,edits,revert);
    if(!active(ticket))return;
    lock(false);
    if(!result?.changes){update(result?.message||'Reload this profile before saving.');return;}
    body.innerHTML=scope()+`<h3>${revert?'Undo matching changes':'Review changes'}</h3>
      <p>All linked fields are shown below. Saving affects the shared driver profile. Restart the game afterwards.</p>`+
      warnings(result.warnings)+Object.entries(result.changes).map(([k,pair])=>{
        const r=profile.rows[k];
        return `<div class="care-line"><span>${esc(r.label)}${r.custom?' · Custom':''}</span><strong>${esc(val(r,r.value))} → ${pair[1]===null?'Reset':esc(val(r,pair[1]))}</strong></div>`;
      }).join('')+`<div class="tune-actions">${button('ncBack','Back')}${button('confirmActionYes',revert?'Undo changes':'Save changes',true)}</div>`;
    body.scrollTop=0;apply.disabled=undo.disabled=true;
    notify('Review all '+Object.keys(result.changes).length+' changes.');
    action('ncBack',()=>draw());
    action('confirmActionYes',async()=>{
      if(input.value.trim().toLowerCase()!==profile.exe){notify('Reload the selected profile first.');return;}
      lock(true);notify('Saving and checking driver values…');
      const r=await api('graphics_edit',profile.exe,profile.revision,edits,revert,result.changes);
      if(!active(ticket))return;
      lock(false);
      if(!r?.ok){notify(r?.message||'Could not verify changes. Reload the profile.');return;}
      games=null;
      if(!profile.exe)await api('nvprofile_refresh');
      if(active(ticket))await load(profile.exe,r.message);
    });
  }
  async function displays(host,t){
    host.textContent='Checking active monitors…';
    const data=await tool('displays');
    if(!active(t))return;
    const monitors=data.displays;
    if(!monitors.length){host.textContent='No active displays available.';return;}
    if(!monitors.some(d=>d.id===screen))screen=monitors[0].id;
    const d=monitors.find(d=>d.id===screen), mode=m=>m[0]+' × '+m[1]+' · '+m[2]+' Hz';
    const factor=m=>d.native?m[0]*m[1]/(d.native[0]*d.native[1]):1;
    const modes=d.choices.map((m,i)=>[i,mode(m)+(factor(m)>1.05?' · '+factor(m).toFixed(2)+'× native pixels':'')]);
    const supersampled=d.choices.filter(m=>factor(m)>1.05);
    const scaling=[[1,'No scaling'],[2,'Centred'],[3,'Stretch'],[4,'Keep aspect ratio'],[128,'Preferred']];
    if(d.scale===5)scaling.push([5,'Current custom mode']);
    const colour=d.colour, formats=['RGB','YCbCr 4:2:2','YCbCr 4:4:4','YCbCr 4:2:0'];
    const pick=(id,label,pairs,value)=>`<label>${label}<select id="${id}">${options(pairs,value)}</select></label>`;
    host.innerHTML=`<div class="tune-actions"><select aria-label="Display" id="ncScreen">${options(monitors.map(m=>[m.id,m.name]),screen)}</select>
      ${button('ncScreens','Refresh')}</div>${warnings(data.error?[data.error]:[])}
      <div class="ncMetrics"><div>Current signal<strong>${mode(d.mode)}</strong></div><div>Windows HDR<strong>${d.hdr==null?'Unavailable':d.active?'Active':d.hdr?'Requested':'Off'}</strong></div>
      ${d.peak?`<div>Reported peak<strong>${d.peak} nits</strong></div>`:''}</div>
      ${d.adaptive!=null?`<div class="tune-actions"><span>Adaptive sync · ${d.adaptive?'Allowed':'Disabled'} · VRR ${d.vrr?'active':'inactive'}</span>${button('ncAdaptive',d.adaptive?'Preview disabled':'Preview enabled')}</div>`:''}
      <p>Test one change at a time. Unconfirmed previews revert after 15 seconds. The reported peak is not a calibration.</p>
      <h3>Resolution and refresh</h3><div class="tune-actions">
      <select id="ncMode" aria-label="Resolution and refresh">${options(modes,d.choices.findIndex(m=>mode(m)===mode(d.mode)))}</select>${button('ncModeTry','Preview')}</div>
      ${d.native?`<p>Native timing · ${d.native.join(' × ')}. ${supersampled.length?'Higher resolutions are available above.':'Enable supported DSR or DLDSR factors in NVIDIA app, then refresh.'}</p>`:''}
      ${d.scale?`<div class="tune-actions">${pick('ncScale','Display scaling ',scaling,d.scale)}${button('ncScaleTry','Preview scaling')}</div>`:''}
      ${colour?`<h3>Output colour</h3><div class="tune-actions ncColour">
        ${pick('ncFormat','Format',formats.map((x,i)=>[i,x]),colour[0])}
        ${pick('ncDepth','Depth',[[2,'8 bpc'],[3,'10 bpc'],[4,'12 bpc']],colour[1])}
        ${pick('ncRange','Range',[[0,'Full'],[1,'Limited']],colour[2])}${button('ncColourTry','Preview')}</div>`:''}
      <div class="tune-actions">${d.hdr==null?'':button('ncHdrTry',d.hdr?'Preview SDR':'Preview HDR')}${button('ncWindows','Windows display settings')}</div>
      <h3>Game HDR session</h3><p>${data.auto?'Watching '+esc(data.auto)+'. Select Refresh to see changes.':
        'Load an executable first. Keep this dashboard open. Windows HDR follows the game for one run, then returns to its previous state unless changed elsewhere.'}</p>
      <div class="tune-actions">${data.auto?button('ncStop','Stop and restore'):profile.exe&&d.hdr!=null?button('ncArm','Use HDR with game')+button('ncArmSdr','Use SDR with game'):''}</div>
      <p>Use NVIDIA app → System → Displays for scaling and monitor-specific G-SYNC. Choose Graphics → Global Settings for DLDSR and Image Scaling.</p>
      <div class="tune-actions">${button('ncDisplayApp','Open NVIDIA app')}</div>`;
    const reload=()=>draw();
    H('ncScreen').onchange=e=>{screen=e.target.value;draw();};
    action('ncScreens',reload);
    action('ncWindows',()=>tool('windows'));action('ncDisplayApp',()=>tool('app'));
    for(const [id,enable] of [['ncArm',true],['ncArmSdr',false],['ncStop',null]]){
      if(H(id))action(id,async()=>{
        await tool(enable===null?'stop':'arm',{id:d.id,exe:profile.exe,enable});if(active(t))await draw();
      });
    }
    async function preview(field,value){
      let token;
      lock(true);notify('Testing the selected output…');
      try{token=await tool('preview',{id:d.id,field,before:d[field],value});}
      finally{lock(false);}
      if(!active(t))return;
      body.innerHTML=`<div class="profileScope"><strong>Keep the new output on ${esc(d.name)}?</strong>
        <p id="ncTimer"></p></div><div class="tune-actions">${button('ncRevert','Revert')}${button('ncKeep','Keep changes',true)}</div>`;
      body.scrollTop=0;
      const deadline=Date.now()+15000;
      let settled=false;
      async function settle(keep){
        if(settled)return;
        settled=true;clearInterval(timer);
        try{const msg=await tool('finish',{token,keep});if(active(t))await draw(msg);}
        catch(e){if(active(t))await draw(e.message);}
      }
      const tick=()=>{
        if(!active(t)){clearInterval(timer);return;}
        const seconds=Math.ceil((deadline-Date.now())/1000);
        if(seconds<=0){settle(false);return;}
        H('ncTimer').textContent='Reverting automatically in '+seconds+' seconds.';
      };
      const timer=setInterval(tick,250);tick();
      action('ncRevert',()=>settle(false));action('ncKeep',()=>settle(true));H('ncRevert').focus();
    }
    action('ncModeTry',()=>preview('mode',d.choices[Number(H('ncMode').value)]));
    if(H('ncAdaptive'))action('ncAdaptive',()=>preview('adaptive',!d.adaptive));
    if(H('ncScaleTry'))action('ncScaleTry',()=>preview('scale',Number(H('ncScale').value)));
    if(H('ncHdrTry'))action('ncHdrTry',()=>preview('hdr',!d.hdr));
    if(colour)action('ncColourTry',()=>preview('colour',[...['ncFormat','ncDepth','ncRange'].map(id=>Number(H(id).value)),0]));
  }
  async function video(host,t){
    const data=await tool('video');
    if(!active(t))return;
    host.innerHTML=`<h3>RTX Video · ${esc(data.adapter)}</h3>
      <p>For compatible players and browsers. These are driver preferences, separate from game HDR. Windows HDR must be on for video HDR. Restart playback after saving.</p>
      <div id="ncFilm"></div><div class="tune-actions">${button('ncFilmUndo','Undo last video edit')}${button('ncFilmSave','Review video',true)}</div>`;
    const edits={};
    for(const [k,r] of Object.entries(data.fields)){
      const line=document.createElement('label');line.className='care-line driverLine';
      const bounds=Array.isArray(r.options)?r.options:null;
      line.innerHTML=`<span>${esc(r.label)}${bounds?`<small>${bounds.join('–')}${/(Contrast|Saturation)$/.test(r.label)?' · 100 neutral':''}</small>`:''}</span>`;
      const field=document.createElement(bounds?'input':'select');
      if(bounds){field.type='number';[field.min,field.max]=bounds;field.placeholder='Driver default';field.value=r.value??'';}
      else{
        const values=Object.entries(r.options);
        if(!(r.value in r.options))values.unshift(['','Driver default']);
        field.innerHTML=options(values,r.value??'');
      }
      field.oninput=()=>{
        if(field.value===''||Number(field.value)===r.value)delete edits[k];else edits[k]=Number(field.value);
        line.classList.toggle('edited',k in edits);
      };
      line.append(field);H('ncFilm').append(line);
    }
    H('ncFilmUndo').disabled=!data.undo.length;
    function check(undo){
      if(!undo)for(const f of host.querySelectorAll('input'))if(!f.reportValidity())return;
      const keys=undo?data.undo:Object.keys(edits);
      if(!keys.length){notify('Choose a video change.');return;}
      host.innerHTML='<h3>Review RTX Video</h3><p>Uses undocumented driver preferences. The driver may cache them until sign-in.</p>'+
        keys.map(k=>`<div class="care-line">${esc(data.fields[k].label)}<strong>${undo?'Restore previous':esc(val(data.fields[k],data.fields[k].value)+' → '+val(data.fields[k],edits[k]))}</strong></div>`).join('')+
        `<div class="tune-actions">${button('ncFilmBack','Cancel')}${button('ncFilmCommit','Confirm video changes',true)}</div>`;
      action('ncFilmBack',()=>draw());
      action('ncFilmCommit',async()=>{
        lock(true);let msg;
        try{msg=await tool('videoSave',{edits,undo,revision:data.revision});}finally{lock(false);}
        if(active(t))await draw(msg);
      });
    }
    action('ncFilmUndo',()=>check(true));action('ncFilmSave',()=>check(false));
  }
  async function benchmark(host,t){
    host.innerHTML=`<div class="tune-actions"><h3>GPU readings</h3>${button('ncPoll','Start live readings')}</div>
      <div class="ncMetrics" id="ncSensors">Reading sensors…</div>
      <h3>Frame-time comparison</h3>
      <p>${profile.exe?'Capture the same scene twice. Switch back to your game within 5 seconds. PresentMon measures application presents. Lows use the 99th and 99.9th percentile frame times.':
      'Choose a running game from Games or load a filename above to capture frame times and compare runs.'}</p>
      ${profile.exe?`<div class="tune-actions"><select id="ncDuration" aria-label="Capture duration"><option value="15">15 seconds</option><option value="30">30 seconds</option><option value="60">60 seconds</option></select>${button('ncCSV','Import CSV')}${button('ncRun','Start capture',true)}</div><div id="ncRuns"></div>`:button('ncGames','Find a game')}`;
    const metric=(label,v)=>`<div>${esc(label)}<strong>${esc(v)}</strong></div>`;
    let live=false;
    async function poll(){
      if(!active(t))return;
      if(!document.hidden){
        try{
          const data=await tool('hardware');
          if(!active(t))return;
          H('ncSensors').innerHTML=data.map(r=>[
            ['Driver '+r.driver_version,r.name.replace('NVIDIA GeForce ','')],
            ['GPU',r['utilization.gpu']+'%'],['Temperature',r['temperature.gpu']+' °C'],
            ['VRAM',r['memory.used']+' / '+r['memory.total']+' MiB'],['Power',r['power.draw']+' W'],
            ['Core / memory',r['clocks.gr']+' / '+r['clocks.mem']+' MHz'],['Fan',r['fan.speed']+'%'],
            ['PCIe','Gen '+r['pcie.link.gen.current']+' ×'+r['pcie.link.width.current']]
          ].map(([k,v])=>metric(k,v.includes('N/A')?'Unavailable':v)).join('')).join('');
        }catch(e){if(active(t))H('ncSensors').textContent=e.message;}
      }
      if(live&&active(t))sensors=setTimeout(poll,3000);
    }
    action('ncPoll',()=>{
      live=!live;clearTimeout(sensors);H('ncPoll').textContent=live?'Stop live readings':'Start live readings';if(live)poll();
    });
    poll();
    if(!profile.exe){action('ncGames',()=>go('Games'));return;}
    function runs(records){
      if(!active(t)||!records)return;
      const el=H('ncRuns'), [a,b]=records;
      if(!a){el.innerHTML='<p>No recorded runs yet. Capture needs the NVIDIA FrameView SDK. You can also import a PresentMon CSV.</p>';return;}
      const scale=Math.max(1,...a.graph,...(b?.graph||[]));
      const plot=(r,color)=>`<polyline fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke" points="${r.graph.map((n,i)=>[500*i/Math.max(1,r.graph.length-1),98-n/scale*92].join(',')).join(' ')}"/>`;
      const delta=b?Math.round((a.p99-b.p99)*100)/100:0;
      const advice=[];
      if(b&&a.seconds!==b.seconds)advice.push('Match capture duration before comparing.');
      if(b&&a.p99>b.p99*1.05)advice.push('The slower frames took longer. Repeat the same scene before keeping this profile.');
      if(a.p99>a.ms*2)advice.push('Large spikes. Check shader compilation and background activity before raising the cap.');
      const cap=profile.rows.limit?.value;
      if(cap>0&&a.fps>=cap*.98&&a.fps<=cap*1.02)advice.push('This run is near the '+cap+' FPS profile cap. Compare lows before changing image quality.');
      if(a.revision&&a.revision!==profile.revision)advice.push('Your current driver settings differ from this result. Capture a new run.');
      if(!advice.length)advice.push('Compare with your display frame budget. Keep changes only if repeated runs improve pacing.');
      el.innerHTML=`<div class="ncMetrics">${metric('Average FPS',a.fps)}${metric('1% low',a.low)}${metric('0.1% low',a.tail??'Under 1,000 frames')}${metric('99th percentile',a.p99+' ms')}</div>
        <p>Peak frame time · 0–${Number(scale).toFixed(1)} ms · Latest in blue${b?', previous in grey':''}</p>
        <svg class="ncPlot" viewBox="0 0 500 102" preserveAspectRatio="none" aria-label="Peak frame time by interval">${b?plot(b,'#9096a4'):''}${plot(a,'#40caff')}</svg>
        <p>${b?'99th percentile '+(delta>0?'+':'')+delta+' ms compared with the previous run. '+(a.revision&&b.revision?(a.revision===b.revision?'Same profile.':'Profile changed.'):'CSV settings unknown.'):'Repeat this scene to compare.'}</p>
        <p class="ncAdvice">${esc(advice.join(' '))}</p>
        ${records.map(r=>`<div class="care-line"><span>${esc(date(r.time))} · ${esc(r.mode)} · ${esc(r.frames)} frames</span><strong>${esc(r.fps)} FPS · ${esc(r.p99)} ms P99</strong></div>`).join('')}`;
    }
    async function measure(action){
      lock(true);notify(action==='capture'?'Return to the game now. Capture begins in 5 seconds.':'Choose a PresentMon CSV.');
      live=false;clearTimeout(sensors);H('ncPoll').textContent='Start live readings';
      try{runs(await tool(action,{exe:profile.exe,seconds:Number(H('ncDuration').value)}));}finally{lock(false);}
    }
    action('ncRun',()=>measure('capture'));action('ncCSV',()=>measure('csv'));
    runs(await tool('runs',{exe:profile.exe}));
  }
  await load(exe);
}
