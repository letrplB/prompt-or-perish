/* plot.js — minimal SVG chart helper shared by all scenes. */
(function () {
  // tick labels: the deck language's decimal mark (de: comma, en: point) and a true minus
  const comma = (() => { try { return new Intl.NumberFormat(document.documentElement.lang || 'en').format(1.5).includes(','); } catch (e) { return false; } })();
  const tick = (v) => { const t = String(v).replace(/^-/, '−'); return comma ? t.replace('.', ',') : t; };
  const { svg } = Lecture.api;

  function plot(parent, o) {
    const W = o.W, H = o.H, m = Object.assign({ l: 90, r: 30, t: 30, b: 80 }, o.m || {});
    const root = svg('svg', { class: 'chart', viewBox: `0 0 ${W} ${H}`, width: W, height: H }, parent);
    let [x0, x1] = o.x, [y0, y1] = o.y;
    const sx = (v) => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r);
    const sy = (v) => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b);
    const cid = 'clip' + Math.random().toString(36).slice(2, 9);
    const cp = svg('clipPath', { id: cid }, svg('defs', {}, root));
    const clipRect = svg('rect', {}, cp);
    const gGrid = svg('g', {}, root), gAx = svg('g', {}, root), gData = svg('g', { 'clip-path': `url(#${cid})` }, root), gTop = svg('g', {}, root);
    function setClip() { clipRect.setAttribute('x', m.l); clipRect.setAttribute('y', m.t - 6); clipRect.setAttribute('width', W - m.l - m.r + 6); clipRect.setAttribute('height', H - m.t - m.b + 12); }
    setClip();

    function axes(opt = {}) {
      gGrid.innerHTML = ''; gAx.innerHTML = '';
      (opt.yticks || []).forEach((v) => {
        svg('line', { x1: sx(x0), x2: sx(x1), y1: sy(v), y2: sy(v), class: 'grid' + (opt.seven && v === 7 ? ' seven' : '') }, gGrid);
        svg('text', { x: m.l - 16, y: sy(v) + 6, 'text-anchor': 'end' }, gAx).textContent = opt.yfmt ? opt.yfmt(v) : tick(v);
      });
      (opt.xticks || []).forEach((v) => {
        svg('line', { x1: sx(v), x2: sx(v), y1: sy(y0), y2: sy(y0) + 8, class: 'ax' }, gAx);
        svg('text', { x: sx(v), y: sy(y0) + 32, 'text-anchor': 'middle' }, gAx).textContent = opt.xfmt ? opt.xfmt(v) : tick(v);
      });
      svg('line', { x1: sx(x0), x2: sx(x1), y1: sy(y0), y2: sy(y0), class: 'ax' }, gAx);
      svg('line', { x1: sx(x0), x2: sx(x0), y1: sy(y0), y2: sy(y1), class: 'ax' }, gAx);
      if (opt.xlabel) stext(svg('text', { x: sx(x1), y: sy(y0) + 66, 'text-anchor': 'end' }, gAx), opt.xlabel);
      if (opt.ylabel) stext(svg('text', { x: m.l - (document.documentElement.dataset.deckTheme === 'neutral' ? 56 : 16), y: m.t - (document.documentElement.dataset.deckTheme === 'neutral' ? 30 : 19), 'text-anchor': document.documentElement.dataset.deckTheme === 'neutral' ? 'start' : 'end' }, gAx), opt.ylabel);   // above the top tick label, left of the axis
    }
    // points [[x,y],...] → path, clipped to the plot box vertically
    function d(pts) {
      let s = '';
      pts.forEach(([x, y], k) => { const Y = Math.max(y0 - 0.3 * (y1 - y0), Math.min(y1 + 0.3 * (y1 - y0), y)); s += (k ? 'L' : 'M') + sx(x).toFixed(1) + ' ' + sy(Y).toFixed(1); });
      return s;
    }
    function sample(fn, a, b, n = 400) { const out = []; for (let k = 0; k <= n; k++) { const x = a + (b - a) * k / n; out.push([x, fn(x)]); } return out; }
    function setRange(x, y) { [x0, x1] = x; [y0, y1] = y; }
    return { root, sx, sy, axes, d, sample, setRange, gGrid, gAx, gData, gTop, m, W, H, get x0() { return x0; }, get x1() { return x1; }, get y0() { return y0; }, get y1() { return y1; } };
  }

  // dense V-grid for titration curves: fine near the equivalence points so the jump is drawn exactly
  function titrationGrid(vmax, eqs = []) {
    const s = new Set();
    for (let v = 0; v <= vmax + 1e-9; v += 0.05) s.add(+v.toFixed(3));
    eqs.forEach((e) => { for (let v = e - 0.6; v <= e + 0.6; v += 0.004) if (v >= 0 && v <= vmax) s.add(+v.toFixed(4)); });
    return [...s].sort((a, b) => a - b);
  }


  // text with _X / _{..} subscripts and ^X / ^{..} superscripts → tspans (SVG has no <sub>)
  function stext(node, str) {
    node.textContent = '';
    const parts = String(str).split(/(_\{[^}]*\}|_[A-Za-z0-9]|\^\{[^}]*\}|\^[A-Za-z0-9+−-])/);
    parts.forEach((s) => {
      if (!s) return;
      const sub = s[0] === '_', sup = s[0] === '^';
      if (!sub && !sup) { node.appendChild(document.createTextNode(s)); return; }
      const body = s[1] === '{' ? s.slice(2, -1) : s.slice(1);
      const t = document.createElementNS('http://www.w3.org/2000/svg', 'tspan');
      t.setAttribute('baseline-shift', sub ? 'sub' : 'super'); t.setAttribute('font-size', '72%');
      t.textContent = body; node.appendChild(t);
    });
    return node;
  }
  function label(parent, attrs, str) { return stext(svg('text', attrs, parent), str); }

  Lecture.api.plot = plot;
  Lecture.api.stext = stext;
  Lecture.api.label = label;
  Lecture.api.titrationGrid = titrationGrid;
})();
