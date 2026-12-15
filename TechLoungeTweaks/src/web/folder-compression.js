'use strict';

// Keep the review and active operation across navigation. Only a native picker can supply a new path.
const compressionMethods = {
  XPRESS8K:['Balanced','Start here for most folders. It saves space without a long wait.'],
  XPRESS4K:['Fastest','Try this for games or apps you often open. It saves the least space.'],
  XPRESS16K:['Extra savings','For files you open occasionally. Allow a little more time to save more space.'],
  LZX:['Maximum savings','Best for old projects you rarely open. It takes the longest.']
};
const folderJob = {running:false, system:'', ticket:null, drive:'', savings:null, method:'XPRESS8K', exclude:true, history:[], review:null,
  result:null, error:'', progress:null, stopping:false, task:'', target:null};

function showFolderPanel() {
  const j=folderJob;
  if (!j.system && !j.running) return folderRequest('status');
  renderFolderPanel();
}
function folderCount(n) { return n.toLocaleString()+(n===1?' file':' files'); }

function folderRows(items) {
  return items.map(f=>`<li><bdi>${textEscape(f.name)}</bdi><span>${textEscape(f.size)}</span></li>`).join('');
}

function folderScope(review) {
  const excluded=[];
  if (review?.media) excluded.push(folderCount(review.media)+' skipped by your settings');
  const skipped=(review?.skipped || 0)-(review?.media || 0);
  if (skipped) excluded.push(skipped.toLocaleString()+(skipped===1?' item skipped':' items skipped')+' for safety');
  const compressed=(review?.compressed || 0)+(review?.other || 0);
  if (compressed) excluded.push(folderCount(compressed)+' already compressed');
  const ready=review?.files>0;
  return `<section class="clean-list folder-scope" aria-label="What compression affects">
    <div>
      <h3>${svg('folder')}${ready?(review.files>3?'Largest files included':'Files included'):'What gets compressed?'}</h3>
      ${ready?`<ul class="folder-rows">${folderRows(review.examples)}</ul>
        <button class="btn ghost" id="folderFiles">View ${review.files>3?'all ':''}${folderCount(review.files)} ${svg('arrow-up-right')}</button>`:
        '<p>There are no new files to compress in this folder.</p>'}
    </div>
    <div>
      <h3>${svg('info')}What changes for you?</h3>
      <p>Files stay where they are and keep their quality. Games may take longer to load. Check the list for game saves and settings before you start.</p>
      <p>Files you add later stay as they are. Editing a file may undo its compression.</p>
    </div>
    ${excluded.length?`<p class="folder-exclusions">${excluded.join(' · ')}</p>`:''}
    <details class="folder-advice folder-tip"><summary>When should I skip this?</summary>
      <p>Have enough space? Leave things as they are. If you need space, start with <strong>Balanced</strong> on a folder you rarely change.</p>
      <p><strong>Fast drive (SSD)</strong> · For games you play often, try Fastest on one game and check how quickly it loads.</p>
      <p><strong>Hard drive (HDD)</strong> · Wait until you’re finished using your PC for the day. It can slow down while it works.</p>
    </details>
  </section>`;
}

