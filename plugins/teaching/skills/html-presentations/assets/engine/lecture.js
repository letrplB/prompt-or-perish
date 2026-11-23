/* lecture.js — the deck engine.
 *
 * Authoring model
 *   <section class="slide" data-title="…" data-notes="…" [data-optional] [data-section="…"]>
 *     elements with data-step="n"        → visible from step n on (data-until="m" hides again at step m)
 *     elements with data-addclass="cls@n" → get class cls from step n on (e.g. "solved@2")
 *     <div data-scene="name" data-config='{…}'> → a registered scene; the engine drives it
 *
 * Scenes are functions of state, not fire-and-forget effects:
 *   factory(el, config, api) → { steps, render({ step, from, k }), activate?(), deactivate?(), summarize?() }
 *   summarize() → { summary, values? }: one sentence on the scene's current settings and readouts, and the named values behind it (since 1.5.0).
 *   render is called with k ∈ [0,1] while the engine tweens from step `from` to `step`.
 *   Same state → same picture: this gives stepping, scrubbing back, print stills and video export for free.
 *
 * Keys: → / space / click next · ← back · ⇧→ / ⇧← next/prev slide · o overview · h course index · p presenter · f fullscreen · b black · g+number jump
 *
 * Hooks for add-ons and host pages (since 1.6.0): every slide carries a stable data-id (scripts/mint_ids.py).
 *   Lecture.on('move', fn)        fn({ index, slideId, step }) after every move
 *   Lecture.on('ready', fn)       fn({ slides, ids }) once, after the first move
 *   Lecture.on('scene-input', fn) fn({ slideId }) after the user changes a control inside a scene (trusted events)
 *   Lecture.deck.goto(slideId, step), Lecture.deck.state() → { slideId, step, summary, values } (what the scenes' summarize() report)
 * The presenter's silent preview copy (?preview) emits nothing. ?embed hides the deck's own controls (a host draws its own).
 * A message bridge to a host frame is an add-on built on these hooks, not part of the engine.
 */
