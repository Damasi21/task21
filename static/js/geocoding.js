(() => {
  const button = document.querySelector("[data-locate-address]");
  if (!button) return;
  const form = button.closest("form");
  const names = ["address_line", "street_number", "neighborhood", "city", "state", "postal_code"];
  const latitude = form.elements.latitude;
  const longitude = form.elements.longitude;
  const hint = document.querySelector("[data-location-hint]");
  const signature = () => names.map((name) => form.elements[name].value.trim()).join("|");
  let previous = signature();
  let timer;
  let controller;
  const locate = async () => {
    const current = signature();
    if (!form.elements.address_line.value.trim() || !form.elements.city.value.trim() || !form.elements.state.value.trim()) {
      hint.textContent = "Preencha endereço, cidade e estado para localizar no mapa.";
      return;
    }
    if (controller) controller.abort();
    controller = new AbortController();
    button.disabled = true;
    hint.textContent = "Localizando endereço…";
    const data = new FormData();
    names.forEach((name) => data.set(name, form.elements[name].value));
    data.set("csrfmiddlewaretoken", form.elements.csrfmiddlewaretoken.value);
    try {
      const response = await fetch(button.dataset.url, { method: "POST", body: data, signal: controller.signal });
      const result = await response.json();
      if (signature() !== current) return;
      if (!response.ok || !result.ok) throw new Error(result.error || "Não foi possível localizar o endereço.");
      latitude.value = result.latitude;
      longitude.value = result.longitude;
      previous = current;
      hint.textContent = result.approximate
        ? `Localização aproximada da rua: ${result.matched_address || "endereço localizado"}. O número do imóvel não foi confirmado. Confira o pino no mapa.`
        : "Coordenadas preenchidas. Salve o cadastro para atualizar o mapa.";
    } catch (error) {
      if (error.name !== "AbortError" && signature() === current) {
        hint.textContent = error instanceof SyntaxError || error instanceof TypeError
          ? "Não foi possível conectar ao serviço de localização. Tente novamente."
          : error.message;
      }
    } finally {
      if (signature() === current) button.disabled = false;
    }
  };
  button.addEventListener("click", locate);
  [latitude, longitude].forEach((field) => field.addEventListener("input", () => {
    clearTimeout(timer);
    if (controller) controller.abort();
    button.disabled = false;
    hint.textContent = "Coordenadas informadas manualmente. Salve para atualizar o mapa.";
  }));
  const addressChanged = () => {
    if (signature() === previous) return;
    if (controller) controller.abort();
    button.disabled = false;
    latitude.value = longitude.value = "";
    clearTimeout(timer);
    timer = setTimeout(locate, 1500);
  };
  names.forEach((name) => {
    form.elements[name].addEventListener("change", addressChanged);
    form.elements[name].addEventListener("input", addressChanged);
  });
  if ((!latitude.value || !longitude.value) && form.elements.address_line.value && form.elements.city.value && form.elements.state.value) {
    timer = setTimeout(locate, 300);
  }
})();