function viewFolderFiles(undo) {
  const review=folderJob.review;
  if (!review || folderJob.running) return;
  // The bridge returns up to 25 files per request. Only advance by the rows
  // that actually fit below the search field and above the page controls.
  const capacity=()=>Math.max(1,Math.min(25,Math.floor((innerHeight-276)/38)));
  let offset=0, pageSize=capacity(), version=0, timer;
  function dismiss() {
    version++;
    clearTimeout(timer);
    window.removeEventListener('resize',resize);
    closeModal();
  }
  showModal(`<div class="modal-card folder-files">
    <h2>${undo?'Files to uncompress':'Files to compress'}</h2>
    <p><bdi>${textEscape(review.path)}</bdi> · Includes subfolders</p>
    <input type="search" id="folderFilter" aria-label="Search files and subfolders" placeholder="Search files and subfolders" maxlength="260">
    <ul id="folderItems" class="folder-rows" tabindex="0" aria-label="Files in the scan"></ul>
    <div class="folder-paging"><span id="folderRange" role="status"></span>
      <button class="btn ghost" id="folderPrevious">Previous</button>
      <button class="btn ghost" id="folderNext">Next</button>
      <button class="btn" id="folderDone">Done</button>
    </div></div>`, dismiss);
  const filter=H('folderFilter'), list=H('folderItems'), range=H('folderRange');
  const prev=H('folderPrevious'), next=H('folderNext');
  list.parentElement.querySelector('p bdi').title=review.path;
  async function page(start) {
    const current=++version;
    const active=document.activeElement;
    prev.disabled=next.disabled=true;
    const data=await api('folder_compression','files',review.token,{undo,offset:start,search:filter.value});
    if (version!==current || !list.isConnected || H('modal').inert) return;
    if (!data?.ok) {
      list.replaceChildren();
      range.textContent=data?.message || 'Couldn’t load files. Rescan the folder.';
      return;
    }
    offset=start;
    const items=data.items.slice(0,pageSize);
    const size=items.length;
    list.innerHTML=folderRows(items);
    for(const file of list.querySelectorAll('bdi'))file.title=file.textContent;
    range.textContent=size?`${(offset+1).toLocaleString()}–${(offset+size).toLocaleString()} of ${folderCount(data.total)}`:'No matching files';
    prev.disabled=!offset;
    next.disabled=offset+size>=data.total;
    prev.hidden=next.hidden=prev.disabled && next.disabled;
    if ((active===prev || active===next) && document.activeElement===document.body)
      (active.disabled ? list : active).focus();
  }
  filter.oninput=()=>{
    clearTimeout(timer);
    offset=0;
    version++;
    prev.disabled=next.disabled=true;
    timer=setTimeout(()=>{ if (filter.isConnected) page(0); },160);
  };
  prev.onclick=()=>page(Math.max(0,offset-pageSize));
  next.onclick=()=>page(offset+pageSize);
  function resize(){
    const size=capacity();
    if(size===pageSize)return;
    pageSize=size;
    clearTimeout(timer);
    timer=setTimeout(()=>page(offset-offset%size),80);
  }
  window.addEventListener('resize',resize);
  list.parentElement.addEventListener('keydown',event=>{
    if(event.key!=='PageUp' && event.key!=='PageDown')return;
    event.preventDefault();
    (event.key==='PageUp'?prev:next).click();
  });
  H('folderDone').onclick=dismiss;
  page(0);
}

// Keep the dashboard interactive. Only update the readout, never replace focused controls.
function paintWindowsSavings() {
  const panel=H('windowsSavings'), s=folderJob.savings;
  if (!panel || !s || STATE.page!=='Disk Cleanup' || cleanView!==folderJob || folderJob.running) return;
  H('compactRefresh').disabled=s.pending;
  if (s.pending) {
    H('savingsProgress').textContent=s.files?folderCount(s.files)+' checked':'Checking your Windows files…';
    return;
  }
  if (!s.ok) {
    panel.innerHTML=`<h3>${svg('info')}Space saved is unavailable</h3>
      <p>Windows compression is on. We couldn’t measure the files this time. Choose Check again to retry.</p>`;
    return;
  }
  H('folderTitle').textContent='About '+human(s.normal-s.used)+' saved';
  panel.innerHTML=`<h3>${svg('hard-drive')}Space used by the files checked</h3>
    <div class="savings-comparison"><span>Now <strong>${human(s.used)}</strong></span>
      <span>Without compression <strong>${human(s.normal)}</strong></span></div>
    <div class="savings-track" aria-hidden="true"><div style="width:${100*s.used/s.normal}%"></div></div>
    <p>${s.measured?'Last measured '+new Date(s.measured*1000).toLocaleTimeString('en-US',{hour:'2-digit',minute:'2-digit',hour12:true})+'. Choose Check again for a new count. ':''}${folderCount(s.files)} counted once each.${s.skipped?' Some files or folders couldn’t be checked.':''}</p>`;
}

