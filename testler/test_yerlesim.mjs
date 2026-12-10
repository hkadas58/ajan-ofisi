import test from 'node:test';
import assert from 'node:assert/strict';
import { yerlestir, yuvaKonumu, anahtarlar, mudurMu, MUDUR, DINLENME_SINIRI } from '../web/yerlesim.js';

let sayac = 0;
const ajan = (ek = {}) => {
  sayac++;
  return { ad: 'a' + sayac, arac: 'claude', hesap: 'hesap2', durum: 'calisiyor', oturum_id: 'o' + sayac,
    basladi: `2026-01-01T10:${String(sayac % 60).padStart(2, '0')}:00`, ust_oturum: null, ...ek };
};
const yerler = s => Object.fromEntries([...s.masalar, ...s.yardimcilar].map(m => [m.anahtar, m.yuva]));
const benzersiz = s => assert.equal(new Set(Object.values(yerler(s))).size, Object.keys(yerler(s)).length);

test('yuvaKonumu her yuvaya ayrı bir yer verir ve kare büyür', () => {
  const p = Array.from({ length: 36 }, (_, i) => yuvaKonumu(i));
  assert.equal(new Set(p.map(x => `${x.sutun},${x.satir}`)).size, 36);
  assert.ok(p.every(x => x.sutun < 6 && x.satir < 6));
});

test('masada yalnız çalışan ve bekleyen; kapalı hiçbir yerde yok', () => {
  const s = yerlestir([ajan(), ajan({ durum: 'bekliyor' }), ajan({ durum: 'bosta' }), ajan({ durum: 'kapali' })]);
  assert.equal(s.masalar.length, 2);
  assert.equal(s.dinlenme.length, 1);
  assert.equal(s.fazla.length, 0);
});

test('boş liste', () => {
  const s = yerlestir([]);
  assert.equal(s.masalar.length + s.yardimcilar.length + s.dinlenme.length + s.fazla.length, 0);
  assert.deepEqual(s.boyut, { sutun: 2, satir: 2 });
});

test('var olan ajan yoklamalar arasında yer değiştirmez', () => {
  const ilk = Array.from({ length: 12 }, () => ajan());
  const a = yerlestir(ilk);
  const sonraki = [ajan({ basladi: '2020-01-01' }), ...ilk.slice(0, 3), ...ilk.slice(4).reverse(), ajan()];
  const b = yerlestir(sonraki, a.durum);
  for (const x of ilk) if (x !== ilk[3]) assert.equal(yerler(b)[x.oturum_id], yerler(a)[x.oturum_id]);
  benzersiz(b);
  // boşalan yuva yeni gelene verilir
  assert.ok(Object.values(yerler(b)).includes(yerler(a)[ilk[3].oturum_id]));
});

test('kısa süre boşta kalıp dönen ajan eski masasını alır', () => {
  const liste = [ajan(), ajan(), ajan()];
  const a = yerlestir(liste);
  const b = yerlestir([liste[0], { ...liste[1], durum: 'bosta' }, liste[2]], a.durum);
  const c = yerlestir(liste, b.durum);
  assert.deepEqual(yerler(c), yerler(a));
});

test('dinlenme en çok 6, gerisi fazla; oturan koltuğunu korur', () => {
  const liste = Array.from({ length: 20 }, (_, i) => ajan({ durum: 'bosta', bosta_dk: i + 1 }));
  const a = yerlestir(liste);
  assert.equal(a.dinlenme.length, DINLENME_SINIRI);
  assert.equal(a.fazla.length, 14);
  const b = yerlestir([ajan({ durum: 'bosta', bosta_dk: 0 }), ...liste], a.durum);
  for (const d of a.dinlenme)
    assert.equal(b.dinlenme.find(x => x.anahtar === d.anahtar)?.koltuk, d.koltuk);
});

test('alt ajan üst oturumun masası yanında', () => {
  const ust = ajan(), diger = [ajan(), ajan()];
  const cocuklar = [ajan({ ust_oturum: ust.oturum_id }), ajan({ ust_oturum: ust.oturum_id })];
  const s = yerlestir([ust, ...diger, ...cocuklar]);
  assert.equal(s.yardimcilar.length, 2);
  const p = s.masalar.find(m => m.anahtar === ust.oturum_id);
  for (const y of s.yardimcilar) {
    assert.equal(y.ustAnahtar, ust.oturum_id);
    assert.ok(Math.hypot(y.sutun - p.sutun, y.satir - p.satir) < 1.5);
  }
  benzersiz(s);
});

