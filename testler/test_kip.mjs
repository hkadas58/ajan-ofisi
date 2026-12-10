import test from 'node:test';
import assert from 'node:assert/strict';
import { panelKipi, veriAdresi, varsayilanSekme, tazelikMetni, kapatGorunur, belirtecIstenir, takvimAdresi,
  komutEkleAdresi, komutIptalAdresi, dusukGuc, pikselOrani, komutlariKuyrugaCevir, panelYaniti, eskiSaatGorunur } from '../web/kip.js';

test('panelKipi', () => {
  assert.equal(panelKipi('/ajanlar'), true);
  assert.equal(panelKipi('/ajanlar/'), true);
  assert.equal(panelKipi('/'), false);
  assert.equal(panelKipi('/index.html'), false);
  assert.equal(panelKipi(undefined), false);
});

test('veriAdresi ve adresler', () => {
  assert.equal(veriAdresi(true), '/api/ajanlar-veri');
  assert.equal(veriAdresi(false), 'api/durum');
  assert.equal(takvimAdresi(false), 'api/takvim');
  assert.equal(takvimAdresi(true), null);
  assert.equal(komutEkleAdresi(true), '/api/ajan-komut-ekle');
  assert.equal(komutEkleAdresi(false), 'api/komut');
  assert.equal(komutIptalAdresi(true), '/api/ajan-komut-iptal');
  assert.equal(komutIptalAdresi(false), 'api/komut/iptal');
});

test('panel kipinde kapat gizli, belirteç yok; yerelde ikisi de var', () => {
  assert.equal(kapatGorunur(true), false);
  assert.equal(belirtecIstenir(true), false);
  assert.equal(kapatGorunur(false), true);
  assert.equal(belirtecIstenir(false), true);
});

test('varsayilanSekme: hash > kayıtlı > genişlik', () => {
  assert.equal(varsayilanSekme(400, '#takvim', 'ofis'), 'takvim');
  assert.equal(varsayilanSekme(400, '', 'ofis'), 'ofis');
  assert.equal(varsayilanSekme(400, '#bilinmeyen', null), 'sema');
  assert.equal(varsayilanSekme(600, '', null), 'sema');
  assert.equal(varsayilanSekme(601, '', null), 'ofis');
  assert.equal(varsayilanSekme(1400, undefined, undefined), 'ofis');
  assert.equal(varsayilanSekme(1400, '#sema', 'takvim'), 'sema');
});

test('tazelikMetni', () => {
  assert.equal(tazelikMetni(5), 'Son güncelleme 5 sn önce');
  assert.equal(tazelikMetni(0), 'Son güncelleme 0 sn önce');
  assert.equal(tazelikMetni(119.9), 'Son güncelleme 119 sn önce');
  assert.equal(tazelikMetni(120), 'PC kapalı olabilir');
  assert.equal(tazelikMetni(9999), 'PC kapalı olabilir');
  assert.equal(tazelikMetni(null), 'PC kapalı olabilir');
});

test('düşük güç ve piksel oranı', () => {
  assert.equal(dusukGuc(500, 60), true);
  assert.equal(dusukGuc(1200, 10), true);
  assert.equal(dusukGuc(1200, 0), false);
  assert.equal(dusukGuc(1200, 60), false);
  assert.equal(pikselOrani(3, true), 1);
  assert.equal(pikselOrani(0.75, true), 0.75);
  assert.equal(pikselOrani(3, false), 2);
});

test('komutlar kuyruk biçimine çevrilir, panel yanıtı normalleşir', () => {
  const k = komutlariKuyrugaCevir([{ id: 7, hedef: 'abc', mesaj: 'm', durum: 'bekliyor', sonuc: null, yas_sn: 10 }, null], 100000);
  assert.equal(k.length, 1);
  assert.equal(k[0].oturum_id, 'abc');
  assert.equal(k[0].eklendi, new Date(90000).toISOString());
  const bos = panelYaniti({ var: false, yas_sn: null, durum: null });
  assert.equal(bos.durum.hazir, false);
  assert.deepEqual(bos.durum.ajanlar, []);
  const dolu = panelYaniti({ var: true, yas_sn: 4, durum: { zaman: 'z', ajanlar: [{ ad: 'x' }] }, takvim: { kayitlar: [] }, komutlar: [], csrf: 'tok' });
  assert.equal(dolu.durum.hazir, true);
  assert.equal(dolu.yas_sn, 4);
  assert.equal(dolu.csrf, 'tok');
  assert.deepEqual(dolu.takvim, { kayitlar: [] });
});

test('panel kipinde eski "son güncelleme HH:MM:SS" hapı gizli, yerelde görünür', () => {
  assert.equal(eskiSaatGorunur(true), false);
  assert.equal(eskiSaatGorunur(false), true);
  assert.equal(tazelikMetni(7), 'Son güncelleme 7 sn önce');
});

test('panel komut kayıtlarında NUL karakteri yok (tofu çıkmaz)', () => {
  const k = komutlariKuyrugaCevir([{ id: 1, hedef: 'x', mesaj: 'm', durum: 'bekliyor', yas_sn: 1 }]);
  assert.equal(k[0].is_adi, 'panel');
  assert.ok(!/[\u0000-\u001f]/.test(k[0].is_adi));
});

test('panel yanıtındaki takvim bekleme odası girdisine dönüşür (yerel /api/takvim ile aynı sayı)', async () => {
  const { bekleyenler } = await import('../web/takvim.js');
  const simdi = Date.parse('2026-12-09T09:00:00+03:00');
  const kayitlar = [
    { id: 'a', baslik: 'Sabah', etkin: true, sonraki: '2026-12-09T10:00:00+03:00', tekrar: 'bir kez', betik: 'kapat_bitince.ps1' },
    { id: 'b', baslik: 'Akşam', etkin: true, sonraki: '2026-12-09T21:30:00+03:00' },
    { id: 'c', baslik: 'Kapalı', etkin: false, sonraki: '2026-12-09T11:00:00+03:00' },
    { id: 'd', baslik: 'Ertesi hafta', etkin: true, sonraki: '2026-12-16T11:00:00+03:00' },
  ];
  const yerel = { zaman: 'z', kayitlar, hatalar: [] };
  const panel = panelYaniti({ var: true, yas_sn: 3, csrf: 'c', durum: { ajanlar: [], ozet: {} }, takvim: yerel, komutlar: [] });
  assert.ok(Array.isArray(panel.takvim.kayitlar));
  const beklemeP = bekleyenler(panel.takvim.kayitlar, simdi), beklemeY = bekleyenler(yerel.kayitlar, simdi);
  assert.equal(beklemeP.length, 2);
  assert.deepEqual(beklemeP.map(x => x.kayit.id), beklemeY.map(x => x.kayit.id));
  // takvim hiç gelmediyse (null) bekleme odası "veri yok" yoluna düşer, çökmez
  assert.equal(panelYaniti({ var: true, durum: { ajanlar: [] }, takvim: null }).takvim, null);
});
