(() => {
  const search = document.getElementById('sleep-person-search');
  const count = document.getElementById('sleep-person-search-count');
  if (!search || !count) return;

  const options = [...document.querySelectorAll('select[name="family_persona_id"] option')]
    .filter(option => option.value);
  const children = [...document.querySelectorAll('.sleep-person-options label')];
  const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('it');

  search.addEventListener('input', () => {
    const query = normalize(search.value.trim());
    let visible = 0;
    for (const option of options) {
      const matches = !query || normalize(option.textContent).includes(query);
      option.hidden = !matches;
      if (matches) visible += 1;
    }
    for (const label of children) {
      const matches = !query || normalize(label.textContent).includes(query);
      label.hidden = !matches;
    }
    count.textContent = query
      ? `${visible} ${visible === 1 ? 'persona trovata' : 'persone trovate'}`
      : `${options.length} persone disponibili`;
  });
})();
