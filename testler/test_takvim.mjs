import test from 'node:test';
import assert from 'node:assert/strict';
import { bekleyenler, takvimBol, vaktiGecmis, sonucTuru } from '../web/takvim.js';

// sahte zaman: yerel saatle 8 Aralık 2026, 14:00
const SIMDI = new Date(2026, 11, 8, 14, 0).getTime();
const iso = (gun, saat, dk = 0) => new Date(2026, 11, gun, saat, dk).toISOString();
const kayit = (id, ek = {}) => ({ id, baslik: id, etkin: true, sonraki: null, son: null, ...ek });
const kimlikler = l => l.map(x => x.kayit.id);

test('bekleme odası: yalnız önümüzdeki 24 saatin etkin işleri, en yakını önde', () => {
  const l = bekleyenler([
    kayit('yarin-sabah', { sonraki: iso(9, 9) }),
    kayit('aksam', { sonraki: iso(8, 23) }),
    kayit('tam-24', { sonraki: iso(9, 14) }),
    kayit('24ten-sonra', { sonraki: iso(9, 14, 1) }),
    kayit('gecmis', { sonraki: iso(8, 13, 59) }),
    kayit('tam-simdi', { sonraki: iso(8, 14) }),
    kayit('kapali', { sonraki: iso(8, 15), etkin: false }),
    kayit('saatsiz'),
    kayit('bozuk', { sonraki: 'yarın' }),
    null,
  ], SIMDI);
  assert.deepEqual(kimlikler(l), ['aksam', 'yarin-sabah', 'tam-24']);
});

test('bekleme odası: liste yoksa ya da bozuksa boş', () => {
  for (const x of [undefined, null, {}, 'x']) assert.deepEqual(bekleyenler(x, SIMDI), []);
});

test('çizelge: bugün, yarın, sonraki günler, saati bilinmeyen, devre dışı ve son 12 saat', () => {
  const b = takvimBol([
    kayit('bugun', { sonraki: iso(8, 18), son: iso(8, 6) }),
    kayit('gecikmis', { sonraki: iso(8, 9) }),
    kayit('yarin', { sonraki: iso(9, 8) }),
    kayit('haftaya', { sonraki: iso(15, 8) }),
    kayit('saatsiz'),
    kayit('kapali', { etkin: false, sonraki: iso(8, 18) }),
    kayit('bitti', { son: iso(8, 3), sonuc: 'tamam' }),
    kayit('13-saat-once', { son: iso(8, 1) }),
  ], SIMDI);
  assert.deepEqual(kimlikler(b.bugun), ['gecikmis', 'bugun']);
  assert.equal(b.bugun[0].gecikti, true);
  assert.deepEqual(kimlikler(b.yarin), ['yarin']);
  assert.deepEqual(kimlikler(b.ileri), ['haftaya']);
  assert.deepEqual(kimlikler(b.gecmis), ['bitti', 'bugun']);
  assert.deepEqual(kimlikler(b.saatsiz).sort(), ['13-saat-once', 'saatsiz']);
  assert.deepEqual(kimlikler(b.kapali), ['kapali']);
});

test('tek seferlik, vakti geçmiş ve çalışmamış iş: ne bekleme odasında ne yaklaşanlarda', () => {
  const tek = (id, ek) => kayit(id, { tekrar: 'bir kez', ...ek });
  const liste = [
    tek('1-saat-once', { sonraki: iso(8, 13) }),
    tek('13-saat-once', { sonraki: iso(8, 1) }),
    tek('gunler-once', { sonraki: iso(1, 9) }),
    tek('eski-calismis', { sonraki: iso(8, 10), son: iso(7, 10) }),
    tek('calisti', { sonraki: iso(8, 11), son: iso(8, 11, 1) }),
    tek('ileride', { sonraki: iso(8, 15) }),
  ];
  assert.deepEqual(kimlikler(bekleyenler(liste, SIMDI)), ['ileride']);
  const b = takvimBol(liste, SIMDI);
  assert.deepEqual(kimlikler(b.kacan), ['eski-calismis', '1-saat-once']);
  assert.deepEqual(kimlikler(b.bugun), ['ileride']);
  assert.deepEqual(kimlikler(b.gecmis), ['calisti']);
  assert.deepEqual([...b.yarin, ...b.ileri, ...b.saatsiz, ...b.kapali], []);
  assert.equal(vaktiGecmis(liste[0], SIMDI), true);
  assert.equal(vaktiGecmis(liste[4], SIMDI), false);
});

test('sonuç rengi: hata ve başarı ayrılır', () => {
  assert.equal(sonucTuru('hata (kod 1)'), 'hata');
  assert.equal(sonucTuru('hata: kota'), 'hata');
  assert.equal(sonucTuru('başarılı'), 'iyi');
  assert.equal(sonucTuru('çalışıyor'), '');
  assert.equal(sonucTuru(null), '');
});
