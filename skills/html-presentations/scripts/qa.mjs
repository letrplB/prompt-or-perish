#!/usr/bin/env node
/* qa.mjs — headless QA for one lecture file.
 *
 *   node tools/qa.mjs L03                 every slide at its final step → qa-out/L03/NN.jpg + report.json
 *   node tools/qa.mjs L03 --slides 4,7    only these slides (1-based)
 *   node tools/qa.mjs L03 --steps         also every intermediate step (NN-s.jpg) + empty-step check (click without visible change)
 *                                         + jump-step check (a scene animation replays or jumps on a click that is not its own)
 *   node tools/qa.mjs L03 --png           PNG instead of JPEG
 *   node tools/qa.mjs L03 --sheet         also contact sheets qa-out/L03/sheet-K.jpg (16 slides each, for review)
 *   node tools/qa.mjs L03 --sheet-only    contact sheets from existing screenshots, no new shots
 *
 * Needs the static server on :8792 (python3 -m http.server 8792 --directory deck), or DECK_URL="file://$PWD" from deck/.
 * Seminar recaps (S01…) also get "dense" (> 60 visible words outside scenes) and "small-text" (HTML text < 22 px,
 * SVG text < 18 px rendered; exempt: .kicker and the SDK label components .tag .lbl .ctl th, sub/sup by their parent, [data-allow-small]).
 * Reports: console errors/warnings, page exceptions, elements outside the stage or in the chrome zone,
 * overlapping text boxes, hyphen-minus before digits, decimal points in numbers, unknown scenes.
 * Warnings are hints; judge them against the screenshot.
 */
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync, rmSync, mkdtempSync, readFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const code = args[0];
if (!code) { console.error('usage: node tools/qa.mjs L03 [--slides 1,2] [--steps] [--png]'); process.exit(2); }
const only = args.includes('--slides') ? args[args.indexOf('--slides') + 1].split(',').map(Number) : null;
const allSteps = args.includes('--steps');
const fmt = args.includes('--png') ? 'png' : 'jpeg';
const sheet = args.includes('--sheet') || args.includes('--sheet-only');
const sheetOnly = args.includes('--sheet-only');
const base = process.env.DECK_URL || 'http://localhost:8792';
const out = process.env.QA_OUT || join(here, '..', 'qa-out', code);
mkdirSync(out, { recursive: true });

