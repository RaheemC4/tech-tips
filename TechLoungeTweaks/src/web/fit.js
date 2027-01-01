'use strict';

// Size real rows after layout so longer labels, font loading and Windows scaling
// change the page breaks. Keep the controls mounted so selections and keyboard
// focus survive a page turn, a rescan or a window resize.
const Fit = (() => {
  const rows = [
    '.tweak','.pin-row','.specrow','.setting-row','.choice','.clean-row','.care-line',
    '.change-option','.appcard','.extra-tool','.update-row','.nvrow','.modecard',
    '.shortcut','.bulkbtn','.maintenance-bar','.panel-title','.tweak-actions',
    '.review-footer','.review-top','.drv-toolbar','.drv-heading','.drv-hero',
    '#drvSelection','#cleanSummary','#memoryPanel','.cleanup-options','.clean-heading','.net-hero',
    '#netMetrics','.utility-heading','.row','article','summary','li','tr','label',
    'h2','h3','h4','p','button','input','select','[role=row]'
  ].join(',');
  const owners = new WeakMap();

  function attach(view, host, before=null) {
    const bar=document.createElement('nav');
    bar.className='view-pager';
    bar.setAttribute('aria-label','Pages');
    bar.hidden=true;
    bar.innerHTML='<button type="button" aria-label="Previous page" title="Previous page (Page Up)"></button>'+
      '<span role="status"></span><button type="button" aria-label="Next page" title="Next page (Page Down)"></button>';
    host.insertBefore(bar,before);
    const [back,label,next]=bar.children;
    let stops=[0], index=0, extra=0, frame=0;
    const pageAt=y=>Math.max(0,stops.findLastIndex(top=>top<=y+1));
    function setLength(key,value){
      const size=value+'px';
      if(view.style.getPropertyValue(key)!==size)view.style.setProperty(key,size);
    }

    function turn(to) {
      index=Math.max(0,Math.min(to,stops.length-1));
      const text=`${index+1} / ${stops.length}`;
      if(label.textContent!==text)label.textContent=text;
      back.disabled=index===0;
      next.disabled=index===stops.length-1;
      const end=stops[index+1];
      setLength('--page-trim',end?Math.max(0,view.clientHeight-end+stops[index]):0);
      if(view.scrollTop!==stops[index])view.scrollTop=stops[index];
    }
    function navigate(dir){
      if(bar.hidden)return false;
      const active=document.activeElement;
      turn(index+dir);
      if(view.id==='matches'){
        // Enter and the arrow keys must act on a result on the new page.
        const first=[...view.querySelectorAll('button')].find(b=>topOf(b)>=stops[index]);
        first?.focus({preventScroll:true});
      }else if(view.contains(active) || (bar.contains(active) && active.disabled)){
        (dir>0 ? back : next).focus({preventScroll:true});
      }
      return true;
    }
    back.onclick=()=>navigate(-1);
    next.onclick=()=>navigate(1);
    // Use logical coordinates instead of animated screen coordinates.
    function topOf(el) {
      let top=0;
      for(;el && el!==view;el=el.offsetParent){
        top+=el.offsetTop;
        if(el.offsetParent!==view)top+=el.offsetParent?.clientTop||0;
      }
      return top;
    }
    function showTarget(el) {
      if(el===view || !view.contains(el) || !el.offsetHeight)return;
      turn(pageAt(topOf(el)+Math.min(10,el.offsetHeight/2)));
    }
    function layout() {
      frame=0;
      if(!view.clientHeight)return;
      const height=view.clientHeight;
      // The shell's bottom padding is decorative. It must never create a page.
      const page=view.id==='scroll'?view.querySelector('.page.show'):
        view.id==='matches'?view.lastElementChild:null;
      const raw=view.scrollHeight-extra;
      const full=page?topOf(page)+page.offsetHeight:raw;
      const previous=view.scrollTop;
      stops=[0];
      if(full>height+1) {
        const blocks=[];
        for(const el of view.querySelectorAll(rows)){
          const h=el.offsetHeight;
          if(!h || h>height-4 || !el.getClientRects().length)continue;
          const top=topOf(el);
          blocks.push({top,bottom:top+h});
        }
        blocks.sort((a,b)=>a.top-b.top);
        let cursor=0, start=0;
        while(start+height<full-1){
          const limit=start+height-2;
          let end=limit;
          while(cursor<blocks.length && blocks[cursor].top<limit){
            const row=blocks[cursor++];
            if(row.bottom>limit && row.top>start+3){
              // Adjacent table rows share an edge. Subtracting a gutter here
              // would cut the bottom of the last row on the previous page.
              end=row.top;
              break;
            }
          }
          if(end<=start)break;
          stops.push(end);
          start=end;
        }
      }
      const paged=stops.length>1;
      if(bar.hidden===paged)bar.hidden=!paged;
      extra=paged?Math.max(0,stops.at(-1)+height-raw):0;
      setLength('--page-space',extra);
      view.classList.toggle('paged',paged);
      const active=document.activeElement;
      if(active!==view && view.contains(active) && active.offsetHeight)showTarget(active);
      else turn(pageAt(previous));
    }
    function schedule() {
      if(!frame)frame=requestAnimationFrame(layout);
    }
    const sizes=new ResizeObserver(schedule);
    sizes.observe(view);
    if(view.id==='scroll'){
      for(const part of view.children)sizes.observe(part);
    }
    const content=new MutationObserver(changes=>{
      if(changes.some(c=>c.target.nodeType===1 && (c.target===view ||
        c.target.children.length || c.type==='attributes')))schedule();
    });
    content.observe(view,{childList:true,subtree:true,attributes:true,attributeFilter:['open','hidden']});
    // Keyboard focus can reveal another page. A mouse click must finish at
    // the same coordinates where it began, even if WebView revealed a target.
    function align(){
      if(frame || view.matches(':active'))return;
      const target=document.activeElement;
      if(target!==view && view.contains(target))showTarget(target);
      else turn(pageAt(view.scrollTop));
    }
    view.addEventListener('focusin',align);
    view.addEventListener('scroll',()=>{
      if(Math.abs(view.scrollTop-stops[index])>1)align();
    });
    view.addEventListener('click',()=>{
      if(Math.abs(view.scrollTop-stops[index])>1)requestAnimationFrame(align);
    },true);
    owners.set(view,navigate);
    schedule();
    return ()=>{
      sizes.disconnect();
      content.disconnect();
      cancelAnimationFrame(frame);
      owners.delete(view);
      bar.remove();
    };
  }

  let releaseModal;
  function modal(card){
    releaseModal?.();
    releaseModal=null;
    if(card?.classList.contains("ncCentre"))return;
    if(!card)return;
    const body=card.querySelector('#careBody');
    if(body)releaseModal=attach(body,card.querySelector('.care-head'),H('careClose'));
    else releaseModal=attach(card,card.parentElement);
  }
  document.addEventListener('keydown',e=>{
    if(e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || !['PageDown','PageUp'].includes(e.key))return;
    if(e.target.matches?.('select,textarea,input[type=range]'))return;
    const view=document.querySelector('#searchDialog[open] #matches, #modal.show:not([inert]) #careBody') ||
      document.querySelector('#modal.show:not([inert]) .modal-card, #updatesPanel:not([hidden]) .update-body') ||
      (!document.querySelector('dialog[open]') && H('scroll'));
    if(owners.get(view)?.(e.key==='PageDown'?1:-1))e.preventDefault();
  });
  attach(H('scroll'),H('pagehead'),H('find'));
  attach(H('matches'),document.querySelector('.search-guide'));
  return {modal,updates:panel=>attach(panel.querySelector('.update-body'),panel.querySelector('header'),H('closeUpdates'))};
})();
