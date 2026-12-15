document.addEventListener('submit', async (event) => {
  const form = event.target.closest('[data-activity-form]');
  if (!form) return;
  event.preventDefault();
  if (form.dataset.saving) return;
  const row = form.closest('tr');
  const feedback = form.querySelector('[data-activity-feedback]');
  const data = new FormData(form);
  const controls = [...row.querySelectorAll('input, select, button')];
  form.dataset.saving = 'true';
  controls.forEach(control => { control.disabled = true; });
  feedback.textContent = 'Salvando…';
  feedback.classList.remove('activity-save-error');
  try {
    const response = await fetch(form.action, { method: 'POST', body: data, headers: { 'X-Requested-With': 'XMLHttpRequest' } });
    if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('Sua sessão pode ter expirado. Atualize a página para continuar.');
    const result = await response.json();
    if (!response.ok) throw new Error(result.errors ? Object.values(result.errors).flat().join(' ') : 'Não foi possível salvar.');
    row.nextElementSibling.querySelector('[data-activity-timeline]').innerHTML = result.timeline;
    const id = form.dataset.taskId;
    const responsible = document.querySelector(`[data-activity-responsible="${id}"]`);
    const due = document.querySelector(`[data-activity-due="${id}"]`);
    if (responsible) responsible.textContent = result.responsible;
    if (due) due.textContent = result.due;
    feedback.textContent = 'Salvo';
  } catch (error) {
    feedback.textContent = error.message || 'Falha ao salvar. Tente novamente.';
    feedback.classList.add('activity-save-error');
  } finally {
    controls.forEach(control => { control.disabled = false; });
    delete form.dataset.saving;
  }
});
