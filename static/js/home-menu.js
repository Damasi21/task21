(() => {
  const toggle = document.querySelector("[data-home-menu-toggle]");
  const sidebar = document.getElementById("main-sidebar");
  const close = document.querySelector("[data-home-menu-close]");
  const backdrop = document.querySelector("[data-home-menu-backdrop]");
  const main = document.querySelector(".main-area");
  if (!toggle || !sidebar || !close || !backdrop) return;
  const setOpen = open => {
    document.body.classList.toggle("home-menu-open", open);
    sidebar.inert = !open;
    backdrop.hidden = !open;
    main.inert = open;
    toggle.setAttribute("aria-expanded", String(open));
    if (open) {
      sidebar.setAttribute("role", "dialog");
      sidebar.setAttribute("aria-modal", "true");
      close.focus();
    } else {
      sidebar.removeAttribute("role");
      sidebar.removeAttribute("aria-modal");
      toggle.focus();
    }
  };
  toggle.addEventListener("click", () => setOpen(true));
  close.addEventListener("click", () => setOpen(false));
  backdrop.addEventListener("click", () => setOpen(false));
  document.addEventListener("keydown", event => {
    if (!document.body.classList.contains("home-menu-open")) return;
    if (event.key === "Escape") { event.preventDefault(); setOpen(false); }
    if (event.key === "Tab") {
      const focusable = [...sidebar.querySelectorAll('a[href], button:not([disabled])')];
      const first = focusable[0], last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });
})();
