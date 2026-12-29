(() => {
  const root = document.documentElement;
  const storageKeyPrefix = 'readable-html:';
  const mainEl = document.getElementById('main');

  /* 0. Translation: ?lang= swaps the text before anything below reads the page */
  const translation = document.getElementById('translation');
  const translated = !!translation && new URLSearchParams(location.search).get('lang') === translation.lang;
  const ui = translated ? JSON.parse(translation.dataset.ui) : {};
  const t = (text, values = {}) => (ui[text] ?? text).replace(/{(\w)}/g, (_, key) => values[key]);
  if (translated) {
    root.lang = translation.lang;
    document.title = translation.dataset.title;
    mainEl.replaceChildren(...translation.content.querySelector('main').childNodes);
    const slides = translation.content.getElementById('deck');
    if (slides) document.getElementById('deck').replaceWith(slides);
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, node =>
      node.nodeType === 1 && node.matches('main, .slide, script, style, template')
        ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.nodeType === 3) {
        const text = node.data.trim();
        if (ui[text]) node.data = node.data.replace(text, ui[text]);
      } else {
        for (const name of ['aria-label', 'title', 'placeholder']) {
          if (ui[node.getAttribute(name)]) node.setAttribute(name, ui[node.getAttribute(name)]);
        }
      }
    }
  }
  root.style.visibility = '';
  const docId = root.dataset.docId ? 'id:' + root.dataset.docId : 'path:' + location.pathname;
  // Read older positional records only for the exact original document.
  let version = 0;
  for (const ch of mainEl.textContent) version = (Math.imul(31, version) + ch.codePointAt(0)) | 0;
  const legacyId = location.pathname + ':' + version;

  const safeGet = (k) => {
    try { return localStorage.getItem(storageKeyPrefix + k); } catch { return null; }
  };
  const safeSet = (k, v) => {
    try { localStorage.setItem(storageKeyPrefix + k, v); } catch { /* ignore */ }
  };

  /* Currency: each amount keeps its original value, so switching back and forth never adds rounding.
     A calculator sets the value of its .money elements and sends a "money" event. */
  const currencyBox = document.getElementById('currency-prefs');
  if (currencyBox) {
    const rates = JSON.parse(currencyBox.dataset.rates);
    const choices = Array.from(currencyBox.querySelectorAll('[data-set-currency]'));
    const inputs = Array.from(document.querySelectorAll('input[data-money]'));
    const rate = (from) => rates[root.dataset.currency][1] / rates[from][1];
    // Same rounding as show() in money.py.
    const show = (raw, from) => {
      const size = Math.abs(raw) * rate(from);
      const digits = (raw.split('.')[1] || '').length;
      if (from === root.dataset.currency) {
        return size.toLocaleString('en-US', {minimumFractionDigits: digits, maximumFractionDigits: digits});
      }
      return size >= 10 || !size ? Math.floor(size + .5).toLocaleString('en-US') : String(Number(size.toPrecision(2)));
    };
    const drawMoney = () => document.querySelectorAll('.money').forEach((el) => {
      const raw = el.getAttribute('value');
      const from = el.dataset.in;
      const symbol = (code) => el.hasAttribute('data-bare') ? '' : rates[code][0];
      el.textContent = (raw < 0 ? '−' : '') + symbol(root.dataset.currency) + show(raw, from);
      if (from === root.dataset.currency) el.removeAttribute('title');
      else el.title = rates[from][0] + Math.abs(raw).toLocaleString('en-US');
    });
    const setCurrency = (code) => {
      root.dataset.currency = code;
      choices.forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.setCurrency === code)));
      document.querySelectorAll('.money-symbol').forEach((el) => { el.textContent = rates[code][0]; });
      inputs.forEach((input) => { if (input.dataset.base) input.value = Number((input.dataset.base * rate(input.dataset.money)).toFixed(2)); });
      drawMoney();
    };
    inputs.forEach((input) => { input.dataset.base = input.value; });
    // Capture: the document's own calculator reads data-base in its input handler.
    document.addEventListener('input', (e) => {
      if (inputs.includes(e.target)) e.target.dataset.base = e.target.value && e.target.value / rate(e.target.dataset.money);
    }, true);
    document.addEventListener('money', drawMoney);
    const saved = safeGet('currency');
    setCurrency(Object.hasOwn(rates, saved) ? saved : currencyBox.dataset.default);
    choices.forEach((btn) => {
      btn.onclick = () => {
        setCurrency(btn.dataset.setCurrency);
        safeSet('currency', btn.dataset.setCurrency);
        document.dispatchEvent(new Event('currencychange'));
      };
    });
  }

  /* 1. Theme (light/dark) & Style */
  const applyWithoutTransition = (fn) => {
    root.setAttribute('data-theme-switching', '');
    fn();
    void document.body.offsetHeight;
    requestAnimationFrame(() => root.removeAttribute('data-theme-switching'));
  };

  const updateThemeColorMeta = () => {
    const meta = document.querySelector('meta[name="theme-color"]');
    if (!meta) return;
    const bg = getComputedStyle(root).getPropertyValue('--bg').trim();
    if (bg) meta.setAttribute('content', bg);
  };

  const isDarkActive = () => {
    const explicit = root.getAttribute('data-theme');
    if (explicit) return explicit === 'dark';
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  };

  const syncControlStates = () => {
    const style = root.getAttribute('data-style') || 'clear';
    document.querySelectorAll('[data-set-style]').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.getAttribute('data-set-style') === style));
    });
    const dark = isDarkActive();
    const themeBtn = document.getElementById('theme-toggle');
    if (themeBtn) {
      themeBtn.querySelector('span').textContent = t(dark ? '浅色模式' : '深色模式');
      themeBtn.setAttribute('data-mode', dark ? 'dark' : 'light');
      const sun = themeBtn.querySelector('.ico-sun');
      const moon = themeBtn.querySelector('.ico-moon');
      if (sun && moon) {
        sun.style.display = dark ? 'block' : 'none';
        moon.style.display = dark ? 'none' : 'block';
      }
    }
    updateThemeColorMeta();
  };

  const styleKey = 'style:' + root.dataset.style;
  const savedStyle = safeGet(styleKey);
  const styleButtons = Array.from(document.querySelectorAll('[data-set-style]'));
  if (styleButtons.some(btn => btn.dataset.setStyle === savedStyle)) {
    root.setAttribute('data-style', savedStyle);
  }
  const savedTheme = safeGet('theme');
  if (savedTheme === 'light' || savedTheme === 'dark') {
    root.setAttribute('data-theme', savedTheme);
  }
  syncControlStates();

  let showLook = () => {};  // the slides follow the style, see below
  const setStyle = next => applyWithoutTransition(() => {
    root.setAttribute('data-style', next);
    safeSet(styleKey, next);
    syncControlStates();
    showLook();
  });
  styleButtons.forEach(btn => { btn.onclick = () => setStyle(btn.dataset.setStyle); });

  const themeToggle = document.getElementById('theme-toggle');
  if (themeToggle) {
    themeToggle.addEventListener('click', () => {
      const next = isDarkActive() ? 'light' : 'dark';
      applyWithoutTransition(() => {
        root.setAttribute('data-theme', next);
        safeSet('theme', next);
        syncControlStates();
      });
    });
  }

  const prefs = document.querySelector('.reader-prefs');
  document.addEventListener('click', e => {
    if (!prefs.contains(e.target)) prefs.open = false;
  });
  prefs.addEventListener('focusout', e => {
    if (e.relatedTarget && !prefs.contains(e.relatedTarget)) prefs.open = false;
  });
  prefs.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      prefs.open = false;
      prefs.querySelector('summary').focus();
    }
  });

  // Close the panel first and leave focus on it, so closing a dialog returns there.
  ['deck-open', 'search-open', 'print-btn'].forEach((id) => {
    document.getElementById(id)?.addEventListener('click', () => {
      prefs.open = false;
      prefs.querySelector('summary').focus();
    }, true);
  });

  const largeButton = document.getElementById('large-text');
  const setLarge = (large) => {
    root.toggleAttribute('data-large', large);
    largeButton.setAttribute('aria-pressed', String(large));
  };
  setLarge(safeGet('large') === 'true');
  largeButton.addEventListener('click', () => {
    setLarge(!root.hasAttribute('data-large'));
    safeSet('large', String(root.hasAttribute('data-large')));
  });

  document.querySelectorAll('.bars').forEach((chart) => {
    const items = Array.from(chart.querySelectorAll('data:not(.money)'));
    const values = items.map(item => Number(item.value));
    const max = Number(chart.dataset.max || Math.max(...values));
    if (!Number.isFinite(max) || max <= 0 || values.some(v => !Number.isFinite(v) || v < 0 || v > max)) return;
    items.forEach((item, i) => {
      const row = item.closest('div');
      if (row && chart.contains(row)) row.style.setProperty('--share', 100 * values[i] / max + '%');
    });
  });

  /* 2. Auto-build TOC + ScrollSpy + Reading Time */
  const tocList = document.getElementById('toc-list');
  const headings = mainEl ? Array.from(mainEl.querySelectorAll('h2[id], h3[id]')) : [];
  const tocLinks = new Map();
  const chapters = headings.filter(h => h.tagName === 'H2');

  /* Tabs: <div class="doc-tab" id="..." data-tab="..."> blocks after the header, one shown at a time */
  const tabs = Array.from(mainEl.querySelectorAll(':scope > .doc-tab[id][data-tab]'));
  const tabButtons = tabs.map((tab) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = tab.dataset.tab;
    button.id = tab.id + '-tab';
    button.setAttribute('role', 'tab');
    button.setAttribute('aria-controls', tab.id);
    tab.setAttribute('role', 'tabpanel');
    tab.setAttribute('aria-labelledby', button.id);
    return button;
  });
  const showTab = (shown) => {
    tabs.forEach((tab, i) => {
      tab.hidden = tab !== shown;
      tabButtons[i].setAttribute('aria-selected', String(tab === shown));
      tabButtons[i].tabIndex = tab === shown ? 0 : -1;
    });
    document.documentElement.toggleAttribute('data-board', shown.hasAttribute('data-board'));
    headings.forEach((h) => { tocLinks.get(h.id).parentElement.hidden = !!h.closest('.doc-tab[hidden]'); });
  };
  const levels = document.getElementById('toc-levels');
  const hasLevels = chapters.length > 0 && chapters.length < headings.length;
  let compact = hasLevels && headings.length > 8;
  const setLevels = () => {
    levels.hidden = !hasLevels;
    levels.textContent = t(compact ? '显示小节' : '隐藏小节');
    levels.setAttribute('aria-expanded', String(!compact));
    tocList.classList.toggle('compact', compact);
  };
  setLevels();

  if (tocList && headings.length > 0) {
    const frag = document.createDocumentFragment();
    headings.forEach((h) => {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.className = 'toc-link' + (h.tagName === 'H3' ? ' is-sub' : '');
      a.href = '#' + h.id;
      const label = () => { a.textContent = (h.getAttribute('data-toc') || h.textContent || '').trim(); };
      label();
      document.addEventListener('currencychange', label);
      li.appendChild(a);
      frag.appendChild(li);
      tocLinks.set(h.id, a);
    });
    tocList.appendChild(frag);
  }
  if (tabs.length > 1) {
    const bar = document.createElement('div');
    bar.className = 'doc-tabs';
    bar.setAttribute('role', 'tablist');
    bar.append(...tabButtons);
    tabs[0].before(bar);
    tabButtons.forEach((button, i) => {
      button.onclick = () => { showTab(tabs[i]); updateScrollUI(); };
      button.onkeydown = (e) => {
        const step = {ArrowRight: 1, ArrowLeft: -1}[e.key];
        if (!step) return;
        const next = tabButtons[(i + step + tabs.length) % tabs.length];
        next.click();
        next.focus();
      };
    });
    showTab(tabs[0]);
  }

  const readStats = document.getElementById('read-stats');
  if (readStats && mainEl) {
    const clone = mainEl.cloneNode(true);
    clone.querySelectorAll('svg, style, script').forEach((n) => n.remove());
    const text = clone.textContent || '';
    const cjkCount = (text.match(/[\u4e00-\u9fff]/g) || []).length;
    const latinWords = (text.replace(/[\u4e00-\u9fff]/g, ' ').match(/[A-Za-z0-9_.-]+/g) || []).length;
    const total = cjkCount + latinWords;
    const mins = Math.max(1, Math.round(total / 380));
    readStats.textContent = t('约 {n} 字 · {m} 分钟', {n: total, m: mins});
  }

  let activeId = null;
  const setActiveHeading = (id) => {
    if (!id || id === activeId) return;
    if (activeId && tocLinks.has(activeId)) {
      tocLinks.get(activeId).classList.remove('is-active');
      tocLinks.get(activeId).removeAttribute('aria-current');
    }
    activeId = id;
    const link = tocLinks.get(id);
    if (link) {
      link.classList.add('is-active');
      link.setAttribute('aria-current', 'location');
      const panel = document.getElementById('toc-sidebar');
      const bounds = link.getBoundingClientRect();
      const area = panel.getBoundingClientRect();
      if (bounds.top < area.top || bounds.bottom > area.bottom) {
        panel.scrollTop += bounds.top - area.top - 40;
      }
    }
  };

  const syncScrollSpy = () => {
    const visible = (compact ? chapters : headings).filter(h => !h.closest('.doc-tab[hidden]'));
    if (visible.length === 0) return;
    const threshold = 112;
    const nearBottom = window.scrollY > 0 &&
      window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 24;
    if (nearBottom) {
      setActiveHeading(visible[visible.length - 1].id);
      return;
    }
    let current = visible[0].id;
    for (let i = 0; i < visible.length; i += 1) {
      if (visible[i].getBoundingClientRect().top <= threshold) {
        current = visible[i].id;
      } else {
        break;
      }
    }
    setActiveHeading(current);
  };
  syncScrollSpy();

  levels.addEventListener('click', () => {
    compact = !compact;
    setLevels();
    syncScrollSpy();
  });

  const resumeId = safeGet('resume:' + docId) ?? safeGet('resume:' + legacyId);
  if (tocLinks.has(resumeId)) {
    const resume = document.createElement('a');
    resume.href = '#' + resumeId;
    resume.textContent = t('继续阅读 · ') + tocLinks.get(resumeId).textContent;
    resume.className = 'toc-link';
    tocList.before(resume);
  }
  window.addEventListener('pagehide', () => {
    if (activeId) safeSet('resume:' + docId, window.scrollY > 112 ? activeId : '');
  });

  /* 3. Mobile TOC Drawer */
  const drawer = document.getElementById('toc-sidebar');
  const backdrop = document.getElementById('toc-backdrop');
  const openBtn = document.getElementById('toc-open');
  const closeBtn = document.getElementById('toc-close');

  const wide = window.matchMedia('(min-width: 1060px)');
  const setDrawer = (open) => {
    if (!drawer || !backdrop) return;
    drawer.classList.toggle('is-open', open);
    backdrop.classList.toggle('is-open', open);
    if (openBtn) openBtn.setAttribute('aria-expanded', String(open));
    document.body.style.overflow = open ? 'hidden' : '';
    drawer.inert = !open && !wide.matches;
    mainEl.inert = open;
    document.querySelector('.topbar').inert = open;
    if (open) closeBtn.focus();
    else if (!wide.matches && drawer.contains(document.activeElement)) openBtn.focus();
  };

  setDrawer(false);
  wide.addEventListener('change', () => setDrawer(false));
  if (openBtn) openBtn.addEventListener('click', () => setDrawer(true));
  if (closeBtn) closeBtn.addEventListener('click', () => setDrawer(false));
  if (backdrop) backdrop.addEventListener('click', () => setDrawer(false));
  if (drawer) {
    drawer.addEventListener('click', (e) => {
      if (e.target.closest('a') && !wide.matches) setDrawer(false);
    });
  }
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && drawer && drawer.classList.contains('is-open')) {
      setDrawer(false);
      if (openBtn) openBtn.focus();
    }
  });

  /* 4. Reading progress */
  const progressBar = document.getElementById('read-progress');
  let scrollTick = false;

  const updateScrollUI = () => {
    scrollTick = false;
    const docEl = document.documentElement;
    const maxScroll = Math.max(1, docEl.scrollHeight - window.innerHeight);
    const ratio = Math.min(1, Math.max(0, window.scrollY / maxScroll));
    if (progressBar) {
      progressBar.style.transform = `scaleX(${ratio.toFixed(4)})`;
    }
    syncScrollSpy();
  };

  window.addEventListener('scroll', () => {
    if (!scrollTick) {
      scrollTick = true;
      requestAnimationFrame(updateScrollUI);
    }
  }, { passive: true });
  new ResizeObserver(updateScrollUI).observe(mainEl);
  updateScrollUI();

  /* 5. Expand / Collapse All Evidence Details */
  const expandBtn = document.getElementById('expand-all');
  const detailsEls = Array.from(document.querySelectorAll('details.evidence'));
  if (expandBtn) {
    if (detailsEls.length === 0) {
      expandBtn.style.display = 'none';
    } else {
      const syncExpandLabel = () => {
        const allOpen = detailsEls.every((d) => d.open);
        expandBtn.setAttribute('aria-pressed', String(allOpen));
        const label = expandBtn.querySelector('.btn-label');
        if (label) label.textContent = t(allOpen ? '收起细节' : '展开细节');
      };
      expandBtn.addEventListener('click', () => {
        const openNext = !detailsEls.every((d) => d.open);
        detailsEls.forEach((d) => { d.open = openNext; });
        syncExpandLabel();
      });
      detailsEls.forEach((d) => d.addEventListener('toggle', syncExpandLabel));
      syncExpandLabel();
    }
  }

  /* 6. Status Filter Pills for Summary Tables */
  document.querySelectorAll('[data-filter-group]').forEach((bar) => {
    const targetId = bar.getAttribute('data-filter-group');
    const table = targetId ? document.getElementById(targetId) : null;
    if (!table) return;
    const rows = Array.from(table.querySelectorAll('tbody tr[data-status]'));
    const pills = Array.from(bar.querySelectorAll('.filter-pill[data-filter]'));

    pills.forEach((pill) => {
      const val = pill.getAttribute('data-filter');
      const countEl = pill.querySelector('.count');
      if (countEl) {
        const n = val === 'all'
          ? rows.length
          : rows.filter((r) => (r.getAttribute('data-status') || '').split(/\s+/).includes(val)).length;
        countEl.textContent = String(n);
      }

      pill.addEventListener('click', () => {
        pills.forEach((p) => p.setAttribute('aria-pressed', String(p === pill)));
        rows.forEach((row) => {
          const statuses = (row.getAttribute('data-status') || '').split(/\s+/);
          row.classList.toggle('filtered-out', val !== 'all' && !statuses.includes(val));
        });
      });
    });
  });

  /* 7. Copy Buttons on Code Blocks (in-place confirmation) */
  document.querySelectorAll('figure.code-block').forEach((fig) => {
    const pre = fig.querySelector('pre');
    let cap = fig.querySelector('figcaption');
    if (!pre) return;
    if (!cap) {
      cap = document.createElement('figcaption');
      cap.innerHTML = '<span>' + t('代码') + '</span>';
      fig.insertBefore(cap, pre);
    }
    if (cap.querySelector('.copy-btn')) return;

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'copy-btn';
    btn.setAttribute('aria-live', 'polite');
    const defaultHtml = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="5" y="5" width="8.5" height="8.5" rx="1.5"/><path d="M3 10.5H2.5A1.5 1.5 0 0 1 1 9V2.5A1.5 1.5 0 0 1 2.5 1H9a1.5 1.5 0 0 1 1.5 1.5V3"/></svg><span>' + t('复制') + '</span>';
    const copiedHtml = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" aria-hidden="true"><path d="M3 8.5 6.5 12 13 4.5" stroke-linecap="round" stroke-linejoin="round"/></svg><span>' + t('已复制') + '</span>';
    btn.innerHTML = defaultHtml;
    let timer = null;

    btn.addEventListener('click', async () => {
      const text = pre.innerText || pre.textContent || '';
      let ok = false;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(text);
          ok = true;
        }
      } catch { /* fallback below */ }
      if (!ok) {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        try { ok = document.execCommand('copy'); } catch { ok = false; }
        ta.remove();
      }
      if (ok) {
        clearTimeout(timer);
        btn.classList.add('is-copied');
        btn.innerHTML = copiedHtml;
        timer = setTimeout(() => {
          btn.classList.remove('is-copied');
          btn.innerHTML = defaultHtml;
        }, 1600);
      }
    });
    cap.appendChild(btn);
  });

  /* 8. Interactive Action Checklist with Persistence */
  const occurrences = new Map();
  document.querySelectorAll('.action-list').forEach((list, listIdx) => {
    const checkboxes = Array.from(list.querySelectorAll('input[type="checkbox"]'));
    const progressEl = list.previousElementSibling && list.previousElementSibling.querySelector('.action-progress');
    const scope = list.id || list.closest('section')?.querySelector('h2, h3')?.id || '';
    let legacy;
    try { legacy = JSON.parse(safeGet('checks:' + legacyId + ':' + listIdx)); } catch { /* invalid legacy state */ }
    const keys = checkboxes.map(cb => {
      const label = cb.labels?.[0] || cb.closest('.action-row');
      const task = cb.id || cb.dataset.key || label?.textContent.trim().replace(/\s+/g, ' ') || '';
      const key = JSON.stringify([docId, scope, task]);
      const index = occurrences.get(key) || 0;
      occurrences.set(key, index + 1);
      return 'task:' + key + ':' + index;
    });

    const syncChecks = () => {
      let doneCount = 0;
      checkboxes.forEach((cb) => {
        const row = cb.closest('.action-row');
        if (row) row.classList.toggle('is-done', cb.checked);
        if (cb.checked) doneCount += 1;
      });
      if (progressEl) {
        progressEl.textContent = t('已完成 {n} / {m}', {n: doneCount, m: checkboxes.length});
      }
    };

    checkboxes.forEach((cb, i) => {
      const saved = safeGet(keys[i]);
      if (saved !== null) cb.checked = saved === 'true';
      else if (typeof legacy?.[i] === 'boolean') {
        cb.checked = legacy[i];
        safeSet(keys[i], String(cb.checked));
      }
      cb.addEventListener('change', () => {
        safeSet(keys[i], String(cb.checked));
        syncChecks();
      });
    });
    syncChecks();
  });

  /* In-document links and search both work through folded evidence. */
  const reveal = (target) => {
    for (let parent = target; parent; parent = parent.parentElement) {
      if (parent.tagName === 'DETAILS') parent.open = true;
      if (tabs.length > 1 && tabs.includes(parent)) showTab(parent);
    }
    const table = target.closest('tr.filtered-out')?.closest('table');
    if (table) {
      const group = Array.from(document.querySelectorAll('[data-filter-group]'))
        .find(el => el.dataset.filterGroup === table.id);
      group?.querySelector('[data-filter="all"]')?.click();
    }
    if (!target.hasAttribute('tabindex')) target.tabIndex = -1;
    target.focus({preventScroll: true});
    target.scrollIntoView({block: /^H[23]$/.test(target.tagName) ? 'start' : 'center'});
  };

  const linkedElement = link => {
    const href = link.getAttribute('href');
    if (!href?.startsWith('#')) return null;
    try { return document.getElementById(decodeURIComponent(href.slice(1))); }
    catch { return null; }
  };

  document.querySelectorAll('#doc-search [data-close], #image-viewer [data-close]').forEach(button => {
    button.addEventListener('click', () => button.closest('dialog').close());
  });
  const search = document.getElementById('doc-search');
  const field = document.getElementById('search-query');
  const results = document.getElementById('search-results');
  const searchButton = document.getElementById('search-open');
  searchButton.hidden = false;
  searchButton.onclick = () => {
    search.showModal();
    field.select();
    findMatches();
  };
  const findMatches = () => {
    const query = field.value.trim().toLowerCase();
    results.replaceChildren();
    let count = 0;
    if (query) {
      const walker = document.createTreeWalker(mainEl, NodeFilter.SHOW_TEXT);
      const found = new Set();
      while (walker.nextNode()) {
        if (!walker.currentNode.data.trim()) continue;
        const el = walker.currentNode.parentElement;
        if (el.closest('script, style, button, [aria-hidden="true"]')) continue;
        const block = el.closest('h1,h2,h3,h4,p,li,td,th,pre,dt,dd,summary,figcaption,svg') || el;
        if (found.has(block)) continue;
        found.add(block);
        const text = block.textContent.replace(/\s+/g, ' ').trim();
        const index = text.toLowerCase().indexOf(query);
        if (index < 0) continue;
        count++;
        if (count > 50) continue;
        const button = document.createElement('button');
        const mark = document.createElement('mark');
        mark.textContent = text.slice(index, index + query.length);
        button.append(index > 25 ? '…' : '', text.slice(Math.max(0, index - 25), index),
          mark, text.slice(index + query.length, index + query.length + 60));
        button.onclick = () => { search.close(); reveal(block); };
        results.append(button);
      }
    }
    document.getElementById('search-count').textContent = query
      ? (count ? t('找到 {n} 处', {n: count}) + (count > 50 ? t('，显示前 50 处') : '') : t('没有匹配内容'))
      : t('输入关键词，按回车前往第一处结果');
  };
  field.addEventListener('input', findMatches);
  field.addEventListener('keydown', e => {
    if (e.isComposing) return;
    if (e.key === 'Enter') results.firstElementChild?.click();
    if (e.key === 'Escape') {
      e.preventDefault();
      search.close();
    }
  });

  /* A single viewer for screenshots and inline diagrams. Regions use percentages. */
  const viewer = document.getElementById('image-viewer');
  const stage = document.getElementById('view-stage');
  const canvas = document.getElementById('view-canvas');
  const images = Array.from(mainEl.querySelectorAll('figure > img, figure.diagram > svg, img[data-zoom]'))
    .filter(el => !el.closest('button, a, [data-no-zoom]'));
  let current = 0;
  let width, height, scale, fit, region;
  const resizeView = (next, x = .5, y = .5) => {
    scale = Math.max(fit, Math.min(Math.max(4, fit * 8), next));
    canvas.style.width = width * scale + 'px';
    canvas.style.height = height * scale + 'px';
    stage.scrollLeft = width * scale * x - stage.clientWidth / 2;
    stage.scrollTop = height * scale * y - stage.clientHeight / 2;
    viewer.querySelector('[data-view="out"]').disabled = scale <= fit;
  };
  const fitView = () => {
    if (!viewer.open) return;
    fit = Math.min(stage.clientWidth / width, stage.clientHeight / height, images[current].viewBox ? 2 : 1);
    if (!region) return resizeView(fit);
    const [x, y, w, h] = region;
    resizeView(Math.min(stage.clientWidth / (width * w), stage.clientHeight / (height * h)) * .85,
      x + w / 2, y + h / 2);
  };
  const showImage = (index, annotation) => {
    current = (index + images.length) % images.length;
    const image = images[current];
    const box = image.viewBox?.baseVal;
    width = image.naturalWidth || box?.width || image.clientWidth || 1;
    height = image.naturalHeight || box?.height || image.clientHeight || 1;
    const copy = image.cloneNode(true);
    // SVG markers and paint servers can keep referring to the original definitions.
    copy.removeAttribute('id');
    copy.querySelectorAll('[id]').forEach(node => node.removeAttribute('id'));
    canvas.replaceChildren(copy);
    region = annotation?.dataset.region.split(',').map(n => Number(n) / 100);
    if (region) {
      const [x, y, w, h] = region;
      if (region.length === 4 && x >= 0 && y >= 0 && w > 0 && h > 0 && x + w <= 1 && y + h <= 1) {
        const outline = document.createElement('div');
        outline.className = 'view-region';
        Object.assign(outline.style, {
          left: x * 100 + '%', top: y * 100 + '%', width: w * 100 + '%', height: h * 100 + '%',
        });
        canvas.append(outline);
      } else region = null;
    }
    const caption = image.closest('figure')?.querySelector('figcaption');
    document.getElementById('view-caption').textContent = annotation?.textContent ||
      caption?.textContent || image.alt || image.getAttribute('aria-label') || '';
    document.getElementById('view-index').textContent = (current + 1) + ' / ' + images.length;
    if (!viewer.open) viewer.showModal();
    fitView();
  };
  images.forEach((image, index) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'view-open';
    button.textContent = t('查看大图');
    button.setAttribute('aria-haspopup', 'dialog');
    button.onclick = () => showImage(index);
    image.after(button);
    image.classList.add('zoomable');
    image.addEventListener('click', e => {
      if (!e.target.closest('a')) showImage(index);
    });
  });
  document.addEventListener('click', e => {
    const link = e.target.closest('a[href^="#"]');
    if (!link || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    const target = linkedElement(link);
    if (!target || !mainEl.contains(target)) return;
    if (link.hasAttribute('data-region')) {
      const index = images.findIndex(img => img === target || img.parentElement === target);
      if (index >= 0) {
        e.preventDefault();
        showImage(index, link);
        return;
      }
    }
    if (link.closest('svg') || target.closest('details:not([open]), tr.filtered-out, .doc-tab[hidden]')) {
      e.preventDefault();
      if (viewer.open) viewer.close();
      reveal(target);
    }
  });
  const changeView = command => {
    if (command === 'prev' || command === 'next') return showImage(current + (command === 'next' ? 1 : -1));
    region = null;
    if (command === 'fit') return fitView();
    const center = (scroll, size, total) => total <= size ? .5 : (scroll + size / 2) / total;
    resizeView(scale * (command === 'in' ? 1.5 : 1 / 1.5),
      center(stage.scrollLeft, stage.clientWidth, width * scale),
      center(stage.scrollTop, stage.clientHeight, height * scale));
  };
  viewer.querySelectorAll('[data-view]').forEach(btn => {
    if (images.length < 2 && ['next', 'prev'].includes(btn.dataset.view)) btn.hidden = true;
    btn.onclick = () => changeView(btn.dataset.view);
  });
  viewer.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const cmd = {ArrowLeft:'prev', ArrowRight:'next', '+':'in', '=':'in', '-':'out', '0':'fit'}[e.key];
    if (cmd) { e.preventDefault(); changeView(cmd); }
  });
  viewer.onclose = () => { if (!viewer.open) canvas.replaceChildren(); };
  window.addEventListener('resize', fitView);
  stage.onpointerdown = e => {
    if (e.pointerType !== 'mouse' || e.button || e.target.closest('a')) return;
    stage.setPointerCapture(e.pointerId);
    const x = stage.scrollLeft + e.clientX, y = stage.scrollTop + e.clientY;
    stage.onpointermove = move => {
      stage.scrollLeft = x - move.clientX;
      stage.scrollTop = y - move.clientY;
    };
  };
  stage.onlostpointercapture = () => { stage.onpointermove = null; };

  /* Slides: present only when the document was built with --slides */
  const deck = document.getElementById('deck');
  if (deck) {
    const screen = document.getElementById('deck-screen');
    const deckStage = document.getElementById('deck-stage');
    const deckCanvas = document.getElementById('deck-canvas');
    const looks = Array.from(deck.querySelectorAll('.look'));
    let pages;
    const control = name => deck.querySelector('[data-deck="' + name + '"]');
    let page = 0;
    const showPage = next => {
      page = Math.max(0, Math.min(pages.length - 1, next));
      pages.forEach((slide, i) => { slide.hidden = i !== page; });
      document.getElementById('deck-index').textContent = (page + 1) + ' / ' + pages.length;
      control('prev').disabled = page === 0;
      control('next').disabled = page === pages.length - 1;
    };
    // Styles without slides of their own use the terminal look.
    let plainStyle = 'clear';
    showLook = () => {
      const style = root.dataset.style;
      const look = looks.find(el => style === 'clear ' + el.dataset.look) || looks[looks.length - 1];
      if (look === looks[looks.length - 1]) plainStyle = style;
      deck.dataset.look = look.dataset.look;
      deck.querySelectorAll('[data-look]').forEach(el => {
        el.hidden = el.dataset.look !== look.dataset.look || (el.dataset.currency || root.dataset.currency) !== root.dataset.currency;
      });
      control('look').querySelector('b').textContent = look.getAttribute('aria-label');
      pages = Array.from(look.querySelectorAll('.slide'));
      showPage(page);
    };
    showLook();
    document.addEventListener('currencychange', showLook);
    new ResizeObserver(() => {
      const {clientWidth: w, clientHeight: h} = deckStage;
      const ratio = Math.min(w / 1280, h / 720);
      deckCanvas.style.transform = `translate(${(w - 1280 * ratio) / 2}px, ${(h - 720 * ratio) / 2}px) scale(${ratio})`;
    }).observe(deckStage);
    const deckActions = {
      prev: () => showPage(page - 1),
      next: () => showPage(page + 1),
      full: () => {
        if (document.fullscreenElement) document.exitFullscreen();
        else screen.requestFullscreen().catch(() => { control('full').hidden = true; });
      },
      look: () => {
        const next = looks[(looks.findIndex(el => !el.hidden) + 1) % looks.length];
        setStyle(next === looks[looks.length - 1] ? plainStyle : 'clear ' + next.dataset.look);
      },
      close: () => deck.close(),
    };
    Object.keys(deckActions).forEach(name => { control(name).onclick = deckActions[name]; });
    control('full').hidden = !document.fullscreenEnabled;
    document.addEventListener('fullscreenchange', () => {
      control('full').textContent = t(document.fullscreenElement ? '退出全屏' : '全屏');
    });
    deckStage.onclick = deckActions.next;
    document.getElementById('deck-open').onclick = () => {
      deck.showModal();
      showPage(page);
      deckStage.focus();
    };
    deck.addEventListener('close', () => { if (document.fullscreenElement) document.exitFullscreen(); });
    // On the document: disabling a focused button at the last page drops focus out of the dialog.
    document.addEventListener('keydown', e => {
      if (!deck.open || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === ' ' && e.target.closest('button, a')) return;
      const goTo = {
        ArrowRight: page + 1, ArrowDown: page + 1, PageDown: page + 1, ' ': page + 1,
        ArrowLeft: page - 1, ArrowUp: page - 1, PageUp: page - 1,
        Home: 0, End: pages.length - 1,
      }[e.key];
      if (goTo !== undefined) { e.preventDefault(); showPage(goTo); }
      else if (e.key.toLowerCase() === 'f' && document.fullscreenEnabled) deckActions.full();
    });
  }

  /* Language: reload with the other text, at the same section */
  const langToggle = document.getElementById('lang-toggle');
  if (langToggle) {
    langToggle.textContent = translated ? '中文' : translation.dataset.label;
    langToggle.lang = translated ? 'zh-CN' : translation.lang;
    langToggle.onclick = () => {
      const url = new URL(location.href);
      if (translated) url.searchParams.delete('lang');
      else url.searchParams.set('lang', translation.lang);
      url.hash = window.scrollY > 112 || tabs[0]?.hidden ? activeId : '';
      location.href = url;
    };
  }
  if (location.hash && (translated || tabs.length > 1)) {
    const target = linkedElement({getAttribute: () => location.hash});
    if (target?.closest('.doc-tab[hidden]')) showTab(target.closest('.doc-tab'));
    target?.scrollIntoView();
  }

  /* Print Button & Expand Details Before Printing */
  const printBtn = document.getElementById('print-btn');
  if (printBtn) {
    printBtn.addEventListener('click', () => window.print());
  }

  let closedBeforePrint = [];
  window.addEventListener('beforeprint', () => {
    closedBeforePrint = detailsEls.filter((d) => !d.open);
    closedBeforePrint.forEach((d) => { d.open = true; });
  });
  window.addEventListener('afterprint', () => {
    closedBeforePrint.forEach((d) => { d.open = false; });
    closedBeforePrint = [];
  });
})();
