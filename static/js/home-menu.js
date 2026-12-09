(() => {
  const toggle = document.querySelector("[data-home-menu-toggle]");
  const sidebar = document.getElementById("main-sidebar");
  const close = document.querySelector("[data-home-menu-close]");
  if (!toggle || !sidebar || !close) return;
  const setOpen = open => {
    document.body.classList.toggle("home-menu-open", open);
    sidebar.inert = !open;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? "Recolher menu lateral" : "Abrir menu lateral");
  };
  toggle.addEventListener("click", () => setOpen(!document.body.classList.contains("home-menu-open")));
  close.addEventListener("click", () => { setOpen(false); toggle.focus(); });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && document.body.classList.contains("home-menu-open")) {
      event.preventDefault(); setOpen(false); toggle.focus();
    }
  });
})();
