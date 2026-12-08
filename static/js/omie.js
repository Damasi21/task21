(() => {
  const button = document.getElementById("omie-import-button");
  const panel = document.getElementById("omie-import-progress");
  if (!button || !panel) return;
  const label = document.getElementById("omie-import-label");
  const detail = document.getElementById("omie-import-detail");
  const bar = document.getElementById("omie-progress-bar");
  const percent = document.getElementById("omie-import-percent");
  const result = document.getElementById("omie-import-result");
  const csrf = document.querySelector('[name="csrfmiddlewaretoken"]').value;
  let busy = false;
  let currentJob = JSON.parse(document.getElementById("omie-import-job").textContent);
  function render(job) {
    const entity = job.entity || "customers";
    const names = {customers: "clientes", products: "produtos", services: "serviços"};
    result.href = {customers: "/clientes/", products: "/produtos/", services: "/servicos/"}[entity];
    result.textContent = `Ver ${names[entity]} importados`;
    panel.hidden = false;
    panel.classList.toggle("is-complete", job.state === "complete");
    panel.classList.toggle("is-error", job.state === "error");
    bar.value = job.percent;
    percent.textContent = `${job.percent}%`;
    label.textContent = job.state === "complete" ? "Importação concluída" : job.state === "error" ? "Importação interrompida" : `Transferindo ${names[entity]} da OMIE…`;
    detail.textContent = job.state === "error" ? `${job.error} ${job.created} novos e ${job.updated} atualizados até agora.` :
      `${job.created} novos · ${job.updated} atualizados · ${job.skipped} ignorados · ${job.scanned} analisados` +
      (job.total_pages ? ` · Página ${job.page} de ${job.total_pages}` : "");
    result.hidden = job.state !== "complete";
  }
  async function post(url) {
    const response = await fetch(url, {method: "POST", credentials: "same-origin", headers: {"X-CSRFToken": csrf, "Accept": "application/json"}});
    if (response.redirected) throw new Error("Sua sessão expirou. Entre novamente para continuar.");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Não foi possível importar. Tente novamente.");
    return data;
  }
  async function run(resume = false, entity = "customers") {
    if (busy) return;
    busy = true;
    button.disabled = true;
    document.querySelectorAll("[data-catalog-import]").forEach(b => b.disabled = true);
    panel.hidden = false;
    label.textContent = "Conectando à OMIE…";
    try {
      if (!resume) currentJob = await post(panel.dataset.startUrl + "?entity=" + entity);
      render(currentJob);
      while (currentJob.state === "pending") {
        currentJob = await post(panel.dataset.stepUrl.replace(/\/0\/$/, `/${currentJob.id}/`));
        render(currentJob);
        if (currentJob.state === "pending") await new Promise(resolve => setTimeout(resolve, 1000));
      }
    } catch (error) {
      panel.classList.add("is-error");
      label.textContent = "Importação interrompida";
      detail.textContent = `${error.message} Clique em importar para continuar.`;
      result.hidden = true;
    } finally {
      busy = false;
      button.disabled = false;
      document.querySelectorAll("[data-catalog-import]").forEach(b => b.disabled = false);
    }
  }
  button.addEventListener("click", () => run());
  document.querySelectorAll("[data-catalog-import]").forEach(b => b.addEventListener("click", () => run(false, b.dataset.catalogImport)));
  if (currentJob) {
    render(currentJob);
    if (currentJob.state === "pending" && !button.disabled) run(true);
  }
})();
