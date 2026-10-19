// Inlines assets/site.css + assets/chrome.css into index.html so the homepage has no
// render-blocking stylesheet requests. Safe to re-run: it replaces the region between markers.
// Other pages keep using the linked stylesheets (they benefit from browser caching).
import { readFileSync, writeFileSync } from 'node:fs';

const PAGE = new URL('../index.html', import.meta.url);
const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

const minify = (css) =>
  css
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/url\((['"]?)img\//g, 'url($1/assets/img/') // page lives at /, CSS lived in /assets/
    .replace(/\s+/g, ' ')
    .replace(/\s*([{};])\s*/g, '$1')
    .replace(/,\s+/g, ',')
    .trim();

const css = minify(read('../assets/site.css')) + minify(read('../assets/chrome.css'));
const block = `<!--CSS:START--><style id="inline-css">${css}</style><!--CSS:END-->`;

let html = readFileSync(PAGE, 'utf8');
const region = /<!--CSS:START-->[\s\S]*?<!--CSS:END-->/;
if (region.test(html)) {
  html = html.replace(region, () => block);
} else {
  const links = /[ \t]*<link rel="stylesheet" href="assets\/site\.css\?v=\w+">\s*\n[ \t]*<link rel="stylesheet" href="\/assets\/chrome\.css\?v=\w+">/;
  if (!links.test(html)) throw new Error('stylesheet links not found in index.html');
  html = html.replace(links, () => `  ${block}`);
}
writeFileSync(PAGE, html);
console.log(`inlined ${(css.length / 1024).toFixed(1)} KiB of CSS into index.html`);