async function measureWindows(ticket,refresh) {
  const result=await api('folder_compression','savings',ticket,refresh?'refresh':null);
  if (folderJob.ticket!==ticket) return;
  const valid=result?.ok && Number.isSafeInteger(result.files) && result.files>0 &&
    Number.isSafeInteger(result.normal) && Number.isSafeInteger(result.used) &&
    result.used>0 && result.normal>=result.used;
  folderJob.savings=valid?result:{ok:false};
  paintWindowsSavings();
}

function renderWindowsCompression(summary,panel,j) {
  const busy=j.running, on=j.system==='On', known=j.ticket && (on || j.system==='Off');
  let title=on?'Windows is compressed':'Compress Windows';
  let note=on?'Windows stores its own files in less space and opens them as needed. Your games, apps and personal files stay as they are.':
    'Windows chooses which of its files to make smaller. This can take several minutes.';
  if (busy) {
    title=j.task==='status'?'Checking Windows…':on?'Turning off compression…':'Compressing Windows…';
    note=j.task==='status'?'Checking whether Windows is already saving space.':'Keep your PC on. You can use other pages while Windows finishes.';
  } else if (!known) {
    title=j.task==='compact'?'Check Windows compression':'Couldn’t check Windows';
    note=j.error || 'We couldn’t tell whether Windows is compressed. Try checking again.';
  }
  const showSavings=known && on && !busy;
  const label=showSavings?'Windows compression is on · '+j.drive:'Windows drive '+j.drive;
  summary.innerHTML=`<section class="clean-hero" data-state="${busy?'working':!known?'failed':on?'done':'ready'}">
    <div class="clean-kicker">${svg(busy?'refresh-cw':on?'check':'hard-drive')}<span>${textEscape(label)}</span></div>
    <h2 id="folderTitle" aria-live="polite">${title}</h2><p id="folderNote" role="status">${textEscape(note)}</p>
    ${busy?'<progress id="folderProgress" aria-label="Windows compression"></progress>':`<div class="clean-actions">
      ${known && !on?`<button class="btn" id="compactEnable">${svg('hard-drive')} Compress Windows</button>`:''}
      <button class="btn ${known?'ghost':''}" id="compactRefresh">${svg('refresh-cw')} Check again</button>
      ${known && on?`<button class="btn ghost" id="compactDisable">${svg('history')} Turn off compression</button>`:''}
    </div>`}</section>`;
  panel.innerHTML=`<section class="clean-list folder-scope">
    ${showSavings?`<div id="windowsSavings">
      <h3>${svg('hard-drive')}Measuring space saved…</h3>
      <progress aria-label="Measuring space saved"></progress><p id="savingsProgress"></p></div>
      <div><h3>${svg('info')}Should I leave it on?</h3>
        <p>You can leave it on. Nothing is deleted. Turning it off makes Windows take up more space again.</p>
        <p>The estimate covers compressed files we could check in your Windows folder. It can change after updates.</p></div>`:
      `<div><h3>${svg('info')}What changes?</h3>
        <p>Windows stores its own files in less space. Your games, apps and personal files stay as they are. Nothing gets deleted.</p></div>
       <div><h3>${svg('hard-drive')}Should I use it?</h3>
        <p>It can help if you’re running out of space. If you have plenty of room, leave the setting alone. Some things may take longer to open.</p></div>`}
    </section>
    <section class="clean-list folder-restore"><div class="folder-line">
      <div><strong>Compress a folder</strong><p>Choose a folder, like a game or an old project. You’ll see which files are included before anything changes.</p></div>
      <button class="btn ghost" id="folderBrowse" ${busy?'disabled':''}>${svg('folder')} Choose folder</button>
    </div></section>`;
  if (showSavings) paintWindowsSavings();
  if (H('compactRefresh')) H('compactRefresh').onclick=()=>folderRequest('status',null,'refresh');
  const ticket=j.ticket;
  if (H('compactEnable')) H('compactEnable').onclick=()=>folderRequest('compact',ticket,true);
  if (H('compactDisable')) H('compactDisable').onclick=async()=>{
    if (!await confirmAction('Turn off Windows compression?',
      'Windows will take up more space again. You may need several gigabytes free. This can take several minutes.','Turn off')) return;
    if (j.ticket===ticket && !j.target && cleanView===j && STATE.page==='Disk Cleanup')
      folderRequest('compact',ticket,false);
  };
}

