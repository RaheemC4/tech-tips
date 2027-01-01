'use strict';

// Separate lists, selections and results. Only the standard scan is shared with Overview.
function cleanupView() {
  return {items:[], choices:new Map(), stamp:0, pending:null, error:'',
    running:false, message:'', log:[], failed:false, result:null};
}
const regularClean=cleanupView(), advancedClean=cleanupView();
let cleanView=regularClean, cleanupDisk=null, memoryReady;
const cleanupModes={cleanStandard:regularClean, cleanAdvanced:advancedClean, cleanCompression:folderJob};

function paintSpace() {
  const job=[regularClean,advancedClean].find(view=>view.running);
  const nav=document.querySelector('[data-nav="Disk Cleanup"]');
  if (nav) {
    const label=job ? 'Cleaning…' : 'Disk cleanup';
    nav.querySelector('span').textContent=label;
    nav.setAttribute('aria-label',job?'Disk cleanup in progress':label);
    nav.title=job?.message || label;
  }
  const label=H('spaceAvailable');
  if (!label) return;
  const view=regularClean;
  const found=view.estimate || (view.stamp && human(view.items.reduce((sum,item)=>sum+item.bytes,0)));
  label.textContent = job ? 'Cleaning…' : view.pending ? 'Scanning…' :
    view.error ? 'Retry scan' : found ? found+' found' : 'Scan for files';
}
function scanCleanup(force=false, afterRun=false, view=regularClean) {
  if (view.running || view.pending) return view.pending;
  if (!force && view.stamp && Date.now()-view.stamp < 60000) return;
  const advanced=view===advancedClean;
  view.error='';
  // An automatic inventory refresh must not erase the last job's receipt.
  if (force && !afterRun) Object.assign(view,{result:null,failed:false,log:[]});
  if (advanced) {
    view.choices.clear();
    if (view===cleanView && STATE.page==='Disk Cleanup') H('cleanList')?.querySelectorAll('input').forEach(row=>row.checked=false);
  }
  view.pending=api(advanced?'scan_caches':'clean_scan').then(result=>{
    if (!Array.isArray(result?.items) || (!advanced && (!result.items.length || !result.disk)))
      throw new Error(result?.message || 'Could not scan this PC. Choose Rescan to try again.');
    view.items=result.items;
    view.estimate=result.estimate;
    for (const item of view.items) if (!item.bytes && !item.default) view.choices.delete(item.id);
    if (result.disk) cleanupDisk=result.disk;
    view.stamp=Date.now();
  }).catch(error=>{
    view.items=[];
    view.stamp=0;
    view.error=error.message;
  }).finally(()=>{
    view.pending=null;
    paintSpace();
    if (view===cleanView && STATE.page==='Disk Cleanup' && H('cleanList')) renderClean();
  });
  paintSpace();
  if (view===cleanView && STATE.page==='Disk Cleanup' && H('cleanList')) paintCleanJob();
  return view.pending;
}