test('üstü masada olmayan alt ajan kendi masasında; boşta alt ajan gösterilmez', () => {
  const ust = ajan({ durum: 'bosta' });
  const s = yerlestir([ust, ajan({ ust_oturum: ust.oturum_id }), ajan({ ust_oturum: ust.oturum_id, durum: 'bosta' })]);
  assert.equal(s.yardimcilar.length, 1);
  assert.equal(s.yardimcilar[0].ustAnahtar, null);
  assert.equal(s.dinlenme.length, 1);
});

test('boş ve tekrarlı oturum_id yedek anahtarla ayrılır, sıradan bağımsız', () => {
  const x = ajan({ oturum_id: null, arac: 'gemini', basladi: '1' });
  const y = ajan({ oturum_id: '', arac: 'agy', basladi: '2' });
  const z = ajan({ oturum_id: 'ayni', ad: 'z' }), w = ajan({ oturum_id: 'ayni', ad: 'w' });
  const k = anahtarlar([x, y, z, w]);
  assert.equal(new Set(k).size, 4);
  assert.deepEqual(anahtarlar([w, z, y, x]), [...k].reverse());
  benzersiz(yerlestir([x, y, z, w]));
});

test('30 masa çakışmasız', () => {
  const s = yerlestir(Array.from({ length: 30 }, () => ajan()));
  assert.equal(s.masalar.length, 30);
  benzersiz(s);
  assert.ok(s.boyut.sutun <= 6 && s.boyut.satir <= 6);
});

const komuta = (ek = {}) => ajan({ hesap: 'ana', gorev: null, etkilesimli: true, ...ek });

test('müdür kuralı: hesap fark etmez; Claude, görevsiz, üstsüz, etkileşimli, açık', () => {
  assert.ok(mudurMu(komuta()));
  assert.ok(mudurMu(komuta({ etkilesimli: null })));
  assert.ok(mudurMu(komuta({ etkilesimli: undefined, durum: 'bosta' })));
  assert.ok(mudurMu(komuta({ durum: 'bekliyor' })));
  assert.ok(mudurMu(komuta({ hesap: 'hesap2' })));
  assert.ok(mudurMu(komuta({ hesap: 'hesap2', durum: 'bosta' })));
  for (const ek of [{ gorev: 'is-1' }, { ust_oturum: 'x' }, { etkilesimli: false }, { durum: 'kapali' }, { arac: 'codex' },
    { hesap: 'hesap2', etkilesimli: false }, { hesap: 'hesap2', etkilesimli: null }, { hesap: 'hesap2', etkilesimli: undefined },
    { hesap: 'hesap2', gorev: 'is-1' }, { hesap: 'hesap2', ust_oturum: 'x' }, { hesap: '-', etkilesimli: null }])
    assert.ok(!mudurMu(komuta(ek)), JSON.stringify(ek));
});

test('hesap 2 komuta oturumu müdür masasındadır, alt ajanı yanına oturur', () => {
  const m = komuta({ hesap: 'hesap2' });
  const s = yerlestir([komuta(), m, ajan({ ust_oturum: m.oturum_id })]);
  assert.equal(s.mudur.oturumlar.length, 2);
  assert.equal(s.masalar.length, 0);
  assert.equal(s.yardimcilar[0].ustAnahtar, MUDUR);
});

test('komuta oturumları masaya da dinlenmeye de konmaz; çalışanlar listenin başında', () => {
  const bos = komuta({ durum: 'bosta' }), bek = komuta({ durum: 'bekliyor' }), cal = komuta();
  const s = yerlestir([bos, bek, cal, komuta({ durum: 'kapali' }), ajan({ hesap: 'ana', etkilesimli: false })]);
  assert.deepEqual(s.mudur.oturumlar.map(x => x.anahtar), [cal, bek, bos].map(x => x.oturum_id));
  assert.equal(s.mudur.durum, 'calisiyor');
  assert.equal(s.masalar.length, 1);
  assert.equal(s.dinlenme.length + s.fazla.length, 0);
});

test('müdür durumu: bekleyen el kaldırır, hepsi boşta ise boşta, oturum yoksa null', () => {
  assert.equal(yerlestir([komuta({ durum: 'bosta' }), komuta({ durum: 'bekliyor' })]).mudur.durum, 'bekliyor');
  const s = yerlestir([komuta({ durum: 'bosta', bosta_dk: 500 })]);
  assert.equal(s.mudur.durum, 'bosta');
  assert.equal(s.dinlenme.length, 0);
  assert.equal(yerlestir([ajan()]).mudur.durum, null);
});

