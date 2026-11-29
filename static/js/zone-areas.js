document.querySelectorAll('[data-zone-editor]').forEach(editor => {
  const list = editor.querySelector('[data-zone-rows]');
  const total = editor.querySelector('[data-zone-total]');
  const template = editor.querySelector('template');
  function refresh() {
    const rows = [...list.querySelectorAll('[data-zone-row]')];
    rows.forEach((row, i) => {
      row.querySelector('[data-zone-number]').textContent = `Area ${i + 1}`;
      row.querySelectorAll('[name], [id], [for]').forEach(el => {
        ['name', 'id', 'for'].forEach(attr => {
          if (el.hasAttribute(attr)) el.setAttribute(attr, el.getAttribute(attr).replace(/areas-\d+-/g, `areas-${i}-`).replace(/areas\[\d+\]/g, `areas[${i}]`));
        });
      });
      const remove = row.querySelector('[data-zone-remove]');
      if (remove) remove.disabled = rows.length === 1;
    });
    if (total) total.value = rows.length;
  }
  editor.querySelector('[data-zone-add]').addEventListener('click', () => {
    if (list.children.length >= 100) return;
    const fragment = template.content.cloneNode(true);
    const index = list.querySelectorAll('[data-zone-row]').length;
    fragment.querySelectorAll('[name], [id], [for]').forEach(el => {
      ['name','id','for'].forEach(attr => { if(el.hasAttribute(attr)) el.setAttribute(attr, el.getAttribute(attr).replaceAll('__prefix__', index)); });
    });
    list.append(fragment); refresh();
    list.lastElementChild.querySelector('input:not([type=hidden])')?.focus();
  });
  list.addEventListener('click', e => {
    const button = e.target.closest('[data-zone-remove]');
    if (button && list.children.length > 1) { button.closest('[data-zone-row]').remove(); refresh(); }
  });
  refresh();
});
