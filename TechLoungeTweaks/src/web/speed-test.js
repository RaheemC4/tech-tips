'use strict';

const TIPS = {
  bloat:['Bufferbloat','How much latency rises when the connection is busy. A higher grade means less delay.',
    'Added latency (ms) · A+ under 5 · A under 30 · B under 60 · C under 200 · D under 400 · F 400 or more.'],
  speed:['Transfer speed','Download measures data coming in. Upload measures data leaving your PC.',
    'The smaller number shows ping during each transfer. Lower ping is better.'],
  lat:['Idle latency','The time it takes to reach the test server and get a response when the connection is quiet.',
    'Compare this with the ping while downloading or uploading.'],
  jit:['Jitter','How much your ping varies between measurements. Lower is better.',
    'Unsteady ping can cause stuttering in calls and games.'],
  conn:['Activity estimates','Each activity compares your measured speed and latency under load with its requirements.',
    'A check means suitable, a cross means below the target, and a question mark means the test couldn’t measure it.'],
};
const tipAttr = k => `data-t="${TIPS[k].join('|')}"`;
const netHelp = k => `<span class="info" ${tipAttr(k)}>?</span>`;
ICONS.pulse = '<path d="M2 12h5l3-9 4 18 3-9h5"/>';
ICONS.jitter = '<path d="M3 9v6m4-10v14m5-12v10m5-14v18m4-12v6"/>';

function pageNetworking() {
  const items = STATE.tweaks.filter(t => t.category === 'Networking');
  const activities = ['Web browsing','Audio calls','4K streaming','Video calls','Online gaming'];
  pageShell('Networking', {crumb:'Tools › Speed test'}, `
    <section id="speedTest" data-state="ready">
      <div class="speed-panel surface">
        <div class="alpine-band net-hero">
          <div class="net-dial" aria-hidden="true">
            <svg viewBox="0 0 140 140" fill="none">
              <defs><linearGradient id="netArc" x1="0" y1="0" x2="1" y2="0">
                <stop stop-color="#48dcf8"/><stop offset=".55" stop-color="#459aff"/><stop offset="1" stop-color="#9d86ff"/>
              </linearGradient></defs>
              <path class="net-ticks" d="M20 114 A66 66 0 1 1 120 114" pathLength="240" stroke-dasharray="1 3"/>
              <path class="net-rail" d="M30 105 A53 53 0 1 1 110 105" pathLength="100"/>
              <path id="netBar" d="M30 105 A53 53 0 1 1 110 105" pathLength="100" stroke="url(#netArc)"/>
            </svg>
            <div class="net-center">${svg('gauge')}<b id="netPercent"></b><b id="grade"></b><small id="gradeLabel"></small></div>
          </div>
          <div class="net-copy">
            <h2 id="netTitle">Test your connection</h2>
            <p id="netStatus" role="status">Uses your full connection for about 30 seconds.</p>
            <div class="net-actions">
              <button class="btn" id="netRun" disabled aria-describedby="netFirst">${svg('arrow')}<span>Start test</span></button>
              <button class="btn ghost" id="netServers" aria-haspopup="dialog"><span>Servers</span>${svg('chevron')}</button>
            </div>
            <div id="netLive" hidden><span></span><span></span><span></span></div>
          </div>
        </div>
        <div id="netFirst" hidden>
          <strong>Speedtest.net for personal, non-commercial use</strong>
          <p>Your first test downloads Ookla’s client. By starting, you accept its
            <button data-policy="eula">licence</button> and <button data-policy="terms">terms</button>
            and consent to sharing your IP address, device details and test data with Ookla.
            <button data-policy="privacy">Privacy policy</button></p>
        </div>
        <div id="netMetrics">
          ${[['download','Download','dl','arrow','speed'],['upload','Upload','ul','arrow','speed'],
            ['idle','Latency','lat0','pulse','lat'],['jitter','Jitter','jit','jitter','jit']].map(([phase,label,id,icon,tip],i)=>`
            <div data-phase="${phase}">
              <div class="metric-label">${svg(icon)}${label} ${netHelp(tip)}</div>
              <b id="${id}">—</b>
              ${i<2 ? `<span>Loaded ping <strong id="lat${i+1}">—</strong></span>` :
                i===2 ? '<span>Idle ping</span>' : '<span id="jitHint">Idle variation</span>'}
            </div>`).join('')}
        </div>
        <div id="netReport" hidden>
          <div class="grade-line"><b>Bufferbloat</b>${netHelp('bloat')}
            <div class="bar" id="gradeMeter" role="meter" aria-label="Bufferbloat grade" aria-valuemin="0" aria-valuemax="6">
              <i id="gradeBar"></i></div><span id="verdict"></span>
          </div>
          <details class="grade-legend"><summary>Added latency (ms) ${svg('chevron')}</summary>
            <span>A+ &lt;5</span><span>A 5 to &lt;30</span><span>B 30 to &lt;60</span><span>C 60 to &lt;200</span><span>D 200 to &lt;400</span><span>F ≥400</span>
          </details>
        </div>
      </div>
      <section class="net-activities surface" hidden>
        <h3>Activities ${netHelp('conn')}</h3>
        <div id="connRows">${activities.map((name,i)=>`<div><span class="badge" id="cr${i}" role="img"></span>${name}</div>`).join('')}</div>
      </section>
      <section class="net-tuning" ${items.length ? '' : 'hidden'}>
        <div class="utility-heading"><h3>Network tweaks</h3>
          <div class="row"><button class="btn ghost" onclick="netBulk(true)">Optimize network</button>
          <button class="btn ghost" onclick="netBulk(false)">Revert network</button></div>
        </div>
        <div id="netTweakGrid" class="surface">${items.map(t=>`
          <div class="card tweak" data-key="${textEscape(t.key)}">
            <div><h3>${textEscape(t.name)}</h3><p>${textEscape(t.desc)}</p>
              ${t.warning ? `<span class="warnpill">${textEscape(t.warning)}</span>` : ''}
              <span class="badge" hidden></span></div>
            ${switchButton(t,'data-sw')}
          </div>`).join('')}</div>
      </section>
    </section>`);
  for(const item of items) paintCard(item);
  for(const sw of H('netTweakGrid').querySelectorAll('[data-sw]')) sw.onclick = () => setToggle(sw.dataset.sw);
  H('netRun').onclick = () => runNetTest(!H('netFirst').hidden);
  H('netServers').onclick = chooseSpeedNetwork;
  wireSpeedPolicies(H('netFirst'));
  NET_JOB.choiceReady = refreshSpeedNetwork();
  restoreNetView();
}

