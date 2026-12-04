(() => {
  const form = document.querySelector('[data-category-picker]');
  if (!form) return;
  const rows = [...form.querySelectorAll('[data-picker-row]')];
  const tabs = [...form.querySelectorAll('[data-picker-tab]')];
  const search = form.querySelector('[data-picker-search]');
  const submit = form.querySelector('button[type="submit"]');
  let group = tabs[0]?.dataset.pickerTab || '';
  const refresh = () => {
    const term = search.value.trim().toLocaleLowerCase();
    let visible = 0;
    for (const row of rows) {
      row.hidden = !(row.dataset.groups.split(' ').includes(group) && row.dataset.name.toLocaleLowerCase().includes(term));
      if (!row.hidden) visible++;
    }
    for (const tab of tabs) {
      const active = tab.dataset.pickerTab === group;
      tab.classList.toggle('is-selected', active);
      tab.setAttribute('aria-pressed', String(active));
    }
    const count = form.querySelectorAll('input[type="checkbox"]:checked:not(:disabled)').length;
    form.querySelector('[data-picker-count]').textContent = count + ' selected';
    form.querySelector('[data-picker-empty]').hidden = visible > 0;
    submit.disabled = count === 0;
  };
  form.querySelector('[data-picker-tabs]').hidden = false;
  form.querySelector('[data-picker-search-wrap]').hidden = false;
  for (const tab of tabs) tab.addEventListener('click', () => { group = tab.dataset.pickerTab; refresh(); });
  search.addEventListener('input', refresh);
  form.addEventListener('change', refresh);
  refresh();
})();
