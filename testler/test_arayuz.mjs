import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const oku = a => readFileSync(new URL('../web/' + a, import.meta.url), 'utf8').replace(/\r?\n/g, '\n');
const EMOJI = /[\u{1F000}-\u{1FFFF}\u{2600}-\u{27BF}️]/u;

test('arayüz kaynaklarında emoji yok (bazı sistemlerde tofu çıkar), rozetler SVG', () => {
  for (const d of ['ofis.js', 'sahne.js', 'sema.js', 'takvim.js', 'index.html', 'kip.js']) assert.ok(!EMOJI.test(oku(d)), d);
  assert.match(oku('ofis.js'), /createElementNS\(SVG_AD, 'svg'\)/);
});

test('eski saat hapı panel kipinde gerçekten gizlenir: hidden kuralı display:flex hapı ezer', () => {
  const html = oku('index.html');
  assert.match(html, /\[hidden\]\{display:none !important\}/);
  assert.match(oku('ofis.js'), /if \(!eskiSaatGorunur\(PANEL\)\) \$\('saat'\)\.hidden = true;/);
  assert.match(html, /id="saat"/);
});

test('dar ekran (<=600px): sahne tam genişlik, sağ panel altta, şerit sarılır', () => {
  const m = oku('index.html').match(/@media \(max-width:600px\)\{([\s\S]*?)\n  \}\n/);
  assert.ok(m);
  assert.match(m[1], /#sahne,#sema,#takvim\{right:0;bottom:var\(--alt-panel\)\}/);
  assert.match(m[1], /aside\{left:0;right:0;top:auto;bottom:0;width:100%/);
  assert.match(m[1], /header\{right:0;flex-wrap:wrap/);
  assert.match(m[1], /\.model-etiketi\{display:none!important\}/);   // model hapları dar ekranda yığılır
});
