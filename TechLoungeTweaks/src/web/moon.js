'use strict';

// Selections only describe the next run. The Windows bridge is authoritative.
const Lunar = (() => {
const keys = ['game_mode','bing_search','cdm_ads','telemetry','ceip','feedback','activity_history','ad_id','typing_insights','speech_data','ink_collection'];
const recommendedGroups = [
  ['shield','Limit tracking','Updating your privacy settings',{
    telemetry:'Limit the information sent to Microsoft',
    ceip:'Stop sharing how you use Windows',
    feedback:'Stop requests for feedback',
    'activity_history':'Stop saving your activity history',
    'typing_insights':'Stop tracking how you type',
    'speech_data':'Stop sharing voice samples',
    'ink_collection':'Stop using handwriting, typing and contacts for your personal dictionary'
  }],
  ['eye-off','Show fewer ads','Updating ads and suggestions',{
    'cdm_ads':'Hide suggested apps and promotions',
    'ad_id':'Turn off personalised ads',
    'DisableEdgeAds':'Hide ads and news in Edge',
    'DisableLockscreenTips':'Hide tips on the lock screen',
    'DisableSettings365Ads':'Hide Copilot promotions in Settings'
  }],
  ['sparkles','Turn off AI features','Updating AI settings',{
    'DisableCopilot':'Turn off Windows Copilot',
    'DisableRecall':'Stop Windows Recall taking snapshots',
    'DisableClickToDo':'Turn off Click to Do',
    'DisablePaintAI':'Turn off AI in Paint',
    'DisableNotepadAI':'Turn off AI in Notepad',
    'DisableEdgeAI':'Turn off AI in Edge'
  }],
  ['panels-top-left','Simplify Start and the taskbar','Updating Start and the taskbar',{
    'bing_search':'Keep Start searches on this PC',
    'TaskbarAlignLeft':'Move taskbar icons to the left',
    'HideSearchTb':'Hide the search button',
    'StartAllAppsList':'Show all apps as a list',
    'DisableStartRecommended':'Hide recommendations in Start',
    'HideTaskview':'Hide the Task View button',
    'EnableEndTask':'Add End task to the right-click menu',
    'ShowSecondsClock':'Show seconds on the clock'
  }],
  ['folder','Change desktop and folder settings','Updating your desktop and folders',{
    'ShowKnownFileExt':'Show file types in file names',
    'ShowHiddenFolders':'Show hidden files, folders and drives',
    'HideHome':'Hide Home in File Explorer',
    'EnableDarkMode':'Use dark mode in Windows and apps',
    'HideDesktopSpotlightIcon':'Hide the desktop wallpaper shortcut'
  }],
  ['package-minus','Remove built-in apps for everyone','Updating your built-in app choices',{
    'app:Clipchamp.Clipchamp':'Remove Clipchamp','app:Microsoft.549981C3F5F10':'Remove Cortana','app:Microsoft.BingFinance':'Remove Bing Finance',
    'app:Microsoft.BingNews':'Remove Bing News','app:Microsoft.BingSports':'Remove Bing Sports','app:Microsoft.BingWeather':'Remove Bing Weather',
    'app:Microsoft.Getstarted':'Remove Get Started','app:Microsoft.MicrosoftOfficeHub':'Remove Office Hub','app:Microsoft.MixedReality.Portal':'Remove Mixed Reality Portal',
    'app:Microsoft.SkypeApp':'Remove Skype','app:Microsoft.Copilot':'Remove Microsoft Copilot'
  }],
  ['pin','Clear Start pins for everyone','Updating pinned apps in Start',{
    'ClearStartOnce':'Clear Start pins for everyone'
  }],
  ['gamepad-2','Enable Game Mode','Turning on Game Mode',{game_mode:'Enable Game Mode'}]
];
const groupsByKey = new Map(recommendedGroups.flatMap(([, ,stage,labels])=>Object.keys(labels).map(id=>[id,stage])));
const options = recommendedGroups.flatMap(group=>Object.keys(group[3])).filter(id=>!keys.includes(id));
const defaults = () => new Set([...keys,...options]);
const artwork = document.querySelector('.moon-banner .scenery');
const glyphs = {"eye-off":"<path d=\"M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.8 10.8 0 0 1-1.444 2.49\" />\n  <path d=\"M14.084 14.158a3 3 0 0 1-4.242-4.242\" />\n  <path d=\"M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143\" />\n  <path d=\"m2 2 20 20\" />","sparkles":"<path d=\"M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z\" />\n  <path d=\"M20 2v4\" />\n  <path d=\"M22 4h-4\" />\n  <circle cx=\"4\" cy=\"20\" r=\"2\" />","panels-top-left":"<rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\" />\n  <path d=\"M3 9h18\" />\n  <path d=\"M9 21V9\" />","package-minus":"<path d=\"M12 22V12\" />\n  <path d=\"M16 17h6\" />\n  <path d=\"M21 13V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.729l7 4a2 2 0 0 0 2 .001l1.675-.955\" />\n  <path d=\"M3.29 7 12 12l8.71-5\" />\n  <path d=\"m7.5 4.27 8.997 5.148\" />","pin":"<path d=\"M12 17v5\" />\n  <path d=\"M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z\" />","circle-check":"<circle cx=\"12\" cy=\"12\" r=\"10\" />\n  <path d=\"m16 9-5.5 5.5L8 12\" />"};
const icon = name => glyphs[name] ? `<svg viewBox="0 0 24 24" aria-hidden="true">${glyphs[name]}</svg>` : svg(name);
const dialog = document.getElementById('recommendDialog');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
let draft, origin, job, visible = false;
const resting = () => document.hidden || !visible || !document.hasFocus() ||
  document.getElementById('shell').inert || !!document.querySelector('dialog[open]');
function pause() { document.body.classList.toggle('resting',resting()); }
new IntersectionObserver(([item])=>{visible=item.isIntersecting;pause();}).observe(artwork);
document.addEventListener('visibilitychange',pause);
window.addEventListener('blur',pause);
window.addEventListener('focus',pause);
// Native dialogs (including Escape and outside clicks) and our modal overlay
// both cover Overview. Resume only when the last overlay has gone away.
const overlays = new MutationObserver(()=>{pause();syncReadings();});
for(const node of document.querySelectorAll('dialog,#shell')){
  overlays.observe(node,{attributes:true,attributeFilter:['open','inert']});
}
function onPage(name) {
  if (name==='Presets') {
    document.getElementById('presetsList').hidden=false;
    document.getElementById('presetReview').replaceChildren();
  }
  if (name!=='Home') { visible=false; pause(); }
}
let shown = 0, lastTarget;
function score(count) {
  const target = Math.round(100*count/keys.length);
  if (target===lastTarget) return;
  lastTarget=target;
  document.querySelector('#page-home .ringwrap').setAttribute('aria-valuenow',target);
  const from = shown, start=performance.now();
  const moon=artwork.querySelector('.lunar'), dusk=artwork.querySelector('.dusk'), aurora=artwork.querySelector('.aurora');
  cancelAnimationFrame(job);
  function draw(now) {
    const t=motion.matches || document.body.classList.contains('quiet') || resting() || from===target ? 1 : Math.max(0,Math.min(1,(now-start)/550));
    shown=from+(target-from)*t*t*(3-2*t);
    const travel=(shown-71)/100;
    moon.style.transform=`translate3d(${travel*19.5}%,${-travel*29}%,0)`;
    dusk.style.opacity=Math.min(1,Math.max(0,(71-shown)/63));
    aurora.style.opacity=Math.max(0,(shown-71)/29);
    H('ring').style.strokeDashoffset=300-shown*3;
    H('ring').style.opacity=shown ? 1 : 0;
    H('scoreNum').textContent=Math.round(shown);
    if (t<1) job=requestAnimationFrame(draw);
  }
  draw(start);
}
// The meter and the button must agree even while a switch is being verified.
function missingKeys() {
  return keys.filter(key=>INFLIGHT[key] || !STATE.tweaks.some(t=>t.key===key && t.applied===true));
}
function status() {
  const button=document.querySelector('#bulkRow .recommended');
  const count=keys.length-missingKeys().length;
  const optional=STATE.tweaks.filter(t=>t.applied===true&&!keys.includes(t.key)).length;
  score(count);
  H('scoreNote').textContent=STATE.tweaks.length
    ? `${count} of ${keys.length} on · ${optional} optional ${optional===1?'tweak':'tweaks'} on`
    : 'Checking your tweaks…';
  const applied=!BULK_BUSY && count===keys.length;
  if(button.dataset.applied===String(applied) && button.firstElementChild) return;
  button.dataset.applied=String(applied);
  button.innerHTML=icon(applied?'circle-check':'sparkles')+(applied?'Review settings':'Apply Recommended');
}
function confirm() {
  if (dialog.open || BULK_BUSY) return;
  origin=STATE.page;
  const missing=missingKeys();
  const applied=missing.length===0;
  const detail=missing.length===1 ? STATE.tweaks.find(t=>t.key===missing[0])?.name : '';
  const summary=applied ? `${STATE.tweaks.filter(t=>t.applied===true).length} of ${STATE.tweaks.length} switches are on in total. The rest are optional.` :
    detail ? 'One switch left · '+detail : '';
  const lines=['Enable Game Mode','Show fewer ads, limit tracking and turn off AI features',
    'Show hidden files and move taskbar icons left','Remove 11 built-in apps for all users','Clear Start pins for everyone'];
  dialog.innerHTML=`<div class="review-top"><img src="mark.svg" alt=""><h2 id="recommendTitle">${applied?'All recommended tweaks are on':'Apply Recommended?'}</h2></div>
    ${summary?`<p class="remaining">${textEscape(summary)}</p>`:''}
    ${applied?'<p class="remaining">The score excludes app removals, Start pins and other one-time changes.</p>':`<ul>${lines.map(label=>`<li>${svg('check')}${label}</li>`).join('')}</ul>`}
    <div class="review-footer"><button class="review-link">Review tweaks ${svg('arrow')}</button>
    <button class="btn ghost" autofocus>${applied?'Done':'Cancel'}</button>
    ${applied?'':'<button class="btn" id="confirmRecommended">Apply Recommended</button>'}</div>`;
  dialog.querySelector('.ghost').onclick=()=>dialog.close();
  dialog.querySelector('.review-link').onclick=()=>{dialog.close();review();};
  if(!applied) H('confirmRecommended').onclick=()=>{
    dialog.close();
    runBulk('recommended',defaults());
  };
  dialog.showModal();
  pause();
}
function control(id,label,group=false) {
  return `<button role="${group?'checkbox':'switch'}" class="pick" data-${group?'group':'option'}="${id}" aria-label="${label}"></button>`;
}
function review() {
  show('Presets');
  draft=defaults();
  H('presetsList').hidden=true;
  const root=H('presetReview');
  root.innerHTML=`<div class="review-top"><h2>Recommended</h2><p>Switch off anything you want to leave unchanged.</p></div>
    <div class="review-choices">${recommendedGroups.map(([symbol,title,,labels],i)=>{
      const ids=Object.keys(labels);
      if(ids.length===1) return `<div class="choice">${icon(symbol)}<span>${title}</span>${control(ids[0],title)}</div>`;
      return `<section><div class="choice"><button class="disclosure" aria-expanded="false" aria-controls="items-${i}">
        ${icon(symbol)}${title}${svg('chevron')}</button><small></small>${control(i,title,true)}</div>
        <div id="items-${i}" class="choice-list" hidden>${ids.map(id=>`<div class="choice"><span>${labels[id]}</span>${control(id,labels[id])}</div>`).join('')}</div></section>`;
    }).join('')}</div>
    <div class="review-footer"><button class="btn ghost" id="cancelReview">Cancel</button>
    <button class="btn" id="applyReview">Apply changes</button></div>`;
  enterPage(root);
  root.querySelectorAll('.disclosure').forEach(button=>button.onclick=()=>{
    const list=H(button.getAttribute('aria-controls'));
    list.hidden=!list.hidden;
    if(!list.hidden)enterPage(list);
    button.setAttribute('aria-expanded',String(!list.hidden));
  });
  root.querySelectorAll('.pick').forEach(button=>button.onclick=()=>{
    const ids=button.dataset.option ? [button.dataset.option] : Object.keys(recommendedGroups[button.dataset.group][3]);
    const on=!ids.every(id=>draft.has(id));
    for(const id of ids) { if(on)draft.add(id);else draft.delete(id); }
    sync();
  });
  function sync() {
    root.querySelectorAll('[data-option]').forEach(button=>button.setAttribute('aria-checked',String(draft.has(button.dataset.option))));
    root.querySelectorAll('[data-group]').forEach(button=>{
      const ids=Object.keys(recommendedGroups[button.dataset.group][3]);
      const n=ids.filter(id=>draft.has(id)).length;
      const partial=n>0 && n<ids.length;
      button.setAttribute('aria-checked',partial?'mixed':String(n>0));
      button.previousElementSibling.textContent=partial?`${n} of ${ids.length}`:'';
    });
    H('applyReview').disabled=!draft.size || BULK_BUSY;
  }
  H('cancelReview').onclick=()=>show(origin);
  H('applyReview').onclick=()=>{
    if(BULK_BUSY || !draft.size)return;
    show('Home');
    runBulk('recommended',draft);
  };
  sync();
  root.querySelector('.disclosure').focus({preventScroll:true});
}
let dismiss;
function message(text,timeout=0) {
  const panel=H('bulkStatus');
  clearTimeout(dismiss);
  if(panel.hidden || panel.textContent!==text) {
    panel.hidden=false;
    const next=document.createElement('span');
    next.textContent=text;
    panel.replaceChildren(next);
  }
  if(timeout) dismiss=setTimeout(()=>{if(!BULK_BUSY&&panel.textContent===text)panel.hidden=true;},timeout);
}
function progress(label,fraction) {
  message((label || 'Updating Windows')+' · '+Math.floor(Math.min(1,Math.max(0,Number(fraction)||0))*100)+'%');
}
return {keys,options,status,confirm,onPage,progress,message,stage:key=>groupsByKey.get(key)};
})();
