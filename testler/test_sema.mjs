import test from 'node:test';
import assert from 'node:assert/strict';
import { semaYerlestir, grubu, kisaAd, MUDUR_LISTE, EKIP_LISTE } from '../web/sema-yerlesim.js';

let sayac = 0;
const ajan = (ek = {}) => {
  sayac++;
  return { ad: 'a' + sayac, arac: 'claude', hesap: 'hesap2', durum: 'calisiyor', oturum_id: 'o' + sayac, etkilesimli: false,
    basladi: `2026-01-01T${String(10 + Math.floor(sayac / 60)).padStart(2, '0')}:${String(sayac % 60).padStart(2, '0')}:00`,
    ust_oturum: null, gorev: null, ...ek };
};
const komuta = (ek = {}) => ajan({ hesap: 'ana', etkilesimli: true, ...ek });
const tip = (s, t) => s.dugumler.filter(d => d.tip === t);
const bul = (s, id) => s.dugumler.find(d => d.id === id);
const cakismaz = s => {
  for (const [i, a] of s.dugumler.entries()) {
    assert.ok(a.x >= 0 && a.y >= 0 && a.x + a.w <= s.en && a.y + a.h <= s.boy, `taşma ${a.id}`);
    for (const b of s.dugumler.slice(i + 1))
      assert.ok(!(a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h), `çakışma ${a.id} x ${b.id}`);
  }
  assert.equal(new Set(s.dugumler.map(d => d.id)).size, s.dugumler.length);
};

function karma() {
  const m = komuta(), m2 = komuta({ hesap: 'hesap2', durum: 'bosta' });
  const is1 = ajan({ gorev: 'is-bir' }), is2 = ajan({ gorev: 'is-iki', durum: 'bekliyor' });
  return { m, m2, is1, is2, liste: [
    m, m2, ajan({ ust_oturum: m.oturum_id, hesap: 'ana' }), is1, is2,
    ...Array.from({ length: 6 }, () => ajan({ ust_oturum: is1.oturum_id })), ajan({ ust_oturum: is2.oturum_id }),
    ajan(), ajan({ hesap: 'ana' }), ajan({ arac: 'codex', hesap: '-' }), ajan({ arac: 'agy', hesap: '-', durum: 'bosta', bosta_dk: 90 }),
    ajan({ arac: 'gemini', hesap: '-' }), ajan({ arac: 'deepseek', hesap: '-' }),
  ] };
}

test('boş veri: yalnız marka, Sen, Müdür ve boş Danışman; boş grup yok', () => {
  const s = semaYerlestir([]);
  assert.deepEqual(s.dugumler.map(d => d.tip), ['marka', 'sen', 'mudur', 'danisman']);
  assert.equal(bul(s, 'mudur').uyeler.length, 0);
  assert.equal(s.baglar.length, 2);
  cakismaz(s);
});

test('karma: grup sırası sabit, çakışma yok, ağaç yukarıdan aşağı', () => {
  const s = semaYerlestir(karma().liste);
  assert.deepEqual(tip(s, 'grup').map(d => d.id), ['h2', 'claude', 'codex', 'agy', 'gemini', 'deepseek'].map(g => 'grup:' + g));
  assert.ok(bul(s, 'sen').y < bul(s, 'mudur').y);
  assert.ok(tip(s, 'ajan').every(d => d.y > bul(s, 'mudur').y + bul(s, 'mudur').h));
  assert.equal(bul(s, 'mudur').uyeler.length, 2);
  cakismaz(s);
});

test('EKİP kartı üst işin hemen altında; müdürün alt ajanları da bir EKİP kartında', () => {
  const k = karma();
  const s = semaYerlestir(k.liste);
  const is1 = bul(s, 'a:' + k.is1.oturum_id), e = bul(s, 'ekip:' + k.is1.oturum_id);
  assert.equal(e.uyeler.length, 6);
  assert.ok(e.uyeler.length > EKIP_LISTE);
  assert.ok(e.y > is1.y + is1.h && e.y - (is1.y + is1.h) < 20);
  assert.ok(e.x >= is1.x && e.x < is1.x + is1.w);
  assert.equal(bul(s, 'ekip:' + k.is2.oturum_id).uyeler.length, 1);
  assert.equal(bul(s, 'ekip:mudur').uyeler.length, 1);
  assert.equal(tip(s, 'ajan').length, 8);
});

