(() => {
  const uppercaseFields = document.querySelectorAll('[data-product-uppercase]');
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
  document.getElementById('product-form').addEventListener('submit', () => uppercaseFields.forEach(uppercase));
  const tabs = [...document.querySelectorAll('[data-product-tab]')];
  const activate = (tab) => tabs.forEach((item) => {
    const active = item === tab;
    item.classList.toggle('is-active', active);
    item.setAttribute('aria-selected', String(active));
    item.tabIndex = active ? 0 : -1;
    document.getElementById(item.dataset.productTab).hidden = !active;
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
    const tab = tabs.find((item) => item.dataset.productTab === panel?.id);
    if (tab) activate(tab);
  };
  document.getElementById('product-form').addEventListener('invalid', (event) => reveal(event.target), true);
  const error = document.querySelector('.errorlist');
  if (error) reveal(error);
  let previewUrl;
  const imageInput = document.getElementById('id_image');
  document.getElementById('product-edit-photo').addEventListener('click', () => imageInput.click());
  document.getElementById('product-delete-photo').addEventListener('click', () => {
    imageInput.value = '';
    const clear = document.getElementById('image-clear_id');
    if (clear) clear.checked = true;
    if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = undefined; }
    const preview = document.getElementById('product-image-preview');
    preview.hidden = true;
    preview.removeAttribute('src');
    document.getElementById('product-image-placeholder').hidden = false;
  });
  document.getElementById('id_image').addEventListener('change', (event) => {
    const file = event.target.files[0];
    if (!file) return;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    const preview = document.getElementById('product-image-preview');
    preview.src = previewUrl; preview.hidden = false;
    document.getElementById('product-image-placeholder').hidden = true;
    const clear = document.getElementById('image-clear_id');
    if (clear) clear.checked = false;
  });
})();
