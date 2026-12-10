import test from 'node:test';
import assert from 'node:assert/strict';
import { ilerlemeKisa, ilerlemeSatirlari, yuzdeDegeri, cubukluMu, baslamasina, sureKisa, asamaIzi, ilerlemeTam, balonBoy, balonYazi, BALON_BOY, belirsizMu, seritMi } from '../web/ilerleme.js';

const adim = (ek = {}) => ({ basladi: '2026-12-09T10:00:00', ilerleme: { tip: 'adim', biten: 3, toplam: 7, yuzde: 42, su_an: 'kare denetimi', metin: '3/7 · şu an: kare denetimi',
  asama: 'denetim', alt_acilan: 3, alt_biten: 2, alt_calisan: 1, gecen_dk: 12, ...ek } });

test('adım çubuğu: biten/toplam ve şu an', () => {
  assert.equal(ilerlemeKisa(adim()), '3/7 · kare denetimi');
  assert.equal(yuzdeDegeri(adim()), 42);
  assert.equal(yuzdeDegeri(adim({ yuzde: 120 })), 95);
  assert.ok(cubukluMu(adim()));
});
test('süre tahmini yalnız ikincil yazı; verisi yoksa hiç yok', () => {
  assert.equal(ilerlemeKisa(adim({ sure_metin: '~8 dk' })), '3/7 · kare denetimi');  // kartta yer yemez
  assert.ok(ilerlemeTam(adim({ sure_metin: '~8 dk' })).includes('~8 dk'));
  assert.ok(!ilerlemeKisa(adim()).includes('~'));
  assert.ok(!ilerlemeSatirlari(adim()).some(([a]) => a === 'Süre tahmini'));
});
test('uzun madde adı kartta kısalır, çubuk başlığında tam metin', () => {
  const a = adim({ su_an: 'a'.repeat(60) });
  assert.ok(ilerlemeKisa(a).length < 40);
  assert.ok(ilerlemeTam(a).includes('alt ajan 2/3 bitti'));
});
test('görev listesi yok: aşama sırası çubuğu (n/5), uydurma süre yok', () => {
  const a = { durum: 'calisiyor', ilerleme: { tip: 'asama', asama: 'test', asama_no: 3, gecen_dk: 9, metin: 'aşama 3/5 · test' } };
  assert.equal(yuzdeDegeri(a), 60);
  assert.equal(cubukluMu(a), true);
  assert.equal(belirsizMu(a), false);
  assert.equal(ilerlemeKisa(a), 'aşama 3/5 · test');
  assert.equal(balonYazi(a, 'tam'), 'aşama 3/5 · test');
  assert.equal(balonYazi(a, 'kisa'), '3/5');
  assert.equal(balonYazi(a, 'mini'), '');
  assert.deepEqual(ilerlemeSatirlari(a).map(([k]) => k), ['Aşama', 'Süre']);
  assert.equal(yuzdeDegeri({ ilerleme: { tip: 'asama', asama: 'commit/canlı' } }), 95);
});
test('ne liste ne aşama: çalışıyorsa yüzdesiz akan şerit, bekleyende yok', () => {
  const a = { durum: 'calisiyor', ilerleme: { tip: 'sure', gecen_dk: 12, metin: 'süre: 12 dk' } };
  assert.equal(yuzdeDegeri(a), null);
  assert.equal(belirsizMu(a), true);
  assert.equal(seritMi(a), true);
  assert.equal(belirsizMu({ ...a, durum: 'bekliyor' }), false);
  assert.equal(belirsizMu({ ...a, durum: 'bosta' }), false);
  assert.equal(ilerlemeKisa(a), 'süre: 12 dk');
  assert.deepEqual(ilerlemeSatirlari(a), [['Süre', '12 dk']]);
  assert.equal(balonBoy('tam', a)[1], BALON_BOY.tam[1] + 22);
  assert.equal(balonBoy('mini', a)[1], BALON_BOY.mini[1]);
  assert.equal(balonYazi(a, 'tam'), '');
});
test('veri yok', () => { assert.equal(ilerlemeKisa({}), ''); assert.deepEqual(ilerlemeSatirlari({}), []); assert.equal(yuzdeDegeri({}), null); });
test('panel satırları: adım, şu an, aşama izi, alt ajan', () => {
  const s = Object.fromEntries(ilerlemeSatirlari(adim()));
  assert.equal(s['Adım'], '3/7');
  assert.equal(s['Şu an'], 'kare denetimi');
  assert.equal(s['Aşama'], 'plan › işçiler › test › [denetim] › commit/canlı');
  assert.equal(s['Alt ajan'], '3 açıldı · 2 bitti · 1 aktif');
});
test('gorev.py işi: başladı, üst sınır ve (varsa) süre tahmini', () => {
  const g = adim({ ust_dk: 90, bitis_ust: '2026-12-09T11:30:00', bitis_beklenen: '2026-12-09T10:20:00', sure_metin: '~8 dk' });
  const s = Object.fromEntries(ilerlemeSatirlari(g));
  assert.ok(s['Başladı'] && s['Üst sınır'].includes('90 dk') && s['Süre tahmini'].startsWith('~8 dk'));
  assert.equal(Object.fromEntries(ilerlemeSatirlari(adim({ ust_dk: 90, bitis_ust: '2026-12-09T11:30:00', sure_metin: 'tahmin aşıldı', tahmin_asildi: true })))['Süre tahmini'], 'aşıldı');
});
test('aşama izi bilinmeyen aşamada boş', () => assert.equal(asamaIzi('x'), ''));
test('başlamasına', () => {
  const s = Date.parse('2026-12-09T10:00:00');
  assert.equal(baslamasina('2026-12-09T10:07:30', s), 'başlamasına 8 dk');
  assert.equal(baslamasina('2026-12-09T09:00:00', s), '');
  assert.equal(baslamasina('2026-12-09T14:00:00', s), 'başlamasına 4 sa');
});

