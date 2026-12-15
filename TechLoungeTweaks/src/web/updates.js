'use strict';
let updateTimer = null;
let updateLast = null;
const EXTRA_TOOLS = [
  {id:'driverbooster', name:'IObit Driver Booster', icon:'wrench', text:'Review drivers in Driver Booster. Choose driver changes inside the tool.'},
  {id:'treesize', name:'TreeSize Professional', icon:'folder', text:'Explore folder sizes and find what is using disk space.'},
  {id:'dlss', name:'DLSS Swapper', icon:'gpu', text:'Manage the upscaling libraries used by your games.'},
  {id:'bcu', name:'Bulk Crap Uninstaller', icon:'box', text:'Remove unwanted apps and review leftover files.'},
  {id:'nvpi', name:'NVIDIA Profile Inspector', icon:'nvidia', text:'Open the full Revamped interface to explore NVIDIA driver profiles.'},
  {id:'openmouse', name:'OpenMouse Desktop', icon:'mouse', text:'Adjust sensitivity, polling rate and button assignments on supported devices.'}
];
const UPDATE_ICON = '<svg class="update-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 7v5h-5M4 17v-5h5"/><path d="M6.1 6.1a8 8 0 0 1 13.2 3.1M4.7 14.8a8 8 0 0 0 13.2 3.1"/></svg>';

function startUpdateMonitor() {
  if (updateTimer || !window.pywebview) return;
  const poll = async () => {
    if(document.hidden){updateTimer=null;return;}
    try {
      const state = await api('updates_status');
      if (state?.items) { updateLast = state; paintUpdates(state); }
    } finally { updateTimer = setTimeout(poll, updateLast?.busy ? 750 : 5000); }
  };
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden&&!updateTimer)updateTimer=setTimeout(poll,150);
  });
  updateTimer = setTimeout(poll, 1500);
}

function toggleUpdates() {
  if (H('updatesButton')?.getAttribute('aria-expanded') === 'true') closeUpdates();
  else openUpdates();
}
let updatesOpener;
function closeUpdates() {
  const panel = H('updatesPanel');
  if (panel && !panel.hidden && !panel.inert) {
    if (panel.contains(document.activeElement)) (updatesOpener?.isConnected ? updatesOpener : H('updatesButton'))?.focus();
    panel.inert = true;
    animatePanel(panel, false, () => { panel.hidden = true; });
  }
  H('updatesButton')?.setAttribute('aria-expanded', 'false');
}

async function openUpdates() {
  let panel = H('updatesPanel');
  if (!panel) {
    panel = document.createElement('aside');
    panel.id = 'updatesPanel'; panel.hidden = true;
    panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', 'Updates');
    panel.innerHTML = `<header><div><h3>Updates</h3>
        <span id="updateSummary" role="status" aria-live="polite">Checking for updates…</span></div>
        <button class="update-close" id="closeUpdates" aria-label="Close updates">${svg('close')}</button>
      </header>
      <div class="update-body">
      <div id="updateAppRow"></div><div id="updateToolRows"></div>
      <div id="updateOperation" role="status" aria-live="polite" hidden><p id="updateStatus"></p><p id="updateProgress"></p>
        <button class="btn ghost" id="updateCancel" hidden>Cancel download</button></div>
      </div>
      <div id="restartNote" role="status" hidden></div>
      <footer><button class="update-check" id="updateCheck">${UPDATE_ICON}<span id="updateCheckLabel">Check for updates</span></button><button class="btn" id="updateAll" hidden>Update all</button><button class="btn" id="updateRestart" hidden>Restart &amp; apply</button><span id="updateChecked"></span></footer>`;
    document.body.appendChild(panel);
    watchShellOverlay(panel);
    Fit.updates(panel);
    H('closeUpdates').onclick = closeUpdates;
    H('updateCheck').onclick = () => updateAction('updates_check');
    H('updateAll').onclick = () => updateAction('updates_apply_all');
    H('updateCancel').onclick = () => updateAction('updates_cancel');
    H('updateRestart').onclick = restartApp;
  }
  const wasHidden = panel.hidden || panel.inert;
  if (wasHidden) updatesOpener = document.activeElement.closest('#settingsUpdates, #find') || H('updatesButton');
  panel.hidden = false; panel.inert = false;
  if (wasHidden) animatePanel(panel, true);
  if (wasHidden) H('closeUpdates')?.focus();
  H('updatesButton')?.setAttribute('aria-expanded', 'true');
  if (updateLast) paintUpdates(updateLast);
  const state = await api('updates_status');
  if (state?.items) { updateLast = state; paintUpdates(state); }
}

document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !H('modal')?.classList.contains('show')) closeUpdates();
});
document.addEventListener('pointerdown', e => {
  if (!e.target.closest('#updatesPanel, #updatesButton, #modal') && !H('modal')?.classList.contains('show')) closeUpdates();
});

