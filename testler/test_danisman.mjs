import test from 'node:test';
import assert from 'node:assert/strict';
import { yerlestir, danismanMasasi, danismanMi, mudurMu, DANISMA_DK } from '../web/yerlesim.js';
import { semaYerlestir } from '../web/sema-yerlesim.js';

const SIMDI = new Date(2026, 11, 8, 14, 30).getTime();
const once = dk => new Date(SIMDI - dk * 60000).toISOString();
const ajan = (id, ek = {}) => ({ ad: id, oturum_id: id, arac: 'claude', hesap: 'hesap2', durum: 'calisiyor', model: 'claude-opus-5-5',
  etkilesimli: false, ust_oturum: null, gorev: null, basladi: once(30), son_etkinlik: once(1), su_an: 'iş', ...ek });
const fable = (id, ek = {}) => ajan(id, { model: 'claude-fable-5-2', ...ek });
const istasyonlar = s => [...s.masalar, ...s.yardimcilar, ...s.dinlenme, ...s.fazla, ...s.mudur.oturumlar].map(x => x.ajan.oturum_id);
const kartlar = s => s.dugumler.flatMap(d => (d.tip === 'danisman' ? [] : [d.ajan, ...(d.uyeler ?? []).map(u => u.ajan)]))
  .filter(Boolean).map(a => a.oturum_id);

test('danışma alt ajanı yalnız danışman masasında, balonda kısa soru', () => {
  const liste = [ajan('usta', { gorev: 'is' }), fable('soru', { ust_oturum: 'usta', su_an: 'Plan doğru mu?' })];
  const s = yerlestir(liste, null, SIMDI);
  assert.equal(s.danisman.durum, 'calisiyor');
  assert.equal(s.danisman.metin, 'Plan doğru mu?');
  assert.deepEqual(istasyonlar(s), ['usta']);
  const sema = semaYerlestir(liste, SIMDI);
  assert.deepEqual(kartlar(sema), ['usta']);
  assert.equal(sema.dugumler.find(d => d.tip === 'danisman').durum, 'calisiyor');
});

test('müdür Fable ise müdür masasında kalır, danışman boş', () => {
  const liste = [fable('komuta', { hesap: 'ana', etkilesimli: true })];
  assert.ok(mudurMu(liste[0]) && !danismanMi(liste[0]));
  const s = yerlestir(liste, null, SIMDI);
  assert.equal(s.mudur.oturumlar.length, 1);
  assert.deepEqual([s.danisman.durum, s.danisman.metin], ['bos', 'Fable · boşta']);
  // kapanan komuta oturumu da danışma sayılmaz
  assert.equal(danismanMasasi([{ ...liste[0], durum: 'kapali' }], SIMDI).durum, 'bos');
});

test('biten danışma 15 dakika yazar, sonra masa boşalır', () => {
  const ust = ajan('usta', { ad: 'ustabasi-video' });
  const bitmis = (dk, ek) => fable('d', { durum: 'kapali', ust_oturum: 'usta', son_etkinlik: once(dk), ...ek });
  const d = danismanMasasi([ust, bitmis(5)], SIMDI);
  assert.equal(d.durum, 'bitti');
  assert.equal(d.metin, 'son danışma: 14:25, ustabasi-video');
  assert.equal(danismanMasasi([ust, bitmis(5, { ust_ad: 'Komuta' })], SIMDI).metin, 'son danışma: 14:25, Komuta');
  assert.equal(danismanMasasi([ust, bitmis(DANISMA_DK)], SIMDI).durum, 'bitti');
  assert.equal(danismanMasasi([ust, bitmis(DANISMA_DK + 1)], SIMDI).metin, 'Fable · boşta');
});

test('boştaki Fable dinlenme köşesine gitmez; boşta dökümü toplamı tutar', () => {
  const liste = [fable('a', { durum: 'bosta', bosta_dk: 90, son_etkinlik: once(90) }),
    fable('b', { durum: 'bosta', ust_oturum: 'x', son_etkinlik: once(90) }), ajan('c', { durum: 'bosta', bosta_dk: 3 })];
  const s = yerlestir(liste, null, SIMDI);
  assert.deepEqual(istasyonlar(s), ['c']);
  const d = s.bostaDokum;
  assert.equal(d.kose + d.mudur + d.alt + d.danisman, d.toplam);
  assert.equal(d.danisman, 2);
});

test('hiç Fable yok: boş masa ve boş şema kartı', () => {
  const s = yerlestir([ajan('a')], null, SIMDI);
  assert.deepEqual([s.danisman.durum, s.danisman.kayit, s.danisman.metin], ['bos', null, 'Fable · boşta']);
  assert.equal(semaYerlestir([], SIMDI).dugumler.find(d => d.tip === 'danisman').uyeler.length, 0);
});

test('Dot kaydı Codex grubunda tek kart ve Codex masasının yanında', () => {
  const liste = [ajan('c', { arac: 'codex', hesap: '-' }), ajan('x'), ajan('y'), ajan('z'),
    ajan('dot', { arac: 'codex', hesap: '-', alt_tur: 'dot', bilgisayar_kullaniyor: true, model: 'gpt-6-astra' })];
  const s = yerlestir(liste, null, SIMDI);
  const yer = id => s.masalar.find(m => m.ajan.oturum_id === id);
  assert.equal(Math.max(Math.abs(yer('c').sutun - yer('dot').sutun), Math.abs(yer('c').satir - yer('dot').satir)), 1);
  const kart = semaYerlestir(liste, SIMDI).dugumler.find(d => d.ajan?.oturum_id === 'dot');
  assert.equal(kart.grup, 'codex');
  assert.equal(kart.h, 120);
});