function wireSpeedPolicies(panel) {
  for (const link of panel.querySelectorAll('[data-policy]'))
    link.onclick = () => api('open_url','https://www.speedtest.net/about/'+link.dataset.policy);
}

async function refreshSpeedNetwork() {
  const button = H('netServers');
  const [choice, saved] = await Promise.all([api('speed_network'), api('speed_server')]);
  if (button?.isConnected) {
    const selected = choice === 'ookla' || choice === 'first';
    const label = saved?.id ? saved.label || 'Speedtest.net · #'+saved.id : 'Speedtest.net · Auto';
    button.querySelector('span').textContent = selected ? label : 'Servers';
    button.title = selected ? label+' · Change server' : 'Built-in servers · Auto';
    H('netRun').disabled = false;
    H('netFirst').hidden = choice !== 'first' || NET_JOB.running;
    if (H('netFirst').hidden) H('netRun').removeAttribute('aria-describedby');
    else H('netRun').setAttribute('aria-describedby','netFirst');
  }
  return {choice, saved};
}

window.addEventListener('focus', () => {
  if (STATE.page === 'Networking' && H('netServers') && !NET_JOB.running) refreshSpeedNetwork();
});

async function chooseSpeedNetwork() {
  const {choice, saved} = await refreshSpeedNetwork();
  const active = choice === 'ookla' || choice === 'first';
  if (STATE.page !== 'Networking' || NET_JOB.running) return;
  const picker = `<section class="modal-card net-servers server-picker">
    <h2>Speedtest.net servers</h2>
    <p id="serverCurrent"></p>
    <div class="server-filter">
      <input type="search" id="serverSearch" placeholder="Provider, town or server ID" aria-label="Search by provider, town or server ID" maxlength="96">
      <button class="btn ghost" id="serverAuto">Auto</button>
    </div>
    <div id="serverResults"></div>
    <div class="server-pages">
      <span id="serverCount" role="status"></span>
      <button class="btn ghost" id="serverBack" aria-label="Previous servers">Back</button>
      <button class="btn ghost" id="serverNext" aria-label="Next servers">Next</button>
    </div>
    <div class="row"><button class="btn ghost" id="serverSwitch">Use built-in servers</button>
      <button class="btn ghost" id="serverCancel">Cancel</button></div>
  </section>`;
  showModal(active ? picker : `<section class="modal-card net-servers">
    <h2>Speed test servers</h2>
    <p>For the dashboard and tray. Each test picks a server for your current connection.</p>
    <h3>Built-in · Selected</h3>
    <p>Compare short transfers and pick download and upload servers separately.</p>
    <h3>Speedtest.net</h3>
    <p>Let Ookla choose a nearby server or select one yourself.</p>
    <p>The first test downloads the official CLI from Ookla for personal, non-commercial use.
       By agreeing, you accept Ookla’s licence and terms and consent to sharing your IP address, device and test data with Ookla.</p>
    <div class="row">${[['eula','Licence'],['terms','Terms'],['privacy','Privacy']].map(([path,title]) =>
      `<button class="btn ghost" data-policy="${path}">${title} ${svg('arrow')}</button>`).join('')}</div>
    <div class="row"><button class="btn ghost" id="serverCancel">Cancel</button>
      <button class="btn" id="serverSwitch">Agree &amp; use Speedtest.net</button></div>
    <p id="networkError" role="alert" hidden></p>
  </section>`);
  H('serverCancel').onclick = closeModal;
  if (active) wireSpeedPicker(saved, choice === 'first');
  else wireSpeedPolicies(document.querySelector('.net-servers'));
  H('serverSwitch').onclick = async event => {
    const button = event.currentTarget;
    button.disabled = true;
    const saved = await api('speed_network', !active);
    if (!button.isConnected) return;
    if (saved !== (active ? 'builtin' : 'ookla')) {
      button.disabled = false;
      const error = H('networkError') || H('serverCount');
      error.hidden = false;
      error.textContent = 'Couldn’t save your choice. Try again.';
      return;
    }
    closeModal();
    refreshSpeedNetwork();
  };
}