let nvpiOpening = false;
let nvpiOpeningTimer = null;
function paintNvpiOpening() {
  document.querySelectorAll('[data-tool="nvpi"], [data-extra-tool="nvpi"]').forEach(button => {
    if (nvpiOpening) {
      if (!button.hasAttribute('data-launch-disabled')) button.dataset.launchDisabled = button.disabled ? '1' : '0';
      button.disabled = true;
    } else if (button.hasAttribute('data-launch-disabled')) {
      button.disabled = button.dataset.launchDisabled === '1';
      delete button.dataset.launchDisabled;
    }
    button.textContent = nvpiOpening ? 'Opening...' : 'Open';
    button.setAttribute('aria-busy', String(nvpiOpening));
  });
}
function setNvpiOpening(value) {
  nvpiOpening = value;
  clearTimeout(nvpiOpeningTimer);
  if (value) nvpiOpeningTimer = setTimeout(() => setNvpiOpening(false), 95000);
  paintNvpiOpening();
}
let restartPending=false, updateRestarting=false;
async function restartApp() {
  if (restartPending || updateRestarting) return;
  restartPending=true;
  H('restartNote').hidden=true;
  paintUpdates(updateLast);
  let result;
  try { result=await api('updates_restart'); }
  catch { result=null; }
  if (result?.ok) return;
  restartPending=false;
  paintUpdates(updateLast);
  H('restartNote').textContent=result?.message || 'Could not restart. Please try again.';
  H('restartNote').hidden=false;
}

async function updateAction(method, key) {
  const openingNvpi = method === 'updates_launch' && key === 'nvpi';
  if (openingNvpi) {
    if (nvpiOpening) return;
    setNvpiOpening(true);
  }
  try {
  const result = await api(method, ...(key === undefined ? [] : [key]));
  if (result?.ok === false) banner(result.message);
  if (openingNvpi && (!result || result.ok === false)) setNvpiOpening(false);
  const state = await api('updates_status');
  if (state?.items) { updateLast = state; paintUpdates(state); }
  if (method === 'updates_apply' && result?.ok) await openUpdates();
  } catch(error) {
    if (openingNvpi) setNvpiOpening(false);
    throw error;
  }
}

function versionLabels(item) {
  if (item.local) return `<div class="tool-versions"><span><span class="version-label">Included version</span><b>${textEscape(item.installed || 'Not installed')}</b></span></div><small class="bundled-note">Updates with Tech Lounge</small>`;
  const older = item.action === 'Update';
  const unavailable = item.check_error || item.status === 'unavailable';
  const latest = !unavailable && item.available && (item.id !== 'app' || /^v?\d+(?:\.\d+)*$/.test(item.available)) ? item.available : null;
  if (latest && latest===item.installed && !older) {
    return `<div class="tool-versions"><span class="version-label">Version</span><b>${textEscape(latest)}</b></div>`;
  }
  const format = value => {
    const match = item.id === 'app' && /^(\d{4}\.\d{2}\.\d{2})\.(\d{6})$/.exec(value || '');
    return match ? `${textEscape(match[1])}<em>Build ${match[2]}</em>` : textEscape(value || 'Unavailable');
  };
  return `<div class="tool-versions"><span><span class="version-label">Current</span><b title="${textEscape(item.installed || '')}" class="${older ? 'version-old' : ''}">${format(item.installed)}</b></span>
    <span><span class="version-label">Latest</span><b title="${textEscape(latest || '')}" class="${latest ? 'version-latest' : 'version-unknown'}">${latest ? format(latest) : unavailable ? 'Unavailable' : 'Checking...'}</b></span></div>
    ${older ? '<small class="version-old">Update available</small>' : ''}`;
}

function updateRow(item, busy) {
  const tool=EXTRA_TOOLS.find(t=>t.id===item.id);
  const symbol=item.id==='app'?'<img src="mark.svg" alt="">':svg(tool?.icon||'box');
  return `<div class="update-row ${item.action === 'Update' ? 'update-needed' : ''}">
    <span class="update-symbol" data-icon="${textEscape(item.id)}">${symbol}</span>
    <div class="update-row-info"><strong>${item.id==='app'?'Tech Lounge Tweaks':textEscape(item.name)}</strong>${versionLabels(item)}</div>
    <div class="update-actions">${item.launch ? `<button class="btn ghost" data-tool="${textEscape(item.id)}">Open</button>` : ''}
    ${item.action ? `<button class="btn" data-update="${textEscape(item.id)}" ${busy ? 'disabled' : ''}>${item.id === 'app' ? 'Download' : textEscape(item.action)}</button>` : ''}</div></div>`;
}

