// Panel kipi: isteğe bağlı uzak bir panelde /ajanlar altında aynı arayüz çalışır. Saf işlevler; DOM'a dokunmaz (node testi).
export const SEKMELER = ['ofis', 'sema', 'takvim'];
export const DAR_ESIK = 600;      // px: bu genişlik ve altı dar ekran
export const DUSUK_FPS = 24;
export const PC_KAPALI_SN = 120;

export const panelKipi = pathname => String(pathname ?? '').startsWith('/ajanlar');

// Panelde sayfa /ajanlar/ altında olduğundan adresler mutlak; yerelde göreli kalır.
export const veriAdresi = kip => kip ? '/api/ajanlar-veri' : 'api/durum';
export const takvimAdresi = kip => kip ? null : 'api/takvim';        // panelde takvim veri yanıtıyla gelir
export const komutEkleAdresi = kip => kip ? '/api/ajan-komut-ekle' : 'api/komut';
export const komutIptalAdresi = kip => kip ? '/api/ajan-komut-iptal' : 'api/komut/iptal';
export const belirtecIstenir = kip => !kip;
export const kapatGorunur = kip => !kip;
export const eskiSaatGorunur = kip => !kip;          // panelde yalnız "Son güncelleme N sn önce" kalır

// adres #'i önce, sonra kayıtlı seçim, sonra genişliğe göre varsayılan (dar: Şema)
export function varsayilanSekme(genislik, hash, kayitli) {
  const h = String(hash ?? '').replace(/^#/, '');
  if (SEKMELER.includes(h)) return h;
  if (SEKMELER.includes(kayitli)) return kayitli;
  return Number(genislik) <= DAR_ESIK ? 'sema' : 'ofis';
}

export function tazelikMetni(yas_sn) {
  if (typeof yas_sn !== 'number' || !Number.isFinite(yas_sn) || yas_sn < 0) return 'PC kapalı olabilir';
  const s = Math.floor(yas_sn);
  return s >= PC_KAPALI_SN ? 'PC kapalı olabilir' : `Son güncelleme ${s} sn önce`;
}

// dar ekran ya da düşük FPS: piksel oranı ≤1, gölge kapalı
export const dusukGuc = (genislik, fps) => Number(genislik) <= DAR_ESIK || (Number(fps) > 0 && Number(fps) < DUSUK_FPS);
export const pikselOrani = (dpr, dusuk) => dusuk ? Math.min(1, dpr || 1) : Math.min(dpr || 1, 2);

// panel komut kayıtlarını yerel kuyruk biçimine çevirir (arayüz aynı kodla çizer)
export function komutlariKuyrugaCevir(komutlar, simdi = Date.now()) {
  return (Array.isArray(komutlar) ? komutlar : []).filter(k => k && typeof k === 'object').map(k => ({
    id: k.id, oturum_id: k.hedef, is_adi: 'panel', proje: '', mesaj: String(k.mesaj ?? ''),
    durum: String(k.durum ?? 'bekliyor'), sonuc: k.sonuc || '',
    eklendi: new Date(simdi - (Number(k.yas_sn) || 0) * 1000).toISOString(),
  }));
}

// panel yanıtından arayüzün beklediği durum ve takvim
export function panelYaniti(d) {
  const var_ = !!d && d.var === true && !!d.durum && typeof d.durum === 'object';
  const durum = var_ ? { ...d.durum, hazir: true, kuyruk: komutlariKuyrugaCevir(d.komutlar) }
    : { zaman: '', ozet: { calisiyor: 0, bekliyor: 0, bosta: 0, kapali: 0 }, hatalar: [], ajanlar: [], hazir: false, kuyruk: [] };
  return { durum, takvim: var_ ? d.takvim ?? null : null, yas_sn: typeof d?.yas_sn === 'number' ? d.yas_sn : null,
    csrf: typeof d?.csrf === 'string' ? d.csrf : '' };
}
