(()=>{for(const root of document.querySelectorAll('[data-subcategory-picker]')){
 const dialog=root.querySelector('dialog'),open=root.querySelector('[data-rcp-open]'),search=root.querySelector('[data-subcategory-search]'),summary=root.querySelector('[data-rcp-summary]'),count=root.querySelector('[data-rcp-count]'),empty=root.querySelector('[data-rcp-empty]');
 const options=[...root.querySelectorAll('[data-rcp-option]')];
 const update=()=>{const selected=options.filter(el=>el.querySelector('input').checked);count.textContent=selected.length||!root.hasAttribute('data-picker-empty-label')?selected.length+' selected':'';summary.replaceChildren();for(const option of selected){const input=option.querySelector('input'),chip=document.createElement('button');chip.type='button';chip.className='rcp-chip';chip.textContent=option.dataset.name+' ×';chip.setAttribute('aria-label','Remove '+option.dataset.name);chip.addEventListener('click',()=>{input.checked=false;update();open.focus();});summary.append(chip);}if(!selected.length)summary.textContent=root.dataset.pickerEmptyLabel??'No related categories selected.';};
 const filter=()=>{const q=search.value.trim().toLocaleLowerCase();let visible=0;for(const option of options){option.hidden=!option.dataset.name.toLocaleLowerCase().includes(q);if(!option.hidden)visible++;}empty.hidden=visible>0;};
 if(dialog.open)dialog.removeAttribute('open');open.hidden=false;
 open.addEventListener('click',()=>{search.value='';filter();dialog.showModal();search.focus();});
 for(const button of root.querySelectorAll('[data-rcp-close]'))button.addEventListener('click',()=>dialog.close());
 dialog.addEventListener('close',()=>{update();open.focus();});
 search.addEventListener('input',filter);search.addEventListener('keydown',event=>{if(event.key==='Enter')event.preventDefault();});
 for(const option of options)option.querySelector('input').addEventListener('change',update);
 update();filter();
}})();