test('müdürün alt ajanı müdür masasının yanındaki yardımcı masaya oturur', () => {
  const m = komuta({ durum: 'bosta' });
  const s = yerlestir([ajan(), ajan(), m, ajan({ hesap: 'ana', ust_oturum: m.oturum_id })]);
  assert.equal(s.yardimcilar.length, 1);
  assert.equal(s.yardimcilar[0].ustAnahtar, MUDUR);
  assert.equal(s.yardimcilar[0].satir, 0);
  benzersiz(s);
});

test('boşta varsa en az bir uyuyan: uzun boşta olan +N içinde kalmaz', () => {
  const liste = Array.from({ length: 10 }, (_, i) => ajan({ durum: 'bosta', bosta_dk: i + 1 }));
  const a = yerlestir(liste);
  assert.equal(a.uyuyan, liste[DINLENME_SINIRI - 1].oturum_id);
  const eski = ajan({ durum: 'bosta', bosta_dk: 90 });
  const b = yerlestir([...liste, eski], a.durum);
  assert.equal(b.uyuyan, eski.oturum_id);
  assert.equal(b.dinlenme.length, DINLENME_SINIRI);
  assert.equal(new Set(b.dinlenme.map(d => d.koltuk)).size, DINLENME_SINIRI);
  assert.equal(yerlestir([ajan()]).uyuyan, null);
});

test('boşta dökümü: köşe (koltuk + N) + müdür oturumları + alt ajan = üst şerit toplamı', () => {
  const ust = ajan();
  const liste = [
    ...Array.from({ length: DINLENME_SINIRI + 3 }, (_, i) => ajan({ durum: 'bosta', bosta_dk: i })),
    komuta({ durum: 'bosta' }), komuta({ durum: 'bosta' }), komuta(),
    ust, ajan({ durum: 'bosta', ust_oturum: ust.oturum_id }), ajan({ durum: 'kapali' }),
  ];
  const s = yerlestir(liste);
  const d = s.bostaDokum;
  assert.equal(d.toplam, liste.filter(a => a.durum === 'bosta').length);
  assert.equal(d.kose, s.dinlenme.length + s.fazla.length);
  assert.equal(s.fazla.length, 3);
  assert.equal(d.mudur, 2);
  assert.equal(d.alt, 1);
  assert.equal(d.kose + d.mudur + d.alt, d.toplam);
});

test('masa düzeni oturum kimliğine bağlı değil: yerel kimlik ile karmalı kimlik aynı düzeni verir', () => {
  const T = '2026-01-01T10:00:00';
  const ham = [
    { ad: 'k1', arac: 'codex', hesap: 'ana', durum: 'calisiyor', oturum_id: 'zz-9', basladi: T, ust_oturum: null },
    { ad: 'c1', arac: 'claude', hesap: 'hesap2', durum: 'calisiyor', oturum_id: 'aa-1', basladi: T, ust_oturum: null },
    { ad: 'c2', arac: 'claude', hesap: 'hesap2', durum: 'bekliyor', oturum_id: 'mm-5', basladi: T, ust_oturum: null },
    { ad: 'c1-alt', arac: 'claude', hesap: 'hesap2', durum: 'calisiyor', oturum_id: 'ab-2', basladi: T, ust_oturum: 'aa-1' },
    { ad: 'g1', arac: 'gemini', hesap: 'ana', durum: 'calisiyor', oturum_id: 'bb-3', basladi: T, ust_oturum: null },
    { ad: 'x1', arac: 'antigravity', hesap: 'ana', durum: 'bekliyor', oturum_id: 'cc-4', basladi: '2026-01-01T09:00:00', ust_oturum: null },
    { ad: 'bos1', arac: 'claude', hesap: 'ana', durum: 'bosta', oturum_id: 'dd-6', basladi: T, ust_oturum: null, bosta_dk: 5 },
  ];
  // karma sırayı yerel kimlik sırasının tersine çevirir: kimlik anahtar olsaydı düzen değişirdi
  const kimlikler = ham.map(a => a.oturum_id).sort();
  const karma = id => id && 'h' + String(1000 - kimlikler.indexOf(id));
  const karmali = ham.map(a => ({ ...a, oturum_id: karma(a.oturum_id), ust_oturum: karma(a.ust_oturum) || null }));
  const duzen = (liste) => {
    const s = yerlestir(liste);
    return {
      masa: Object.fromEntries([...s.masalar, ...s.yardimcilar].map(m => [m.ajan.ad, m.yuva])),
      dinlenme: s.dinlenme.map(d => d.ajan.ad),
    };
  };
  const a = duzen(ham);
  assert.deepEqual(duzen(karmali), a);
  assert.deepEqual(duzen([...karmali].reverse()).masa, a.masa);
  assert.equal(Object.keys(a.masa).length, 6);
});
