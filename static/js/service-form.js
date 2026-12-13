(() => {
  const uppercaseFields = document.querySelectorAll('[data-service-uppercase]');
  const uppercase = (field) => {
    const start = field.selectionStart;
    const end = field.selectionEnd;
    field.value = field.value.toLocaleUpperCase('pt-BR');
    if (start !== null && document.activeElement === field) field.setSelectionRange(start, end);
  };
  uppercaseFields.forEach((field) => {
    uppercase(field);
    field.addEventListener('input', () => uppercase(field));
  });
  document.getElementById('service-form').addEventListener('submit', () => uppercaseFields.forEach(uppercase));
  const tabs = [...document.querySelectorAll('[data-service-tab]')];
  const activate = (tab) => tabs.forEach((item) => {
    const active = item === tab;
    item.classList.toggle('is-active', active);
    item.setAttribute('aria-selected', String(active));
    item.tabIndex = active ? 0 : -1;
    document.getElementById(item.dataset.serviceTab).hidden = !active;
  });
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => activate(tab));
    tab.addEventListener('keydown', (event) => {
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === 'Home' ? tabs[0] : event.key === 'End' ? tabs.at(-1) : tabs[(index + (event.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
      activate(next); next.focus();
    });
  });
  const reveal = (field) => {
    const panel = field.closest('[role="tabpanel"]');
    const tab = tabs.find((item) => item.dataset.serviceTab === panel?.id);
    if (tab) activate(tab);
  };
  document.getElementById('service-form').addEventListener('invalid', (event) => reveal(event.target), true);
  const error = document.querySelector('.errorlist');
  if (error) reveal(error);
})();
