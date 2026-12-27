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