function paintUpdates(state) {
  if(!state)return;
  if(restartPending && updateRestarting && !state.restarting)restartPending=false;
  updateRestarting=!!state.restarting;
  const rows = state.items || [];
  const app = rows.find(x => x.id === 'app');
  const tools = rows.filter(x => x.id !== 'app' && x.action === 'Update');
  const visibleTools = rows.filter(x => EXTRA_TOOLS.some(tool => tool.id === x.id));
  const appAvailable = app?.action === 'Update';
  const pill = H('updatesButton');
  if (pill) {
    const label = state.ready ? 'Restart to apply' : state.busy ? 'Downloading...' : !state.checking && appAvailable ? 'App update' : !state.checking && tools.length ? tools.length + (tools.length === 1 ? ' tool update' : ' tool updates') : 'Updates';
    H('updatesButtonLabel').textContent = label;
    const count = (appAvailable ? 1 : 0) + tools.length;
    H('updatesButtonCount').hidden = !count || state.checking || state.busy || !!state.ready;
    H('updatesButtonCount').textContent = count;
    pill.classList.toggle('has-update', !!state.ready || (!state.checking && (appAvailable || tools.length > 0)));
    pill.classList.toggle('is-checking', !!state.checking);
    pill.setAttribute('aria-label', label + '. Open update panel');
  }
  paintExtraTools(state);
  if (!H('updatesPanel')) return;
  H('updatesPanel').dataset.state = state.checking ? 'checking' : state.ready || appAvailable || tools.length ? 'available' : app?.status === 'current' ? 'current' : 'unavailable';
  H('updateSummary').textContent = state.checking ? 'Checking for updates...' : state.ready ? 'Your update is ready to apply' : appAvailable ? 'A new app version is available' : app?.status === 'current' ? 'App is up to date' : app?.status === 'unavailable' ? 'App version could not be checked' : 'Checking app version...';
  const busy=state.busy || state.checking || restartPending;
  const appContent = JSON.stringify([app,busy,!!state.ready]);
  if (H('updateAppRow').dataset.content !== appContent) {
    H('updateAppRow').dataset.content = appContent;
    H('updateAppRow').innerHTML = app ? updateRow({...app, action:state.ready?null:app.action, launch:false},busy) : '';
  }
  const toolContent = JSON.stringify([visibleTools,busy]);
  if (H('updateToolRows').dataset.content !== toolContent) {
    H('updateToolRows').dataset.content = toolContent;
    H('updateToolRows').innerHTML = visibleTools.length ? '<div class="update-label">Included tools</div>' + visibleTools.map(x => updateRow(x,busy)).join('') : '';
  }
  H('updatesPanel').querySelectorAll('[data-update]').forEach(b => b.onclick = () => updateAction('updates_apply', b.dataset.update));
  H('updatesPanel').querySelectorAll('[data-tool]').forEach(b => b.onclick = () => updateAction('updates_launch', b.dataset.tool));
  H('updateCheck').disabled = busy;
  H('updateAll').hidden = !!state.ready || !rows.some(item => item.action);
  H('updateAll').disabled = busy;
  H('updateCheckLabel').textContent = state.checking ? 'Checking...' : 'Check for updates';
  H('updateChecked').textContent = state.checked ? 'Checked ' + new Date(state.checked * 1000).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}) : '';
  H('updateRestart').hidden = !state.ready;
  H('updateRestart').disabled = busy || !!state.restarting;
  H('updateRestart').textContent = restartPending || state.restarting ? 'Applying update…' : 'Restart & apply';
  H('updateChecked').hidden = !!state.ready || !H('updateAll').hidden;
  if (!state.ready || state.busy) H('restartNote').hidden=true;
  for(const button of H('updatesPanel').querySelectorAll('[data-tool]'))button.disabled=restartPending;
  const operation = state.busy || state.message && !state.checking && !state.message.startsWith('Checks finished.') && !state.message.startsWith('App update ready.');
  H('updateOperation').hidden = !operation;
  H('updateStatus').textContent = state.message || '';
  H('updateProgress').textContent = state.busy ? state.progress == null ? 'Working in the background...' : Math.round(state.progress * 100) + '% downloaded' : '';
  H('updateCancel').hidden = !state.busy;
  paintNvpiOpening();

}

