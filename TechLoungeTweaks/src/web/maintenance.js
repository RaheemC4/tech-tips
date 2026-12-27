'use strict';

const carePages=[
  ['health','Health','shield','PC status'],
  ['history','History','history','Undo changes'],
  ['activity','Activity','clock','Activity'],
  ['monitor','Monitor','shield','Monitor']
];
let healthRequest=0;
async function refreshHealth() {
  const request=++healthRequest;
  const report=await api('maintenance_summary');
  if (!report?.events) return null;
  if (request===healthRequest) markHealth(report);
  return report;
}
function markHealth(data) {
  const review=data.lowSpace || data.restart || data.shutdown || data.devices || data.changed.length || data.unknown.length;
  H('pcHealth').classList.toggle('attention',!!review);
  H('pcHealth').setAttribute('aria-label',review?'PC status, needs attention':'PC status');
}

// Share one sample between Overview and PC status. Stop when neither is visible.
let readingTimer, readingBusy=false, lastReading;
function wantsReadings() {
  return !document.hidden && document.body.classList.contains('launch-ready') && !document.querySelector('dialog[open]') &&
    (H('shell').inert ? H('careBody')?.dataset.page==='health' : STATE.page==='Home');
}
function syncReadings(force=false) {
  const active=wantsReadings();
  if (!active || force) {
    clearTimeout(readingTimer);
    readingTimer=null;
  }
  if (!active || readingBusy || readingTimer) return;
  paintReadings(lastReading);
  readingTimer=setTimeout(sampleReadings,force?0:300);
}
async function sampleReadings() {
  readingTimer=null;
  if (!wantsReadings()) return;
  readingBusy=true;
  try {
    const data=await api('health_readings');
    lastReading=Array.isArray(data?.temperatures)?data:null;
    if (wantsReadings()) paintReadings(lastReading);
    if (data && !regularClean.pending && !regularClean.running) {
      if (data.cleanupEstimate) {
        regularClean.estimate=data.cleanupEstimate;
        paintSpace();
      } else if (regularClean.estimate && data.cleanupEstimate===null && Date.now()-regularClean.stamp>=60000) {
        regularClean.estimate=null;
        scanCleanup();
      }
    }
  } finally {
    readingBusy=false;
    if (wantsReadings()) readingTimer=setTimeout(sampleReadings,5000);
  }
}
document.addEventListener('visibilitychange',()=>syncReadings());
function paintReadings(data) {
  const temperatures=data?.temperatures||[];
  const cpu=temperatures.find(t=>t.name==='Processor');
  const cards=temperatures.filter(t=>t.name!=='Processor');
  const cell=(label,usage,temp)=>{
    const value=Number.isFinite(usage)?usage+'%':data===undefined?'…':'N/A';
    return `<div><span>${label}</span> <strong>${value}</strong>${temp?`<small>${Number(temp.degrees)} °C</small>`:''}</div>`;
  };
  const html=cell('CPU',data?.cpu,cpu)+cell('GPU',data?.gpu,cards.length===1?cards[0]:null)+cell('RAM',data?.ram);
  H('homeReadings').innerHTML=html;
  const detail=H('careReadings');
  if (!detail) return;
  detail.innerHTML=html;
  const lines=[];
  if (data) {
    lines.push(`${data.available} GB of ${data.total} GB memory free.`);
    if (cards.length>1) for (const t of cards) lines.push(`${t.name} ${t.degrees} °C.`);
    const missing=[!cpu?'CPU':'',!cards.length?'GPU':''].filter(Boolean);
    if (missing.length) lines.push(`Windows isn’t sharing a ${missing.join(' or ')} temperature reading.`);
  } else lines.push(data===undefined?'Reading your PC…':'Readings unavailable. We’ll try again shortly.');
  H('sensorNote').textContent=lines.join(' ');
}

