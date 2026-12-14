(() => {
  document.querySelectorAll('[data-record-tabs]').forEach(root=>{
    const tabs=[...root.querySelectorAll('[data-record-tab]')];
    const panels=[...root.querySelectorAll('[data-record-panel]')];
    const activate=(tab,updateUrl=false)=>{
      tabs.forEach(item=>{
        const active=item===tab;
        item.classList.toggle('is-active',active);
        item.setAttribute('aria-selected',String(active));
        item.tabIndex=active ? 0 : -1;
      });
      panels.forEach(panel=>{panel.hidden=panel.id!==tab.dataset.recordTab;});
      if(updateUrl){ const url=new URL(window.location.href); url.hash=tab.dataset.recordTab; window.history.replaceState(null,'',url); }
    };
    const fromHash=()=>tabs.find(tab=>'#'+tab.dataset.recordTab===window.location.hash);
    tabs.forEach((tab,index)=>{
      tab.addEventListener('click',()=>activate(tab,true));
      tab.addEventListener('keydown',event=>{
        if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) return;
        event.preventDefault();
        const next=event.key==='Home' ? tabs[0] : event.key==='End' ? tabs.at(-1) : tabs[(index+(event.key==='ArrowRight' ? 1 : tabs.length-1))%tabs.length];
        activate(next,true);next.focus();
      });
    });
    document.addEventListener('click',event=>{
      const link=event.target.closest('a[href^="#"]');
      if(!link) return;
      const tab=tabs.find(item=>'#'+item.dataset.recordTab===link.getAttribute('href'));
      if(!tab) return;
      event.preventDefault(); activate(tab,true);
      document.getElementById(tab.dataset.recordTab).scrollIntoView({block:'start'});
    });
    window.addEventListener('hashchange',()=>{const tab=fromHash();if(tab) activate(tab);});
    const initial=fromHash() || tabs.find(tab=>tab.getAttribute('aria-selected')==='true') || tabs[0];
    if(initial) activate(initial);
  });
})();
