'use strict';

// State outlives the route. A job may finish after the user has switched pages.
const deviceDrivers = (() => {
  const categories = {All:'', Graphics:'gpu', Audio:'audio', Network:'net',
                      Storage:'hard-drive', Accessories:'mouse', System:'cpu'};
  ICONS.audio = '<path d="M3 10v4m4-8v12m5-15v18m5-14v10m4-7v4"/>';
  const reasons = {
    graphics:'Use the graphics section to check this adapter with the manufacturer.',
    multiple:'More than one device matches. Review this offer in Windows Update.',
    unmatched:'Windows could not identify a single device. Review this offer in Windows Update.',
    status:'Check this device in Device Manager first.',
    windows:'Review this update directly in Windows Update.'
  };
  let inventory = null, pendingInventory, inventoryFailed = false;
  let inventoryTime = -Infinity;
  let category = 'All', query = '', limit = 12;
  let action = '', offers = [], heading = '', message = '', progress = '';
  const count = rows => rows.reduce((n, r) => n + r.count, 0);
  const visible = () => STATE.page === 'Drivers' && H('deviceDrivers');
  // Construct the locale formatter once, only when Drivers needs it.
  let dateFormat;
  function date(value) {
    const time=value && Date.parse(value+'T12:00:00');
    if(!Number.isFinite(time))return 'Unavailable';
    dateFormat ??= new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric'});
    return dateFormat.format(time);
  }
  const esc = value => textEscape(value || 'Unavailable');
  // Windows only supplies a title for some versions. Use its final version
  // number for readability, never to determine eligibility or ordering.
  const listedVersion = offer => offer.catalogId || offer.reference ? esc(offer.version) : offer.title?.match(/\((\d+(?:\.\d+)+)\)$/)?.[1];
  const source = o => o.reference ? 'Model comparison' : o.catalogId ? 'Microsoft Update Catalog' : 'Windows Update';
  const origin = o => o.package==='intel'?'Intel':o.package==='catalog'?'Microsoft Update Catalog':source(o);
  const support = {
    graphics:'https://www.intel.com/content/www/us/en/download/864990/intel-11th-14th-gen-processor-graphics-windows.html',
    ethernet:'https://www.intel.com/content/www/us/en/support/products/75020/ethernet-products/500-series-controllers-up-to-10gbe/intel-ethernet-controller-x550.html',
    mei:'https://www.intel.com/content/www/us/en/support/articles/000058834/software.html',
    gpio:'https://www.intel.com/content/www/us/en/download-center/home.html'
  };

  ICONS.driverClock='<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>';
  ICONS.bluetooth='<path d="m6 7 11 10-5 4V3l5 4L6 17"/>';
  ICONS.wifi='<path d="M2 8a16 16 0 0 1 20 0M5 12a11 11 0 0 1 14 0m-11 4a6 6 0 0 1 8 0M12 20h.01"/>';
  ICONS.ethernet='<path d="M3 5h18v11h-6v3H9v-3H3zM7 5v4m3-4v4m4-4v4m3-4v4"/>';
  ICONS.skipDriver='<circle cx="12" cy="12" r="9"/><path d="M6 6l12 12"/>';
  ICONS.exportDrivers='<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>';
  ICONS.removeDriver='<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/>';
  const ignored = new Map(), selected = new Set();
  const ignoredStore = 'tl-ignored-drivers-v1';
  let batch = null, lastScan = null, lastCheck = -Infinity, backup = '';
  let preview = [], expired = false;
  // Ignore a release, not a device forever. Never persist live installation keys.
  function identity(o) {
    return JSON.stringify([source(o),o.release || o.catalogId || o.reference || o.title,
      o.name, o.version, o.date]);
  }
  function restoreIgnored(prefs) {
    for (const row of dashboardList(ignoredStore,prefs) || []) {
      if (typeof row?.id==='string' && typeof row.name==='string' && typeof row.version==='string')
        ignored.set(row.id,row);
    }
  }
  const active = () => offers.filter(o=>!ignored.has(identity(o)));
  const eligible = o => Boolean(o.key && !o.reason && (o.package || (!o.reference && !o.catalogId)));
  const releaseVersion = o => o.version || o.title?.match(/\((\d+(?:\.\d+)+)\)$/)?.[1];
  function saveIgnored(next) {
    try { localStorage.setItem(ignoredStore,JSON.stringify([...next.values()])); }
    catch { banner('Couldn’t save ignored drivers. Check your app storage.'); return; }
    shareDashboardList(ignoredStore,[...next.values()]);
    for(const o of offers){
      if(next.has(identity(o)))selected.delete(o);
      else if(ignored.has(identity(o)) && eligible(o))selected.add(o);
    }
    ignored.clear();
    next.forEach((v,k)=>ignored.set(k,v));
    scanSummary();
    paintStatus();
    paintLists();
    H('showIgnored').focus({preventScroll:true});
  }
  function ignore(rows) {
    const next=new Map(ignored);
    for (const o of rows) {
      const id=identity(o);
      next.set(id,{id,name:o.name || o.title || 'Driver',version:releaseVersion(o) || o.title || source(o),source:source(o)});
    }
    saveIgnored(next);
  }
  function open() {
    pageShell('Drivers', {crumb:'Tools › Drivers'}, `
      <div id="deviceDrivers">
        <section class="drv-hero alpine-band">
          <div><h2 id="driverHeadline"></h2>
            <p id="driverSummary" role="status"></p>
            <small id="drvTerms" class="drv-terms" hidden></small></div>
          <div class="row">
            <div id="drvInstall" class="drv-split" hidden>
              <button class="btn" id="drvBatch" aria-describedby="driverSummary drvTerms drvSelected">Update all</button>
              <button class="btn" id="drvBatchMore" aria-label="More update actions" aria-haspopup="menu" popovertarget="drvMenu" aria-expanded="false">${svg('chevron')}</button>
            </div>
            <button id="drvRetryFailed" class="btn" hidden>Retry remaining</button>
            <button id="driverScan" class="btn ghost">${svg('refresh-cw')}<span></span></button>
          </div>
        </section>
        <div id="driverBackup" role="status" hidden></div>
        <section id="drvQueue" role="table" aria-label="Driver update progress" hidden></section>
        <div class="drv-toolbar">
          <label class="drv-search">${svg('search')}<input type="search" id="driverSearch" aria-label="Search drivers and providers" placeholder="Search drivers" autocomplete="off"></label>
          <select id="driverCategory" aria-label="Filter by device type"></select>
          <button class="btn ghost" id="showGraphics" aria-controls="drvGraphics" aria-expanded="false">${svg('gpu')}<span id="drvStatus">Graphics drivers</span></button>
          <button class="btn ghost" id="showIgnored" aria-controls="drvIgnored" aria-expanded="false">Ignored <span></span></button>
          <button id="driverTools" class="btn ghost">${svg('wrench')} Driver tools</button>
        </div>
        <section id="drvIgnored" hidden></section>
        <section id="drvGraphics" class="drv-graphics" hidden>
          <div id="drvList"></div>
          <div class="row"><button id="drvRefresh" class="btn ghost">Check graphics again</button>
            <small>Vendor downloads open a separate installer.</small></div>
        </section>
        <section aria-label="Available updates" id="driverOffers"></section>
        <section id="drvInstalled">
          <div class="drv-heading">
            <h3 id="drvInstalledTitle">Installed drivers</h3>
            <span id="driverTotal" role="status"></span>
            <button id="reloadDevices" class="btn ghost" title="Refresh installed devices" aria-label="Refresh installed devices">${svg('refresh-cw')}</button>
          </div>
          <div id="driverTable"></div>
        </section>
        <div id="drvMenu" role="menu" popover="auto"></div>
      </div>`);
    H('drvBatch').onclick=()=>{
      const picks=targets();
      if(!action && STATE.admin && picks.length && !H('drvBatch').disabled) run(picks);
    };
    H('drvBatchMore').onclick=options;
    H('deviceDrivers').onkeydown=e=>{
      if(e.key==='ArrowDown' && e.target.getAttribute('popovertarget')==='drvMenu') options(e);
    };
    for(const button of [H('showGraphics'),H('showIgnored')]){
      button.onclick=()=>{
        const open = button.getAttribute('aria-expanded')!=='true';
        for(const other of [H('showGraphics'),H('showIgnored')]){
          other.setAttribute('aria-expanded',String(open && button===other));
          H(other.getAttribute('aria-controls')).hidden=!open || other!==button;
        }
      };
    }
    H('driverTools').onclick = tools;
    H('drvRetryFailed').onclick = () => {
      if (!action && STATE.admin && batch?.retry.length) run(batch.retry, {retry:true});
    };
    H('driverScan').onclick = () => action === 'scan' ? cancel() : run();
    H('drvRefresh').onclick = () => loadDriverGraphics(true);
    H('reloadDevices').onclick = () => loadInventory();
    renderCategories();
    H('driverSearch').value = query;
    H('driverSearch').oninput = e => { query = e.target.value; limit=12; paintLists(); };
    H('driverCategory').onchange = e => { category = e.target.value; limit=12; paintLists(); };
    if (!action && performance.now()-lastCheck>=driverReadInterval) run(null, {automatic:true});
    else {
      paintStatus();
      paintLists();
      if (!action && performance.now()-inventoryTime>driverReadInterval) loadInventory();
    }
    loadDriverGraphics();
  }

  async function loadInventory() {
    const request = pendingInventory ||= api('device_inventory');
    H('reloadDevices').disabled = true;
    H('reloadDevices').classList.add('drv-working');
    const result = await request;
    if (pendingInventory !== request) return;
    pendingInventory = null;
    inventoryFailed = !Array.isArray(result?.devices);
    inventory = inventoryFailed ? [] : result.devices;
    inventoryTime = inventory.length ? performance.now() : -Infinity;
    if (visible()) { renderCategories(); paintLists(); }
  }

  function paintStatus() {
    if (!visible()) return;
    const busy=Boolean(action);
    H('driverHeadline').textContent = busy ? {merge:heading,scan:'Checking for drivers',install:'Updating drivers',
      uninstall:'Uninstalling driver',rollback:'Restoring previous driver',save:'Saving driver files'}[action] : heading || 'Check all devices';
    H('driverSummary').textContent = busy && action!=='merge' ? progress : message || 'Windows Update, Microsoft Update Catalog and Intel model comparisons';
    const button=H('driverScan');
    button.disabled = busy && action!=='scan';
    button.querySelector('span').textContent = busy ? (action==='scan'?'Cancel check':'Working…') :
      heading?'Check again':'Check for updates';
    button.classList.toggle('drv-working',busy);
    const retry=H('drvRetryFailed');
    retry.hidden=busy || !STATE.admin || !batch?.retry.length;
    if (!retry.hidden) retry.textContent='Retry failed ('+batch.retry.length+')';
    H('driverBackup').hidden=!backup;
    H('driverBackup').textContent=backup;
    H('driverTools').disabled=busy && action!=='scan';
    H('driverOffers').querySelectorAll('button,input').forEach(b=>b.disabled=busy || expired);
    H('reloadDevices').disabled=busy || !!pendingInventory;
    H('driverTable').querySelectorAll('[data-remove],[data-rollback]').forEach(b=>b.disabled=busy);
  }

  function scanSummary() {
    if(!lastScan)return;
    const shown=active();
    const n=shown.length, catalog=shown.filter(o=>o.catalogId).length, refs=shown.filter(o=>o.reference).length;
    const windows=n-catalog-refs;
    const ready=shown.filter(eligible).length;
    heading = ready?ready+(ready===1?' update available':' updates available'):
      n?n+(n===1?' suggestion to review':' suggestions to review'):
      lastScan.partial?'Check incomplete':offers.length?'All results ignored':'No driver updates found';
    const note = ready?['Save your work first. Updates may briefly interrupt your screen or connection.',
      lastScan.partial && 'Some checks were incomplete.']:[windows && windows+' from Windows Update',catalog && catalog+' from the catalog',
      refs && refs+(refs===1?' model comparison':' model comparisons'),
      (offers.length-n) && (offers.length-n)+' ignored',
      lastScan.partial && 'Some catalog checks were incomplete.',
      !offers.length && !lastScan.partial && 'No matching updates found in the sources checked.',lastScan.time];
    if (lastScan.refresh) {
      if (!offers.length) {
        heading='Checking Windows Update';
        note.length=0;
      }
      note.unshift('Checking online for more drivers');
    } else if (lastScan.windowsUnavailable) note.unshift('Windows Update unavailable');
    else if (lastScan.recentWindows) note.unshift('Using recent Windows Update results');
    const resume=shown.filter(o=>eligible(o) && o.resume).length;
    const confirmed=lastScan.recovery?.confirmed;
    if (resume) note.unshift(`${resume} ready to resume`);
    if (confirmed) note.unshift(`${confirmed} ${confirmed===1?'driver':'drivers'} now installed`);
    if (lastScan.recovery?.unmatched) note.push('Some earlier updates could not be matched. Check the installed versions below.');
    message=note.filter(Boolean).join(' · ');
  }

  const stageLabels = {
    waiting:'Waiting', checking:'Checking', downloading:'Downloading', retrying:'Retrying', verifying:'Verifying',
    downloaded:'Downloaded', backup:'Backing up', installing:'Installing', confirming:'Confirming',
    installed:'Installed', failed:'Failed', skipped:'Skipped', restart:'Restart needed',
    shutdown:'Shut down to finish', blocked:'On hold', unconfirmed:'Not confirmed', unknown:'Unconfirmed'
  };

  function startBatch(items) {
    // The native updater reports positions in the selection, before it reorders
    // packages. Keep that display order independent of subsequent inventory reads.
    const drivers=items.map(o=>{
      const row=matchRow(o);
      return {name:o.name || o.title, icon:deviceIcon(row),
        installed:row?.displayVersion || o.installed, target:listedVersion(o) || esc(o.title)};
    });
    return {drivers,rows:[],retry:[],slots:[],step:0};
  }

  function setBatchRows(rows) {
    // Retries report a smaller set in request order. Keep completed rows in place.
    batch.slots.forEach((slot,i)=>{ batch.rows[slot]=rows[i]; });
  }

  function paintStage(cell,stage,percent,reused=false) {
    const measured=stage==='downloading' && Number.isInteger(percent) && percent>=0 && percent<=100;
    if(cell.dataset.stage!==stage){
      const done=stage==='downloaded' || stage==='installed';
      const busy=['checking','downloading','retrying','verifying','backup','installing','confirming'].includes(stage);
      const icon=done?'check':stage==='waiting'?'driverClock':stage==='skipped'?'skipDriver':'info';
      cell.dataset.stage=stage;
      cell.dataset.tone=done?'done':busy?'active':stage==='failed'?'error':
        stage==='waiting' || stage==='skipped'?'idle':'attention';
      cell.innerHTML=(busy?'':svg(icon))+'<span></span>'+(busy?
        '<div class="drv-meter" role="progressbar"><i></i></div>':'');
    }
    const label=stage==='downloaded' && reused?'Already downloaded':stageLabels[stage] || stageLabels.unknown;
    const text=label+(measured?' '+percent+'%':'');
    const span=cell.querySelector('span');
    if(span.textContent===text)return;
    span.textContent=text;
    const bar=cell.querySelector('.drv-meter');
    if(!bar)return;
    bar.setAttribute('aria-label',label+' '+cell.parentElement.querySelector('b').textContent);
    if(measured){
      bar.setAttribute('aria-valuenow',percent);
      bar.style.setProperty('--fraction',percent/100);
    } else bar.removeAttribute('aria-valuenow');
  }

  function paintBatch() {
    const queue=H('drvQueue');
    queue.hidden=!batch;
    if(!batch){queue.replaceChildren();return;}
    if(!H('drvCount')){
      queue.innerHTML=`<div class="drv-track" role="row">
        <b id="drvCount" role="columnheader"></b>
        <span role="columnheader">Download</span><span role="columnheader">Installation</span></div>`+
        batch.drivers.map(d=>`<article class="drv-track" role="row">
          <div class="drv-name" role="rowheader">${d.icon}<span><b>${esc(d.name)}</b>
            <small>${d.installed?esc(d.installed)+' → ':''}${d.target}</small></span></div>
          <div class="drv-stage" role="cell"></div><div class="drv-stage" role="cell"></div>
        </article>`).join('');
    }
    const done=batch.rows.filter(r=>r.install==='installed').length;
    const countLabel=`${done} of ${batch.rows.length} installed`;
    if(H('drvCount').textContent!==countLabel) H('drvCount').textContent=countLabel;
    batch.rows.forEach(({download,install,percent,reused,detail},i)=>{
      const row=queue.children[i+1];
      paintStage(row.children[1],download,percent,reused);
      paintStage(row.children[2],install);
      let note=row.querySelector('.drv-reason');
      if (detail) {
        if (!note) {
          note=document.createElement('div');
          note.className='drv-reason';
          note.setAttribute('role','cell');
          row.append(note);
        }
        note.textContent=detail;
      } else note?.remove();
    });
  }

  JOB_RENDERERS['device-drivers'] = job => {
    if (!action || job.state !== 'running' || !job.line) return;
    if (action==='scan' && !offers.length && !batch && !preview.length && Array.isArray(job.driverPreview) && job.driverPreview.length) {
      preview=job.driverPreview;
      if(visible())paintLists();
    }
    if (job.driverProgress) {
      if (action!=='install' || !Number.isInteger(job.driverStep) || job.driverStep<=batch.step ||
          !Array.isArray(job.driverProgress) || job.driverProgress.length!==batch.slots.length) return;
      batch.step=job.driverStep;
      setBatchRows(job.driverProgress);
      if(visible())paintBatch();
    }
    if(progress===job.line)return;
    progress = job.line;
    if (visible()) H('driverSummary').textContent=progress;
  };

  async function cancel() {
    const button = H('driverScan');
    button.disabled = true;
    const requested = await api('cancel_driver_scan');
    if (button.isConnected && !requested) paintStatus();
  }

  function showResults(result, previous=null) {
    const unchecked=new Set(active().filter(o=>eligible(o) && !selected.has(o)).map(identity));
    // After a user narrows the selection, late offers (including replacements
    // from another source) must not enlarge the batch they are about to start.
    const keep=previous && unchecked.size ? new Set([...selected].map(identity)) : null;
    batch=null;
    expired=false;
    offers=result.offers.concat(result.catalog || [], result.references || []);
    selected.clear();
    const candidates=active().filter(eligible);
    const recovering=candidates.some(o=>o.resume);
    for (const o of candidates) {
      if (recovering && !o.resume) continue;
      if (keep ? keep.has(identity(o)) : !unchecked.has(identity(o))) selected.add(o);
    }
    const recovery={...result.recovery};
    if (previous?.recovery?.confirmed) recovery.confirmed=(recovery.confirmed || 0)+previous.recovery.confirmed;
    lastScan={recovery,refresh:result.refresh,partial:result.catalogPartial,windowsUnavailable:result.windowsUnavailable,
      recentWindows:result.recentWindows,time:new Date().toLocaleTimeString('en-US',
      {hour:'2-digit',minute:'2-digit',hour12:true})};
    scanSummary();
    if (lastScan.refresh) refreshOnline(lastScan);
  }

  async function refreshOnline(scan) {
    const ready=await api('refresh_driver_sources',scan.refresh);
    if (lastScan!==scan) return;
    if (ready===true && !action) {
      action='merge';
      const result=await api('finish_driver_refresh',scan.refresh);
      action='';
      if (result?.ok) {
        showResults(result,scan);
        if (visible()) { hideMenu(); paintStatus(); paintLists(); }
        return;
      }
    }
    scan.refresh=null;
    scan.windowsUnavailable=scan.partial=true;
    scanSummary();
    paintStatus();
  }

  async function run(offer, {remove=false, restore=false, retry=false, automatic=false}={}) {
    if (action || !visible()) return;
    action = restore?'rollback':remove?'uninstall':offer?'install':'scan';
    progress = remove?'Checking the driver package':offer?'Checking your selection':'Checking for updates';
    lastScan=null;
    backup='';
    preview=[];
    if (offer) {
      if (batch) batch.retry=[];
      if (!retry) batch=remove || restore?null:startBatch(offer);
      if (batch) {
        batch.step=0;
        batch.slots=offer.map((o,i)=>retry?o.slot:i);
        setBatchRows(offer.map(()=>({download:'waiting',install:'waiting'})));
      }
      offers=[];
      selected.clear();
      expired=false;
      H('scroll').scrollTop=0;
      query=H('driverSearch').value='';
      category='All';
      limit=12;
    }
    hideMenu();
    paintStatus();
    if (offer || (!H('driverOffers').children.length && !H('drvCount'))) paintLists();
    else paintSelection();
    if (!offer && !inventory?.length) loadInventory();
    const result = await (restore ? api('rollback_device_driver',offer.rollbackKey) :
      remove ? api('uninstall_device_driver',offer.removeKey) :
      offer ? api('install_device_driver',offer.map(o=>o.key)) : api('scan_device_drivers',automatic));
    action = '';
    preview=[];
    lastCheck=performance.now();
    if (offer) {
      if(batch) {
        const final=result?.driverProgress;
        if(Array.isArray(final) && final.length===batch.slots.length) {
          setBatchRows(final);
          batch.retry=batch.slots.flatMap((slot,i)=>{
            const key=result.retryKeys?.[i];
            return key && final[i].install==='failed' ? [{key,slot}] : [];
          });
        } else {
          setBatchRows(batch.slots.map(slot=>{
            const r=batch.rows[slot];
            return {download:r.download==='downloaded'?'downloaded':'unknown',
                    install:r.install==='installed'?'installed':'unknown'};
          }));
        }
        batch.reboot ||= result?.reboot;
        batch.shutdown ||= result?.shutdown;
      }
      if (batch?.shutdown || result?.shutdown) heading='Shut down to finish';
      else if (batch?.reboot || result?.reboot) heading='Restart needed';
      else if (remove) heading=result?.ok?'Driver uninstalled':'Check the removal';
      else if (restore) heading=result?.ok?'Driver restored':'Check the rollback';
      else heading=result?.ok?(offer.length>1?'Drivers updated':'Driver installed'):'Check the installation';
      backup = (remove || restore) && result?.backup ? 'Driver backup saved in '+result.backup : '';
      message = result?.message || (result?.ok ? offer.name || 'Installation complete.' : 'Check your devices in Device Manager.');
      if (retry && result?.driverProgress) {
        const done=batch.rows.filter(r=>r.install==='installed').length;
        message=`${done} of ${batch.rows.length} installed.`;
        if (batch.shutdown) message+=' Shut down your PC and turn it back on to finish.';
        else if (batch.reboot) message+=' Restart your PC to finish.';
        else heading=done===batch.rows.length?'Drivers updated':'Check the installation';
      }
      pendingInventory=inventory=null;
      inventoryTime=-Infinity;
      invalidateGraphics();
    } else if (result?.ok && Array.isArray(result.offers)) {
      showResults(result);
    } else {
      heading = result?.cancelled ? 'Check cancelled' : 'Couldn’t check for updates';
      expired=offers.length>0;
      message = result?.message || 'Check your connection and try again.';
      if(expired || batch) message+=' Showing previous results.';
    }
    if (visible()) {
      paintStatus();
      paintLists();
      if (offer) { loadInventory(); loadDriverGraphics(); }
      else if(result?.ok && performance.now()-inventoryTime>=driverReadInterval) loadInventory();
    }
  }

  function matchesFilter(row, offer) {
    if (category!=='All' && row?.group!==category) return false;
    const term=query.trim().toLowerCase();
    return !term || [row?.name,row?.provider,row?.version,row?.displayVersion,row?.inf,row?.kind,row?.group,
      offer?.name,offer?.provider,offer?.title,offer?.version,offer?.installed].some(s=>s?.toLowerCase().includes(term));
  }

  function matchRow(offer) {
    const rows=(inventory||[]).filter(r=>r.name===offer.name && r.version===offer.installed &&
      (!offer.installedInf || offer.installedInf===r.inf));
    return rows.length===1?rows[0]:null;
  }

  const filteredOffers=()=>batch?[]:active().filter(o=>matchesFilter(matchRow(o),o));
  const targets=()=>filteredOffers().filter(o=>eligible(o) && selected.has(o));

  function paintSelection() {
    const ready=filteredOffers().filter(eligible), picks=ready.filter(o=>selected.has(o));
    const all=H('drvAll'), batchButton=H('drvBatch');
    H('drvInstall').hidden=!ready.length;
    if (!ready.length) {
      batchButton.disabled=true;
      H('drvTerms').hidden=true;
      return;
    }
    const groups=picks.map(o=>o.deviceGroup).filter(id=>id!=null);
    const conflict=new Set(groups).size!==groups.length;
    all.checked=picks.length===ready.length;
    all.indeterminate=!!picks.length && !all.checked;
    H('driverOffers').querySelectorAll('[data-pick]').forEach(box=>box.checked=selected.has(offers[box.dataset.pick]));
    H('drvSelected').textContent=!STATE.admin?'Administrator access required':conflict?'Choose one version per device':
      `${picks.length} of ${ready.length} selected`;
    batchButton.disabled=!picks.length || !STATE.admin || conflict || !!action || expired;
    batchButton.textContent=picks.length && picks.every(o=>o.resume)?'Resume updates':
      all.checked && ready.length===active().filter(eligible).length?'Update all':'Update selected';
    batchButton.title=batchButton.disabled?H('drvSelected').textContent:'Download and install now';
    H('drvBatchMore').disabled=!!action || expired;
    const terms=H('drvTerms');
    const intel=ready.filter(o=>o.package==='intel');
    const links=[
      intel.some(o=>o.reference==='ethernet') && '<button type="button" id="drvEthernetTerms">Ethernet</button>',
      intel.some(o=>o.reference==='graphics') && '<button type="button" id="drvGraphicsTerms">graphics</button>'
    ].filter(Boolean);
    terms.hidden=!links.length;
    terms.innerHTML=links.length?`By updating Intel drivers, you accept the ${links.join(' and ')} licence terms.`:'';
    if(H('drvEthernetTerms')) H('drvEthernetTerms').onclick=()=>api('open_url',
      'https://www.intel.com/content/www/us/en/download/727998/intel-network-adapter-driver-for-microsoft-windows-11.html');
    if(H('drvGraphicsTerms')) H('drvGraphicsTerms').onclick=()=>api('open_url',support.graphics);
  }

  function deviceIcon(row) {
    const group=row?.group || 'System';
    const type=/bluetooth/i.test(row?.name)?'bluetooth':/wi-?fi/i.test(row?.name)?'wifi':
      /ethernet/i.test(row?.name)?'ethernet':categories[group] || 'cpu';
    return `<i data-type="${esc(group)}">${svg(type)}</i>`;
  }

  function paintLists() {
    hideMenu();
    paintBatch();
    const shown=filteredOffers(), ready=shown.filter(eligible), reviewOnly=shown.filter(o=>!eligible(o));
    const box=H('driverOffers');
    const early=preview.filter(o=>!ignored.has(identity(o)) && matchesFilter(matchRow(o),o));
    const rows=(items,canInstall,checking=false)=>items.map(o=>{
      const i=offers.indexOf(o), row=matchRow(o);
      const name=esc(o.name || o.title);
      const primary=canInstall && STATE.admin?'Update':o.reason==='graphics'?'View graphics':o.reason==='status'?'Device Manager':o.reason?'Windows Update':'Review';
      const title=`${deviceIcon(row)}<span><b>${name}</b><small>${origin(o)}</small></span>`;
      return `<article>
        ${canInstall?`<label class="drv-name"><input type="checkbox" aria-label="Select ${name}" data-pick="${i}">${title}</label>`:
          `<div class="drv-name">${title}</div>`}
        <div class="drv-versions">${o.installed?`<span title="Installed">${esc(row?.displayVersion || o.installed)}</span>${svg('arrow')}`:''}
          <b title="${canInstall?'Available':'For comparison'}">${listedVersion(o) || esc(o.title)}</b></div>
        ${checking?`<span class="drv-pending">Checking…</span>`:`<div class="drv-split">
          <button class="btn ghost" data-offer="${i}" ${primary==='Update'?'title="Download and install now" aria-describedby="driverSummary drvTerms"':''} aria-label="${primary} ${name}">${primary}</button>
          <button class="btn ghost" data-options="${i}" aria-label="Options for ${name}" aria-haspopup="menu" popovertarget="drvMenu" aria-expanded="false">${svg('chevron')}</button>
        </div>`}
      </article>`;
    }).join('');
    const selection=`<div class="drv-select-all"><label><input type="checkbox" id="drvAll" aria-label="Select all available updates">Available updates</label>
      <span id="drvSelected" role="status"></span></div>`;
    box.innerHTML=(early.length?`<div class="drv-section"><h3>Possible updates · ${early.length}</h3>
      <span>Waiting for Windows to finish checking.</span></div>`+rows(early,false,true):'')+
      (ready.length?`<div id="drvSelection" class="drv-section">
      ${selection}<span class="drv-column-labels"><span>Installed</span>${svg('arrow')}<span>Available</span></span>
      <span></span></div>`+rows(ready,true):'')+
      (reviewOnly.length?`<div class="drv-section"><h3>Review only · ${reviewOnly.length}</h3>
        <span>Check compatibility first. These are excluded from Update all.</span></div>`+rows(reviewOnly,false):'');
    if(ready.length) H('drvAll').onchange=e=>{
      for (const o of ready) e.target.checked?selected.add(o):selected.delete(o);
      paintSelection();
    };
    box.querySelectorAll('[data-pick]').forEach(b=>b.onchange=()=>{
      const offer=offers[b.dataset.pick];
      if (b.checked) selected.add(offer); else selected.delete(offer);
      paintSelection();
    });
    box.querySelectorAll('[data-options]').forEach(b=>b.onclick=options);
    box.querySelectorAll('[data-offer]').forEach(b=>b.onclick=()=>{
      const offer=offers[Number(b.dataset.offer)];
      if (!offer || action) return;
      if (eligible(offer) && STATE.admin) run([offer]);
      else if (offer.reason==='graphics') {
        if(H('drvGraphics').hidden) H('showGraphics').click();
        H('showGraphics').focus();
      } else if (offer.reason) api('driver_utility',offer.reason==='status'?'manager':'windows');
      else review(offer);
    });
    if (action || expired) box.querySelectorAll('button,input').forEach(b=>b.disabled=true);
    paintSelection();
    paintIgnored();
    renderInventory();
  }

  function paintIgnored() {
    H('showIgnored').querySelector('span').textContent=ignored.size || '';
    const hidden=H('drvIgnored');
    const saved=[...ignored.values()];
    hidden.innerHTML=saved.length?`<div class="utility-heading"><h3>Ignored versions</h3>
      <button class="btn ghost" id="restoreAll">Restore all</button></div>
      <div class="surface">${saved.map((row,i)=>`<article><span><b>${esc(row.name)}</b>
        <small>${esc(row.source)} · ${esc(row.version)}</small></span>
        <button class="btn ghost" data-restore="${i}">Restore</button></article>`).join('')}</div>
      <p class="drv-empty">Restored versions appear here only if the last check found them.</p>`:
      '<div class="drv-empty surface"><b>No ignored drivers</b><p>Ignore a version from the arrow next to its Update button.</p></div>';
    if (saved.length) H('restoreAll').onclick=()=>saveIgnored(new Map());
    hidden.querySelectorAll('[data-restore]').forEach(b=>b.onclick=()=>{
      const next=new Map(ignored);
      next.delete(saved[b.dataset.restore].id);
      saveIgnored(next);
    });
  }

  function hideMenu() {
    const menu=H('drvMenu');
    if (menu?.matches(':popover-open')) menu.hidePopover();
  }

  function options(event) {
    // Keep the trigger inside the native popover's light-dismiss area, but
    // populate and position the shared menu ourselves.
    event.preventDefault();
    const button=event.target.closest('[popovertarget]');
    const offer=offers[button.dataset.options];
    if(action || !visible()) return;
    const menu=H('drvMenu');
    if(button.getAttribute('aria-expanded')==='true') {hideMenu();return;}
    hideMenu();
    const picks=offer?[offer]:targets();
    const row=offer && matchRow(offer);
    const items=[];
    if(offer) {
      items.push(['Details','info',()=>details(offer,row)]);
      if (row) items.push(['Roll back in Windows','history',()=>rollback(row)]);
    }
    if(picks.length) items.push([offer?'Ignore this version':'Ignore selected','skipDriver',()=>ignore(picks)]);
    if(row && STATE.admin && eligible(offer) && /^oem\d+\.inf$/i.test(offer.installedInf))
      items.push(['Back up driver','shield',()=>saveFile(offer)]);
    items.push(['Export driver list','exportDrivers',()=>saveFile()]);
    if(row?.removeKey && STATE.admin)
      items.push(['Uninstall driver','removeDriver',()=>confirmRemoval(row)]);
    else if(offer) items.push(['Device Manager','wrench',()=>api('driver_utility','manager')]);

    menu.setAttribute('aria-label',button.getAttribute('aria-label'));
    menu.innerHTML=items.map(([label,icon])=>`<button role="menuitem" tabindex="-1" class="${icon==='removeDriver'?'danger':''}">${svg(icon)}${label}</button>`).join('');
    const buttons=[...menu.children];
    buttons.forEach((item,i)=>item.onclick=()=>{
      hideMenu();
      button.focus({preventScroll:true});
      if (!action && (!offer || active().includes(offer))) items[i][2]();
    });
    menu.onkeydown=e=>{
      const i=buttons.indexOf(document.activeElement);
      if (e.key==='Tab' || e.key==='Escape') {
        hideMenu();
        button.focus({preventScroll:true});
        if(e.key==='Escape')e.preventDefault();
        return;
      }
      const next={ArrowDown:(i+1)%buttons.length,ArrowUp:(i+buttons.length-1)%buttons.length,Home:0,End:buttons.length-1};
      if(Object.hasOwn(next,e.key)){ e.preventDefault(); buttons[next[e.key]].focus(); }
    };
    const top=H('scroll').scrollTop;
    const close=e=>{ if(e.type==='resize' || H('scroll').scrollTop!==top) hideMenu(); };
    menu.onbeforetoggle=e=>{
      const open=e.newState==='open';
      button.setAttribute('aria-expanded',String(open));
      if(open){
        H('scroll').addEventListener('scroll',close);
        window.addEventListener('resize',close);
      } else {
        H('scroll').removeEventListener('scroll',close);
        window.removeEventListener('resize',close);
      }
    };
    menu.showPopover();
    const box=button.getBoundingClientRect();
    menu.style.left=Math.max(8,box.right-menu.offsetWidth)+'px';
    const below=box.bottom+5;
    menu.style.top=Math.max(8,below+menu.offsetHeight<=innerHeight-8?below:box.top-menu.offsetHeight-5)+'px';
    buttons[0].focus({preventScroll:true});
  }

  function details(offer,row) {
    showModal(`<div class="modal-card drv-dialog">
      <small>Driver details</small><h2>${esc(offer.name || offer.title)}</h2>
      <p>${esc(offer.provider || row?.provider)} · ${origin(offer)}</p>
      <dl><div><dt>Installed</dt><dd>${esc(offer.installed)}</dd></div>
        <div><dt>${eligible(offer)?'Available':'For review'}</dt><dd>${listedVersion(offer) || esc(offer.title)}</dd></div></dl>
      <dl><div><dt>Driver date</dt><dd>${date(row?.date)}</dd></div>
        <div><dt>Update date</dt><dd>${date(offer.date)}</dd></div>
        ${row?.inf?`<div><dt>Installed file</dt><dd>${esc(row.inf)}</dd></div>`:''}</dl>
      ${offer.reason && Object.hasOwn(reasons,offer.reason)?`<p>${reasons[offer.reason]}</p>`:''}
      ${offer.package?'<p>Tech Lounge verifies the download and backs up your current driver before replacing it.</p>':''}
      <div class="row"><button class="btn ghost" id="drvCancel">Close</button></div></div>`);
    H('drvCancel').onclick=closeModal;
  }

  function rollback(row) {
    const canRestore = row.rollbackKey && STATE.admin;
    showModal(`<div class="modal-card drv-dialog">
      <small>Roll back in Windows</small><h2>${esc(row.name)}</h2>
      ${canRestore ? `<p>Use this if a recent update caused problems. We’ll back up version ${esc(row.version)} and ask Windows to restore the previous driver if one is available.</p>
      <p>Save your work. Your screen or connection may drop briefly. Windows may ask you to confirm.</p>` :
      `<p>In Device Manager, right-click this device and choose <b>Properties → Driver → Roll Back Driver</b>.</p>
      <p>If the button is unavailable, Windows has no previous version to restore.</p>`}
      <div class="row"><button class="btn ghost" id="drvCancel">Cancel</button>
      <button class="btn ghost" id="drvManager">Open Device Manager</button>
      ${canRestore?'<button class="btn" id="drvRestore">Restore previous driver</button>':''}</div></div>`);
    H('drvCancel').onclick=closeModal;
    H('drvManager').onclick=()=>{closeModal();api('driver_utility','manager');};
    if (canRestore) H('drvRestore').onclick=()=>{closeModal();run(row,{restore:true});};
  }

  async function saveFile(offer) {
    action='save';
    progress=offer?'Backing up your driver':'Choose a folder for the driver list';
    backup='';
    paintStatus();
    paintSelection();
    const result=await (offer ? api('backup_device_driver',offer.key) : api('export_driver_list'));
    action='';
    backup=result?.cancelled?'':result?.ok?(offer?'Driver backup saved in '+result.backup:'Driver list saved to '+result.path):
      result?.message || 'Couldn’t save the file. Please try again.';
    if(visible()){ paintStatus(); paintSelection(); }
  }

  function confirmRemoval(row) {
    if(action || !row.removeKey || !STATE.admin)return;
    showModal(`<div class="modal-card drv-dialog">
      <small>Installed driver</small><h2>Uninstall ${esc(row.name)}?</h2>
      <p>${esc(row.provider)} · ${esc(row.version)} · ${esc(row.inf)}</p>
      <p>Tech Lounge will back up this package, then ask Windows to remove it. The device may stop working, disconnect or need a restart.</p>
      ${row.group==='Network'?'<p class="drv-warning">You could lose internet access or disconnect Bluetooth devices.</p>':''}
      <div class="row"><button class="btn ghost" id="drvCancel">Cancel</button>
        <button class="btn danger" id="drvConfirm">Uninstall driver</button></div></div>`);
    H('drvCancel').onclick=closeModal;
    H('drvConfirm').onclick=()=>{closeModal();run(row,{remove:true});};
  }

  function review(offer) {
    const catalog = Boolean(offer.catalogId);
    const model = Boolean(offer.reference);
    const confirm = model ? 'View Intel support' : catalog ? 'View on Microsoft' : 'Open Windows Update';
    showModal(`<div class="modal-card drv-dialog">
      <small>${source(offer)}</small><h2>${esc(offer.name)}</h2>
      <p>${esc(catalog || model ? offer.provider : offer.title)}</p>
      <dl><div><dt>Installed version</dt><dd>${esc(offer.installed)}</dd></div>
        ${listedVersion(offer) ? `<div><dt>${model ? 'Reference version' : catalog ? 'Listed version' : 'Available'}</dt><dd>${listedVersion(offer)}</dd></div>` : ''}
        <div><dt>${model ? 'Reference date' : 'Driver date'}</dt><dd>${date(offer.date)}</dd></div></dl>
      <p>${model ? (offer.listing?'Microsoft lists a newer version for this Intel model.':'The release data bundled with Tech Lounge lists a newer version for this model.')+' Windows Update hasn’t offered it for your PC. Check compatibility with your PC or motherboard manufacturer.' :
        catalog ? 'The hardware ID matches, but Windows Update hasn’t offered this driver. Check compatibility with your PC manufacturer before installing.' :
        'Review this driver in Windows Update.'}</p>
      <div class="row"><button class="btn ghost" id="drvCancel">Cancel</button>
        ${model && offer.listing?'<button class="btn ghost" id="drvListing">View listing</button>':''}
        <button class="btn" id="drvConfirm">${confirm}</button></div>
    </div>`);
    H('drvCancel').onclick = closeModal;
    if (model && offer.listing) H('drvListing').onclick=()=>api('open_url',
      'https://www.catalog.update.microsoft.com/ScopedViewInline.aspx?updateid='+encodeURIComponent(offer.listing));
    H('drvConfirm').onclick = () => {
      closeModal();
      if (offers.includes(offer) && !action) {
        if (model) {
          if (Object.hasOwn(support, offer.reference)) api('open_url', support[offer.reference]);
        } else if (catalog) api('open_url', 'https://www.catalog.update.microsoft.com/ScopedViewInline.aspx?updateid=' + encodeURIComponent(offer.catalogId));
        else api('driver_utility','windows');
      }
    };
  }

  function tools() {
    showModal(`<div class="modal-card drv-dialog"><h2>Driver tools</h2>
      <p>Review device status or check optional updates in Windows.</p>
      <div class="row"><button class="btn ghost" id="drvManager">Device Manager</button>
      <button class="btn ghost" id="drvWindows">Windows Update</button>
      <button class="btn ghost" id="drvHistory">Update history</button>
      <button class="btn ghost" id="drvExport">Export driver list</button></div>
      <h3>IObit Driver Booster</h3>
      <p>This optional backup tool has a modified publisher signature that Windows can’t verify.</p>
      <div class="row"><button class="btn ghost" id="drvBooster">Open Driver Booster</button>
      <button class="btn" id="drvCancel">Close</button></div></div>`);
    H('drvCancel').onclick = closeModal;
    H('drvManager').onclick = () => { closeModal(); api('driver_utility','manager'); };
    H('drvWindows').onclick = () => { closeModal(); api('driver_utility','windows'); };
    H('drvHistory').onclick = () => { closeModal(); api('driver_utility','history'); };
    H('drvExport').disabled=!!action;
    H('drvExport').onclick = () => {closeModal(); if(!action)saveFile();};
    H('drvBooster').onclick = () => { closeModal(); updateAction('updates_launch','driverbooster'); };
  }

  function renderCategories() {
    H('driverCategory').replaceChildren(...Object.keys(categories).map(name=>{
      const total=count((inventory||[]).filter(r=>name==='All'||r.group===name));
      const title=name==='All'?'All devices':name;
      return new Option(inventory?`${title} (${total})`:title,name);
    }));
  }

  function renderInventory() {
    H('reloadDevices').disabled=!!action || !!pendingInventory;
    H('reloadDevices').classList.toggle('drv-working',!!pendingInventory);
    H('driverCategory').value=category;
    const table=H('driverTable');
    H('drvInstalled').hidden=false;
    H('drvInstalledTitle').textContent='Installed drivers';
    if (!inventory?.length) {
      H('driverTotal').textContent = !inventory ? 'Reading devices…' :
        inventoryFailed ? 'Couldn’t read your devices.' : 'No devices found.';
      table.innerHTML=inventory && !action?'<button id="drvRetry" class="btn ghost">Read devices again</button>':'';
      if (H('drvRetry')) H('drvRetry').onclick = () => { inventory = null; renderInventory(); loadInventory(); };
      return;
    }

    // A shared package can cover several devices. Count each offered device once,
    // even when Windows offers alternative versions for that same device.
    const promoted=new Map();
    for(const o of active()) {
      const row=matchRow(o);
      if(!row || !eligible(o))continue;
      if(!promoted.has(row))promoted.set(row,new Set());
      promoted.get(row).add(o.deviceGroup ?? o.key);
    }
    const rows=[];
    for(const row of inventory) {
      if(!matchesFilter(row))continue;
      const remaining=row.count-(promoted.get(row)?.size || 0);
      if(remaining>0)rows.push(remaining===row.count?row:{...row,count:remaining});
    }
    const n=count(rows);
    H('drvInstalledTitle').textContent=promoted.size?'Other installed drivers':'Installed drivers';
    H('driverTotal').textContent=`${n} ${n===1?'device':'devices'}`;
    if (!rows.length) {
      H('drvInstalled').hidden=!!H('driverOffers').children.length || (!query && category==='All');
      table.innerHTML='<div class="drv-empty">No matching drivers. <button class="btn ghost">Clear filters</button></div>';
      table.querySelector('button').onclick=()=>{
        category='All';
        query=H('driverSearch').value='';
        limit=12;
        paintLists();
        H('driverSearch').focus();
      };
      return;
    }
    const list = document.createElement('div');
    list.className = 'drv-rows';
    list.innerHTML = '<div class="drv-columns"><span>Device</span><span>Provider</span><span>Version</span><span>Driver date</span></div>';
    table.replaceChildren(list);
    function appendRows(first) {
      const items = rows.slice(first, limit).map((r,index) => {
        const driverDate=date(r.date);
        return `<details>
        <summary class="drv-columns">
          <span class="drv-name">${deviceIcon(r)}
            <span><b>${esc(r.name)}</b><small>${esc(r.group)}${r.count > 1 ? ' · ' + r.count + ' devices' : ''}
            ${r.problem ? '<strong> · Check device</strong>' : ''}</small></span></span>
          <span>${esc(r.provider)}</span><span>${esc(r.displayVersion || r.version)}</span>
          <span>${driverDate}</span>${svg('chevron')}
        </summary>
        <div class="drv-extra">
          ${r.displayVersion ? `<span>Full driver version <b>${esc(r.version)}</b></span>` : ''}
          <span class="drv-compact-date">Driver date <b>${driverDate}</b></span>
          <span>Driver file <b>${esc(r.inf)}</b></span>
          <span>Device class <b>${esc(r.kind)}</b></span>
          ${r.rollbackKey && STATE.admin ? `<button class="btn ghost" data-rollback="${first+index}" ${action?'disabled':''}>Roll back</button>` : ''}
          ${r.problem ? `<strong>Windows reported code ${esc(r.problem)}. Check Device Manager.</strong>` : ''}
          ${r.removeKey && STATE.admin ? `<button class="btn ghost danger" data-remove="${first+index}" ${action?'disabled':''}>Uninstall driver</button>` :
            '<button class="btn ghost" data-manager>Device Manager</button>'}
        </div>
      </details>`;
      }).join('');
      list.insertAdjacentHTML('beforeend', items);
      if (rows.length > limit) {
        const more = document.createElement('button');
        more.className = 'btn ghost';
        more.textContent = 'Show more drivers';
        more.onclick = () => {
          const previous = limit;
          limit += 24;
          more.remove();
          appendRows(previous);
          list.querySelectorAll('summary')[previous].focus({preventScroll:true});
        };
        table.append(more);
      }
    }
    list.onclick=e=>{
      const button=e.target.closest('button');
      if (!button) return;
      if (button.hasAttribute('data-remove')) confirmRemoval(rows[button.dataset.remove]);
      if (button.hasAttribute('data-rollback')) rollback(rows[button.dataset.rollback]);
      if (button.hasAttribute('data-manager')) api('driver_utility','manager');
    };
    appendRows(0);
  }
  return {open,hideMenu,restoreIgnored};
})();

