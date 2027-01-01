const compact = window.matchMedia('(max-width: 800px)');

function layoutFilters() {
  const sheet = document.querySelector('.tea-side dialog');
  if (!sheet?.showModal) return;
  const trigger = document.querySelector('#open-filters');
  trigger.hidden = !compact.matches;
  if (sheet.open) sheet.close();
  if (!compact.matches) sheet.show();
  trigger.onclick = () => sheet.showModal();
  sheet.querySelector('#close-filters').onclick = () => sheet.close();
}

compact.addEventListener('change', layoutFilters);
document.addEventListener('htmx:afterSwap', layoutFilters);
document.addEventListener('htmx:historyRestore', layoutFilters);
document.addEventListener('change', event => {
  if (event.target.matches('#tea-search [name="sort"]')) event.target.form.requestSubmit();
});
layoutFilters();
