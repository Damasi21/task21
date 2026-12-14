(() => {
  const page = document.querySelector('[data-collapse-page]');
  page?.querySelector('[data-project-expand-all]')?.addEventListener('click', () => {
    page.querySelectorAll('details.project-collapse').forEach(section => { section.open = true; });
  });
  page?.querySelector('[data-project-collapse-all]')?.addEventListener('click', () => {
    page.querySelectorAll('details.project-collapse').forEach(section => { section.open = false; });
  });
  const reveal = target => {
    const content = target.querySelector(':scope > details.project-collapse');
    if (content) content.open = true;
    let parent = target;
    while (parent) {
      if (parent.matches?.('details.project-collapse')) parent.open = true;
      parent = parent.parentElement;
    }
  };
  const revealHash = () => {
    const target = document.getElementById(window.location.hash.slice(1));
    if (target) reveal(target);
  };
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (!link) return;
    const target = document.getElementById(link.getAttribute('href').slice(1));
    if (target) reveal(target);
  }, true);
  window.addEventListener('hashchange', revealHash);
  revealHash();
})();
