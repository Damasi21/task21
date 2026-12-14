(() => {
  const rows = document.getElementById('project-participants');
  const count = document.getElementById('id_participants-TOTAL_FORMS');
  document.querySelector('[data-add-participant]').addEventListener('click', () => {
    if (Number(count.value) >= 100) return;
    rows.insertAdjacentHTML('beforeend', document.getElementById('empty-participant').innerHTML.replaceAll('__prefix__',count.value));
    count.value = String(Number(count.value)+1);
  });
  rows.querySelectorAll('[data-participant-row]').forEach(row => { if (row.querySelector('[name$="-DELETE"]').checked) row.hidden=true; });
  rows.addEventListener('click', event => {
    const button=event.target.closest('[data-remove-participant]');
    if (!button) return;
    const row=button.closest('[data-participant-row]');
    const deletion=row.querySelector('[name$="-DELETE"]');
    deletion.checked=true;
    row.hidden=true;
    row.querySelectorAll('input:not([type="hidden"]),select').forEach(field => { if(field!==deletion) field.disabled=true; });
  });
})();
