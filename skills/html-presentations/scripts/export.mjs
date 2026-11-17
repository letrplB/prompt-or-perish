#!/usr/bin/env node
/* Offline HTML/IMS export. Defaults to a student copy; --presenter retains notes. */
import {readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, rmSync} from 'node:fs';
import {resolve, dirname, join, extname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';

const args = process.argv.slice(2);
const rootFlag = args.indexOf('--deck');
const deck = rootFlag >= 0 ? resolve(args[rootFlag + 1]) : resolve(dirname(fileURLToPath(import.meta.url)), '..');
if (rootFlag >= 0) args.splice(rootFlag, 2);
const spec = args.find(a => !a.startsWith('--'));
if (!spec || !existsSync(join(deck, 'lectures'))) {
  console.error('usage: node tools/export.mjs CODE | A01-A05 | all [--site] [--scorm] [--presenter] [--strict] [--deck PATH]');
  process.exit(2);
}
const available = readdirSync(join(deck, 'lectures')).filter(f => f.endsWith('.html')).map(f => f.slice(0, -5)).sort();
let codes = spec === 'all' ? available : spec.split(',');
const range = spec.match(/^([A-Za-z]+)(\d+)-([A-Za-z]+)(\d+)$/);
if (range) codes = available.filter(c => { const m = c.match(/^([A-Za-z]+)(\d+)$/); return m && m[1] === range[1] && +m[2] >= +range[2] && +m[2] <= +range[4]; });
for (const c of codes) if (!available.includes(c)) throw new Error('unknown deck code: ' + c);
if (!codes.length) throw new Error('no slides selected');
const presenter = args.includes('--presenter'), site = args.includes('--site') || codes.length > 1;
const dist = join(deck, 'dist');
const MIME = {'.woff2':'font/woff2','.woff':'font/woff','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.svg':'image/svg+xml','.gif':'image/gif','.webp':'image/webp','.ico':'image/x-icon'};
const external = url => /^(?:data:|https?:|mailto:|#|javascript:|\/\/)/i.test(url);
const clean = url => decodeURIComponent(url.split(/[?#]/)[0]);
const data = file => 'data:' + (MIME[extname(file).toLowerCase()] || 'application/octet-stream') + ';base64,' + readFileSync(file).toString('base64');
const safeScript = js => js.replace(/<\/script/gi, '<\\/script');
const esc = text => text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;');

function css(file, stack = new Set()) {
  if (stack.has(file)) throw new Error('circular CSS import: ' + file);
  const next = new Set([...stack, file]);
  let text = readFileSync(file, 'utf8');
  text = text.replace(/@import\s+(?:url\()?["']([^"']+)["']\)?\s*;/g, (_, url) => {
    if (external(url)) throw new Error('external CSS import prevents offline export: ' + url);
    return css(resolve(dirname(file), clean(url)), next);
  });
  return text.replace(/url\(\s*(?:"([^"]+)"|'([^']+)'|([^)]*))\s*\)/g, (all, a, b, c) => {
    const url = (a || b || c).trim();
    if (external(url)) {
      if (/^https?:/i.test(url)) throw new Error('external font/image prevents offline export: ' + url);
      return all;
    }
    return 'url("' + data(resolve(dirname(file), clean(url))) + '")';
  });
}
function inline(code) {
  const source = join(deck, 'lectures', code + '.html');
  const base = dirname(source);
  let html = readFileSync(source, 'utf8');
  if (!presenter) html = html.replace(/\sdata-(?:notes|bridge)="[^"]*"/g,'').replace(/<script\b(?=[^>]*\bid=["']speaker-notes["'])[^>]*>[\s\S]*?<\/script>/gi,'');
  html = html.replace(/<!--[\s\S]*?-->/g, '');
  const visible = html.replace(/<style[\s\S]*?<\/style>|<script[\s\S]*?<\/script>/g, ' ').replace(/<[^>]+>/g, ' ');
  const warnings = visible.match(/Quelle klären|Quelle prüfen|Platzhalter|[Pp]laceholder|[Ss]ource to check|⚠|TODO/g) || [];
  if (args.includes('--strict') && warnings.length) throw new Error(code + ': unresolved placeholders: ' + [...new Set(warnings)].join(', '));
  if (warnings.length) console.warn(code + ': visible placeholders: ' + [...new Set(warnings)].join(', '));
  const switches = '<script>window.DECK_STANDALONE=true;window.LECTURE_STUDENT=' + !presenter + ';</script>';
  html = html.replace(/<head([^>]*)>/i, '<head$1>' + switches);
  html = html.replace(/<link\b[^>]*>/gi, tag => {
    const href = tag.match(/href=["']([^"']+)["']/i)?.[1];
    if (!/rel=["']stylesheet["']/i.test(tag)) return /rel=["']preconnect["']/i.test(tag) ? '' : tag;
    if (!href || external(href)) throw new Error('external stylesheet prevents offline export: ' + href);
    return '<style>' + css(resolve(base, clean(href))) + '</style>';
  });
  html = html.replace(/<script\b[^>]*src=["']([^"']+)["'][^>]*>\s*<\/script>/gi, (_, url) => {
    if (external(url)) throw new Error('external script prevents offline export: ' + url);
    let js = readFileSync(resolve(base, clean(url)), 'utf8');
    // Scene image URLs are relative to the HTML document, not their JS file.
    js = js.replace(/(["'])(\.\.\/assets\/[^"'\s]+)\1/g, (_, quote, asset) => quote + data(resolve(base, clean(asset))) + quote);
    return '<script>' + safeScript(js) + '</script>';
  });
  html = html.replace(/(<img\b[^>]*\bsrc=["'])([^"']+)(["'])/gi, (all, a, url, b) => external(url) ? all : a + data(resolve(base, clean(url))) + b);
  return {html, title: html.match(/<title>([^<]+)<\/title>/i)?.[1] || code};
}
const products = codes.map(code => ({code, ...inline(code)})); // Validate before writing.
mkdirSync(dist, {recursive: true});
const output = site ? join(dist, 'site') : dist;
if (site) { rmSync(output, {recursive:true, force:true}); mkdirSync(join(output,'lectures'),{recursive:true}); }
for (const {code, html, title} of products) {
  writeFileSync(join(output, site ? 'lectures' : '', code + '.html'), html);
  if (args.includes('--scorm')) {
    const work = join(dist, code + '-scorm');
    rmSync(work,{recursive:true,force:true}); mkdirSync(work);
    const shim = '<script>(function(){try{var w=window,a=null;for(var i=0;i<10&&w;i++){if(w.API){a=w.API;break;}if(w===w.parent)break;w=w.parent;}if(!a&&window.opener)a=window.opener.API;if(a){a.LMSInitialize("");a.LMSSetValue("cmi.core.lesson_status","completed");a.LMSCommit("");addEventListener("pagehide",function(){a.LMSFinish("");});}}catch(e){}})();</script>';
    writeFileSync(join(work,'index.html'), html.replace('</body>',shim+'</body>'));
    writeFileSync(join(work,'imsmanifest.xml'), '<?xml version="1.0" encoding="UTF-8"?><manifest identifier="deck-' + esc(code) + '" version="1.0" xmlns="http://www.imsproject.org/xsd/imscp_rootv1p1p2" xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2"><metadata><schema>ADL SCORM</schema><schemaversion>1.2</schemaversion></metadata><organizations default="org"><organization identifier="org"><title>' + esc(title) + '</title><item identifier="item" identifierref="res"><title>' + esc(title) + '</title></item></organization></organizations><resources><resource identifier="res" type="webcontent" adlcp:scormtype="sco" href="index.html"><file href="index.html"/></resource></resources></manifest>');
    const zip=join(dist,code+'-scorm.zip'); rmSync(zip,{force:true}); execFileSync('zip',['-qrX',zip,'.'],{cwd:work}); rmSync(work,{recursive:true});
  }
  console.log(code + ': exported ' + (presenter ? 'with presenter notes' : 'student copy without notes'));
}
if (site) {
  const links = products.map(p => '<li><a href="lectures/' + esc(p.code) + '.html">' + esc(p.title) + '</a></li>').join('');
  writeFileSync(join(output,'index.html'),'<!doctype html><meta charset="utf-8"><title>Presentations</title><style>body{font:20px/1.7 system-ui;max-width:900px;margin:60px auto;padding:24px}a{color:inherit}</style><h1>Presentations</h1><ul>'+links+'</ul>');
  const zip=join(dist,'site.zip'); rmSync(zip,{force:true}); execFileSync('zip',['-qrX',zip,'.'],{cwd:output});
}
