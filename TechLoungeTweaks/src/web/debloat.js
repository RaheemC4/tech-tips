'use strict';
let DEBLOAT_SELECTION = null;
function textEscape(value) {
  const el = document.createElement('span'); el.textContent = String(value ?? ''); return el.innerHTML.replace(/"/g, '&quot;');
}
async function confirmAction(title, message, yes = 'Continue') {
  return new Promise(resolve => {
    showModal(`<div class="modal-card" role="dialog" aria-modal="true"><h2>${textEscape(title)}</h2>
      <p style="margin:14px 0;line-height:1.6;color:var(--muted)">${textEscape(message)}</p>
      <div class="row"><button class="btn" id="confirmActionYes">${textEscape(yes)}</button>
      <button class="btn ghost" id="confirmActionNo">Cancel</button></div></div>`, () => finish(false));
    const finish = result => { closeModal(); resolve(result); };
    H('confirmActionYes').onclick = () => finish(true);
    H('confirmActionNo').onclick = () => finish(false);
    H('confirmActionNo').focus();
  });
}
function paintDebloatJob(job) {
  if (job?.state === 'running' && BULK_BUSY) Lunar.progress(job.line, job.progress);
  const status = H('debloatStatus'); if (!status || !job) return;
  status.hidden = false;
  const running = job.state === 'running';
  status.textContent = running ? `${job.line || 'Working...'} · ${job.elapsed || 0}s` : (job.result?.message || 'Finished.');
  const bar = H('debloatProgress');
  if (bar) { bar.style.display = running ? '' : 'none'; bar.querySelector('i').style.width = ((job.progress || 0) * 100) + '%'; }
  document.querySelectorAll('[data-debloat-action], [data-debloat-choice], [data-debloat-undo], #debloatRecommended').forEach(b => { b.disabled = running || b.dataset.unsupported === 'true'; });
}
async function waitForDebloat() {
  for (;;) {
    const job = await api('job_state', 'debloat');
    if (!job) return {ok:false,message:'Debloat progress is unavailable. Check the Debloat tab before retrying.'};
    paintDebloatJob(job);
    if (job.state !== 'running') {
      if (STATE.page === 'Debloat & Customization') await pageDebloat();
      return job.result;
    }
    await new Promise(resolve => setTimeout(resolve, 700));
  }
}
async function pageDebloat() {
  pageShell('Debloat & Customization', {crumb:'Tools › Debloat & Customization'},
    `<div class="card utility-intro">
      <h3>Choose what to change</h3>
      <p>Switches select changes for the next run. Removing apps affects everyone on this PC.
        Start pins are cleared once per existing profile, so you can pin apps again afterwards.</p>
      <div class="row">
        <button class="btn" data-bulk="recommended" id="debloatRecommended">Apply Recommended</button>
        <button class="btn ghost" data-debloat-action="selected">Apply Selected</button>
        <button class="btn ghost" data-debloat-action="all">Apply All</button>
        <button class="btn ghost" id="debloatRefresh">Refresh status</button>
      </div><p>Recommended turns on Game Mode and uses the same privacy choices as Overview. Xbox, Game Bar, Store, printing, Windows Update and Defender stay as they are.</p>
      <div id="debloatStatus" class="bulkstatus" role="status" aria-live="polite">Reading Windows settings...</div>
      <div id="debloatProgress" class="jobbar" style="display:none"><i></i></div>
    </div><div id="debloatItems"></div>
    <p style="color:var(--muted);font-size:var(--copy-size);margin-top:16px">Powered by Raphire/Win11Debloat · MIT licence. Unsupported Windows options are skipped.
      Registry values are checked; some UI policies depend on your Windows edition and rollout. Sign out or restart to see changes.</p>`);
  H('debloatRecommended').onclick = () => runBulk('recommended');
  H('debloatRefresh').onclick = pageDebloat;
  JOB_RENDERERS.debloat = paintDebloatJob;
  document.querySelectorAll('[data-debloat-action]').forEach(button => {
    button.onclick = async () => {
      const mode = button.dataset.debloatAction;
      if (mode === 'all' && !await confirmAction('Apply all debloat and customization options?', 'This also includes optional Gallery and duplicate-drive customization. Selected app packages will be removed for all users and existing Start pins cleared once. Xbox, Game Bar, Store and printing remain untouched.', 'Apply All')) return;
      button.disabled = true;
      H('debloatStatus').textContent = 'Starting...';
      try {
        const result = await api('debloat_apply', mode, [...(DEBLOAT_SELECTION || [])], mode === 'all');
        if (!result?.ok) { H('debloatStatus').textContent = result?.message || 'Could not start.'; return; }
        await waitForDebloat();
      } finally { button.disabled = false; }
    };
  });
  const result = await api('debloat_status');
  if (STATE.page !== 'Debloat & Customization') return;
  if (!result?.ok) { H('debloatStatus').textContent = result?.message || 'Could not read current state.'; return; }
  if (!DEBLOAT_SELECTION) DEBLOAT_SELECTION = new Set(result.items.filter(i => i.recommended && i.supported).map(i => i.id));
  const available = ['Customization','Debloat','Optional apps'].filter(g=>result.items.some(i=>i.group===g));
  let html = `<div class="segments" role="group" aria-label="Change categories">${available.map((g,i)=>
    `<button data-debloat-tab="${i}" aria-pressed="${i===0}">${g}</button>`).join('')}</div>`;
  for (const [i,group] of available.entries()) {
    html += `<div class="surface" data-debloat-panel="${i}" ${i?'hidden':''}>`;
    for (const item of result.items.filter(i => i.group === group)) {
      const state = !item.supported ? 'Needs Windows build ' + item.min_build + '+' : item.applied === null ? 'Status unavailable' : item.applied ? (item.kind === 'app' ? 'Not installed' : item.kind === 'pins' ? 'Already cleared once' : 'Setting applied') : 'Not applied';
      html += `<div class="change-option"><div><b>${textEscape(item.title)}</b>
        <p>${textEscape(item.description)}</p>
        <small>${textEscape(state)}${item.recommended ? ' · Recommended' : ' · Optional'}</small></div>
        ${item.kind === 'registry' && item.supported ? `<button class="btn ghost" data-debloat-undo="${textEscape(item.id)}">Undo setting</button>` : ''}
        <input type="checkbox" role="switch" aria-label="${textEscape(item.title)}" data-debloat-choice="${textEscape(item.id)}" data-unsupported="${!item.supported}" ${DEBLOAT_SELECTION.has(item.id) ? 'checked' : ''} ${!item.supported ? 'disabled' : ''}></div>`;
    }
    html += '</div>';
  }
  H('debloatItems').innerHTML = html;
  const tabs=H('debloatItems').querySelectorAll('[data-debloat-tab]');
  const panels=H('debloatItems').querySelectorAll('[data-debloat-panel]');
  for (const [i,tab] of tabs.entries()) tab.onclick=()=>{
    if (!panels[i].hidden) return;
    const old=[...panels].findIndex(p=>!p.hidden);
    panels.forEach((p,j)=>{
      p.hidden=i!==j;
      tabs[j].setAttribute('aria-pressed', i===j);
    });
    enterPage(panels[i],Math.sign(i-old));
  };
  const countChoices=()=>{
    H('debloatStatus').textContent=DEBLOAT_SELECTION.size+' selected across all categories';
  };
  countChoices();
  document.querySelectorAll('[data-debloat-choice]').forEach(input => {
    input.onchange = () => {
      if (input.checked) DEBLOAT_SELECTION.add(input.dataset.debloatChoice);
      else DEBLOAT_SELECTION.delete(input.dataset.debloatChoice);
      countChoices();
    };
  });
  document.querySelectorAll('[data-debloat-undo]').forEach(button => {
    button.onclick = async () => {
      if (!await confirmAction('Undo this setting?', 'Apply the upstream inverse setting. This uses its default value, not an exact restore of your previous choice.', 'Undo setting')) return;
      const result = await api('debloat_apply', 'undo', [button.dataset.debloatUndo]);
      if (result?.ok) await waitForDebloat();
      else H('debloatStatus').textContent = result?.message || 'Could not undo setting.';
    };
  });
  restoreJobs();
}