function renderSelectedFolder(summary,panel,j) {
  const review=j.review, result=j.result, busy=j.running;
  const applying=j.task==='apply';
  let title='Folder compression', detail='Save disk space without deleting files, creating a ZIP or changing file quality. You can undo compression later.';
  if (busy) {
    title=applying ? (j.undo?'Uncompressing files…':'Compressing files…') : 'Checking folder…';
    detail='You can leave this page while it runs.';
  } else if (j.error) {
    title=applying?'Couldn’t finish compression':'Couldn’t check this folder';
    detail=j.error;
  } else if (result) {
    title=result.status==='stopped' ? 'Stopped' : result.status==='space' ? 'Low disk space' :
      !result.files ? 'No files changed' : result.undo ? 'Restored '+folderCount(result.files) : result.saved+' saved';
    detail=folderCount(result.files)+(result.undo?' uncompressed':' compressed')+
      (result.status!=='complete' && !result.undo?' · '+result.saved+' saved':'')+
      (result.skipped?' · '+result.skipped.toLocaleString()+' skipped':'')+
      (result.unchanged?' · '+result.unchanged.toLocaleString()+' with no space saved':'')+
      (result.status==='space'?'. Free up space before continuing.':'');
  } else if (review) {
    title=review.files ? folderCount(review.files)+' to compress' : review.compressed ? review.saved+' saved' : 'No suitable files';
    detail=review.files?`${review.size} in this folder and its subfolders before compression. Actual savings vary.` :
      review.compressed?folderCount(review.compressed)+' available to uncompress.':'Try a different folder or check the options below.';
  }
  const canStart=!busy && review?.files>0;
  const path=j.target?.path;
  const state=busy?'working':j.error || result?.status==='space'?'failed':result?.files?'done':'ready';
  summary.innerHTML=`<section class="clean-hero" data-state="${state}">
    <div class="clean-kicker">${svg(busy?'refresh-cw':state==='done'?'check':'folder')}<span>${textEscape(path || 'Local folders')}</span></div>
    <h2 id="folderTitle">${textEscape(title)}</h2><p id="folderNote" role="status">${textEscape(detail)}</p>
    <progress id="folderProgress" aria-label="Folder operation" hidden></progress>
    <div class="clean-actions">
      ${busy ? `<button class="btn ghost" id="folderStop">${applying?'Stop after this file':'Cancel check'}</button>` :
        `${canStart?`<button class="btn" id="folderCompress">${svg('box')} Compress folder</button>`:''}
        <button class="btn ${canStart?'ghost':''}" id="folderBrowse" ${busy?'disabled':''}>${svg('folder')} Choose folder</button>
        <button class="btn ghost" id="folderBack">${svg('hard-drive')} Windows drive</button>
        ${path?`<button class="btn ghost" id="folderRefresh">${svg('refresh-cw')} ${result?.files && !result.undo?'Review for undo':'Rescan'}</button>`:''}`}
    </div></section>`;
  const undo=review?.compressed && !busy ? `<div class="folder-line">
    <div><strong>${review.owned?'Undo Tech Lounge compression':'Previously compressed files'}</strong>
    <p>${folderCount(review.compressed)} · About ${textEscape(review.saved)} of free space needed.
    ${review.owned?'Files compressed outside Tech Lounge stay as they are.':'These files were compressed outside this review.'}</p></div>
    <button class="btn ghost" id="folderRestoreFiles">View files</button>
    <button class="btn ghost" id="folderUndo">${svg('history')} ${review.owned?'Undo compression':'Uncompress folder'}</button></div>`:'';
  if (H('folderBack')) H('folderBack').onclick=()=>{
    j.target=j.review=j.result=null;
    j.error='';
    renderFolderPanel();
  };
  if (H('folderRefresh')) H('folderRefresh').onclick=()=>folderRequest('review',j.target.id,j.exclude);
  if (H('folderStop')) H('folderStop').onclick=()=>{
    if (j.stopping) return;
    j.stopping=true;
    paintFolderProgress();
    api('folder_compression','stop');
  };
  if (!review || busy) {
    panel.replaceChildren();
    return;
  }
  panel.innerHTML=`${folderScope(review)}${undo?`<div class="clean-list folder-restore">${undo}</div>`:''}
    <div class="clean-heading"><h3 id="methodTitle">What matters most?</h3></div>
    <div class="folder-methods" role="radiogroup" aria-labelledby="methodTitle">
      ${Object.entries(compressionMethods).map(([code,[name,description]])=>`
        <label class="folder-choice">
          <input type="radio" name="folderMethod" id="choice-${code}" value="${code}"
            ${code===j.method?'checked':''} ${busy?'disabled':''}>
          <span class="folder-method-body">
            <span class="method-name"><strong>${name}</strong>${code==='XPRESS8K'?'<span class="method-pick">Recommended</span>':''}
            </span>
            <span class="method-copy">${description}</span>
          </span>
        </label>`).join('')}
    </div>
    <div class="clean-list">
      <label class="folder-line clean-row"><span><strong>Skip photos, videos and archives</strong>
        <span>Keep this on to finish sooner. Photos, videos and ZIP files are usually compressed already.</span></span>
        <input type="checkbox" id="folderSkip" ${j.exclude?'checked':''} ${busy?'disabled':''}></label>
    </div>
    <details class="folder-tip"><summary>Which files are skipped and how do I undo this?</summary>
      <p>We skip very small files, hidden or protected files, links and files stored only online. We also skip files that are open or have changed since the scan.</p>
      <p>To undo, find your folder under Compressed folders and choose Review, then Undo compression. You’ll need enough free space to put the files back to their original size.</p>
    </details>`;
  panel.querySelector('.folder-methods').onchange=e=>{j.method=e.target.value;};
  H('folderSkip').onchange=e=>{
    j.exclude=e.target.checked;
    folderRequest('review',j.target.id,j.exclude);
  };
  if (H('folderCompress')) H('folderCompress').onclick=()=>confirmFolder(false);
  if (H('folderFiles')) H('folderFiles').onclick=()=>viewFolderFiles(false);
  if (H('folderRestoreFiles')) H('folderRestoreFiles').onclick=()=>viewFolderFiles(true);
  if (H('folderUndo')) H('folderUndo').onclick=()=>confirmFolder(true);
}

