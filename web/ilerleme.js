// İş ilerleme çubuğu (ADIM tabanlı): görev listesinde biten/toplam madde. Veri toplayıcıdan: a.ilerleme.
// tip 'adim' = görev listesi var (biten/toplam çubuğu), 'asama' = liste yok (aşama sırası n/5 çubuğu),
// 'sure' = hiçbiri yok: çalışıyorsa yüzdesiz akan şerit (belirsiz), oran iddia edilmez.
// Süre tahmini yalnız ikincil küçük yazıdır (sure_metin), geçmiş verisi yoksa gelmez.
const dk = n => `${Math.max(0, Math.round(n))} dk`;
const hhmm = iso => { const d = new Date(iso); return Number.isNaN(+d) ? '—' : `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
const kes = (m, n) => (m.length > n ? `${m.slice(0, n - 1)}…` : m);

export const ASAMALAR = ['plan', 'işçiler', 'test', 'denetim', 'commit/canlı'];
const asamaNo = i => (ASAMALAR.includes(i?.asama) ? ASAMALAR.indexOf(i.asama) + 1 : (i?.asama_no || 0));
/** yüzdeli çubuk: görev listesi (adim) ya da aşama sırası (asama) */
export const cubukluMu = a => a?.ilerleme?.tip === 'adim' || (a?.ilerleme?.tip === 'asama' && asamaNo(a.ilerleme) > 0);
/** yüzdesiz akan şerit: yalnız çalışan ve ne liste ne aşama bilinen ajan (oran iddia etmez) */
export const belirsizMu = a => a?.ilerleme?.tip === 'sure' && a.durum === 'calisiyor';
/** çubuk ya da şerit alanı var mı (balon boyu / sınıf için) */
export const seritMi = a => cubukluMu(a) || belirsizMu(a);
/** aşama izi: "plan › işçiler › [test] › denetim › commit/canlı" (güncel aşama köşeli) */
export const asamaIzi = asama => (ASAMALAR.includes(asama) ? ASAMALAR.map(x => (x === asama ? `[${x}]` : x)).join(' › ') : '');
/** kart altı kısa metin: "3/7 · kare denetimi · ~8 dk" | "aşama: test · 12 dk" | "süre: 12 dk" | '' */
export function ilerlemeKisa(a) {
  const i = a?.ilerleme;
  if (!i) return '';
  if (i.tip === 'adim') return [`${i.biten}/${i.toplam}`, i.su_an && kes(i.su_an, 16)].filter(Boolean).join(' · ');
  if (i.tip === 'asama') return i.metin || '';
  return i.metin || `süre: ${dk(i.gecen_dk)}`;
}
/** çubuğun üstüne gelince çıkan tam metin */
export const ilerlemeTam = a => {
  const i = a?.ilerleme;
  if (!i) return '';
  return [i.metin, i.alt_acilan ? `alt ajan ${i.alt_biten}/${i.alt_acilan} bitti` : '', i.sure_metin && `süre tahmini ${i.sure_metin}`].filter(Boolean).join(' · ');
};
/** sağ panel satırları: [[ad, değer], ...] */
export function ilerlemeSatirlari(a) {
  const i = a?.ilerleme;
  if (!i) return [];
  const s = [];
  if (i.tip === 'adim') s.push(['Adım', `${i.biten}/${i.toplam}`], ['Şu an', i.su_an || '—']);
  if (i.tip !== 'sure') s.push(['Aşama', asamaIzi(i.asama) || i.asama || '—']);
  if (i.alt_acilan) s.push(['Alt ajan', `${i.alt_acilan} açıldı · ${i.alt_biten} bitti · ${i.alt_calisan} aktif`]);
  s.push(['Süre', dk(i.gecen_dk ?? 0)]);
  if (i.ust_dk) {
    s.push(['Başladı', hhmm(i.basladi ?? a.basladi)], ['Üst sınır', `${hhmm(i.bitis_ust)} (${dk(i.ust_dk)})`]);
    if (i.sure_metin) s.push(['Süre tahmini', i.tahmin_asildi ? 'aşıldı' : `${i.sure_metin} · bitiş ${hhmm(i.bitis_beklenen)}`]);
  }
  return s;
}
export const yuzdeDegeri = a => {
  if (!cubukluMu(a)) return null;
  const i = a.ilerleme;
  return Math.max(0, Math.min(95, i.tip === 'adim' ? i.yuzde : Math.round(asamaNo(i) / ASAMALAR.length * 100)));
};
/** 3D balon boyları [genişlik, yükseklik]; çubuk satırı yalnız görev listesi (tip 'adim') varken boyu uzatır, mini balonda çubuk yok */
export const BALON_BOY = { tam: [190, 62], kisa: [136, 39], mini: [96, 20] };
const BALON_EK = { tam: 22, kisa: 16, mini: 0 };
export const balonBoy = (boy, a) => { const [w, h] = BALON_BOY[boy]; return [w, h + (seritMi(a) ? BALON_EK[boy] : 0)]; };
/** balonun alt satırındaki yazı: tam "3/7 · şu an: madde" (madde … ile kısalır), kısa "3/7", mini/çubuksuz boş */
export function balonYazi(a, boy) {
  if (!cubukluMu(a) || boy === 'mini') return '';
  const i = a.ilerleme;
  if (i.tip === 'asama') return boy === 'tam' ? `aşama ${asamaNo(i)}/${ASAMALAR.length} · ${kes(i.asama || '', 14)}` : `${asamaNo(i)}/${ASAMALAR.length}`;
  const n = `${i.biten}/${i.toplam}`;
  return boy === 'tam' && i.su_an ? `${n} · şu an: ${kes(i.su_an, 18)}` : n;
}
/** balon alt satırı: [yazı + ince çubuk]; çubuk dolgusu kartın --d rengi */
export function balonSatiriKur(el) {
  const c = cubukKur(el), yazi = el('span', 'iler-yazi'), satir = el('div', 'iler-satir', yazi, c.kap);
  satir.hidden = true;
  return { satir, yazi, ...c };
}
export function balonSatiriYaz(b, a, boy) {
  const y = balonYazi(a, boy), serit = boy !== 'mini' && belirsizMu(a);
  b.satir.hidden = !y && !serit;
  if (b.satir.hidden) return;
  if (b.yazi.textContent !== y) b.yazi.textContent = y;
  cubukYaz(b, a);
  b.satir.title = ilerlemeTam(a);
}
/** zamanlanmış iş: "başlamasına N dk"; geçmişse boş */
export function baslamasina(sonraki, simdi = Date.now()) {
  const t = Date.parse(sonraki);
  if (Number.isNaN(t) || t < simdi) return '';
  const n = Math.ceil((t - simdi) / 60000);
  return n >= 120 ? `başlamasına ${Math.round(n / 60)} sa` : `başlamasına ${n} dk`;
}
/** 3D balon için kısa biçim: "8dk" / "4sa" (saatte ≥60 dk); geçmişse boş (uzun hali baslamasina) */
export function sureKisa(sonraki, simdi = Date.now()) {
  const t = Date.parse(sonraki);
  if (Number.isNaN(t) || t < simdi) return '';
  const n = Math.ceil((t - simdi) / 60000);
  return n >= 60 ? `${Math.round(n / 60)}sa` : `${n}dk`;  // en çok 5 karakter: balon 96 px
}
/** ince çubuk DOM'u; dolgu rengi kartın --d değişkeninden (durum rengi) */
export function cubukKur(el) {
  const dolgu = el('i', 'ilerleme-dolgu'), kap = el('div', 'ilerleme', dolgu);
  kap.hidden = true;
  return { kap, dolgu };
}
export function cubukYaz(c, a) {
  const y = yuzdeDegeri(a), serit = y === null && belirsizMu(a);
  c.kap.hidden = y === null && !serit;
  c.kap.classList.toggle('belirsiz', serit);
  if (c.kap.hidden) return;
  c.dolgu.style.width = serit ? '' : `${y}%`;
  c.kap.title = ilerlemeTam(a);
}
