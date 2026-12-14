(() => {
  const tabs=[...document.querySelectorAll('[data-negotiation-tab]')];
  const activate=tab=>{
    tabs.forEach(item=>{
      const selected=item===tab;
      item.classList.toggle('is-active',selected);
      item.setAttribute('aria-selected',String(selected));
      item.tabIndex=selected ? 0 : -1;
      document.getElementById('negotiation-panel-'+item.dataset.negotiationTab).hidden=!selected;
    });
    const url=new URL(window.location.href);
    url.searchParams.set('tab',tab.dataset.negotiationTab);
    window.history.replaceState(null,'',url);
  };
  tabs.forEach((tab,index)=>{
    tab.addEventListener('click',()=>activate(tab));
    tab.addEventListener('keydown',event=>{
      if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) return;
      event.preventDefault();
      const next=event.key==='Home' ? tabs[0] : event.key==='End' ? tabs.at(-1) : tabs[(index+(event.key==='ArrowRight' ? 1 : tabs.length-1))%tabs.length];
      activate(next); next.focus();
    });
  });
})();