test('torun ajan en üstteki oturumun ekibine girer; üstü görünmeyen alt ajan tek kart olur', () => {
  const ust = ajan({ gorev: 'is' }), cocuk = ajan({ ust_oturum: ust.oturum_id });
  const torun = ajan({ ust_oturum: cocuk.oturum_id }), yetim = ajan({ ust_oturum: 'yok' });
  const s = semaYerlestir([ust, cocuk, torun, yetim]);
  assert.equal(bul(s, 'ekip:' + ust.oturum_id).uyeler.length, 2);
  assert.equal(bul(s, 'a:' + yetim.oturum_id).grup, 'h2');
  cakismaz(s);
});

test('kapalı gösterilmez; kapalı üstün açık alt ajanı kaybolmaz', () => {
  const ust = ajan({ durum: 'kapali' }), alt = ajan({ ust_oturum: ust.oturum_id });
  const s = semaYerlestir([ust, alt, ajan({ arac: 'codex', durum: 'kapali' }), komuta({ durum: 'kapali' })]);
  assert.deepEqual(tip(s, 'ajan').map(d => d.anahtar), [alt.oturum_id]);
  assert.deepEqual(tip(s, 'grup').map(d => d.id), ['grup:h2']);
  assert.equal(bul(s, 'mudur').uyeler.length, 0);
});

test('hesap 2: müdür olmayan her Claude ajanı h2 grubunda, Claude grubunda yalnız ana hesap', () => {
  assert.equal(grubu(ajan({ gorev: 'x' })), 'h2');
  assert.equal(grubu(ajan()), 'h2');
  assert.equal(grubu(ajan({ ust_oturum: 'yok' })), 'h2');
  assert.equal(grubu(ajan({ hesap: 'ana' })), 'claude');
  const k = semaYerlestir(karma().liste);
  assert.ok(tip(k, 'ajan').filter(d => d.grup === 'claude').every(d => d.ajan.hesap === 'ana'));
  const s = semaYerlestir([ajan({ etkilesimli: true })]);
  assert.equal(tip(s, 'ajan').length, 0);
  assert.equal(bul(s, 'mudur').uyeler.length, 1);
});

test('sıra kararlı: liste sırası, durum ve son etkinlik değişince kartlar yer değiştirmez', () => {
  const { liste } = karma();
  const a = semaYerlestir(liste);
  const b = semaYerlestir([...liste].reverse().map((x, i) => ({ ...x, son_etkinlik: String(i),
    durum: x.durum === 'calisiyor' && x.arac !== 'claude' ? 'bekliyor' : x.durum })));
  const yer = s => Object.fromEntries(s.dugumler.map(d => [d.id, [d.x, d.y]]));
  assert.deepEqual(yer(b), yer(a));
});

test('renk eşlemesi: 30 dk altı boşta hazır, üstü uyuyor', () => {
  const h = ajan({ durum: 'bosta', bosta_dk: 29 }), u = ajan({ durum: 'bosta', bosta_dk: 30 });
  const s = semaYerlestir([h, u]);
  assert.equal(bul(s, 'a:' + h.oturum_id).durum, 'hazir');
  assert.equal(bul(s, 'a:' + u.oturum_id).durum, 'uyuyor');
});

test('çok ajan: alt sütuna bölünür, ağaç aşırı uzamaz, çakışma yok', () => {
  const liste = [
    ...Array.from({ length: 25 }, () => komuta()),
    ...Array.from({ length: 30 }, () => ajan({ arac: 'codex' })),
    ...Array.from({ length: 5 }, () => ajan({ gorev: 'is' })),
  ];
  const s = semaYerlestir(liste);
  assert.equal(tip(s, 'ajan').length, 35);
  assert.ok(new Set(tip(s, 'ajan').filter(d => d.grup === 'codex').map(d => d.x)).size > 1);
  assert.ok(bul(s, 'mudur').h < 80 + (MUDUR_LISTE + 1) * 20);
  assert.ok(s.en / s.boy < 3 && s.boy / s.en < 2, `oran ${s.en}x${s.boy}`);
  cakismaz(s);
});

test('tek grup: müdür ve ekibi gruptan geniş olsa da taşma yok', () => {
  const m = komuta();
  cakismaz(semaYerlestir([m, ajan({ hesap: 'ana', ust_oturum: m.oturum_id }), ajan({ arac: 'codex' })]));
});

test('ham URL başlığı alan adı ve kısa yola iner, diğer adlar aynen kalır', () => {
  assert.equal(kisaAd('https://www.instagram.com/reel/DAbc123/?igsh=x'), 'instagram.com/reel…');
  assert.equal(kisaAd('http://example.com/'), 'example.com');
  assert.equal(kisaAd('www.youtube.com/shorts'), 'youtube.com/shorts');
  assert.equal(kisaAd('https://youtu.be/abc bunu izle'), 'youtu.be/abc…');
  assert.equal(kisaAd('Plan: https://a.com/b'), 'Plan: https://a.com/b');
});
