(() => {
  const root = document.documentElement;
  const storageKeyPrefix = 'readable-html:';
  const mainEl = document.getElementById('main');
  let version = 0;
  for (const ch of mainEl.textContent) version = (Math.imul(31, version) + ch.codePointAt(0)) | 0;
  const docId = location.pathname + ':' + version;

  const safeGet = (k) => {
    try { return localStorage.getItem(storageKeyPrefix + k); } catch { return null; }
  };
  const safeSet = (k, v) => {
    try { localStorage.setItem(storageKeyPrefix + k, v); } catch { /* ignore */ }
  };

  /* 1. Theme (light/dark) & Style (clear/paper/tech) */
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
      themeBtn.setAttribute('aria-label', dark ? '切换到浅色模式' : '切换到深色模式');
      themeBtn.setAttribute('title', dark ? '切换到浅色模式' : '切换到深色模式');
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
  if (['clear', 'paper', 'tech'].includes(savedStyle)) {
    root.setAttribute('data-style', savedStyle);
  }
  const savedTheme = safeGet('theme');
  if (savedTheme === 'light' || savedTheme === 'dark') {
    root.setAttribute('data-theme', savedTheme);
  }
  syncControlStates();

  document.querySelectorAll('[data-set-style]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const next = btn.getAttribute('data-set-style');
      if (!next) return;
      applyWithoutTransition(() => {
        root.setAttribute('data-style', next);
        safeSet(styleKey, next);
        syncControlStates();
      });
    });
  });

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
    const items = Array.from(chart.querySelectorAll('data'));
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
  const levels = document.getElementById('toc-levels');
  const hasLevels = chapters.length > 0 && chapters.length < headings.length;
  let compact = hasLevels && headings.length > 8;
  const setLevels = () => {
    levels.hidden = !hasLevels;
    levels.textContent = compact ? '显示小节' : '隐藏小节';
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
      a.textContent = (h.getAttribute('data-toc') || h.textContent || '').trim();
      li.appendChild(a);
      frag.appendChild(li);
      tocLinks.set(h.id, a);
    });
    tocList.appendChild(frag);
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
    readStats.textContent = `约 ${total} 字 · ${mins} 分钟`;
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
    const visible = compact ? chapters : headings;
    if (visible.length === 0) return;
    const threshold = 112;
    const nearBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 24;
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

  const resumeId = safeGet('resume:' + docId);
  if (tocLinks.has(resumeId)) {
    const resume = document.createElement('a');
    resume.href = '#' + resumeId;
    resume.textContent = '继续阅读 · ' + tocLinks.get(resumeId).textContent;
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
        if (label) label.textContent = allOpen ? '收起细节' : '展开细节';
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
          row.hidden = val !== 'all' && !statuses.includes(val);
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
      cap.innerHTML = '<span>代码</span>';
      fig.insertBefore(cap, pre);
    }
    if (cap.querySelector('.copy-btn')) return;

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'copy-btn';
    btn.setAttribute('aria-live', 'polite');
    const defaultHtml = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="5" y="5" width="8.5" height="8.5" rx="1.5"/><path d="M3 10.5H2.5A1.5 1.5 0 0 1 1 9V2.5A1.5 1.5 0 0 1 2.5 1H9a1.5 1.5 0 0 1 1.5 1.5V3"/></svg><span>复制</span>';
    const copiedHtml = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" aria-hidden="true"><path d="M3 8.5 6.5 12 13 4.5" stroke-linecap="round" stroke-linejoin="round"/></svg><span>已复制</span>';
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
  document.querySelectorAll('.action-list').forEach((list, listIdx) => {
    const checkboxes = Array.from(list.querySelectorAll('input[type="checkbox"]'));
    const progressEl = list.previousElementSibling && list.previousElementSibling.querySelector('.action-progress');
    const key = `checks:${docId}:${listIdx}`;
    let saved = [];
    try { saved = JSON.parse(safeGet(key) || '[]'); } catch { saved = []; }
    if (!Array.isArray(saved)) saved = [];

    const syncChecks = () => {
      let doneCount = 0;
      const state = checkboxes.map((cb) => {
        const row = cb.closest('.action-row');
        if (row) row.classList.toggle('is-done', cb.checked);
        if (cb.checked) doneCount += 1;
        return cb.checked;
      });
      safeSet(key, JSON.stringify(state));
      if (progressEl) {
        progressEl.textContent = `已完成 ${doneCount} / ${checkboxes.length}`;
      }
    };

    checkboxes.forEach((cb, i) => {
      if (typeof saved[i] === 'boolean') cb.checked = saved[i];
      cb.addEventListener('change', syncChecks);
    });
    syncChecks();
  });

  /* 9. Print Button & Expand Details Before Printing */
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