function wireSpeedPicker(saved, first) {
  const input=H('serverSearch'), results=H('serverResults'), status=H('serverCount');
  const back=H('serverBack'), next=H('serverNext');
  const card=input.closest('.server-picker');
  const name=saved?.id ? (saved.label || 'Server')+' #'+saved.id : 'Automatic';
  H('serverCurrent').textContent='Dashboard and tray · '+name;
  H('serverAuto').setAttribute('aria-pressed', String(!saved?.id));
  let servers=[], page=0, loading=false, saving=false;
  async function select(entry) {
    if (saving) return;
    saving=true;
    const value=await api('speed_server', entry);
    if (!card.isConnected || H('modal').inert) return;
    saving=false;
    if (!value || value.__error__ || value.id!==entry.id) {
      status.textContent='Couldn’t save this server. Try again.';
      return;
    }
    closeModal();
    refreshSpeedNetwork();
  }
  async function lookup() {
    first=false;
    loading=true;
    render();
    const data=await api('speed_servers');
    if (!card.isConnected || H('modal').inert) return;
    loading=false;
    servers=data?.servers || [];
    render();
  }
  function row(title, detail, action, current=false) {
    const button=document.createElement('button');
    button.className='btn ghost server-line';
    const label=document.createElement('span'), tag=document.createElement('small');
    label.textContent=title;
    tag.textContent=detail;
    button.append(label,tag);
    button.title=title+' '+detail;
    button.onclick=action;
    if(current)button.setAttribute('aria-current','true');
    results.append(button);
  }
  function render() {
    results.replaceChildren();
    const query=input.value.trim().toLowerCase().replace(/^#/, '');
    const terms=query.split(/\s+/);
    const matches=servers.filter(s=>{
      const name=(s.label+' '+s.id).toLowerCase();
      return terms.every(term=>name.includes(term));
    });
    if (/^[1-9]\d{0,9}$/.test(query) && Number(query)<=2147483647 &&
        !matches.some(s=>s.id===Number(query))) {
      matches.push({id:Number(query),label:''});
    }
    const size=window.innerHeight<600 ? 3 : 5;
    page=Math.max(0,Math.min(page, Math.ceil(matches.length/size)-1));
    const start=page*size;
    for(const s of matches.slice(start,start+size)){
      const current=saved?.id===s.id;
      row(s.label || 'Use server ID',(current?'Selected · ':'')+'#'+s.id,()=>select(s),current);
    }
    back.hidden=next.hidden=matches.length<=size;
    back.disabled=!page;
    next.disabled=start+size>=matches.length;
    if (loading) status.textContent='Finding nearby servers…';
    else if (first || !servers.length) {
      row(first?'Find nearby servers':'Retry lookup','Speedtest.net', lookup);
      status.textContent=first?'Downloads Ookla’s client to list servers.':'List unavailable. Enter a server ID.';
    } else if (!matches.length) status.textContent='No match. Try a town or numeric ID.';
    else status.textContent=matches.length===1 ? '1 server' :
      (start+1)+'–'+Math.min(start+size,matches.length)+' of '+matches.length;
  }
  input.oninput=()=>{ page=0;render(); };
  input.onkeydown=e=>{
    if(e.key==='Enter' && (results.childElementCount===1 || first || !servers.length))
      results.firstElementChild?.click();
  };
  back.onclick=()=>{page--;render();};
  next.onclick=()=>{page++;render();};
  H('serverAuto').onclick=()=>select({});
  if (first) render();
  else lookup();
  input.focus({preventScroll:true});
}

function netBulk(on) {
  return applyCategory('Networking',on);
}
const fmtSpeed = m => m >= 1000 ? (m/1000).toFixed(2)+' Gbps' : (m<10?m.toFixed(1):Math.round(m))+' Mbps';
const NET_JOB = {running:false, result:null, progress:null, partial:null};
const netStages = {
  'Measuring idle latency':[0,14,'idle'],
  'Comparing servers':[14,0,'idle'],
  'Testing download':[14,43,'download'],
  'Testing upload':[57,43,'upload']
};

function restoreNetView() {
  if (STATE.page!=='Networking' || !H('speedTest')) return;
  if (NET_JOB.result) { paintNetResult(NET_JOB.result); return; }
  if (!NET_JOB.running) return;
  H('speedTest').dataset.state = 'running';
  H('netFirst').hidden = true;
  H('netRun').hidden = true;
  H('netServers').hidden = true;
  H('netLive').hidden = false;
  H('netReport').hidden = false;
  H('speedTest').querySelector('.net-activities').hidden = true;
  H('netTitle').textContent = 'Testing your connection';
  H('netStatus').textContent = 'Preparing the test…';
  paintNet(NET_JOB.partial || {res:{}});
  if (NET_JOB.progress) paintNetProgress(NET_JOB.progress);
}
function paintNetProgress({label,percent,stage}) {
  if (STATE.page!=='Networking' || !H('speedTest')) return;
  const status=H('netStatus');
  const server=NET_JOB.partial?.res?.[stage+'_server'];
  const text=server?label+' · '+server:label+'…';
  if (status.textContent!==text) status.textContent=text;
  H('netBar').style.strokeDashoffset=100-percent;
  H('netPercent').textContent=Math.floor(percent)+'%';
  H('netMetrics').dataset.phase=stage;
  H('netLive').dataset.phase=stage;
}
window.py_netprogress = ({label,frac}) => {
  if (!NET_JOB.running || !Number.isFinite(frac)) return;
  const [start,span,stage]=netStages[label] || [0,100,''];
  const percent=start+span*Math.min(1,Math.max(0,frac));
  // A late bridge callback must not rewind the progress arc.
  if(percent < (NET_JOB.progress?.percent || 0)) return;
  NET_JOB.progress={label,percent,stage};
  paintNetProgress(NET_JOB.progress);
};
// Start each 200 ms interval at the number actually on screen. A newer
// measurement, a final result or a page change stops the previous animation.
function netValue(id,value,format,animate) {
  const el=H(id);
  cancelAnimationFrame(el.frame);
  const from=el.reading;
  function put(v) {
    el.reading=v;
    const text=Number.isFinite(v)?format(v):'—';
    if (text!==el.textContent) el.textContent=text;
  }
  if (!animate || !motionAllowed() || !Number.isFinite(from) ||
      !Number.isFinite(value) || format(from)===format(value)) { put(value);return; }
  const start=performance.now();
  function step(now) {
    if (!el.isConnected || STATE.page!=='Networking' || !NET_JOB.running || !motionAllowed()) { put(value);return; }
    const t=Math.min(1,Math.max(0,(now-start)/200));
    put(from+(value-from)*t*(2-t));
    if(t<1) el.frame=requestAnimationFrame(step);
  }
  el.frame=requestAnimationFrame(step);
}
function paintGrade(grade,increase) {
  const rank = { 'A+':6, A:5, B:4, C:3, D:2, F:1 }[grade] || 0;
  H('gradeBar').style.width = (rank / 6 * 100) + '%';
  if(rank) H('gradeMeter').setAttribute('aria-valuenow',String(rank));
  else H('gradeMeter').removeAttribute('aria-valuenow');
  H('gradeMeter').setAttribute('aria-valuetext',rank ? `Grade ${grade}${Number.isFinite(increase) ? ': ' + increase.toFixed(1) + ' ms added latency' : ''}` : 'Grade unavailable');
  H('grade').textContent = rank ? grade : '—';
  H('gradeLabel').textContent = rank ? 'Bufferbloat' : 'No grade';
  H('gradeBar').style.background = rank>=4?'var(--good)':rank>=2?'var(--warn)':'var(--bad)';
}
const netMs = v => Math.round(v)+' ms';
function paintNet({res:r,stage},animate=false) {
  if (!H('netMetrics') || STATE.page!=='Networking') return;
  if (r.live_fields) H('netMetrics').dataset.phase=stage;
  netValue('lat0',r.idle_ms ?? r.idle?.med,netMs,animate);
  for (const [id,field,lat,key] of [['dl','download_mbps','lat1','down'],['ul','upload_mbps','lat2','up']]) {
    const value=r[field]>0?r[field]:null;
    H(id).parentElement.title=r[key==='down'?'download_server':'upload_server'] || '';
    netValue(id,value,fmtSpeed,animate);
    netValue(lat,value ? r[key+'_ms'] ?? r[key]?.med : null,netMs,animate);
  }
  const idleJitter=r.idle_jitter ?? r.idle?.jitter;
  const both=Number.isFinite(idleJitter) && Number.isFinite(r.jitter_ms) && r.jitter_ms > idleJitter * 1.5;
  H('jit').textContent = both ? `${Math.round(idleJitter)} / ${netMs(r.jitter_ms)}` :
    Number.isFinite(idleJitter) ? netMs(idleJitter) : '—';
  H('jitHint').textContent = both ? 'Idle / under load' : 'Idle variation';
  paintGrade(r.grade,r.increase_ms);
  if (NET_JOB.running) {
    H('verdict').textContent = r.grade ? 'Live estimate · '+r.grade : 'Waiting for loaded latency';
  }
}
window.py_netpartial = window.py_netlive = d => {
  if (!NET_JOB.running) return;
  // A stage completion can arrive without the last live grade.
  const last=NET_JOB.partial?.res.grade;
  NET_JOB.partial=last && !d.res.grade ? {...d,res:{...d.res,grade:last}} : d;
  paintNet(NET_JOB.partial,!!d.res.live_fields);
};
async function runNetTest(firstStart=false) {
  if (NET_JOB.running) return;
  Object.assign(NET_JOB, {running:true, result:null, progress:null, partial:null});
  syncSpeedShortcut();
  H('netBar').style.strokeDashoffset=100;
  H('netPercent').textContent='0%';
  H('netMetrics').dataset.phase='';
  H('netLive').dataset.phase='';
  restoreNetView();
  let r;
  try { r = await api('nettest', firstStart); }
  catch (error) { r = {error:String(error)}; }
  NET_JOB.running = false;
  NET_JOB.result = r && !r.__error__ ? r : {error:'Test failed'};
  if (STATE.page === 'Networking') refreshSpeedNetwork();
  syncSpeedShortcut();
  restoreNetView();
}
function paintNetResult(r) {
  if (!H('netRun')) return;
  const failed=!r || !!r.error;
  H('speedTest').dataset.state=failed?'error':'done';
  H('netRun').hidden=false;
  H('netServers').hidden=false;
  H('netRun').querySelector('span').textContent=failed?'Retry test':'Test again';
  H('netLive').hidden=true;
  H('netMetrics').dataset.phase='';
  H('netBar').style.strokeDashoffset=failed?100:0;
  H('netTitle').textContent=failed?'Test incomplete':'Test complete';
  H('netReport').hidden=failed;
  H('speedTest').querySelector('.net-activities').hidden=failed || !r.activities?.length;
  paintNet({res:failed?{}:r});
  if (failed) {
    H('netStatus').textContent=r?.error || 'Check your connection and try again.';
    return;
  }
  H('netStatus').textContent = Number.isFinite(r.increase_ms)
    ? `Latency rose ${Math.round(r.increase_ms)} ms under load.`
    : 'Some readings were unavailable. Try another test.';
  if (r.network === 'ookla' && r.download_server)
    H('netStatus').textContent = r.download_server+' · '+H('netStatus').textContent;
  if (r.fallback) H('netStatus').textContent = 'Speedtest.net unavailable. Used built-in servers.';
  H('verdict').textContent = r.verdict || (r.grade ? 'Grade '+r.grade : 'No grade available');
  for (const [i,el] of [...H('connRows').querySelectorAll('.badge')].entries()) {
    const [name,ok]=r.activities?.[i] || [el.parentElement.textContent,null];
    el.innerHTML=svg(ok==null?'help':ok?'check':'close');
    el.setAttribute('aria-label', name + ': ' + (ok==null?'Not measured':ok?'Suitable':'Below target'));
    el.className='badge '+(ok==null?'':ok?'on':'below');
  }
}
