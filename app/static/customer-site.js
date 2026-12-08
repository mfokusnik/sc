// Progressive enhancement: all sections and every tariff remain readable without JS.
(() => {
  const normal = value => String(value || '')
    .toLocaleLowerCase('ru-RU')
    .replaceAll('ё', 'е')
    .trim();


  function enhanceWorkbench(bench) {
    const choices = Array.from(bench.querySelectorAll('[data-bench-choice]'));
    if (!choices.length) return;
    const panels = choices.map(choice => document.getElementById(choice.hash.slice(1)));
    const tablist = choices[0].parentElement;
    tablist.setAttribute('role', 'tablist');
    function select(index) {
      choices.forEach((choice, i) => {
        const active = i === index;
        choice.tabIndex = active ? 0 : -1;
        choice.setAttribute('aria-selected', String(active));
        panels[i].hidden = !active;
      });
    }
    choices.forEach((choice, i) => {
      const panel = panels[i];
      choice.setAttribute('role', 'tab');
      choice.setAttribute('aria-controls', panel.id);
      panel.setAttribute('role', 'tabpanel');
      panel.setAttribute('aria-labelledby', choice.id);
      choice.addEventListener('click', event => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        select(i);
      });
      choice.addEventListener('keydown', event => {
        const positions = {ArrowRight: (i + 1) % choices.length,
          ArrowLeft: (i + choices.length - 1) % choices.length, Home: 0, End: choices.length - 1};
        if (event.key === ' ') { event.preventDefault(); select(i); return; }
        if (!(event.key in positions)) return;
        event.preventDefault();
        const next = positions[event.key];
        select(next);
        choices[next].focus();
      });
    });
    const restore = () => {
      const index = choices.findIndex(choice => choice.hash === location.hash);
      if (index !== -1) select(index);
    };
    select(0);
    restore();
    window.addEventListener('hashchange', restore);
    for (const box of bench.querySelectorAll('.bench-object')) {
      const range = box.querySelector('input[type=range]');
      if (range) {
        range.parentElement.hidden = false;
        range.addEventListener('input', () => box.style.setProperty('--split', range.value + '%'));
        continue;
      }
      const inspect = event => {
        if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        const bounds = box.getBoundingClientRect();
        const position = (value, span) => Math.min(84, Math.max(16, value / span * 100)) + '%';
        box.style.setProperty('--lx', position(event.clientX - bounds.left, bounds.width));
        box.style.setProperty('--ly', position(event.clientY - bounds.top, bounds.height));
      };
      box.addEventListener('pointermove', event => { if (event.pointerType === 'mouse') inspect(event); });
      box.addEventListener('pointerup', inspect);
    }
  }
  document.querySelectorAll('[data-workbench]').forEach(enhanceWorkbench);

  // Price search and category filters.
  const toolbar = document.querySelector('[data-price-search]');
  const input = toolbar?.querySelector('input[type="search"]');
  const groups = Array.from(document.querySelectorAll('[data-price-group]'));
  if (toolbar && input && groups.length) {
    const count = toolbar.querySelector('[role="status"]');
    const reset = toolbar.querySelector('[data-price-reset]');
    const compactModel = value => normal(value).replace(/[^a-zа-я0-9]/g, '');
    const filters = Array.from(toolbar.querySelectorAll('[data-price-filter]'));
    let activeCategory = 'all';
    toolbar.hidden = false;

    const filter = (updateOpen = false) => {
      const words = normal(input.value).split(/\s+/).filter(Boolean);
      const compact = compactModel(input.value);
      const modelLike = /[a-zа-я]/i.test(compact) && /[0-9]/.test(compact) && compact.length >= 4;
      let matches = 0;
      for (const group of groups) {
        const category = group.dataset.category || '';
        const categoryMatches = activeCategory === 'all' || category === activeCategory;
        const label = normal(group.querySelector('.price-group-title')?.textContent);
        let visible = 0;
        for (const row of group.querySelectorAll('[data-price-row]')) {
          const haystack = normal(label + ' ' + row.textContent);
          const match = categoryMatches && (words.every(word => haystack.includes(word)) || (modelLike && compactModel(row.textContent).includes(compact)));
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
      if (reset) reset.hidden = activeCategory === 'all' && !input.value.trim();
      if (count) {
        count.textContent = matches
          ? 'Найдено: ' + matches + ' ' + (matches%100>=11&&matches%100<=14?'позиций':matches%10===1?'позиция':matches%10>=2&&matches%10<=4?'позиции':'позиций')
          : 'Ничего не найдено. Измените запрос или категорию.';
      }
    };

    input.addEventListener('input', () => filter(true));
    reset?.addEventListener('click', () => {
      activeCategory = 'all';
      input.value = '';
      filter(true);
      input.focus({preventScroll:true});
    });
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

  // Chapter navigation: all sections remain in the document, including without JS.
  const chapters = Array.from(document.querySelectorAll('[data-showcase-panel]'));
  const chapterLinks = Array.from(document.querySelectorAll('[data-showcase-tab]'));
  // Ordinary fragment links still expose the complete catalogue without scripting.
  function showChapter(id) {
    const active = document.getElementById(id);
    if (!chapters.includes(active)) return;
    for (const chapter of chapters) chapter.hidden = chapter !== active;
    setChapterLink(active.dataset.showcasePanel);
  }
  function setChapterLink(key) {
    for (const link of chapterLinks) {
      if (link.dataset.showcaseTab === key) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    }
  }
  if (chapters.length) {
    const syncChapter = () => {
      const id = location.hash.slice(1);
      if (chapters.some(chapter => chapter.id === id)) showChapter(id);
      else if (!id || id === 'devices') showChapter(chapters[0].id);
    };
    showChapter(chapters[0].id);
    syncChapter();
    for (const link of chapterLinks) {
      link.addEventListener('click', event => {
        if (!event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) showChapter(link.hash.slice(1));
      });
    }
    window.addEventListener('hashchange', syncChapter);
  }
  const sections = Array.from(document.querySelectorAll('main .site-section[id]'));
  const navLinks = Array.from(document.querySelectorAll('header .links a[href^="/#"]'));
  const progress = document.querySelector('[data-reading-progress]');
  const scenes = Array.from(document.querySelectorAll('[data-scene]'));
  const process = document.querySelector('[data-process-steps]');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  // The Russian navigation may wrap onto extra lines at narrow widths.
  const header = document.querySelector('header');
  const measureHeader = () => {
    if (header) document.documentElement.style.setProperty('--header-offset', Math.ceil(header.getBoundingClientRect().height + 16) + 'px');
  };
  measureHeader();
  if (header && 'ResizeObserver' in window) new ResizeObserver(measureHeader).observe(header);
  window.addEventListener('resize', measureHeader, {passive:true});
  let pending = false;
  const clamp = value => Math.max(0, Math.min(1, value));
  const current = nodes => {
    const line = Math.min(240, innerHeight * .28);
    let selected = null;
    for (const node of nodes) {
      const rect = node.getBoundingClientRect();
      if (rect.top <= line && rect.bottom > line) selected = node;
    }
    return selected;
  };
  const setActive = (links, predicate) => {
    for (const link of links) {
      if (predicate(link)) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    }
  };
  const update = () => {
    pending = false;
    const doc = document.documentElement;
    const range = Math.max(1, doc.scrollHeight - innerHeight);
    if (progress) progress.style.transform = 'scaleX(' + clamp(scrollY / range) + ')';
    const section = current(sections);
    setActive(navLinks, link => link.getAttribute('href') === '/#' + section?.id);
    if (process) {
      const rect = process.getBoundingClientRect();
      process.style.setProperty('--process-progress', String(clamp((innerHeight * .85 - rect.top) / Math.max(1, rect.height))));
    }
    // A tiny scroll-linked shift only for decorative artwork, only while visible.
    for (const scene of scenes) {
      const rect = scene.getBoundingClientRect();
      if (rect.bottom < 0 || rect.top > innerHeight) continue;
      const offset = reduced.matches ? 0 : (clamp((rect.top + rect.height / 2) / innerHeight) - .5) * 24;
      scene.style.setProperty('--scene-offset', offset.toFixed(1) + 'px');
    }
  };
  const requestUpdate = () => {
    if (!pending) { pending = true; requestAnimationFrame(update); }
  };
  window.addEventListener('scroll', requestUpdate, {passive:true});
  window.addEventListener('resize', requestUpdate, {passive:true});
  reduced.addEventListener?.('change', requestUpdate);
  requestUpdate();
  if (!reduced.matches && 'IntersectionObserver' in window) {
    const artObserver = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add('scene-in-view');
        artObserver.unobserve(entry.target);
      }
    }, {threshold:.22});
    scenes.forEach(scene => artObserver.observe(scene));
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