function paintExtraTools(state) {
  if (!H('extraTools')) return;
  const key = JSON.stringify([state.items, state.busy, state.checking]);
  if (H('extraTools').dataset.content === key) return;
  const focused = document.activeElement.closest('#extraTools .extra-tool');
  const toolId = focused?.querySelector('[data-extra-tool]')?.dataset.extraTool;
  const action = document.activeElement.hasAttribute('data-extra-update') ? 'data-extra-update' : 'data-extra-tool';
  H('extraTools').dataset.content = key;
  H('extraTools').innerHTML = EXTRA_TOOLS.map(tool => {
    const row = state.items?.find(x => x.id === tool.id);
    return `<div class="card extra-tool"><div class="extra-tool-icon" data-icon="${tool.id}">${svg(tool.icon)}</div><h3>${tool.name}</h3><p>${tool.text}</p>
      ${versionLabels(row || {})}
      <div class="row"><button class="btn ghost" data-extra-tool="${tool.id}" ${!row?.launch ? 'disabled' : ''}>Open</button>
      ${row?.action ? `<button class="btn" data-extra-update="${tool.id}" ${state.busy || state.checking ? 'disabled' : ''}>${textEscape(row.action)}</button>` : ''}</div></div>`;
  }).join('');
  H('extraTools').querySelectorAll('[data-extra-tool]').forEach(b => b.onclick = () => updateAction('updates_launch', b.dataset.extraTool));
  if (toolId) {
    const next = H('extraTools').querySelector(`[data-extra-tool="${CSS.escape(toolId)}"]`)?.closest('.extra-tool');
    const button = next?.querySelector(`[${action}]:enabled`);
    if (focused.classList.contains('search-target') || !button) focusSearchTarget(next);
    else button.focus({preventScroll:true});
  }
  H('extraTools').querySelectorAll('[data-extra-update]').forEach(b => b.onclick = () => updateAction('updates_apply', b.dataset.extraUpdate));
  paintNvpiOpening();
}

async function pageUpdates() {
  pageShell('Extra tools', {crumb:'Tools › Extra Tools'}, '<div id="extraTools" class="extra-tools"></div>');
  paintExtraTools(updateLast || {items:[], checking:true});
  const state = await api('updates_status');
  if (state?.items) { updateLast = state; paintUpdates(state); }
}

let activeTool = null;
function toolVisibility(key, visible) {
  if (key === 'nvpi') setNvpiOpening(false);
  let backdrop = H('toolBackdrop');
  if (!visible) {
    if (activeTool === key && backdrop) {
      activeTool = null;
      backdrop.hidden = true;
    }
    return;
  }
  if (activeTool === key) return;
  if (!backdrop) {
    backdrop = document.createElement('div'); backdrop.id = 'toolBackdrop';
    backdrop.innerHTML = `<section id="toolFrame" aria-labelledby="toolName">
      <div id="toolBar">
        <div id="toolGrip" title="Drag to move Tech Lounge"><span id="toolIcon"></span><span id="toolName"></span></div>
        <button id="toolHide" title="Hide and keep running"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg>Hide</button>
        <button id="toolClose" title="Close tool" aria-label="Close tool">${svg('close')}</button>
      </div>
    </section>`;
    document.body.appendChild(backdrop);
    backdrop.onclick = e => { if (e.target === backdrop) H('toolHide').click(); };
    H('toolGrip').onmousedown = e => { if (e.button === 0) { e.preventDefault(); api('start_drag'); } };
    H('toolHide').onclick = () => activeTool && api('tools_hide', activeTool);
    H('toolClose').onclick = async () => {
      if (!activeTool) return;
      const result = await api('tools_close', activeTool);
      if (result?.ok === false && result.message) banner(result.message);
    };
  }
  const tool = EXTRA_TOOLS.find(item => item.id === key);
  H('toolName').textContent = tool?.name || 'Tool';
  H('toolIcon').innerHTML = svg(tool?.icon || 'box');
  activeTool = key;
  closeUpdates();
  backdrop.hidden = false;
}

// Native tool windows must yield both painting and input to these shell panels.
let shellOverlayFrame = null;
let shellOverlaySignature = '';
function syncShellOverlays() {
  if (shellOverlayFrame !== null) return;
  shellOverlayFrame = requestAnimationFrame(async () => {
    shellOverlayFrame = null;
    const regions = ['updatesPanel','themepop'].map(id => H(id)).filter(el =>
      el && !el.hidden && getComputedStyle(el).display !== 'none').map(el => {
        const r = el.getBoundingClientRect(), margin = 18;
        return [r.x-margin,r.y-margin,r.width+margin*2,r.height+margin*2,window.devicePixelRatio || 1];
      });
    const signature = JSON.stringify(regions);
    if (signature === shellOverlaySignature) return;
    shellOverlaySignature = signature;
    const result = await api('tools_overlay_regions', regions);
    if (result?.ok === false) shellOverlaySignature = '';
  });
}
function watchShellOverlay(el) {
  new ResizeObserver(syncShellOverlays).observe(el);
  new MutationObserver(syncShellOverlays).observe(el,{attributes:true,attributeFilter:['hidden','class','style']});
  syncShellOverlays();
}
window.addEventListener('resize', syncShellOverlays);
