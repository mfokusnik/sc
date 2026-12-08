// Progressive enhancement: all sections and every tariff remain readable without JS.
(() => {
  const normal = value => String(value || '')
    .toLocaleLowerCase('ru-RU')
    .replaceAll('ё', 'е')
    .trim();

  // Price search and category filters.
  const toolbar = document.querySelector('[data-price-search]');
  const input = toolbar?.querySelector('input[type="search"]');
  const groups = Array.from(document.querySelectorAll('[data-price-group]'));
  if (toolbar && input && groups.length) {
    const count = toolbar.querySelector('[role="status"]');
    const filters = Array.from(toolbar.querySelectorAll('[data-price-filter]'));
    let activeCategory = 'all';
    toolbar.hidden = false;

    const filter = (updateOpen = false) => {
      const words = normal(input.value).split(/\s+/).filter(Boolean);
      let matches = 0;
      for (const group of groups) {
        const category = group.dataset.category || '';
        const categoryMatches = activeCategory === 'all' || category === activeCategory;
        const label = normal(group.querySelector('.price-group-title')?.textContent);
        let visible = 0;
        for (const row of group.querySelectorAll('[data-price-row]')) {
          const haystack = normal(label + ' ' + row.textContent);
          const match = categoryMatches && words.every(word => haystack.includes(word));
          row.hidden = !match;
          if (match) visible += 1;
        }
        group.hidden = visible === 0;
        if (updateOpen) group.open = visible > 0 && (words.length > 0 || activeCategory !== 'all');
        matches += visible;
      }
      for (const button of filters) {
        const selected = button.dataset.priceFilter === activeCategory;
        button.classList.toggle('is-active', selected);
        button.setAttribute('aria-pressed', String(selected));
      }
      if (count) {
        count.textContent = matches
          ? 'Найдено позиций: ' + matches
          : 'Ничего не найдено. Измените запрос или категорию.';
      }
    };

    input.addEventListener('input', () => filter(true));
    toolbar.addEventListener('click', event => {
      const button = event.target.closest('[data-price-filter]');
      if (!button || !toolbar.contains(button)) return;
      activeCategory = button.dataset.priceFilter || 'all';
      filter(true);
    });
    for (const link of document.querySelectorAll('[data-price-jump]')) {
      link.addEventListener('click', () => {
        const key = link.dataset.priceJump;
        activeCategory = filters.some(b => b.dataset.priceFilter === key) ? key : 'all';
        input.value = '';
        filter(true);
      });
    }
    filter(true);
  }

  // Compact device showcase: keyboard-accessible tabs with a no-JS fallback.
  for (const showcase of document.querySelectorAll('[data-showcase]')) {
    const tabs = showcase.querySelector('[data-showcase-tabs]');
    const buttons = Array.from(showcase.querySelectorAll('[data-showcase-tab]'));
    const panels = Array.from(showcase.querySelectorAll('[data-showcase-panel]'));
    if (!tabs || buttons.length < 2 || panels.length !== buttons.length) continue;

    const activate = key => {
      for (const button of buttons) {
        const selected = button.dataset.showcaseTab === key;
        button.setAttribute('aria-pressed', String(selected));
      }
      for (const panel of panels) {
        panel.hidden = panel.dataset.showcasePanel !== key;
      }
    };
    showcase.classList.add('is-interactive');
    tabs.hidden = false;
    activate(buttons[0].dataset.showcaseTab);
    tabs.addEventListener('click', event => {
      const button = event.target.closest('[data-showcase-tab]');
      if (button && tabs.contains(button)) activate(button.dataset.showcaseTab);
    });
  }

  // Scroll reveals are progressive and never hide content if the API is absent.
  const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  if (!reduceMotion && 'IntersectionObserver' in window) {
    const targets = Array.from(document.querySelectorAll('[data-reveal]'));
    if (targets.length) {
      document.documentElement.classList.add('motion-ready');
      const observer = new IntersectionObserver(entries => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      }, {threshold: 0.12, rootMargin: '0px 0px -36px 0px'});
      targets.forEach(target => observer.observe(target));
    }
  }
})();