const activityDate=new Intl.DateTimeFormat('en-US',{year:'numeric',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',hour12:true});
function activityLabel(label) {
  // Previous versions saved the action prompt as part of the result.
  const batch=label.match(/^Driver updates · (\d+) of (\d+) installed\b/);
  if (batch) return `Driver updates · ${batch[1]} of ${batch[2]} installed at the time`;
  return label.replace(/\. Restart your PC to finish\.$/,'.').replace('Driver rollback · Restart your PC to finish the rollback.','Driver rollback requested');
}
async function undoSaved(item) {
  const ok=await confirmAction('Undo this change?',`Restore the previous setting for “${item.name}”? Other tweaks will stay as they are.`,'Undo change');
  if (!ok) return openMaintenance('history');
  if (BULK_BUSY || Object.keys(INFLIGHT).length) return banner('Wait for your other changes to finish.');
  BULK_BUSY=true;
  try {
    const result=await api('restore_saved_tweak',item.key,item.id);
    if (result?.ok) {
      reconcileTweaks({applied:{[item.key]:result.applied}},[]);
      Lunar.message(result.message,4500);
    } else banner(result?.message || 'Couldn’t undo this change. Review it in Tweaks.');
  } finally { BULK_BUSY=false; }
  await rescan();
  refreshHealth();
}
async function undoSession(){
  if (!await confirmAction('Undo changes from this session?',
    'Restore supported changes from this session. Settings changed elsewhere will be skipped. Drivers, apps and files stay as they are.','Undo session'))
    return openMaintenance('history');
  await runBulk('revert');
  refreshHealth();
}

function openMaintenance(tab='health') {
  const buttons=carePages.map(([key,id,,label])=>`<button class="btn ghost" id="care${id}" data-page="${key}" aria-controls="careBody">${label}</button>`);
  showModal(`<div class="modal-card maintenance">
    <div class="care-head"><h2>Your PC</h2><button class="btn ghost" id="careClose">Done</button></div>
    <div class="care-pages" role="group" aria-label="Your PC">${buttons.join('')}</div>
    <div id="careBody" tabindex="0"></div></div>`);
  H('careClose').onclick=closeModal;
  const body=H('careBody'), controls=body.parentElement.querySelectorAll('[data-page]');
  let revision=0;
  const active=id=>id===revision && body.isConnected && !H('modal').inert;
  async function render(page) {
    const id=++revision;
    H('playFooter')?.remove();
    body.dataset.page=page;
    controls.forEach(b=>b.setAttribute('aria-pressed',b.dataset.page===page));
    body.scrollTop=0;
    body.innerHTML='<p role="status">Loading…</p>';
    const health=page==='health';
    syncReadings(health);
    if (page==='monitor') {
      await showMonitor(body,()=>active(id),()=>render(page));
      return;
    }
    const devices=health?api('health_devices'):null;
    const [data,saved]=await Promise.all([refreshHealth(),page==='history'?api('saved_tweaks'):null]);
    if (!active(id)) return;
    if (!data) {
      body.innerHTML='<p>Couldn’t load your PC details.</p><button class="btn ghost">Try again</button>';
      body.querySelector('button').onclick=()=>render(page);
      return;
    }
    const actions=[];
    function row(title,hint,button,action,stay=false) {
      const control=button?`<button class="btn ghost" data-care="${actions.push({action,stay})-1}">${button}</button>`:'';
      return `<div class="care-line"><div><strong>${textEscape(title)}</strong>
        <p>${textEscape(hint)}</p></div>${control}</div>`;
    }
    let html='';
    if (page==='activity') {
      html='<h3>Past activity</h3><p>These results are from earlier runs. Open PC status to see what needs attention now.</p>';
      html+=data.events.length?data.events.slice(0,60).map(e=>row(activityLabel(e.label),activityDate.format(e.time*1000))).join(''):
        '<p class="care-empty">No activity recorded yet.</p>';
    } else if (page==='history') {
      if (!Array.isArray(saved)) html+='<p>Couldn’t load saved changes. Try opening Undo changes again.</p>';
      else if (!saved.length && !data.undo) html+='<h3>No tweaks to undo</h3><p>Check Monitor for newer changes. Supported backups appear here when their saved values still match.</p>';
      else if (saved.length) {
        html+='<h3>Undo one tweak</h3><p>Restore a tweak to its previous setting. These changes stay available after you close the app.</p>';
        if (saved.length>1) html+=row('Undo latest changes','Go back one step for each of the '+saved.length+' switches below.','Review',()=>restoreBatch(saved,false));
        for (const item of saved) html+=row(item.name,activityDate.format(item.time*1000)+(item.depth>1?' · '+item.depth+' steps saved':''),'Undo',()=>undoSaved(item));
      }
      if (data.undo) html+=row('Undo this session','Restore all supported tweaks changed since you opened the app. This option ends when you close it.','Undo session',undoSession);
      html+='<h3>Other changes</h3>';
      html+=row('Compression','Turn off compression for Windows or a folder. You’ll need free space.','Open compression',()=>openCleanup('cleanCompression'));
      html+=row('Ignored drivers','Show updates you previously hid.','View ignored',()=>openMatch({route:'Drivers',view:'showIgnored'}));
      html+='<p class="care-foot">Disk cleanup permanently deletes files. You can’t restore them here.</p>';
    } else {
      if (data.shutdown || data.restart) {
        const reasons=data.reasons?.length?data.reasons.join(', '):'A change made in this app';
        const instruction=data.shutdown?'Save your work, shut down your PC and turn it back on.':'Save your work, then choose Restart from the Windows power menu.';
        html+=`<div class="care-notice">${svg('refresh-cw')}<div><strong>${data.shutdown?'Shut down to finish':'Restart Windows to finish'}</strong>
          <p>${textEscape(reasons)}</p><p>${instruction}</p></div></div>`;
      }
      html+=row('Windows drive',data.lowSpace==null?'Couldn’t check free space.':`${data.freeGB} GB free. ${data.lowSpace?'Space is running low.':'You have enough space.'}`,
        data.lowSpace?'Disk cleanup':'',()=>openCleanup());
      html+=`<div id="careDevices">${row('Devices','Checking connected devices…','Drivers',()=>show('Drivers'))}</div>`;
      const note=!data.checked?'Checking your tweaks…':!data.bootKnown?'Windows didn’t report when it last restarted.':
        data.changed.length?`${data.changed.length} ${data.changed.length===1?'tweak has':'tweaks have'} changed since your last restart.`:
        data.compared?`All ${data.compared} tweaks we could check kept their settings.`:
        'We’ll check what stayed the same when you open the app after restarting Windows.';
      html+=row('Tweaks after a restart',note,'Recheck tweaks',async b=>{
        b.disabled=true;
        b.textContent='Checking…';
        try {
          await rescan();
          if (active(id)) {
            await render(page);
            if (body.isConnected && !H('modal').inert) body.focus();
          }
        } finally { b.disabled=false; }
      },true);
      for (const key of [...data.changed,...data.unknown]) {
        const t=STATE.tweaks.find(t=>t.key===key);
        if (t) html+=row(t.name,data.unknown.includes(key)?'Couldn’t read this setting.':
          (data.previous?.[key]===true?'On before the restart. Now off.':data.previous?.[key]===false?
          'Off before the restart. Now on.':'Changed since the restart.'),'Review',()=>openMatch({route:filterRoute(t.category),t}));
      }
      html+='<h3>Current usage</h3><div class="pc-readings" id="careReadings"></div><p id="sensorNote"></p>';
    }
    body.innerHTML=html;
    body.querySelectorAll('[data-care]').forEach(b=>b.onclick=()=>{
      const {action,stay}=actions[+b.dataset.care];
      if (!stay) closeModal();
      action(b);
    });
    if (health) {
      paintReadings(lastReading);
      const report=await devices;
      if (!active(id)) return;
      const result=H('careDevices').querySelector('p');
      const list=new Intl.ListFormat('en-GB');
      const notes=[];
      if (!report?.problems) notes.push('Couldn’t check your devices. Try Drivers.');
      if (report?.problems?.length) notes.push('Windows reported a problem with '+list.format(report.problems)+'.');
      if (report?.missing?.length) notes.push('Windows can’t detect '+list.format(report.missing)+'. Check the connection if you use this equipment.');
      result.textContent=notes.join(' ')||'Windows reports no device problems.';
      markHealth({...data,devices:report?.problems?.length});
    }
  }
  controls.forEach(b=>b.onclick=()=>{ if (body.dataset.page!==b.dataset.page) render(b.dataset.page); });
  return render(tab);
}
for (const [key,id,icon] of carePages) {
  const button=H('pc'+id);
  if (!button) continue;
  button.insertAdjacentHTML('afterbegin',svg(icon));
  button.onclick=()=>openMaintenance(key);
}