function renderFolderPanel() {
  if (STATE.page!=='Disk Cleanup' || cleanView!==folderJob || !H('folderPanel')) return;
  const j=folderJob, busy=j.running;
  const summary=H('folderSummary'), panel=H('folderPanel');
  const focused=document.activeElement.id;
  if (j.target || (j.task==='browse' && (busy || j.error))) renderSelectedFolder(summary,panel,j);
  else renderWindowsCompression(summary,panel,j);
  if (j.history.length) panel.insertAdjacentHTML('beforeend',`<div class="clean-heading"><h3>Compressed folders</h3><span>Last recorded savings</span></div>
    <div class="clean-list">${j.history.map((row,i)=>`<div class="folder-line"><div>
      <strong>${textEscape(row.path)}</strong><p>${row.interrupted?'Interrupted · Review files':folderCount(row.files)+' · '+textEscape(row.saved)+' saved'}</p></div>
      <button class="btn ghost" data-folder-review="${i}" ${busy?'disabled':''}>Review ${svg('arrow-up-right')}</button></div>`).join('')}</div>`);
  if (H('folderBrowse')) H('folderBrowse').onclick=()=>folderRequest('browse',null,j.exclude);
  for (const button of panel.querySelectorAll('[data-folder-review]')) {
    button.onclick=()=>folderRequest('review',j.history[+button.dataset.folderReview].id,j.exclude);
  }
  lockCleanupModes(busy);
  paintFolderProgress();
  if (focused && H(focused)?.closest('#folderPanel,#folderSummary')) H(focused).focus({preventScroll:true});
}