test('sureKisa: balon için kısa biçim', () => {
  const s = Date.parse('2026-12-09T10:00:00');
  assert.equal(sureKisa('2026-12-09T10:07:30', s), '8dk');
  assert.equal(sureKisa('2026-12-09T14:00:00', s), '4sa');
  assert.equal(sureKisa('2026-12-09T10:59:00', s), '59dk');
  assert.equal(sureKisa('2026-12-09T11:45:00', s), '2sa');
  assert.equal(sureKisa('2026-12-09T09:00:00', s), '');
  assert.equal(sureKisa('bozuk', s), '');
});

test('balon boyu: çubuklu tam/kisa uzar, çubuksuz ve mini eski boyunda', () => {
  assert.deepEqual(balonBoy('tam', adim()), [190, 62 + 22]);
  assert.deepEqual(balonBoy('kisa', adim()), [136, 39 + 16]);
  assert.deepEqual(balonBoy('mini', adim()), BALON_BOY.mini);
  assert.deepEqual(balonBoy('tam', { ilerleme: { tip: 'asama', asama: 'test' } }), [190, 62 + 22]);
  assert.deepEqual(balonBoy('tam', { durum: 'calisiyor', ilerleme: { tip: 'sure', gecen_dk: 5 } }), [190, 62 + 22]);
  assert.deepEqual(balonBoy('tam', { durum: 'bekliyor', ilerleme: { tip: 'sure', gecen_dk: 5 } }), BALON_BOY.tam);
  assert.deepEqual(balonBoy('tam', {}), BALON_BOY.tam);
});
test('balon yazısı: tam "3/7 · şu an: madde", kısa "3/7", mini boş, uzun madde … ile kısalır', () => {
  assert.equal(balonYazi(adim(), 'tam'), '3/7 · şu an: kare denetimi');
  assert.equal(balonYazi(adim(), 'kisa'), '3/7');
  assert.equal(balonYazi(adim(), 'mini'), '');
  const u = balonYazi(adim({ su_an: 'a'.repeat(60) }), 'tam');
  assert.ok(u.endsWith('…') && u.length <= 34);
  assert.equal(balonYazi(adim({ su_an: '' }), 'tam'), '3/7');
  assert.equal(balonYazi({ ilerleme: { tip: 'sure', metin: 'süre: 3 dk' } }, 'tam'), '');
});
