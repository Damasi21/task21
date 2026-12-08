(() => {
  const board = document.querySelector('.kanban-page');
  if (!board) return;
  const errorLabel = document.getElementById('kanban-error');
  let dragged = null;
  let busy = false;
  async function move(card, column) {
    if (busy || !column) return;
    busy = true;
    errorLabel.hidden = true;
    card.classList.add('is-moving');
    const body = new FormData();
    body.set('column', column);
    try {
      const response = await fetch(card.dataset.moveUrl, {method: 'POST', body, credentials: 'same-origin',
        headers: {'X-CSRFToken': document.querySelector('#kanban-csrf input').value, 'Accept': 'application/json'}});
      if (response.redirected) throw new Error('Sua sessão expirou. Entre novamente para continuar.');
      if (!response.ok) throw new Error('Não foi possível mover a negociação. Confira a etapa e tente novamente.');
      window.location.reload();
    } catch (error) {
      errorLabel.textContent = error.message;
      errorLabel.hidden = false;
      card.classList.remove('is-moving');
      busy = false;
    }
  }
  board.addEventListener('dragstart', event => {
    if (event.target.closest('a, select, button, summary, input, textarea')) { event.preventDefault(); return; }
    dragged = event.target.closest('.kanban-card');
    if (!dragged || busy) { event.preventDefault(); return; }
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', dragged.dataset.moveUrl);
    dragged.classList.add('is-dragging');
  });
  board.addEventListener('dragover', event => {
    const lane = event.target.closest('.kanban-lane');
    if (lane && dragged && !busy) { event.preventDefault(); lane.classList.add('is-drop-target'); }
  });
  board.addEventListener('dragleave', event => {
    const lane = event.target.closest('.kanban-lane');
    if (lane && !lane.contains(event.relatedTarget)) lane.classList.remove('is-drop-target');
  });
  board.addEventListener('drop', event => {
    const lane = event.target.closest('.kanban-lane');
    if (lane && dragged) { event.preventDefault(); move(dragged, lane.dataset.columnId); }
    document.querySelectorAll('.is-drop-target').forEach(lane => lane.classList.remove('is-drop-target'));
  });
  board.addEventListener('dragend', () => {
    dragged?.classList.remove('is-dragging');
    dragged = null;
    document.querySelectorAll('.is-drop-target').forEach(lane => lane.classList.remove('is-drop-target'));
  });
})();
