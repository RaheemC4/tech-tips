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
  let category = 'All', query = '', limit = 12;
  let action = '', offers = [], heading = '', message = '', progress = '';
  const count = rows => rows.reduce((n, r) => n + r.count, 0);
  const visible = () => STATE.page === 'Drivers' && H('deviceDrivers');
  const date = value => value ? new Date(value + 'T12:00:00').toLocaleDateString('en-GB',
                     {day:'numeric',month:'short',year:'numeric'}) : 'Unavailable';
  const esc = value => textEscape(value || 'Unavailable');
  // Windows only supplies a title for some versions. Use its final version
  // number for readability, never to determine eligibility or ordering.
  const listedVersion = offer => offer.title?.match(/\((\d+(?:\.\d+)+)\)$/)?.[1];

  function open() {
    pageShell('Drivers', {crumb:'Tools › Drivers', text:''}, `
      <div id="deviceDrivers">
        <section class="drv-hero">
          <div class="drv-source">Windows Update</div>
          <h2 id="driverHeadline"></h2>
          <p id="driverSummary" role="status"></p>
          <div class="row">
            <button id="driverScan" class="btn"></button>
            <button id="driverTools" class="btn ghost">${svg('wrench')} Driver tools</button>
          </div>
        </section>
        <div id="driverOffers"></div>
        <details class="drv-graphics">
          <summary>${svg('gpu')}<span id="drvStatus">Graphics drivers</span>${svg('chevron')}</summary>
          <div id="drvList"></div>
          <div class="row"><button id="drvRefresh" class="btn ghost">Check graphics again</button>
            <small>Verified downloads open the installer so you can choose what to install.</small></div>
        </details>
        <div class="drv-heading">
          <div><h2>Installed drivers</h2><p id="driverTotal"></p></div>
          <label>${svg('search')}<input type="search" id="driverSearch" aria-label="Search installed drivers" placeholder="Search drivers and providers" autocomplete="off"></label>
        </div>
        <div id="driverFilters" role="group" aria-label="Device category"></div>
        <div id="driverTable"></div>
      </div>`);
    H('driverTools').onclick = tools;
    H('driverScan').onclick = () => action === 'scan' ? cancel() : run();
    H('drvRefresh').onclick = loadDriverGraphics;
    H('driverSearch').value = query;
    H('driverSearch').oninput = e => { query = e.target.value; limit = 12; renderRows(); };
    paintStatus();
    paintOffers();
    renderInventory();
    loadInventory();
    loadDriverGraphics();
  }

  async function loadInventory() {
    const request = pendingInventory ||= api('device_inventory');
    const result = await request;
    if (pendingInventory !== request) return;
    pendingInventory = null;
    inventoryFailed = !Array.isArray(result?.devices);
    inventory = inventoryFailed ? [] : result.devices;
    if (visible()) renderInventory();
  }

  function paintStatus() {
    if (!visible()) return;
    const busy = Boolean(action);
    const label = action === 'scan' ? 'Checking for drivers' : 'Updating your driver';
    H('driverHeadline').textContent = busy ? label : heading || 'Check all devices';
    const summary = H('driverSummary');
    const line = busy ? progress : message || 'Look for drivers for audio, networking, accessories and more.';
    if (summary.textContent !== line) summary.textContent = line;
    const button = H('driverScan');
    button.disabled = action === 'install';
    button.innerHTML = busy ? svg('refresh-cw') + (action === 'scan' ? ' Cancel check' : ' Installing…') :
      (heading ? 'Check again ' : 'Check for updates ') + svg('arrow');
    button.classList.toggle('drv-working', busy);
  }

  JOB_RENDERERS['device-drivers'] = job => {
    if (!action || job.state !== 'running' || !job.line || progress === job.line) return;
    progress = job.line;
    paintStatus();
  };

  async function cancel() {
    const button = H('driverScan');
    button.disabled = true;
    const requested = await api('cancel_driver_scan');
    if (button.isConnected && !requested) paintStatus();
  }

  async function run(offer) {
    if (action) return;
    action = offer ? 'install' : 'scan';
    progress = offer ? 'Checking the selected driver' : 'Checking Windows Update';
    offers = [];
    paintStatus();
    paintOffers();
    const result = await (offer ? api('install_device_driver', offer.key) : api('scan_device_drivers'));
    action = '';
    if (offer) {
      heading = result?.ok ? (result.reboot ? 'Restart needed' : 'Driver installed') : 'Check the installation';
      message = result?.ok ? offer.name + (result.reboot ? ' · Restart your PC when you’re ready.' : ' · Check again for more updates.') :
        (result?.message || 'Check Windows Update for the result.') + (result?.reboot ? ' Windows requests a restart.' : '');
    } else if (result?.ok && Array.isArray(result.offers)) {
      const checked = new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
      offers = result.offers;
      heading = offers.length === 1 ? 'One driver to review' : offers.length ?
        offers.length + ' drivers to review' : 'No drivers offered';
      message = (offers.length ? 'Choose a driver below to see what changes.' : 'Windows Update found no new drivers.') + ' · ' + checked;
    } else {
      heading = result?.cancelled ? 'Check cancelled' : 'Couldn’t check for updates';
      message = result?.message || 'Check your connection and try again.';
    }
    paintStatus();
    paintOffers();
    if (visible()) loadInventory();
  }

  function paintOffers() {
    if (!visible()) return;
    const box = H('driverOffers');
    box.innerHTML = offers.map((o, i) => `<article>
      <div><h3>${esc(o.name || o.title)}</h3>
        <p>${listedVersion(o) && o.provider ? esc(o.provider) + ' · Available ' + listedVersion(o) : esc(o.title)}
          ${o.installed ? ' · Installed ' + esc(o.installed) : ''}</p>
        ${o.reason ? '<p>' + textEscape(reasons[o.reason]) + '</p>' : ''}</div>
      <button class="btn ${o.reason ? 'ghost' : ''}" data-offer="${i}">${o.reason === 'graphics' ? 'View graphics' :
         o.reason === 'status' ? 'Device Manager' : o.reason ? 'Windows Update' : 'Review'} ${svg('arrow')}</button>
    </article>`).join('');
    box.querySelectorAll('[data-offer]').forEach(b => b.onclick = () => {
      const offer = offers[Number(b.dataset.offer)];
      if (!offer || action) return;
      if (offer.reason === 'graphics') {
        const panel = H('drvList').closest('details');
        panel.open = true;
        panel.querySelector('summary').focus();
        panel.scrollIntoView({block:'nearest'});
      } else if (offer.reason) api('driver_utility', offer.reason === 'status' ? 'manager' : 'windows');
      else review(offer);
    });
  }

  function review(offer) {
    showModal(`<div class="modal-card drv-dialog">
      <small>Windows Update</small><h2>${esc(offer.name)}</h2>
      <p>${esc(offer.title)}</p>
      <dl><div><dt>Installed version</dt><dd>${esc(offer.installed)}</dd></div>
        ${listedVersion(offer) ? `<div><dt>Available</dt><dd>${listedVersion(offer)}</dd></div>` : ''}
        <div><dt>Driver date</dt><dd>${date(offer.date)}</dd></div></dl>
      <p>${STATE.admin ? 'Install only this driver from ' + esc(offer.provider) +
        '? Windows may ask for input. Save your work in case a restart is needed.' :
        'Administrator access is required. You can review the driver in Windows Update.'}</p>
      <div class="row"><button class="btn ghost" id="drvCancel">Cancel</button>
        <button class="btn" id="drvConfirm">${STATE.admin ? 'Download and install' : 'Open Windows Update'}</button></div>
    </div>`);
    H('drvCancel').onclick = closeModal;
    H('drvConfirm').onclick = () => {
      closeModal();
      if (offers.includes(offer) && !action) {
        if (STATE.admin) run(offer);
        else api('driver_utility','windows');
      }
    };
  }

  function tools() {
    showModal(`<div class="modal-card drv-dialog"><h2>Driver tools</h2>
      <p>Review device status or check optional updates in Windows.</p>
      <div class="row"><button class="btn ghost" id="drvManager">Device Manager</button>
      <button class="btn ghost" id="drvWindows">Windows Update</button>
      <button class="btn ghost" id="drvHistory">Update history</button></div>
      <h3>IObit Driver Booster</h3>
      <p>This optional backup tool has a modified publisher signature that Windows can’t verify.</p>
      <div class="row"><button class="btn ghost" id="drvBooster">Open Driver Booster</button>
      <button class="btn" id="drvCancel">Close</button></div></div>`);
    H('drvCancel').onclick = closeModal;
    H('drvManager').onclick = () => { closeModal(); api('driver_utility','manager'); };
    H('drvWindows').onclick = () => { closeModal(); api('driver_utility','windows'); };
    H('drvHistory').onclick = () => { closeModal(); api('driver_utility','history'); };
    H('drvBooster').onclick = () => { closeModal(); updateAction('updates_launch','driverbooster'); };
  }

  function renderInventory() {
    H('driverSearch').disabled = !inventory?.length;
    H('driverFilters').replaceChildren();
    if (!inventory?.length) {
      H('driverTotal').textContent = !inventory ? 'Reading devices…' :
        inventoryFailed ? 'Couldn’t read your devices.' : 'No devices found.';
      H('driverTable').innerHTML = inventory ? '<button id="drvRetry" class="btn ghost">Read devices again</button>' : '';
      if (inventory) H('drvRetry').onclick = () => { inventory = null; renderInventory(); loadInventory(); };
      return;
    }
    const names = Object.keys(categories);
    for (const name of names) {
      const n = count(inventory.filter(r => name === 'All' || name === r.group));
      const button = document.createElement('button');
      button.dataset.group = name;
      button.innerHTML = `${name === 'All' ? 'All devices' : name}<small>${n}</small>`;
      button.onclick = () => {
        if (category === name) return;
        const direction = Math.sign(names.indexOf(name) - names.indexOf(category));
        category = name;
        limit = 12;
        renderRows();
        enterPage(H('driverTable'), direction);
      };
      H('driverFilters').append(button);
    }
    renderRows();
  }

  function renderRows() {
    const table = H('driverTable');
    for (const b of H('driverFilters').children) b.setAttribute('aria-pressed', b.dataset.group === category);
    const search = query.trim().toLowerCase();
    const rows = inventory.filter(r => (category === 'All' || category === r.group) &&
      (!search || [r.name, r.provider, r.version, r.displayVersion, r.inf, r.kind, r.group]
          .some(s => s?.toLowerCase().includes(search))));
    const n = count(rows);
    H('driverTotal').textContent = `${n} ${n === 1 ? 'device' : 'devices'} grouped by driver`;
    if (!rows.length) {
      table.innerHTML = '<div class="drv-empty">No matching drivers. <button class="btn ghost">Clear filters</button></div>';
      table.querySelector('button').onclick = () => {
        category = 'All';
        query = H('driverSearch').value = '';
        limit = 12;
        renderRows();
        H('driverSearch').focus();
      };
      return;
    }
    const list = document.createElement('div');
    list.className = 'drv-rows';
    list.innerHTML = '<div class="drv-columns"><span>Device</span><span>Provider</span><span>Version</span><span>Driver date</span></div>';
    table.replaceChildren(list);
    function appendRows(first) {
      const items = rows.slice(first, limit).map(r => `<details>
        <summary class="drv-columns">
          <span class="drv-name"><i data-type="${esc(r.group)}">${svg(categories[r.group])}</i>
            <span><b>${esc(r.name)}</b><small>${esc(r.group)}${r.count > 1 ? ' · ' + r.count + ' devices' : ''}
            ${r.problem ? '<strong> · Check device</strong>' : ''}</small></span></span>
          <span>${esc(r.provider)}</span><span>${esc(r.displayVersion || r.version)}</span>
          <span>${date(r.date)}</span>${svg('chevron')}
        </summary>
        <div class="drv-extra">
          ${r.displayVersion ? `<span>Full driver version <b>${esc(r.version)}</b></span>` : ''}
          <span class="drv-compact-date">Driver date <b>${date(r.date)}</b></span>
          <span>Driver file <b>${esc(r.inf)}</b></span>
          <span>Device class <b>${esc(r.kind)}</b></span>
          ${r.problem ? `<strong>Windows reported code ${esc(r.problem)}. Check Device Manager.</strong>` : ''}
        </div>
      </details>`).join('');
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
    appendRows(0);
  }
  return {open};
})();

