(() => {
  const container = document.querySelector("#customer-map");
  if (!container) return;
  const notice = document.querySelector("[data-map-notice]");
  const points = JSON.parse(document.querySelector("#map-points").textContent);
  const pending = JSON.parse(document.querySelector("#map-pending").textContent);
  const filters = [...document.querySelectorAll("[data-map-filter]")];
  const matches = (point) => filters.every((filter) => !filter.value ||
    (filter.value === "__empty__" ? !point[filter.dataset.mapFilter] : point[filter.dataset.mapFilter] === filter.value));
  const element = (tag, text, className = "") => {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = className;
    return node;
  };
  const popup = (point) => {
    const card = element("div", "", "map-popup");
    card.append(element("h2", point.name));
    for (const [label, value] of [
      ["Status", point.status], ["Grupo", point.group], ["Contato principal", point.contact],
      ["WhatsApp", point.whatsapp],
      ["Vendedor", point.salesperson], ["Segmento", point.segment],
    ]) {
      if (label === "Grupo" && !String(value || "").trim()) continue;
      const row = element("div", "", "map-popup-row");
      row.append(element("strong", label), element("span", value || "Não informado"));
      card.append(row);
    }
    const openCustomer = element("a", "Abrir cadastro do cliente", "primary-action map-popup-customer-link");
    openCustomer.href = point.edit_url;
    card.append(openCustomer);
    return card;
  };
  let map, markers;
  if (window.L && window.L.markerClusterGroup) {
    map = L.map(container).setView([-14.235, -51.925], 4);
    L.tileLayer(container.dataset.tileUrl, {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map).on("tileerror", () => {
      notice.hidden = false;
      notice.textContent = "A imagem do mapa não carregou. Confira sua conexão e tente novamente.";
    });
    markers = L.markerClusterGroup({ chunkedLoading: true, spiderfyOnMaxZoom: true });
    map.addLayer(markers);
  } else {
    notice.hidden = false;
    notice.textContent = "Não foi possível carregar o mapa. Confira sua conexão e atualize a página.";
  }
  const render = () => {
    const visible = points.filter(matches);
    const missing = pending.filter(matches);
    document.querySelector("[data-map-count]").textContent = visible.length;
    document.querySelectorAll("[data-pending-count]").forEach((node) => { node.textContent = missing.length; });
    const list = document.querySelector("[data-pending-list]");
    list.replaceChildren();
    missing.forEach((point) => {
      const link = element("a", point.name, "map-pending-link");
      link.href = point.edit_url;
      list.append(link);
    });
    if (!missing.length) list.append(element("p", "Nenhum cliente pendente para estes filtros."));
    if (!map) return;
    markers.clearLayers();
    markers.addLayers(visible.map((point) => L.marker([point.latitude, point.longitude], { title: point.name })
      .bindPopup(popup(point), { maxWidth: 320 })));
    if (visible.length) map.fitBounds(markers.getBounds(), { padding: [40, 40], maxZoom: 16 });
    if (!visible.length) {
      notice.hidden = false;
      notice.textContent = "Nenhum cliente com localização para estes filtros.";
    } else {
      notice.hidden = true;
    }
  };
  filters.forEach((filter) => filter.addEventListener("change", render));
  document.querySelector("[data-map-reset]").addEventListener("click", () => {
    filters.forEach((filter) => { filter.value = ""; });
    render();
  });
  render();
})();