function openCleanup(id='cleanStandard') {
  const target=cleanupModes[id] || regularClean;
  if (STATE.page!=='Disk Cleanup') {
    if (!cleanView.running) cleanView=target;
    show('Disk Cleanup');
  } else if (target!==cleanView && !cleanView.running) {
    cleanView=target;
    showCleanupMode();
    H('scroll').scrollTop=0;
  }
  if (id==='memoryOptions') H('memoryPanel').open=true;
  if (id==='memoryOptions') memoryReady?.then(()=>{
    if (STATE.page==='Disk Cleanup' && cleanView===target && H(id)?.getClientRects().length) H(id).focus();
  });
}
function showCleanupMode() {
  const folders=cleanView===folderJob;
  for (const [id,mode] of Object.entries(cleanupModes)) H(id).setAttribute('aria-pressed',String(mode===cleanView));
  H('cleanSummary').hidden=H('cleanBody').hidden=folders;
  H('folderSummary').hidden=H('folderPanel').hidden=!folders;
  H('cleanup').classList.toggle('folder-mode',folders);
  if (folders) return showFolderPanel();
  scanCleanup(false,false,cleanView);
  renderClean();
}
function lockCleanupModes(busy) {
  for (const id of Object.keys(cleanupModes)) H(id).disabled=busy;
}
function memoryReading(last) {
  if (!last) return 'Right-click the desktop → Show more options → Reduce Memory to see a result here.';
  if (last.dwmExitCode===1223) return 'The last request was cancelled.';
  const size=n=>n.toLocaleString(undefined,{maximumFractionDigits:2});
  const gb=n=>size(n/1e9)+' GB';
  const change=last.afterBytes-last.beforeBytes;
  const rows=[];
  if (Number.isFinite(last.usedBeforeBytes) && Number.isFinite(last.usedAfterBytes))
    rows.push('In use '+gb(last.usedBeforeBytes)+' → '+gb(last.usedAfterBytes));
  if (Number.isFinite(change)) {
    const delta=Math.abs(change);
    rows.push('Available '+gb(last.beforeBytes)+' → '+gb(last.afterBytes)+' ('+
      (change>0?'+':change<0?'−':'')+(delta && delta<10000?delta+' bytes':size(delta/1e6)+' MB')+')');
  } else rows.push('RAM readings unavailable');
  if (last.dwmExitCode) rows.push('DWM skipped (code '+last.dwmExitCode+')');
  if (last.appsSkipped) rows.push('Apps skipped '+last.appsSkipped);
  return rows.join(' · ');
}
async function memoryOptions() {
  const panel=H('memoryPanel'), toggle=H('idleMemory'), hint=H('idleHint'), clear=H('clearStandby');
  const messages={
    off:'Off. Turn on to check every minute while you’re signed in.',
    on:'Checks every minute while you’re signed in. Runs silently.',
    external:'A separate DWM task is active. Tech Lounge will leave it in control.',
    standard:'Automatic checks require an administrator signed in to this desktop.',
    unavailable:'Couldn’t verify the task. Reopen Tech Lounge to retry.'
  };
  const render=data=>{
    if (!panel.isConnected || !data?.available) return;
    panel.hidden=false;
    const mode=data.automatic;
    toggle.checked=mode==='on';
    toggle.disabled=mode!=='on' && mode!=='off';
    hint.textContent=messages[mode] || messages.unavailable;
    H('memoryLast').textContent=memoryReading(data.last);
    clear.disabled=!data.standby;
    H('standbyHelp').hidden=!!data.standby;
  };
  async function refresh(){
    const result=await api('memory_management');
    if (panel.isConnected && !toggle.matches('[aria-busy]')) render(result);
  }
  toggle.onchange=async()=>{
    const wanted=toggle.checked;
    toggle.disabled=true;
    toggle.setAttribute('aria-busy','true');
    const result=await api('memory_management',wanted);
    toggle.removeAttribute('aria-busy');
    if (result?.available) render(result);
    else {
      toggle.checked=!wanted;
      await refresh();
      hint.textContent='Couldn’t change the task. Check administrator access and try again.';
    }
  };
  clear.onclick=async()=>{
    if (!await confirmAction('Clear the standby list?',
        'This discards cached data across the PC. Games may stutter and apps may load more slowly. Windows already counts this RAM as available.',
        'Clear standby list') || !panel.isConnected) return;
    clear.disabled=true;
    const result=await api('clear_standby',true);
    clear.disabled=false;
    if (panel.isConnected) H('standbyStatus').textContent=result?.ok?'RAMMap finished.':'Couldn’t complete the RAMMap request.';
  };
  panel.ontoggle=()=>{if(panel.open)refresh();};
  await refresh();
}
function pageClean() {
  pageShell('Disk Cleanup', {crumb:'System › Disk Cleanup'}, `
    <div id="cleanup">
      <div id="folderSummary" hidden></div>
      <div class="clean-summary" id="cleanSummary">
        <section class="clean-hero" aria-labelledby="cleanTotal">
          <div class="clean-kicker">${svg('hard-drive')}<span id="cleanStage"></span></div>
          <div role="status" aria-atomic="true">
            <h2 id="cleanTotal"></h2>
            <p id="cleanStatus"></p>
          </div>
          <div class="clean-actions">
            <button class="btn" id="cleanRun" onclick="runClean()">${svg('brush-cleaning')}<span></span></button>
            <button class="btn ghost" id="cleanRescan" onclick="scanCleanup(true,false,cleanView)">${svg('refresh-cw')}<span>Rescan</span></button>
          </div>
        </section>
        <div id="diskUsage" hidden>
          <span id="diskLbl"></span><div class="clean-track"><i id="diskBar"></i></div><strong id="diskFree"></strong>
        </div>
      </div>
      <div class="cleanup-options">
        <div class="clean-modes" role="group" aria-label="Cleanup options">
          <button id="cleanStandard">Standard</button>
          <button id="cleanAdvanced">Advanced</button>
          <button id="cleanCompression">Compression</button>
        </div>
      </div>
      <div id="folderPanel" hidden></div>
      <div id="cleanBody">
      <details id="memoryPanel" class="clean-details" hidden>
        <summary id="memoryOptions">${svg('chevron-right')}Memory settings and last result</summary>
        <section class="memory-settings">
          <div class="desktop-options">
            <label><span>Automatic DWM cleanup<small id="idleHint" role="status"></small></span>
              <input id="idleMemory" type="checkbox" role="switch" aria-label="Automatic DWM cleanup" aria-describedby="idleHint idleRules" disabled>
            </label>
          </div>
          <p id="idleRules">Checks require 60 seconds idle, at least 512 MiB in DWM and at most 15% RAM available. Waits 30 minutes between attempts. Skips games, fullscreen apps and presentations.</p>
          <h3>Last desktop cleanup</h3>
          <p id="memoryLast" role="status"></p>
          <p>Changes are temporary. Other activity can affect both readings.</p>
          <h3>Advanced · Standby memory</h3>
          <p>Windows can reuse this cache. Clearing it can slow loading and cause stutter.</p>
          <p id="standbyHelp">Requires Microsoft RAMMap in Program Files\\Sysinternals (RAMMap64.exe or RAMMap64a.exe on ARM64).</p>
          <button class="btn ghost" id="clearStandby" disabled>Clear standby list…</button>
          <span id="standbyStatus" role="status"></span>
        </section>
      </details>
      <details id="cleanDetails" class="clean-details" hidden>
        <summary>${svg('chevron-right')}Cleanup details</summary><div id="cleanLog"></div>
      </details>
      <div id="cleanGroup" hidden>
        <div class="clean-heading"><h3 id="cleanHeading">Files to remove</h3><span id="cleanCount" role="status"></span></div>
        <div class="clean-list" id="cleanList"></div>
      </div>
      <details id="cleanEmpty" class="clean-details" hidden>
        <summary>${svg('chevron-right')}<span></span></summary><div></div>
      </details>
      </div>
    </div>`);
  for (const id of Object.keys(cleanupModes)) H(id).onclick=()=>openCleanup(id);
  H('cleanList').onchange=e=>{
    cleanView.choices.set(e.target.dataset.cl,e.target.checked);
    cleanView.result=null;
    cleanView.failed=false;
    paintCleanJob();
  };
  memoryReady=memoryOptions();
  showCleanupMode();
}
function chosenForCleanup(item) {
  return item.bytes>0 && !item.blocked &&
    (cleanView.choices.get(item.id) ?? (cleanView===regularClean && item.default));
}
function renderClean() {
  const view=cleanView, advanced=view===advancedClean;
  H('cleanHeading').textContent=advanced?'Optional caches':'Files to remove';
  const d = cleanupDisk;
  H('diskUsage').hidden = advanced || !d?.total || !d.freeH;
  if (!H('diskUsage').hidden) {
    H('diskLbl').textContent = `Drive ${d.drive || 'C'}:  ${d.usedH} of ${d.totalH} used`;
    H('diskFree').textContent = d.freeH + ' free';
    H('diskBar').style.transform = `scaleX(${Math.min(1, d.used / d.total)})`;
  }
  const items=view.items.filter(it=>it.bytes>0);
  const empty=view.items.filter(it=>!it.bytes);
  H('cleanGroup').hidden=!items.length;
  H('cleanList').innerHTML=items.map((it,i)=>`
    ${advanced && it.group!==items[i-1]?.group ? `<h4>${textEscape(it.group)}</h4>` : ''}
    <label class="clean-row">
      <input type="checkbox" ${chosenForCleanup(it)?'checked':''} data-cl="${textEscape(it.id)}" ${it.blocked?'disabled data-blocked':''}>
      <span class="clean-copy"><b>${textEscape(it.name)}</b><span class="${it.blocked?'clean-blocked':''}">${textEscape(it.blocked || it.desc)}</span></span>
      <span class="clean-size"><b>${textEscape(it.human || human(it.bytes))}</b>
        ${it.files ? `<span>${it.files.toLocaleString()} ${it.files===1?'file':'files'}</span>` : ''}</span>
    </label>`).join('');
  const disclosure = H('cleanEmpty');
  disclosure.hidden = !empty.length;
  disclosure.querySelector('summary span').textContent = empty.some(it=>it.unavailable) ? 'Empty or unavailable categories' :
    empty.length === 1 ? '1 empty category' : empty.length + ' empty categories';
  disclosure.querySelector('div').innerHTML = empty.map(it =>
    `<div class="clean-empty"><span>${textEscape(it.name)}</span><span>${it.unavailable?'Couldn’t read':'0 B'}</span></div>`).join('');
  paintCleanJob();
}
function recalcClean() {
  const selected = cleanView.items.filter(chosenForCleanup);
  const bytes = selected.reduce((sum, it) => sum + it.bytes, 0);
  const count = H('cleanCount');
  const previous = count.textContent;
  const eligible=cleanView.items.filter(item=>item.bytes && !item.blocked).length;
  const selection = `${selected.length} of ${eligible} selected`;
  if (previous !== selection) count.textContent = selection;
  const button = H('cleanRun');
  button.querySelector('span').textContent = cleanView.running ? 'Cleaning…' :
    bytes ? 'Clean up ' + human(bytes) : 'Clean up';
  button.disabled = !!cleanView.pending || !!cleanView.error || cleanView.running || !bytes;
  if (previous && previous !== selection && motionAllowed() && !button.disabled) {
    for (const element of [count, button.querySelector('span')]) {
      if (!element.getAnimations().length) element.animate(
        [{transform:'translateY(2px)',opacity:.7},{transform:'none',opacity:1}],{duration:160,easing:'ease-out'});
    }
  }
}
function human(n) {
  const u = ['B','KB','MB','GB','TB']; let i = 0;
  while (n >= 1024 && i < 4) { n /= 1024; i++; }
  return (i < 2 ? Math.round(n) : n.toFixed(1)) + ' ' + u[i];
}
function paintCleanJob() {
  if (STATE.page !== 'Disk Cleanup' || !H('cleanRun')) return;
  const {running, failed, result, message, log} = cleanView;
  const scanning = !!cleanView.pending;
  const busy = scanning || running;
  const advanced=cleanView===advancedClean;
  const total=cleanView.items.reduce((sum,it)=>sum+(it.blocked?0:it.bytes),0);
  const hero = H('cleanSummary').querySelector('.clean-hero');
  let stage = 'Disk scan', title = total ? human(total) + ' found' : 'Nothing to clean';
  let status = total ? 'Only ticked categories count towards your cleanup total.' : 'No files were found in the cleanup categories.';
  if (advanced) {
    stage='Advanced cleanup';
    title=total ? human(total)+' available' : cleanView.items.length?'Close apps to clean':'No caches found';
    status=cleanView.items.length ? 'Choose the caches to remove. Keep shader caches unless you’re fixing graphics issues.' :
      'No optional caches were found on this PC.';
  }
  if (running) {
    stage = 'Cleanup in progress';
    title = 'Removing files…';
    status = message;
  } else if (scanning && !result && !failed) {
    title=advanced?'Checking caches…':'Scanning your PC…';
    status=advanced?'Checking browsers, apps, graphics and developer tools.':'Checking temporary files and caches.';
  } else if (cleanView.error) {
    title = 'Scan unavailable';
    status = cleanView.error;
  } else if (failed) {
    stage = 'Cleanup stopped';
    title = 'Couldn’t finish cleanup';
    status = message;
  } else if (result) {
    stage = 'Last cleanup';
    title = 'Freed ' + result.freed;
    const skipped=result.skipped || 0;
    status=skipped ? `Skipped ${skipped.toLocaleString()} ${skipped===1?'file':'files'} ${advanced?'that were new, in use or protected':'in use or protected by Windows'}.` :
      'All selected categories were cleaned.';
    if (result.blocked?.length) status=`Skipped ${result.blocked.join(', ')} because the app reopened.`;
    if (result.notice) status=result.notice;
    if (!advanced && skipped && result.freed==='0 B') title='No space freed';
  }
  const state = running || (scanning && !result && !failed) ? 'working' :
    failed || cleanView.error || result?.notice || (result?.skipped && result.freed==='0 B') ? 'failed' : result ? 'done' : 'ready';
  if (hero.dataset.state !== state) {
    hero.dataset.state = state;
    hero.querySelector('svg').outerHTML = svg(state === 'done' ? 'check' : state === 'working' ? 'refresh-cw' : 'hard-drive');
  }
  for (const [id, value] of [['cleanStage',stage],['cleanTotal',title],['cleanStatus',status]]) {
    if (H(id).textContent !== value) H(id).textContent = value;
  }
  H('cleanRun').setAttribute('aria-busy', String(running));
  lockCleanupModes(running);
  H('cleanRescan').disabled = busy;
  H('cleanRescan').setAttribute('aria-busy', String(scanning));
  H('cleanRescan').querySelector('span').textContent = scanning ? 'Scanning…' : 'Rescan';
  H('cleanList').setAttribute('aria-busy', String(busy));
  H('cleanList').querySelectorAll('input').forEach(c => c.disabled = busy || c.hasAttribute("data-blocked"));
  H('cleanDetails').hidden = !log.length;
  H('cleanLog').innerHTML = log.map(d => `<div><span>${textEscape(d.name)}</span>
    <span>${textEscape(d.freed)} freed${d.skipped ? ' · ' + Number(d.skipped).toLocaleString() + ' skipped' : ''}</span></div>`).join('');
  recalcClean();
}
window.py_cleanprogress = d => {
  if (!regularClean.running) return;
  regularClean.message=d.fraction===1 ? 'Checking the remaining files…' : 'Cleaning '+d.name+'…';
  paintSpace();
  paintCleanJob();
};
window.py_cleanlog = d => {
  if (cleanView===folderJob || !cleanView.running) return;
  cleanView.log.push(d);
  cleanView.message = `${d.name} · ${d.freed} freed`;
  paintCleanJob();
};
async function runClean() {
  const view=cleanView, advanced=view===advancedClean;
  if (view===folderJob || view.running || view.pending || view.error || STATE.page!=='Disk Cleanup') return;
  const scan=view.items, selected=scan.filter(chosenForCleanup), ids=selected.map(it=>it.id);
  if (!ids.length) return;
  if (advanced || ids.includes('recycle')) {
    const warning=selected.some(it=>it.group==='Graphics') ?
      ' Games may stutter while shaders rebuild.' : '';
    const names=selected.map(it=>it.name).join(', ');
    const total=human(selected.reduce((sum,it)=>sum+it.bytes,0));
    const message=advanced ?
      `Clear ${total} from ${names}? Apps may need to download files again.${warning}` :
      'This permanently deletes everything in your Recycle Bin on all drives.' +
      (ids.length>1?' Your other selected files will also be removed.':'');
    if (!await confirmAction(advanced?'Clear selected caches?':'Empty the Recycle Bin?',message,
        advanced?'Clear caches':'Delete permanently')) return;
    if (STATE.page!=='Disk Cleanup' || view!==cleanView || scan!==view.items || view.running || view.pending ||
        view.error || ids.join()!==scan.filter(chosenForCleanup).map(it=>it.id).join()) return;
  }
  Object.assign(view,{running:true,message:'Cleaning selected files. Files in use will be skipped.',log:[],failed:false,result:null});
  paintCleanJob();
  paintSpace();
  const result=await api(advanced?'clean_caches':'clean_run',ids);
  view.running=false;
  view.failed=!result?.ok;
  view.result=result?.ok ? result : null;
  view.message=result?.message || 'Cleanup could not finish. Try again.';
  for (const item of scan) if (!item.default) view.choices.delete(item.id);
  // Don't offer the same protected files again as immediately recoverable space.
  for (const id of result?.kept || []) view.choices.set(id,false);
  if (STATE.page!=='Disk Cleanup' && !BULK_BUSY) {
    const summary=view.failed ? view.message : result.notice || 'Freed '+result.freed+
      (result.skipped?' · '+result.skipped+' skipped':'');
    Lunar.message('Disk cleanup · '+summary,5000);
  }
  await scanCleanup(true,true,view);
}