(function () {
  const VERSION = '1.6.1';
  const scenes = {};
  const listeners = {};
  let deck = null;
  function on(type, fn) {
    (listeners[type] = listeners[type] || []).push(fn);
    return () => { listeners[type] = listeners[type].filter((f) => f !== fn); };
  }
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  // decimal comma for languages that write one (de, fr, …), point otherwise (en); read from <html lang> at call time
  const decimalComma = () => { try { return new Intl.NumberFormat(document.documentElement.lang || 'en').format(1.5).includes(','); } catch (e) { return false; } };
  const easeInOut = (t) => (t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

  const api = {
    easeInOut,
    lerp: (a, b, k) => a + (b - a) * k,
    clamp: (x, a, b) => Math.max(a, Math.min(b, x)),
    svg(tag, attrs = {}, parent) {
      const n = document.createElementNS('http://www.w3.org/2000/svg', tag);
      for (const k in attrs) if (attrs[k] != null) n.setAttribute(k, attrs[k]);
      if (parent) parent.appendChild(n);
      return n;
    },
    el(tag, attrs = {}, parent, html) {
      const n = document.createElement(tag);
      for (const k in attrs) if (attrs[k] != null) n.setAttribute(k, attrs[k]);
      if (html != null) n.innerHTML = html;
      if (parent) parent.appendChild(n);
      return n;
    },
    fmt(x, d = 2) { const t = x.toFixed(d).replace(/^-/, '−'); return decimalComma() ? t.replace('.', ',') : t; },   // the deck language's decimal mark, true minus sign
    reveal(step, from, k, at) { const now = step >= at, before = from >= at; return now && before ? 1 : now ? k : before ? 1 - k : 0; },
    seeded(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); },
  };

  function scene(name, factory) { scenes[name] = factory; }
  // lowercase Latin letters only: Greek symbols (Δ, Ω) keep their meaning
  const lower = (t) => t.replace(/[A-ZÄÖÜ]/g, (c) => c.toLowerCase());
  // data-title may carry _X / ^X (or _{…} / ^{…}) markup: as HTML it becomes sub/sup, as plain text the markers go
  const titleHtml = (t) => (t || '').replace(/_\{([^}]*)\}|_([A-Za-z0-9])/g, (m, a, b) => `<sub>${a ?? b}</sub>`).replace(/\^\{([^}]*)\}|\^([A-Za-z0-9+−-])/g, (m, a, b) => `<sup>${a ?? b}</sup>`);
  const titleText = (t) => (t || '').replace(/[_^]\{([^}]*)\}/g, '$1').replace(/[_^]([A-Za-z0-9+−-])/g, '$1');

  function start(meta = {}) {
    const theme = meta.theme || document.documentElement.dataset.deckTheme || 'neutral';
    // chrome profile from the theme's theme.json (sync_engine writes data-deck-chrome): 'line' = one footer line, 'bands' = header and footer band
    const chrome = meta.chrome || document.documentElement.dataset.deckChrome || 'line';
    const mode = meta.mode || document.documentElement.dataset.deckMode || 'course';
    const english = document.documentElement.lang.startsWith('en');
    const words = english ? {home: mode === 'talk' ? 'presentation' : 'all lectures', end: 'end of presentation', next: 'next slide', final: 'Final state', play: 'Play animations', stop: 'Stop', help: 'Keyboard shortcuts', overview: 'Overview', back: 'Slide view', notes: 'Notes', ghost: 'faint = next click', buffer: 'optional · buffer'} : {home: mode === 'talk' ? 'Präsentation' : 'alle Vorlesungen', end: mode === 'talk' ? 'Ende der Präsentation' : 'Ende der Vorlesung', next: 'nächste Folie', final: 'Endzustand', play: 'Animationen abspielen', stop: 'Stopp', help: 'Tastaturkürzel', overview: 'Übersicht', back: 'Folienansicht', notes: 'Notizen', ghost: 'blass = nächster Klick', buffer: 'optional · zeitpuffer'};
    const standalone = window.DECK_STANDALONE === true;
    const home = standalone ? '' : (meta.home || '../index.html');
    document.documentElement.dataset.deckTheme = theme;
    document.documentElement.dataset.deckChrome = chrome;
    let jsonNotes = [];
    try { jsonNotes = JSON.parse(document.querySelector('#speaker-notes')?.textContent || '[]'); } catch {}

    const stage = $('#stage');
    const slides = $$('.slide', stage);
    const q = new URLSearchParams(location.search);
    // student copy (tools/export.mjs sets window.LECTURE_STUDENT): no presenter view, no notes, no window sync
    const student = meta.student || window.LECTURE_STUDENT === true;
    // ?preview: the silent copy inside the presenter view's next-slide frame (no keys, no clicks, no sync)
    const preview = q.has('preview');
    let presenterMode = !student && !preview && q.has('presenter');
    if (q.has('static') || preview) document.body.classList.add('static');
    if (preview) document.body.classList.add('preview');
    if (q.has('embed')) document.body.classList.add('embedded');
    const channel = !student && !preview && 'BroadcastChannel' in window ? new BroadcastChannel('deck-' + (meta.id || location.pathname)) : null;
    const ids = slides.map((s) => s.dataset.id || null);
    // hooks for add-ons; the presenter's silent preview copy emits nothing
    const emit = (type, detail) => {
      if (preview) return;
      (listeners[type] || []).forEach((fn) => { try { fn(detail); } catch (e) { console.warn('Lecture.on(' + type + ')', e); } });
    };

    // ---------- chrome ----------
    let section = '';
    slides.forEach((s, i) => {
      if (s.dataset.section) section = s.dataset.section;
      s.dataset.sec = section;
      const opt = s.hasAttribute('data-optional');
      if (s.hasAttribute('data-nochrome')) return;
      if (chrome === 'line') {
        api.el('div', { class: 'chrome bot', 'aria-hidden': 'true' }, s,
          `<span>${meta.course || ''} · ${meta.code || ''}${section ? ' · ' + section : ''}${opt ? ' · optional' : ''}</span><span class="n">${i + 1}</span>`);
      } else {
        api.el('div', { class: 'chrome top', 'aria-hidden': 'true' }, s,
          `<span>${meta.course || ''}</span><span class="c">${meta.code || ''} · ${meta.title || ''}${section ? ' · ' + section : ''}</span><span>${String(i + 1).padStart(2, '0')}</span>`);
        api.el('div', { class: 'chrome bot', 'aria-hidden': 'true' }, s,
          `<span>${lower(titleHtml(s.dataset.title))}</span><span>${opt ? '<span class="opt">' + words.buffer + '</span>' : ''}</span>`);
      }
    });

    // ---------- scenes + step counts ----------
    window.__sceneNames = Object.keys(scenes);
    const model = slides.map((s) => {
      const inst = $$('[data-scene]', s).map((el) => {
        const f = scenes[el.dataset.scene];
        if (!f) { console.warn('unknown scene', el.dataset.scene); return null; }
        let cfg = {};
        try { cfg = el.dataset.config ? JSON.parse(el.dataset.config) : {}; } catch (e) { console.error('bad config', el, e); }
        return f(el, cfg, api);
      }).filter(Boolean);
      let steps = 0;
      $$('[data-step]', s).forEach((n) => { steps = Math.max(steps, +n.dataset.step); });
      $$('[data-addclass]', s).forEach((n) => n.dataset.addclass.split(/\s+/).forEach((p) => { const at = +p.split('@')[1]; if (at) steps = Math.max(steps, at); }));
      inst.forEach((x) => { steps = Math.max(steps, x.steps || 0); });
      if (s.dataset.notes == null && jsonNotes[slides.indexOf(s)]) s.dataset.notes = jsonNotes[slides.indexOf(s)];
      return { el: s, scenes: inst, steps };
    });

    // ---------- state ----------
    let i = 0, step = 0, anim = null;
    let controls, counter, helpButton, helpPanel;

    function applyStatic(m, st) {
      $$('[data-step]', m.el).forEach((n) => {
        const a = +n.dataset.step, u = n.dataset.until != null ? +n.dataset.until : Infinity;
        n.classList.toggle('on', st >= a && st < u);
        n.classList.toggle('past', st > a);
      });
      $$('[data-addclass]', m.el).forEach((n) => n.dataset.addclass.split(/\s+/).forEach((p) => {
        const [cls, at] = p.split('@'); n.classList.toggle(cls, st >= +at);
      }));
    }
    function renderScenes(m, st, from, k) { m.scenes.forEach((x) => x.render && x.render({ step: st, from, k })); }

    function tweenTo(m, from, to) {
      if (anim) cancelAnimationFrame(anim.raf);
      const dur = Math.max(...m.scenes.map((x) => (x.dur ? x.dur(from, to) : 900)), 0) || 0;
      if (!m.scenes.length || dur === 0) { renderScenes(m, to, from, 1); return; }
      const t0 = performance.now();
      const tick = (t) => {
        const k = Math.min(1, (t - t0) / dur);
        renderScenes(m, to, from, easeInOut(k));
        if (k < 1) anim = { raf: requestAnimationFrame(tick) }; else anim = null;
      };
      anim = { raf: requestAnimationFrame(tick) };
    }

    function show(ni, nstep, opts = {}) {
      ni = api.clamp(ni, 0, slides.length - 1);
      if (anim) { cancelAnimationFrame(anim.raf); anim = null; }
      const changed = ni !== i || !slides[i].classList.contains('active');
      if (changed) {
        slides[i].classList.remove('active');
        model[i].scenes.forEach((x) => x.deactivate && x.deactivate());
        i = ni; slides[i].classList.add('active');
        model[i].scenes.forEach((x) => x.activate && x.activate());
        step = -1;
      }
      const from = step < 0 ? nstep : step;
      step = api.clamp(nstep, 0, model[i].steps);
      applyStatic(model[i], step);
      if (opts.instant || changed) renderScenes(model[i], step, step, 1); else tweenTo(model[i], from, step);
      if (!presenterMode && !preview) history.replaceState(null, '', '#' + (i + 1) + (step ? '.' + step : ''));
      if (counter) counter.textContent = String(i + 1).padStart(2, '0') + ' / ' + String(slides.length).padStart(2, '0');
      if (channel && !opts.remote) channel.postMessage({ i, step });
      emit('move', { index: i, slideId: ids[i], step });
      updatePresenter();
    }
    const next = () => (step < model[i].steps ? show(i, step + 1) : show(i + 1, 0));
    const prev = () => (step > 0 ? show(i, step - 1) : (i > 0 ? show(i - 1, model[i - 1].steps, { instant: true }) : null));

    // ---------- fit ----------
    const fit = () => {
      const r = document.documentElement.style;
      if (presenterMode) { const w = innerWidth * 0.6 - 40, h = (innerHeight - 150) * 0.68, s = Math.min(w / 1920, h / 1080);
        r.setProperty('--s', s); r.setProperty('--pn-top', (120 + 1080 * s + 16) + 'px'); r.setProperty('--pn-w', (1920 * s) + 'px'); }
      else r.setProperty('--s', Math.min(innerWidth / 1920, innerHeight / 1080));
    };
    addEventListener('resize', fit); fit();

    // ---------- overview ----------
    const ov = api.el('div', { id: 'overview' }, document.body);
    ov.innerHTML = `<h3>${home ? '<a class="home" href="' + home + '">← ' + words.home + ' (h)</a>' : ''}${meta.code || ''} · ${meta.title || ''} · ${words.overview}</h3><div class="grid"></div>`;
    slides.forEach((s, k) => {
      const a = api.el('a', { class: s.hasAttribute('data-optional') ? 'opt' : '' }, $('.grid', ov),
        `<span class="n">${String(k + 1).padStart(2, '0')}</span>${titleHtml(s.dataset.title) || '—'}`);
      a.addEventListener('click', () => { ov.classList.remove('show'); show(k, 0); });
    });
    const toggleOverview = () => { ov.classList.toggle('show'); $$('a', ov).forEach((a, k) => a.classList.toggle('now', k === i)); };

    // ---------- presenter ----------
    // layout: current slide left (the next click drawn faintly into it) with the bridge to the next slide below; right: next slide (final state)
    const pr = (student || preview) ? null : api.el('div', { id: 'presenter' }, document.body,
      `<div class="p-head"><div class="clock" id="p-clock">00:00</div><div><div class="now" id="p-now"></div><div class="meta" id="p-meta"></div></div><button id="p-exit" title="Esc">× ${words.back}</button></div><div class="p-below"><div class="bridge" id="p-bridge"></div><details class="p-notes"><summary>${words.notes}</summary><div class="notes" id="p-notes"></div></details></div><div class="p-side"><div class="p-ntitle" id="p-next"></div><iframe id="p-prev" title="Next slide preview" tabindex="-1"></iframe><div class="preview-actions"><button id="p-preview-play" type="button">${words.play}</button><button id="p-preview-final" type="button">${words.final}</button><span id="p-preview-state" aria-live="polite"></span></div><div class="pending" id="p-pending"></div><div class="keys">→ weiter · ← zurück · o übersicht · h startseite · Esc zurück zur Folienansicht · ⇧P zweites Fenster</div></div>`);
    const frame = pr && $('#p-prev');
    if (frame) frame.addEventListener('load', () => { previewIndex = -1; updatePresenter(); });
    let previewIndex = -1, previewPlaying = false;
    const previewSend = (action, index = i + 1) => {
      if (frame?.contentWindow && index < model.length) frame.contentWindow.postMessage({ deckPreview: true, action, index }, location.origin === 'null' ? '*' : location.origin);
    };
    function stopPreview() {
      previewPlaying = false;
      if (pr) $('#p-preview-play').textContent = words.play;
      previewSend('final');
    }
    if (pr) {
      $('#p-preview-play').addEventListener('click', () => {
        previewPlaying = !previewPlaying;
        $('#p-preview-play').textContent = previewPlaying ? words.stop : words.play;
        previewSend(previewPlaying ? 'play' : 'final');
      });
      $('#p-preview-final').addEventListener('click', stopPreview);
      addEventListener('message', (e) => {
        if (e.source !== frame.contentWindow || !e.data?.deckPreviewStatus) return;
        $('#p-preview-state').textContent = e.data.text;
        if (e.data.finished) { previewPlaying = false; $('#p-preview-play').textContent = words.play; }
      });
    }
    // ghost: in the presenter window only, the current slide also shows what the next click adds, faintly.
    // DOM builds get .ghost-in / .ghost-out; each scene that still changes gets a second instance rendered at step + 1 on top.
    let ghostOn = true; const ghosts = new Map();
    function ghostScene(host) {
      if (ghosts.has(host)) return ghosts.get(host);
      const el = api.el('div', { class: (host.className + ' deck-ghost').trim(), 'aria-hidden': 'true' }, host.offsetParent || host.parentNode);
      let cfg = {}; try { cfg = host.dataset.config ? JSON.parse(host.dataset.config) : {}; } catch (e) {}
      let inst = null; try { inst = scenes[host.dataset.scene](el, cfg, api); } catch (e) { console.warn('ghost scene', host.dataset.scene, e); }
      const g = { el, inst }; ghosts.set(host, g); return g;
    }
    function updateGhost() {
      $$('.ghost-in, .ghost-out', stage).forEach((n) => n.classList.remove('ghost-in', 'ghost-out'));
      $$('.deck-ghost-cls', stage).forEach((n) => n.remove());
      ghosts.forEach((g) => { g.el.hidden = true; });
      const m = model[i], nx = step + 1;
      if (!presenterMode || !ghostOn || step >= m.steps) return;
      $$('[data-step]', m.el).forEach((n) => {
        if (n.closest('.deck-ghost')) return;
        const a = +n.dataset.step, u = n.dataset.until != null ? +n.dataset.until : Infinity;
        if (a === nx && u > nx) n.classList.add('ghost-in');
        if (u === nx && a <= step) n.classList.add('ghost-out');
      });
      // data-addclass that switches on with the next click: a faint copy in its next state, laid over the element
      $$('[data-addclass]', m.el).forEach((n) => {
        if (n.closest('.deck-ghost')) return;
        const add = n.dataset.addclass.split(/\s+/).map((p) => p.split('@')).filter(([, at]) => +at === nx).map(([cls]) => cls);
        if (!add.length || !n.offsetParent) return;
        const c = n.cloneNode(true);
        c.classList.add(...add, 'deck-ghost', 'deck-ghost-cls'); c.setAttribute('aria-hidden', 'true');
        [c, ...c.querySelectorAll('*')].forEach((d) => {
          if (d.dataset.step != null) { const a = +d.dataset.step, u = d.dataset.until != null ? +d.dataset.until : Infinity; if (!(a <= nx && nx < u)) d.style.visibility = 'hidden'; }
          ['step', 'until', 'addclass', 'scene', 'id'].forEach((k) => delete d.dataset[k]); d.removeAttribute('id');
        });
        Object.assign(c.style, { position: 'absolute', left: n.offsetLeft + 'px', top: n.offsetTop + 'px', width: n.offsetWidth + 'px', height: n.offsetHeight + 'px', right: 'auto', bottom: 'auto', margin: '0' });
        n.offsetParent.appendChild(c);
      });
      $$('[data-scene]', m.el).filter((h) => scenes[h.dataset.scene] && !h.closest('.deck-ghost')).forEach((h, k) => {
        if ((m.scenes[k]?.steps || 0) < nx) return;   // this scene is already complete: its ghost would only double it
        const g = ghostScene(h); if (!g.inst?.render) return;
        Object.assign(g.el.style, { left: h.offsetLeft + 'px', top: h.offsetTop + 'px', width: h.offsetWidth + 'px' });
        g.el.hidden = false;
        g.inst.render({ step: nx, from: nx, k: 1 });
      });
    }
    const t0 = Date.now();
    function updatePresenter() {
      updateGhost();
      if (!presenterMode) return;
      const s = slides[i];
      $('#p-now').textContent = (i + 1) + ' · ' + titleText(s.dataset.title) + (model[i].steps ? `  (schritt ${step}/${model[i].steps})` : '');
      const n = slides[i + 1], clean = (t) => (t || '').replace(/_([A-Za-z0-9])/g, '$1'), left = model[i].steps - step;
      $('#p-next').textContent = n ? words.next + ' · ' + (i + 2) + ' · ' + titleText(n.dataset.title) : words.end;
      $('#p-pending').textContent = left > 0 ? (english ? `${left} ${left === 1 ? 'step' : 'steps'} remaining on this slide` : `noch ${left} ${left === 1 ? 'Klick' : 'Klicks'} auf dieser Folie`) + (ghostOn ? ' · ' + words.ghost : '') : (english ? 'next click: next slide' : 'nächster Klick: neue Folie');
      $('#p-notes').textContent = clean(s.dataset.notes);
      // bridge: where the talk goes next; authored per slide as data-bridge, otherwise the next slide's kicker and title
      const kick = n?.querySelector('.kicker')?.textContent.trim();
      $('#p-bridge').textContent = s.dataset.bridge ? '→ ' + s.dataset.bridge : n ? '→ ' + (kick ? kick + ' · ' : '') + titleText(n.dataset.title) : words.end;
      frame.style.visibility = n ? 'visible' : 'hidden';
      $('#p-preview-play').disabled = !n || !model[i + 1].steps;
      $('#p-preview-final').disabled = !n;
      if (previewIndex !== i + 1) { previewIndex = i + 1; previewPlaying = false; $('#p-preview-play').textContent = words.play; previewSend('final'); }
      if (!n) $('#p-preview-state').textContent = '';
      $('#p-meta').textContent = (s.dataset.sec || '') + (s.hasAttribute('data-optional') ? ' · optional' : '') + (s.dataset.time ? ' · richtzeit ' + s.dataset.time : '');
    }
    setInterval(() => { if (!presenterMode) return; const d = Math.floor((Date.now() - t0) / 1000); $('#p-clock').textContent = String(Math.floor(d / 60)).padStart(2, '0') + ':' + String(d % 60).padStart(2, '0'); }, 1000);
    function setPresenter(on) {
      if (student || preview) return;
      presenterMode = on;
      if (on && !frame.getAttribute('src')) frame.src = location.pathname + '?preview';
      if (!on) stopPreview();
      document.body.classList.toggle('presenter', on);
      if (!on && q.has('presenter')) { q.delete('presenter'); history.replaceState(null, '', location.pathname + (q.toString() ? '?' + q : '') + location.hash); }
      fit(); updatePresenter();
    }
    if (pr) $('#p-exit').addEventListener('click', () => setPresenter(false));
    // windows stay in sync: every navigation is broadcast; incoming positions are applied without echo
    if (channel) channel.onmessage = (e) => { const d = e.data; if (typeof d.i === 'number' && (d.i !== i || d.step !== step)) show(d.i, d.step, { remote: true }); };
    // move by slide ID (for add-ons and hosts); unknown IDs are ignored
    function goto(slideId, st = 0) {
      if (typeof slideId !== 'string') return false;
      const k = ids.indexOf(slideId);
      if (k < 0) return false;
      st = Number.isInteger(st) ? st : 0;
      if (k !== i || st !== step) show(k, st);
      return true;
    }

    // ---------- scene state (since 1.5.0) ----------
    // What the scenes of slide k say about themselves, bounded: one text of at most 600 characters and at most 20 named
    // values (numbers, booleans, short strings). With several reporting scenes, value names carry the scene's name.
    const STATE_KEY = /^[A-Za-z][A-Za-z0-9_]{0,39}$/;
    function slideState(k = i) {
      const hosts = $$('[data-scene]', slides[k]).filter((h) => scenes[h.dataset.scene] && !h.closest('.deck-ghost'));
      const reports = model[k].scenes.map((x, n) => {
        if (typeof x.summarize !== 'function') return null;
        let r = null; try { r = x.summarize(); } catch (e) { console.warn('scene summarize', hosts[n]?.dataset.scene, e); }
        if (!r || typeof r.summary !== 'string' || !r.summary.trim()) return null;
        return { name: hosts[n]?.dataset.scene || 'scene' + n, r };
      }).filter(Boolean);
      const values = {}; let count = 0;
      reports.forEach(({ name, r }) => {
        Object.entries(r.values && typeof r.values === 'object' ? r.values : {}).forEach(([key, v]) => {
          if (count >= 20 || !STATE_KEY.test(key)) return;
          if (typeof v === 'number' ? !Number.isFinite(v) : typeof v === 'string' ? v.length > 120 : typeof v !== 'boolean') return;
          values[reports.length > 1 ? name.replace(/[^A-Za-z0-9_]/g, '_') + '_' + key : key] = v; count++;
        });
      });
      return { slideId: ids[k], step: k === i ? step : 0, summary: reports.map((x) => x.r.summary.trim()).join(' ').slice(0, 600), values };
    }
    let stateTimer = null;
    if (!preview) {
      // a change the user makes to a scene's control (trusted events only), a moment later so the scene has applied it
      ['input', 'change', 'click'].forEach((type) => document.addEventListener(type, (e) => {
        if (!e.isTrusted || !e.target.closest || !e.target.closest('.slide.active [data-scene]')) return;
        clearTimeout(stateTimer); stateTimer = setTimeout(() => emit('scene-input', { slideId: ids[i] }), 400);
      }, true));
    }

    // ---------- keys & clicks ----------
    let jump = '';
    let previewTimer = null;
    if (preview) addEventListener('message', (e) => {
      if (e.source !== parent || !e.data?.deckPreview) return;
      const d = e.data, index = api.clamp(d.index, 0, slides.length - 1);
      clearTimeout(previewTimer);
      const status = (finished) => parent.postMessage({deckPreviewStatus: true, finished, text: words.final + ' · ' + model[index].steps + ' steps'}, location.origin === 'null' ? '*' : location.origin);
      if (d.action === 'final') { document.body.classList.add('static'); show(index, model[index].steps, {instant: true}); status(true); return; }
      if (d.action === 'play') {
        document.body.classList.add('static');
        show(index, 0, {instant: true});
        void stage.offsetHeight; // Commit reset before enabling CSS build transitions.
        document.body.classList.remove('static');
        let at = 0;
        const advance = () => {
          if (at >= model[index].steps) { document.body.classList.add('static'); status(true); return; }
          at++;
          show(index, at);
          parent.postMessage({deckPreviewStatus: true, text: at + ' / ' + model[index].steps}, location.origin === 'null' ? '*' : location.origin);
          const duration = Math.max(0, ...model[index].scenes.map(s => s.dur ? s.dur(at - 1, at) : 900));
          previewTimer = setTimeout(advance, duration + 700);
        };
        previewTimer = setTimeout(advance, 500);
      }
    });
    addEventListener('keydown', (e) => {
      if (preview) return;
      if (e.target.closest && e.target.closest('input, textarea, select')) return;
      const k = e.key;
      if (k === 'ArrowRight' || k === ' ' || k === 'PageDown') { e.preventDefault(); if (e.shiftKey) show(i + 1, 0); else next(); }
      else if (k === 'ArrowLeft' || k === 'PageUp') { e.preventDefault(); if (e.shiftKey) show(i - 1, 0); else prev(); }
      else if (k === 'o') toggleOverview();
      else if (k === 'h' && home) location.href = home;
      else if (k === '?') { e.preventDefault(); toggleHelp(); }
      else if (k === 'p' && !student) setPresenter(!presenterMode);
      else if (k === 'g' && presenterMode) { ghostOn = !ghostOn; updatePresenter(); }
      else if (k === 'P' && !student) window.open(location.pathname + '?presenter' + location.hash, 'presenter-' + (meta.code || ''), 'width=1280,height=760');
      else if (k === 'f') { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(() => {}); }
      else if (k === 'b') document.body.style.opacity = document.body.style.opacity === '0' ? '' : '0';
      else if (k === 'Escape') { if (helpPanel?.classList.contains('show')) toggleHelp(false); else if (ov.classList.contains('show')) ov.classList.remove('show'); else if (presenterMode) setPresenter(false); else if (document.body.style.opacity === '0') document.body.style.opacity = ''; }
      else if (/^[0-9]$/.test(k)) { jump += k; }
      else if (k === 'Enter' && jump) { show(+jump - 1, 0); jump = ''; }
    });
    stage.addEventListener('click', (e) => {
      if (preview) return;
      if (e.target.closest('button, input, select, a, .interactive, [data-scene] .ctl')) return;
      next();
    });

    // ---------- print: every slide, final step ----------
    addEventListener('beforeprint', () => model.forEach((m) => { applyStatic(m, m.steps); renderScenes(m, m.steps, m.steps, 1); }));

    if (!preview) {
      controls = api.el('nav', {id: 'deck-controls', 'aria-label': english ? 'Slide navigation' : 'Foliennavigation'}, document.body);
      const button = (label, text, action) => { const b = api.el('button', {type: 'button', 'aria-label': label, title: label}, controls, text); b.addEventListener('click', action); return b; };
      button(english ? 'Previous step' : 'Vorheriger Schritt', '‹', prev);
      counter = api.el('span', {class: 'deck-counter', 'aria-live': 'polite'}, controls);
      button(english ? 'Next step' : 'Nächster Schritt', '›', next);
      helpButton = button(words.help, '?', () => toggleHelp());
      helpButton.setAttribute('aria-controls', 'deck-shortcuts'); helpButton.setAttribute('aria-expanded', 'false');
      helpPanel = api.el('section', {id: 'deck-shortcuts', role: 'dialog', 'aria-label': words.help, 'aria-hidden': 'true'}, document.body);
      const rows = english ? [['← / →', 'Previous / next step'], ['Shift + ← / →', 'Previous / next slide'], ['O', 'Slide overview'], ['F', 'Fullscreen'], ['B', 'Black screen'], ['number + Enter', 'Jump to slide'], ['?', 'Keyboard shortcuts']] : [['← / →', 'Schritt zurück / weiter'], ['Shift + ← / →', 'Folie zurück / weiter'], ['O', 'Folienübersicht'], ['F', 'Vollbild'], ['B', 'Schwarzblende'], ['Zahl + Enter', 'Zur Folie springen'], ['?', 'Tastaturkürzel']];
      if (!student) rows.push(['P / Shift + P', english ? 'Presenter / separate window' : 'Referentenansicht / zweites Fenster']);
      if (!student) rows.push(['G', english ? 'Presenter: show next click faintly' : 'Referentenansicht: nächsten Klick blass zeigen']);
      if (home) rows.push(['H', words.home]);
      helpPanel.innerHTML = '<h3>' + words.help + '</h3><dl>' + rows.map(([key, meaning]) => '<div><dt><kbd>' + key + '</kbd></dt><dd>' + meaning + '</dd></div>').join('') + '</dl>';
      addEventListener('pointermove', () => controls.classList.remove('quiet'), {passive: true});
      let idle;
      const scheduleIdle = () => { clearTimeout(idle); idle = setTimeout(() => { if (!helpPanel.classList.contains('show')) controls.classList.add('quiet'); }, 2500); };
      addEventListener('pointermove', scheduleIdle, {passive: true}); scheduleIdle();
    }
    function toggleHelp(force) {
      if (!helpPanel) return;
      const open = force ?? !helpPanel.classList.contains('show');
      helpPanel.classList.toggle('show', open); helpPanel.setAttribute('aria-hidden', String(!open));
      helpButton.setAttribute('aria-expanded', String(open)); controls.classList.remove('quiet');
      if (open) helpButton.focus();
    }

    // ---------- start ----------
    const h = (location.hash || '#1').slice(1).split('.');
    slides[0].classList.add('active');
    i = 0; show((+h[0] || 1) - 1, +h[1] || 0, { instant: true });
    if (presenterMode) setPresenter(true);
    deck = { version: VERSION, theme, chrome, mode, ids: ids.slice(), goto, state: slideState, get index() { return i; }, get step() { return step; }, get slideId() { return ids[i]; } };
    window.__lecture = { version: VERSION, theme, mode, show, next, prev, goto, model, ids, state: slideState, get i() { return i; }, get step() { return step; } };
    // add-ons answer 'ready' (e.g. a host bridge announces itself); moves follow from then on
    emit('ready', { slides: ids.length, ids: ids.slice() });
  }

  window.Lecture = { version: VERSION, scene, start, api, on, get deck() { return deck; } };
})();
