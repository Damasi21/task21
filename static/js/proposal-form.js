(() => {
  const form = document.getElementById('proposal-form');
  const catalog = JSON.parse(document.getElementById('proposal-catalog').textContent);
  const tabs = [...document.querySelectorAll('[data-proposal-tab]')];
  const activate = (tab) => tabs.forEach((item) => {
    const active = item === tab;
    item.classList.toggle('is-active', active);
    item.setAttribute('aria-selected', String(active));
    item.tabIndex = active ? 0 : -1;
    document.getElementById('panel-' + item.dataset.proposalTab).hidden = !active;
  });
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => activate(tab));
    tab.addEventListener('keydown', (event) => {
      if (!['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === 'Home' ? tabs[0] : event.key === 'End' ? tabs.at(-1) : tabs[(index + (event.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
      activate(next); next.focus();
    });
  });
  const reveal = (element) => {
    const panel = element.closest('[role="tabpanel"]');
    const tab = tabs.find((item) => 'panel-' + item.dataset.proposalTab === panel?.id);
    if (tab) activate(tab);
  };
  form.addEventListener('invalid', (event) => reveal(event.target), true);
  const money = new Intl.NumberFormat('pt-BR', {style:'currency', currency:'BRL'});
  const number = (input) => Number((input?.value || '0').replace(',', '.')) || 0;
  const round = (value) => Math.round((value + Number.EPSILON) * 100) / 100;
  function calculate() {
    const totals = {products:0, services:0};
    for (const kind of ['products','services']) {
      document.querySelectorAll('[data-item-list="' + kind + '"] [data-proposal-item]').forEach((row) => {
        if (row.querySelector('[name$="-DELETE"]').checked) return;
        const amount = round(number(row.querySelector('[name$="-quantity"]')) * number(row.querySelector('[name$="-unit_price"]')));
        row.querySelector('[data-line-total]').textContent = money.format(amount);
        totals[kind] += amount;
      });
      document.getElementById('total-' + kind).textContent = money.format(totals[kind]);
    }
    document.getElementById('total-general').textContent = money.format(round(totals.products + totals.services + number(document.getElementById('id_freight_amount')) - number(document.getElementById('id_discount'))));
  }
  document.querySelectorAll('[data-add-item]').forEach((button) => button.addEventListener('click', () => {
    const kind = button.dataset.addItem;
    const totalForms = document.getElementById('id_' + kind + '-TOTAL_FORMS');
    if (Number(totalForms.value) >= 200) return;
    const html = document.getElementById(kind + '-empty-row').innerHTML.replaceAll('__prefix__', totalForms.value);
    document.querySelector('[data-item-list="' + kind + '"]').insertAdjacentHTML('beforeend', html);
    totalForms.value = String(Number(totalForms.value) + 1);
    calculate();
  }));
  form.addEventListener('click', (event) => {
    const button = event.target.closest('[data-remove-item]');
    if (!button) return;
    const row = button.closest('[data-proposal-item]');
    const deletion = row.querySelector('[name$="-DELETE"]');
    deletion.checked = true;
    row.hidden = true;
    row.querySelectorAll('input:not([type="hidden"]), select, textarea').forEach((input) => { if (input !== deletion) input.disabled = true; });
    calculate();
  });
  form.addEventListener('change', (event) => {
    const select = event.target.closest('select[name$="-product"], select[name$="-service"]');
    if (select) {
      const row = select.closest('[data-proposal-item]');
      const kind = select.name.startsWith('products-') ? 'products' : 'services';
      const item = catalog[kind][select.value];
      if (item) {
        row.querySelector('[name$="-description"]').value = item.name;
        row.querySelector('[name$="-unit_price"]').value = item.price;
      }
    }
    calculate();
  });
  form.addEventListener('input', calculate);
  document.querySelectorAll('[data-proposal-item]').forEach((row) => { if (row.querySelector('[name$="-DELETE"]').checked) row.hidden = true; });
  const error = form.querySelector('.errorlist');
  if (error) reveal(error);
  calculate();

  const modal = document.getElementById('proposal-customer-modal');
  const searchForm = document.getElementById('proposal-customer-search');
  const status = document.getElementById('proposal-search-status');
  const previous = document.getElementById('proposal-search-previous');
  const next = document.getElementById('proposal-search-next');
  let page = 1, sequence = 0;
  async function search(targetPage) {
    const request = ++sequence;
    const url = new URL(modal.dataset.searchUrl, window.location.origin);
    url.searchParams.set('q', searchForm.elements.q.value);
    url.searchParams.set('page', targetPage);
    status.textContent = 'Buscando clientes…';
    previous.disabled = true; next.disabled = true;
    try {
      const response = await fetch(url, {headers:{'Accept':'application/json'}});
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (request !== sequence) return;
      page = data.page;
      const body = document.getElementById('proposal-customer-results');
      body.replaceChildren();
      for (const customer of data.customers) {
        const row = document.createElement('tr');
        for (const value of [customer.name, customer.tax_id || '—', customer.seller]) {
          const cell = document.createElement('td'); cell.textContent = value; row.append(cell);
        }
        const cell = document.createElement('td');
        const button = document.createElement('button'); button.type = 'button'; button.className = 'secondary-action'; button.textContent = 'Selecionar';
        button.addEventListener('click', () => {
          document.getElementById('id_customer').value = customer.id;
          document.getElementById('proposal-customer-name').value = customer.name;
          document.getElementById('proposal-seller').value = customer.seller;
          bootstrap.Modal.getOrCreateInstance(modal).hide();
        });
        cell.append(button); row.append(cell); body.append(row);
      }
      status.textContent = data.customers.length ? 'Página ' + page : 'Nenhum cliente encontrado.';
      previous.disabled = !data.has_previous; next.disabled = !data.has_next;
    } catch {
      if (request === sequence) status.textContent = 'Não foi possível buscar os clientes. Tente novamente.';
    }
  }
  modal.addEventListener('show.bs.modal', () => search(1));
  searchForm.addEventListener('submit', (event) => { event.preventDefault(); search(1); });
  previous.addEventListener('click', () => search(page - 1));
  next.addEventListener('click', () => search(page + 1));
})();
