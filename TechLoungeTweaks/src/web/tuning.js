'use strict';

async function restoreBatch(items, competitive) {
  const tab=competitive?'monitor':'history';
  const names=items.map(t=>t.name).join(', ');
  const title=competitive?'Use competitive stability mode?':'Undo the latest saved changes?';
  if (!await confirmAction(title,'Restore the previous values for '+names+'. Newer external changes will be skipped. This is a one-time change.','Restore'))
    return openMaintenance(tab);
  if (BULK_BUSY || Object.keys(INFLIGHT).length) return banner('Wait for other changes to finish.');
  BULK_BUSY=true;
  let result;
  try {
    const tokens=Object.fromEntries(items.map(t=>[t.key,competitive?t.restore:t.id]));
    result=await api('restore_group',tokens,competitive);
  } finally { BULK_BUSY=false; }
  await rescan();
  const message=result?.message||'Check the settings again before retrying.';
  if (result?.ok) Lunar.message(message,5500);
  else banner(message);
}

async function showMonitor(body,active,reload) {
  const data=await api('tuning_report');
  if (!active()) return;
  if (!data?.rows) {
    body.innerHTML='<p>Couldn’t read the tweak history.</p><button class="btn ghost">Retry</button>';
    body.querySelector('button').onclick=reload;
    return;
  }
  const {rows,config}=data;
  const issues=rows.filter(t=>['conflict','unavailable'].includes(t.state));
  const stable=rows.filter(t=>t.restore);
  const esc=textEscape;
  const checkbox=(key,title,hint)=>`<label class="care-line"><span><strong>${title}</strong><span class="tune-note">${hint}</span></span>
      <input type="checkbox" id="${key}" ${config[key]?'checked':''}></label>`;
  const status={matched:'Matches',conflict:'Changed',unavailable:'Unreadable',untracked:'No backup'};
  const value=v=>esc(v??'Unset');
  function evidence(t) {
    const fields=t.fields.map(f=>`<p>${esc(f.name)} · ${value(f.current)}${t.history.length?' / saved '+value(f.expected):''}</p>`).join('');
    const history=t.history.map(item=>`<p>${activityDate.format(item.time*1000)} · ${item.before.map(value).join(', ')} → ${item.after.map(value).join(', ')}</p>`).join('');
    return `<details class="audit-row"><summary>${esc(t.name)} <span>${status[t.state]}</span></summary>
      <p><b>${esc(t.level)}</b> · ${esc(t.note)}</p>
      ${t.url?'<button class="btn ghost" data-source="'+esc(t.url)+'">Microsoft reference ↗</button>':''}
      ${fields||'<p>'+(t.persistent?'Couldn’t read all settings.':'Session only. Use Tweaks to check the live state.')+'</p>'}
      ${history?'<h3>Saved changes</h3>'+history:''}</details>`;
  }
  const matched=rows.filter(t=>t.state==='matched').length;
  body.innerHTML=`<div class="monitor">
    <div class="tune-strip"><div><strong>${issues.length?issues.length+' to review':'No conflicts detected'}</strong>
      <p>${matched} saved tweak${matched===1?' matches':'s match'} · ${data.playing?'Maintenance paused':'Checked just now'}</p></div>
      <button id="auditRefresh" class="btn ghost">Recheck</button></div>
    ${issues.length?'<p>Newer or unreadable values stay untouched. Expand a setting to compare.</p>'+issues.map(evidence).join(''):''}
    <div class="care-line"><div><strong>Competitive stability mode</strong>
      <p>${stable.length?'Restore priority, timing or graphics tweaks you applied. Review the list first.':'No matching changes to restore. Only saved scheduling, fullscreen and network tweaks are eligible.'}</p></div>
      <button id="stability" class="btn ghost" ${stable.length?'':'disabled'}>Review (${stable.length})</button></div>
    <div class="care-line"><div><strong>Tweak evidence</strong><p>See current values, saved changes and the limits of each check.</p></div>
      <button id="audit" class="btn ghost">Audit tweaks</button></div>
    ${checkbox('monitor','Monitor saved tweaks','The tray checks every five minutes and alerts you to changes. It never reapplies tweaks.')}
    ${checkbox('defer','Pause maintenance during play','Defer scheduled checks for full-screen games and the foreground games listed below.')}
    <details id="gameConfig"><summary>Games &amp; background apps <span>${config.games.length} games</span></summary>
      <p>Enter game filenames separated by commas, or browse for a game. Only the filename is saved.</p>
      <div class="tune-actions"><input type="text" aria-label="Game filenames" placeholder="cs2.exe, forza.exe" id="playGames" value="${esc(config.games.join(', '))}"><button id="addGame" class="btn ghost">Browse</button></div>
      <p>Lower these apps from Normal to Below normal while a listed game is in front. The tray restores its changes when you switch away or exit.</p>
      <div class="backgroundApps">${data.apps.map(app=>`<label><input type="checkbox" value="${esc(app)}" ${config.apps.includes(app)?'checked':''}>${esc(app)}</label>`).join('')}</div>
    </details>
    <div class="tune-actions"><span id="playNote" role="status">${data.tray===false?'Start the updated companion for background checks.':'Applies while the companion runs.'}</span><button class="btn" id="savePlay">Save settings</button></div>
  </div>`;
  function wireSources(){
    body.querySelectorAll('[data-source]').forEach(b=>b.onclick=()=>api('open_url',b.dataset.source));
  }
  wireSources();
  H('auditRefresh').onclick=reload;
  H('stability').onclick=()=>restoreBatch(stable,true);
  H('audit').onclick=()=>{
    footer.remove();
    body.scrollTop=0;
    body.innerHTML=`<div class="monitor"><div class="tune-actions"><button class="btn ghost" id="auditBack">Back</button>
      <input type="search" id="auditSearch" aria-label="Filter evidence" placeholder="Search tweaks or evidence"></div>
      <p>Registry values show configuration. They cannot prove an FPS or latency improvement.</p>
      <div id="evidence"></div></div>`;
    H('auditBack').onclick=reload;
    const search=H('auditSearch');
    const ordered=[...rows].sort((a,b)=>Number(a.level==='Setting only')-Number(b.level==='Setting only'));
    search.oninput=()=>{
      const matches=ordered.filter(t=>(t.name+' '+t.level+' '+t.note).toLowerCase().includes(search.value.trim().toLowerCase()));
      H('evidence').innerHTML=matches.map(evidence).join('')||'<p>No matching tweaks.</p>';
      wireSources();
    };
    search.oninput();
    search.focus();
  };
  const footer=H('playNote').parentElement;
  footer.id='playFooter';
  body.after(footer);
  const games=H('playGames'), note=H('playNote');
  const names=()=>games.value.split(',').map(s=>s.trim()).filter(Boolean);
  H('addGame').onclick=async()=>{
    const game=await api('select_game');
    if (typeof game==='string' && games.isConnected) games.value=[...new Set([...names(),game])].join(', ');
  };
  H('savePlay').onclick=async e=>{
    const button=e.currentTarget;
    button.disabled=true;
    const settings={monitor:H('monitor').checked,defer:H('defer').checked,games:names(),
      apps:[...body.querySelectorAll('.backgroundApps input:checked')].map(el=>el.value)};
    const result=await api('save_play_settings',settings);
    note.textContent=result?.ok?(data.tray===false?'Saved. Start the updated companion.':'Settings saved.'):result?.message||'Couldn’t save settings.';
    if (result?.ok && active()) H('gameConfig').querySelector('span').textContent=result.config.games.length+' games';
    button.disabled=false;
  };
}

