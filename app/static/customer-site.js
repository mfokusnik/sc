// Progressive enhancement: the complete price list is readable without JS.
(() => {
  const root = document.querySelector('[data-price-search]');
  const input = root?.querySelector('input');
  if (!input) return;
  const groups = Array.from(document.querySelectorAll('[data-price-group]'));
  const count = root.querySelector('[role="status"]');
  const normal = s => s.toLocaleLowerCase('ru-RU').replaceAll('ё', 'е').trim();
  root.hidden = false;
  const filter = () => {
    const words = normal(input.value).split(/\s+/).filter(Boolean);
    let matches = 0;
    for (const group of groups) {
      const category = normal(group.querySelector('h3').textContent);
      let found = 0;
      for (const row of group.querySelectorAll('[data-price-row]')) {
        const text = category + ' ' + normal(row.textContent);
        row.hidden = !words.every(word => text.includes(word));
        if (!row.hidden) found++;
      }
      group.hidden = found === 0;
      matches += found;
    }
    count.textContent = matches ? 'Найдено позиций: ' + matches : 'Ничего не найдено. Попробуйте другой запрос.';
  };
  input.addEventListener('input', filter);
  filter();
})();
