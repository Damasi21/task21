(() => {
  const rows = document.getElementById('project-participants');
  const count = document.getElementById('id_participants-TOTAL_FORMS');
  document.querySelector('[data-add-participant]')?.addEventListener('click', () => {
    if (Number(count.value) >= 100) return;
    rows.insertAdjacentHTML('beforeend', document.getElementById('empty-participant').innerHTML.replaceAll('__prefix__',count.value));
    count.value = String(Number(count.value)+1);
    window.lucide?.createIcons();
  });
  rows.querySelectorAll('[data-participant-row]').forEach(row => { if (row.querySelector('[name$="-DELETE"]')?.checked) row.hidden=true; });
  rows.addEventListener('click', event => {
    const button=event.target.closest('[data-remove-participant]');
    if (!button) return;
    const row=button.closest('[data-participant-row]');
    const deletion=row.querySelector('[name$="-DELETE"]');
    deletion.checked=true;
    row.hidden=true;
    row.querySelectorAll('input:not([type="hidden"]),select').forEach(field => { if(field!==deletion) field.disabled=true; });
  });

  const modal = document.getElementById('project-customer-modal');
  const search = document.getElementById('project-customer-search');
  const results = document.getElementById('project-customer-results');
  const status = document.getElementById('project-customer-status');
  const previous = document.getElementById('project-customer-previous');
  const next = document.getElementById('project-customer-next');
  const pageLabel = document.getElementById('project-customer-page');
  let activeRow, page=1, controller, timer;
  const node = (tag,text) => { const element=document.createElement(tag); element.textContent=text; return element; };
  async function load(requestedPage=1) {
    controller?.abort();
    controller=new AbortController();
    previous.disabled=next.disabled=true;
    status.textContent='Buscando clientes…';
    results.replaceChildren(); pageLabel.textContent='';
    const url=new URL(modal.dataset.searchUrl,window.location.origin);
    url.searchParams.set('q',search.elements.q.value.trim());
    url.searchParams.set('page',requestedPage);
    try {
      const response=await fetch(url,{signal:controller.signal,credentials:'same-origin',headers:{'Accept':'application/json'}});
      if (!response.ok || response.redirected) throw new Error('Não foi possível buscar clientes. Confira sua sessão e tente novamente.');
      const data=await response.json();
      page=data.page;
      for (const customer of data.customers) {
        const row=node('tr','');
        const name=node('td','');
        name.append(node('strong',customer.name),node('span',customer.trading_name || ''));
        const cell=node('td','');
        const button=node('button','Selecionar');
        button.type='button'; button.className='secondary-action';
        button.setAttribute('aria-label','Selecionar '+customer.name);
        button.addEventListener('click',()=>{
          if (!activeRow?.isConnected || activeRow.hidden) return;
          activeRow.querySelector('input[name$="-customer"], input[name="main_customer"]').value=customer.id;
          activeRow.querySelector('[data-project-customer-display]').value=customer.name;
          bootstrap.Modal.getOrCreateInstance(modal).hide();
        });
        cell.append(button); row.append(name,node('td',customer.tax_id || '—'),cell); results.append(row);
      }
      status.textContent=data.total ? data.total+' cliente(s) encontrado(s).' : 'Nenhum cliente encontrado.';
      previous.disabled=!data.has_previous; next.disabled=!data.has_next;
      pageLabel.textContent='Página '+data.page+' de '+data.pages;
    } catch(error) {
      if (error.name!=='AbortError') status.textContent=error.message;
    }
  }
  modal.addEventListener('show.bs.modal',event=>{activeRow=event.relatedTarget?.closest('[data-participant-row], [data-project-customer-target]'); load(1);});
  modal.addEventListener('shown.bs.modal',()=>search.elements.q.focus());
  modal.addEventListener('hidden.bs.modal',()=>{controller?.abort(); clearTimeout(timer); activeRow=null;});
  search.addEventListener('submit',event=>{event.preventDefault(); clearTimeout(timer); load(1);});
  search.elements.q.addEventListener('input',()=>{clearTimeout(timer); timer=setTimeout(()=>load(1),300);});
  previous.addEventListener('click',()=>load(page-1));
  next.addEventListener('click',()=>load(page+1));
})();