async function openGraphics(exe='') {
  showModal(`<div class="modal-card maintenance graphics">
    <div class="care-head"><h2>NVIDIA driver settings</h2><button class="btn ghost" id="careClose">Done</button></div>
    <div class="tune-actions" id="driverTarget"><button class="btn ghost" id="globalProfile">Global</button>
      <input type="text" id="gameExe" placeholder="Game filename.exe" aria-label="Game filename">
      <button id="lookupGame" class="btn ghost">Load</button><button id="browseGame" class="btn ghost">Browse</button></div>
    <div id="careBody" tabindex="0"></div>
    <div class="tune-actions driverFooter"><span role="status" id="graphicsNote"></span>
      <button class="btn ghost" id="graphicsUndo" disabled>Undo last edit</button>
      <button class="btn" id="graphicsApply" disabled>Review</button></div></div>`);
  const body=H('careBody'), input=H('gameExe'), note=H('graphicsNote'), apply=H('graphicsApply'), undo=H('graphicsUndo');
  let serial=0;
  const active=t=>serial===t && body.isConnected && !H('modal').inert;
  H('careClose').onclick=closeModal;
  H('globalProfile').onclick=()=>load('');
  H('browseGame').onclick=async()=>{
    const game=await api('select_game');
    if (typeof game==='string' && active(serial)) load(game);
  };
  H('lookupGame').onclick=()=>{
    if (!input.value.trim()) { note.textContent='Enter a game filename.'; return; }
    load(input.value.trim());
  };
  input.onkeydown=e=>{if(e.key==='Enter') H('lookupGame').click();};
  async function load(target,message='') {
    const ticket=++serial;
    input.value=target;
    apply.disabled=undo.disabled=true;
    note.textContent='';
    body.scrollTop=0;
    body.innerHTML='<p>Reading NVIDIA settings…</p>';
    const data=await api('graphics_read',target);
    if (!active(ticket)) return;
    if (!data?.rows) {
      body.textContent=data?.message||'Couldn’t open the driver profile. Check the NVIDIA driver and try again.';
      return;
    }
    const scope=data.exe?(data.name||'New game profile'):'Global settings';
    const detail=!data.exe?'Applies to every application without its own override.':
      data.name?data.exe+' · This NVIDIA profile covers '+data.count+(data.count===1?' executable.':' executables.'):
      'A profile for '+data.exe+' will be created when you save.';
    const changes=new Map();
    body.innerHTML=`<div class="profileScope"><strong>${textEscape(scope)}</strong><p>${textEscape(detail)}</p></div>
      <p>Reset removes a custom override. DLSS controls require a compatible game, driver and GPU. Enable the matching override to use a model.</p>`;
    function update(){
      const changed=input.value.trim().toLowerCase()!==data.exe;
      undo.disabled=changed||!data.undo.length;
      apply.disabled=changed||!changes.size;
      note.textContent=changed?'Load the game before editing.':changes.size?changes.size+' pending':message||'Only edited settings are saved.';
    }
    input.oninput=update;
    for (const [key,row] of Object.entries(data.rows)) {
      const wrap=document.createElement('div');
      wrap.className='care-line driverLine';
      const source=row.custom?'Custom':data.exe?'Inherited or predefined':'Driver default';
      wrap.innerHTML=`<label for="drs-${key}">${textEscape(row.label)}<small>${source}</small></label>`;
      const field=document.createElement(row.options?'select':'input');
      field.id='drs-'+key;
      if (row.options) {
        for (const [id,name] of Object.entries(row.options)) field.add(new Option(name,id));
        if (!(row.value in row.options)) field.add(new Option(row.value===null?'Driver default':'Driver value · '+row.value,String(row.value)));
      } else {
        field.type='number'; field.min=0; field.max=1000;
        wrap.querySelector('small').textContent+=' · 0 off, 20–1000 FPS';
      }
      field.value=String(row.value);
      const reset=document.createElement('button');
      reset.className='btn ghost'; reset.textContent='Reset'; reset.disabled=!row.custom;
      reset.setAttribute('aria-label','Reset '+row.label);
      field.oninput=()=>{
        const n=Number(field.value);
        if (!row.options && (field.value===''||!Number.isInteger(n)||n<0||n>1000||(n>0&&n<20))) {
          field.setCustomValidity('Use 0 or a whole number from 20 to 1000.');
        } else field.setCustomValidity('');
        if (field.value===String(row.value)) changes.delete(key);
        else changes.set(key,n);
        wrap.classList.toggle('edited',changes.has(key));
        reset.disabled=!row.custom&&!changes.has(key);
        update();
      };
      reset.onclick=()=>{
        if (changes.has(key)) {
          field.disabled=false; field.value=String(row.value);
          field.oninput(); reset.textContent='Reset';
        } else {
          changes.set(key,null); reset.textContent='Keep';
          field.disabled=true; wrap.classList.add('edited'); update();
        }
      };
      wrap.append(field,reset);
      body.append(wrap);
    }
    async function review(revert){
      for (const el of body.querySelectorAll('input,select')) if (!revert&&!el.reportValidity()) return;
      const keys=revert?data.undo:[...changes.keys()];
      const labels=keys.map(k=>{
        const r=data.rows[k], v=changes.get(k);
        return r.label+(revert?'':v===null?' → Reset':' → '+(r.options?.[v]??v+' FPS'));
      });
      const yes=await confirmAction(revert?'Undo last matching edits?':'Save NVIDIA settings?',
        scope+' · '+detail+' '+labels.join(', '),revert?'Undo':'Save');
      let result;
      if (yes) {
        result=await api('graphics_edit',data.exe,data.revision,revert?{}:Object.fromEntries(changes),revert);
        if (!data.exe) { await api('nvprofile_refresh'); await refreshNvProfile(); loadNvSettings(); }
      }
      if (!H('shell').inert && H('nvEditor')) {
        await openGraphics(data.exe);
        if (yes && H('graphicsNote')) H('graphicsNote').textContent=result?.message||'Unable to verify. Reload the profile.';
      }
    }
    apply.onclick=()=>review(false);
    undo.onclick=()=>review(true);
    update();
  }
  await load(exe);
}

