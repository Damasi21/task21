(() => {
  const negotiation = document.querySelector("[data-task-opportunity]");
  const customer = document.getElementById("id_customer");
  const hint = document.querySelector("[data-task-customer-hint]");
  if (!negotiation || !customer || !hint) return;
  const permanentlyLocked = customer.disabled;
  const update = () => {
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
      hint.textContent = "Sem negociação: selecione o cliente para uma tarefa de relacionamento.";
    }
  };
  negotiation.addEventListener("change", update);
  update();
})();
