(() => {
  const negotiation = document.querySelector("[data-task-opportunity]");
  const customer = document.getElementById("id_customer");
  const hint = document.querySelector("[data-task-customer-hint]");
  if (!negotiation || !customer || !hint) return;
  const project = document.querySelector('[data-task-project]');
  const initialProject = project?.value || '';
  const permanentlyLocked = customer.disabled;
  const update = () => {
    if (project) {
      if (negotiation.value) {
        project.value = negotiation.selectedOptions[0]?.dataset.projectId || '';
        project.disabled = true;
      } else if (project.disabled) {
        project.disabled = false;
        project.value = initialProject;
      }
    }
    const customerId = negotiation.selectedOptions[0]?.dataset.customerId;
    if (customerId) {
      const available = [...customer.options].some(option => option.value === customerId);
      if (available) {
        customer.value = customerId;
        customer.disabled = true;
        hint.textContent = "Cliente preenchido pela negociação selecionada. Para escolher outro cliente, remova ou troque a negociação.";
      } else {
        customer.disabled = permanentlyLocked;
        hint.textContent = "O cliente desta negociação não está disponível na lista. Confira o cadastro antes de salvar.";
      }
    } else {
      customer.disabled = permanentlyLocked;
      hint.textContent = "Sem negociação: selecione um projeto para uma tarefa geral, ou um cliente para relacionamento.";
    }
  };
  negotiation.addEventListener("change", update);
  update();
})();