const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const prof = mkdtempSync(join(tmpdir(), 'qa-chrome-'));
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${prof}`,
  '--window-size=1920,1080', '--hide-scrollbars', '--no-first-run', '--no-default-browser-check', '--disable-gpu', 'about:blank'],
  { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const cleanup = () => { try { chrome.kill('SIGKILL'); } catch {} try { rmSync(prof, { recursive: true, force: true }); } catch {} };
process.on('exit', cleanup);

let targets, port;
for (let t = 0; t < 100; t++) {
  try { if (!port && existsSync(join(prof, 'DevToolsActivePort'))) port = +readFileSync(join(prof, 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch {}
  if (!port) { await sleep(150); continue; }
  try { targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); if (targets.length) break; } catch {}
  await sleep(200);
}
const page = targets.find((t) => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r, { once: true }));
let id = 0; const pending = new Map(); const logs = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.rej(new Error(m.error.message)) : p.res(m.result); return; }
  if (m.method === 'Runtime.consoleAPICalled' && ['error', 'warning', 'warn'].includes(m.params.type))
    logs.push({ kind: 'console.' + m.params.type, text: m.params.args.map((a) => a.value ?? a.description ?? '').join(' ') });
  if (m.method === 'Runtime.exceptionThrown') logs.push({ kind: 'exception', text: m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text });
  if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error' && !/favicon/.test(m.params.entry.url || '')) logs.push({ kind: 'log.error', text: m.params.entry.text + ' ' + (m.params.entry.url || '') });
});
const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej }); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };

await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });

async function makeSheets() {
  const { readdirSync } = await import('node:fs');
  const files = readdirSync(out).filter((f) => /^\d\d\.(jpg|png)$/.test(f)).sort();
  const per = 16, cols = 4;
  let k = 0;
  for (let a = 0; a < files.length; a += per, k++) {
    const chunk = files.slice(a, a + per);
    const html = `<!doctype html><meta charset=utf-8><style>body{margin:0;background:#000;width:1920px;display:grid;grid-template-columns:repeat(${cols},480px)}
      div{position:relative;width:480px;height:270px;outline:1px solid #333}img{width:480px;height:270px;display:block}
      b{position:absolute;right:4px;bottom:3px;font:bold 22px monospace;color:#000;background:#d29c3e;padding:0 5px}</style>` +
      chunk.map((f) => `<div><img src="${f}"><b>${f.slice(0, 2)}</b></div>`).join('');
    const hp = join(out, `sheet-${k + 1}.html`); writeFileSync(hp, html);
    await send('Page.navigate', { url: 'file://' + hp }); await sleep(700);
    const shot = await send('Page.captureScreenshot', { format: 'jpeg', quality: 80, clip: { x: 0, y: 0, width: 1920, height: 270 * Math.ceil(chunk.length / cols), scale: 1 } });
    writeFileSync(join(out, `sheet-${k + 1}.jpg`), Buffer.from(shot.data, 'base64')); rmSync(hp);
  }
  console.log(`${k} contact sheet(s) → ${out}/sheet-*.jpg`);
}
if (sheetOnly) { await makeSheets(); ws.close(); cleanup(); process.exit(0); }

await send('Page.navigate', { url: `${base}/lectures/${code}.html?static#1` });
for (let t = 0; t < 100; t++) { if (await ev('!!window.__lecture').catch(() => false)) break; await sleep(100); }
if (!(await ev('!!window.__lecture').catch(() => false))) { console.error('engine did not start'); console.error(JSON.stringify(logs, null, 1)); process.exit(1); }
await ev('document.fonts.ready.then(() => true)');
await sleep(400);

// in-page checks for the active slide
const CHECK = `(() => {
  const W = 1920, H = 1080, warn = [];
  const s = document.querySelector('.slide.active');
  const vis = (n) => { const cs = getComputedStyle(n); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < 0.05) return false;
    let p = n.parentElement; while (p && p !== s) { const c = getComputedStyle(p); if (c.display === 'none' || c.visibility === 'hidden' || +c.opacity < 0.05) return false; p = p.parentElement; } return true; };
  const label = (n) => (n.tagName.toLowerCase() + (n.className && typeof n.className === 'string' ? '.' + n.className.trim().split(/\\s+/).join('.') : '') + ' "' + (n.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 50) + '"');
  // A step element without its own box (display: contents) ignores opacity: the click does nothing visible.
  for (const n of s.querySelectorAll('[data-step]')) if (getComputedStyle(n).display === 'contents') warn.push({ type: 'dead-step', el: label(n) });
  const boxes = [];
  for (const n of s.querySelectorAll('*')) {
    if (n.closest('.chrome')) continue;
    if (!vis(n)) continue;
    const r = n.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    const direct = [...n.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim());
    const isText = direct && (n instanceof SVGTextElement || !['inline', 'contents'].includes(getComputedStyle(n).display) || n.parentElement.closest('svg') == null && getComputedStyle(n).display !== 'inline');
    if (direct || n instanceof SVGTextElement) {
      if (r.left < -2 || r.top < -2 || r.right > W + 2 || r.bottom > H + 2) warn.push({ type: 'outside-stage', el: label(n), rect: [r.left, r.top, r.right, r.bottom].map(Math.round) });
      else if ((r.bottom > H - 50 || r.top < 50) && !n.closest('[data-allow-edge]')) warn.push({ type: 'chrome-zone', el: label(n), rect: [r.left, r.top, r.right, r.bottom].map(Math.round) });
    }
    if (n instanceof SVGTextElement || (direct && getComputedStyle(n).display !== 'inline' && !n.closest('svg'))) {
      if (!n.closest('svg text') || n instanceof SVGTextElement) boxes.push({ n, r });
    }
    if (!n.closest('svg') && direct && ['auto', 'hidden', 'scroll', 'clip'].includes(getComputedStyle(n).overflowY) && n.scrollHeight > n.clientHeight + 3)
      warn.push({ type: 'clipped-text', el: label(n) });
  }
  // pairwise overlap of text boxes (ignore nesting)
  for (let a = 0; a < boxes.length; a++) for (let b = a + 1; b < boxes.length; b++) {
    const A = boxes[a], B = boxes[b];
    if (A.n.contains(B.n) || B.n.contains(A.n)) continue;
    const ix = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left), iy = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
    if (ix <= 2 || iy <= 2) continue;
    const small = Math.min(A.r.width * A.r.height, B.r.width * B.r.height);
    if (ix * iy > 0.18 * small) warn.push({ type: 'text-overlap', a: label(A.n), b: label(B.n), frac: +(ix * iy / small).toFixed(2) });
  }
  // typography
  const walker = document.createTreeWalker(s, NodeFilter.SHOW_TEXT);
  let t; const txt = [];
  while ((t = walker.nextNode())) { if (t.parentElement.closest('.chrome, script, style')) continue; if (!vis(t.parentElement)) continue; txt.push(t.textContent); }
  const all = txt.join(' ');
  const hy = all.match(/(^|[\\s(=≈<>~\\[])-\\d[\\d,]*/g); if (hy) warn.push({ type: 'hyphen-minus', hits: [...new Set(hy)].slice(0, 6) });
  const dp = all.replace(/GK\s*[\d.]+/g, '').match(/\\b\\d+\\.\\d+\\b/g); if (dp && document.documentElement.lang.startsWith('de')) warn.push({ type: 'decimal-point', hits: [...new Set(dp)].slice(0, 6) });
  const un = [...s.querySelectorAll('[data-scene]')].map((x) => x.dataset.scene).filter((x) => !window.__sceneNames || !window.__sceneNames.includes(x));
  // density (seminar recaps): visible words outside / inside scenes, and rendered text below 22 px
  const words = { body: 0, scene: 0 }, small = [];
  const w2 = document.createTreeWalker(s, NodeFilter.SHOW_TEXT);
  while ((t = w2.nextNode())) {
    const p = t.parentElement; if (p.closest('.chrome, .kicker, script, style') || !vis(p) || !t.textContent.trim()) continue;
    words[p.closest('[data-scene]') ? 'scene' : 'body'] += t.textContent.trim().split(/\\s+/).length;
    if (p.closest('[data-allow-small], .tag, .lbl, .ctl, .tab th, .herleitung .was, .quelle')) continue;   // SDK label components keep their design size
    const svg = p.closest('svg'), base = p.closest('sub, sup') ? (p.closest('sub, sup').parentElement || p) : p;
    const isScript = !svg && base !== p, el = svg ? (p.closest('text') || p) : (isScript ? base : p);
    const fs = parseFloat(getComputedStyle(el).fontSize) * (svg && el.getScreenCTM ? el.getScreenCTM().a : 1);
    if (svg && (p.closest('tspan[baseline-shift], tspan[dy]') && p.closest('text') !== p)) continue;   // SVG sub/superscript runs
    if (fs < (svg ? 17.5 : 21.5)) small.push(Math.round(fs) + 'px "' + t.textContent.trim().slice(0, 30) + '"');
  }
  if (${/^S\d/.test(code)}) {
    if (words.body > 60) warn.push({ type: 'dense', hits: [words.body + ' words outside scenes (max 60)'] });
    if (small.length) warn.push({ type: 'small-text', hits: [...new Set(small)].slice(0, 6).concat(small.length > 6 ? ['… ' + small.length + ' total'] : []) });
  }
  return { title: s.dataset.title, optional: s.hasAttribute('data-optional'), words, warn };
})()`;

const n = await ev('window.__lecture.model.length');
const steps = await ev('window.__lecture.model.map(m => m.steps)');
const report = { code, slides: n, steps, logs: [], perSlide: [] };
const idx = only ? only.map((x) => x - 1) : [...Array(n).keys()];
if (!only) { const { readdirSync } = await import('node:fs'); for (const f of readdirSync(out)) if (/^\d\d(-\d+)?\.(jpg|png)$|^sheet-\d+\.jpg$/.test(f)) rmSync(join(out, f)); }   // full run: drop stale shots
for (const i of idx) {
  const shots = allSteps ? [...Array(steps[i] + 1).keys()] : [steps[i]];
  let res, prevPix = null; const empty = [];
  for (const st of shots) {
    await ev(`window.__lecture.show(${i}, ${st}, { instant: true })`);
    await sleep(180);
    if (st === steps[i]) res = await ev(CHECK);
    if (allSteps) {   // empty click: the slide body (chrome and progress bar excluded) is pixel-identical to the step before
      const grab = async () => (await send('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 52, width: 1920, height: 976, scale: 0.5 } })).data;
      let pix = await grab();
      if (prevPix !== null && pix === prevPix) { await sleep(900); pix = await grab(); }   // slow render under load: look again before flagging
      if (prevPix !== null && pix === prevPix) empty.push(st);
      prevPix = pix;
    }
    const shot = await send('Page.captureScreenshot', { format: fmt, quality: fmt === 'jpeg' ? 72 : undefined, clip: { x: 0, y: 0, width: 1920, height: 1080, scale: 1 } });
    const name = String(i + 1).padStart(2, '0') + (allSteps && st !== steps[i] ? `-${st}` : '') + (fmt === 'png' ? '.png' : '.jpg');
    writeFileSync(join(out, name), Buffer.from(shot.data, 'base64'));
  }
  if (empty.length) res.warn.push({ type: 'empty-step', hits: empty.map((x) => `click ${x} changes nothing`) });
  if (allSteps) {   // continuity: the first frame of every transition (k = 0) must equal the picture before the click, forward and backward; otherwise the animation replays or jumps
    const jumps = await ev(`(() => { const m = window.__lecture.model[${i}]; if (!m.scenes.length) return [];
      const hosts = [...m.el.querySelectorAll('[data-scene]')], snaps = () => hosts.map((h) => h.innerHTML), R = (a) => m.scenes.forEach((x) => x.render && x.render(a)), bad = [];
      for (let s = 1; s <= m.steps; s++) {
        // a clean switch (k=0 already equals k=1) is fine; an animation must start from the previous picture
        const test = (prev, to, from, dir) => { R({ step: prev, from: prev, k: 1 }); const a = snaps(); R({ step: to, from, k: 0 }); const b0 = snaps(); R({ step: to, from, k: 1 }); const b1 = snaps();
          hosts.forEach((h, j) => { if (b0[j] !== a[j] && b0[j] !== b1[j]) bad.push(h.dataset.scene + ' click ' + s + ' ' + dir + (b1[j] === a[j] ? ': replays an animation that belongs to another click' : ': jumps, then animates')); }); };
        test(s - 1, s, s - 1, 'vorwärts'); test(s, s - 1, s, 'rückwärts');
      }
      R({ step: ${steps[i]}, from: ${steps[i]}, k: 1 }); return bad; })()`);
    if (jumps.length) res.warn.push({ type: 'jump-step', hits: jumps });
  }
  report.perSlide.push({ slide: i + 1, steps: steps[i], ...res });
}
report.logs = logs;
writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 1));

// summary
const nWarn = report.perSlide.reduce((a, s) => a + s.warn.length, 0);
console.log(`${code}: ${n} slides, ${steps.reduce((a, b) => a + b, 0)} steps · ${logs.length} console/exception entries · ${nWarn} layout/typography warnings`);
for (const l of logs) console.log(`  [${l.kind}] ${l.text.split('\n')[0]}`);
for (const s of report.perSlide) for (const w of s.warn)
  console.log(`  #${String(s.slide).padStart(2, '0')} ${w.type}: ${w.el || w.a || ''}${w.b ? ' ×× ' + w.b + ' (' + w.frac + ')' : ''}${w.hits ? ' ' + w.hits.join(' | ') : ''}${w.rect ? ' ' + w.rect.join(',') : ''}`);
console.log(`screenshots → ${out}`);
if (sheet) await makeSheets();
ws.close(); cleanup(); process.exit(0);
