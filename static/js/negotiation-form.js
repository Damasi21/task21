(() => {
  const modal = document.getElementById('negotiation-customer-modal');
  if (!modal) return;
  const search = document.getElementById('negotiation-customer-search');
  const results = document.getElementById('negotiation-customer-results');
  const status = document.getElementById('negotiation-customer-status');
  const previous = document.getElementById('negotiation-customer-previous');
  const next = document.getElementById('negotiation-customer-next');
  const pageLabel = document.getElementById('negotiation-customer-page');
  let page = 1, controller, timer;
  const node = (tag, text) => { const element = document.createElement(tag); element.textContent = text; return element; };
  async function load(requestedPage = 1) {
    controller?.abort();
    controller = new AbortController();
    previous.disabled = next.disabled = true;
    status.textContent = 'Buscando clientes…';
    results.replaceChildren();
    pageLabel.textContent = '';
    const url = new URL(modal.dataset.searchUrl, window.location.origin);
    url.searchParams.set('q', search.elements.q.value.trim());
    url.searchParams.set('page', requestedPage);
    try {
      const response = await fetch(url, {signal: controller.signal, credentials: 'same-origin', headers: {'Accept': 'application/json'}});
      if (!response.ok || response.redirected) throw new Error('Não foi possível buscar clientes. Confira sua sessão e tente novamente.');
      const data = await response.json();
      page = data.page;
      for (const customer of data.customers) {
        const row = node('tr', '');
        const name = node('td', '');
        name.append(node('strong', customer.name), node('span', customer.trading_name || ''));
        const action = node('td', '');
        const choose = node('button', 'Selecionar');
        choose.type = 'button';
        choose.className = 'secondary-action';
        choose.setAttribute('aria-label', `Selecionar ${customer.name}`);
        choose.addEventListener('click', () => {
          document.getElementById('id_customer').value = customer.id;
          document.getElementById('negotiation-customer-display').value = customer.name;
          const title = document.getElementById('id_title');
          if (!title.value.trim()) title.value = customer.name;
          bootstrap.Modal.getOrCreateInstance(modal).hide();
        });
        action.append(choose);
        row.append(name, node('td', customer.tax_id || '—'), action);
        results.append(row);
      }
      status.textContent = data.total ? `${data.total} cliente(s) encontrado(s).` : 'Nenhum cliente encontrado.';
      previous.disabled = !data.has_previous;
      next.disabled = !data.has_next;
      pageLabel.textContent = `Página ${data.page} de ${data.pages}`;
    } catch (error) {
      if (error.name !== 'AbortError') status.textContent = error.message;
    }
  }
  modal.addEventListener('show.bs.modal', () => load(1));
  modal.addEventListener('shown.bs.modal', () => search.elements.q.focus());
  modal.addEventListener('hidden.bs.modal', () => { controller?.abort(); clearTimeout(timer); });
  search.addEventListener('submit', event => { event.preventDefault(); clearTimeout(timer); load(1); });
  search.elements.q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => load(1), 300); });
  previous.addEventListener('click', () => load(page - 1));
  next.addEventListener('click', () => load(page + 1));
})();