function paintFolderProgress() {
  if (STATE.page!=='Disk Cleanup' || cleanView!==folderJob || !H('folderStop')) return;
  const j=folderJob, d=j.progress, meter=H('folderProgress');
  meter.hidden=false;
  if (d?.total) { meter.max=d.total;meter.value=d.done; }
  H('folderStop').disabled=j.stopping;
  if (j.stopping) H('folderNote').textContent=j.task==='apply'?'Stopping after the current file…':'Cancelling check…';
  else if (d) H('folderNote').textContent=d.total ?
    d.done.toLocaleString()+' of '+folderCount(d.total)+(j.undo?'':' · '+d.saved+' saved') :
    d.checked.toLocaleString()+' items checked';
}
window.py_folderprogress=data=>{
  if (data?.savings) {
    if (folderJob.ticket===data.savings && folderJob.savings?.pending) {
      folderJob.savings.files=data.files;
      paintWindowsSavings();
    }
    return;
  }
  if (!folderJob.running) return;
  folderJob.progress=data;
  paintFolderProgress();
};
async function confirmFolder(undo) {
  const j=folderJob, review=j.review;
  if (!review || j.running) return;
  const action=undo?'Uncompress':'Compress', method=j.method;
  const note=undo ? `Uncompress ${folderCount(review.compressed)} in ${review.path}? This uses about ${review.saved} of free space.` :
    `Compress ${folderCount(review.files)} in ${review.path} and its subfolders using ${compressionMethods[method][0]}? Only the scanned files are included. Close apps using them first. Files changed since the scan will be skipped.`;
  if (!await confirmAction(action+' files?',note,action)) return;
  if (j.review!==review || cleanView!==j || STATE.page!=='Disk Cleanup') return;
  j.undo=undo;
  return folderRequest('apply',review.token,undo?'uncompress':method);
}
async function folderRequest(task,value=null,option=null) {
  const j=folderJob;
  if (j.running) return;
  Object.assign(j,{task,running:true,progress:null,stopping:false,error:''});
  if (task==='review') {
    j.target=j.history.find(row=>row.id===value) || j.target;
    j.review=j.result=null;
  }
  renderFolderPanel();
  if (task!=='status') H('scroll').scrollTop=0;
  try {
    const r=await api('folder_compression',task,value,option);
    if (!r?.ok) {
      const windows=task==='compact' || task==='status';
      j.error=r?.message || (windows?'Couldn’t confirm the Windows setting. Check again.':'Couldn’t check the folder. Please try again.');
      if (windows) { j.ticket=null; j.system='Unknown'; j.savings=null; }
      if (task==='browse') j.target=null;
      j.review=j.result=null;
    } else if (!r.cancelled) {
      if (r.history) j.history=r.history;
      if (task==='status' || task==='compact') {
        j.system=r.system;
        j.ticket=r.ticket;
        j.drive=r.drive || '';
        j.savings=j.system==='On' && j.ticket?{pending:true,files:0}:null;
        if (j.savings) measureWindows(j.ticket,task==='compact' || option==='refresh');
      } else {
        j.target={id:r.id,path:r.path};
        j.review=task==='apply'?null:r;
        j.result=task==='apply'?r:null;
      }
    }
  } finally {
    j.running=false;
    renderFolderPanel();
  }
}
