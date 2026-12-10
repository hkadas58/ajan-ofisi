// Canlı ofis: yoklama, sekmeler, HTML etiketleri, panel, kaydırma ve yakınlaştırma.
import { yerlestir, anahtarlar, dotMu, danismanMi, MUDUR, DANISMAN, MONITOR_SINIRI, UZUN_BOSTA_DK } from './yerlesim.js';
import { sahneKur, vurguRengi, amblemCiz, maskotTuru, ARAC_ADI } from './sahne.js';
import { semaKur } from './sema.js';
import { cubukKur, cubukYaz, ilerlemeKisa, ilerlemeSatirlari, baslamasina, sureKisa, cubukluMu, seritMi, balonBoy, balonSatiriKur, balonSatiriYaz } from './ilerleme.js';
import { panelKipi, veriAdresi, komutEkleAdresi, komutIptalAdresi, belirtecIstenir, kapatGorunur, eskiSaatGorunur, varsayilanSekme, tazelikMetni, dusukGuc, panelYaniti, PC_KAPALI_SN } from './kip.js';
import { kisaAd } from './sema-yerlesim.js';
import { bekleyenler, takvimCiz, vaktiGecmis, saatKisa, BEKLEME_SINIRI, KAYNAK_AD, TAKVIM_ARAC_AD, TAKVIM_HESAP_AD } from './takvim.js';

const YOKLAMA_MS = 3000, KOPMA_MS = 15000;
const $ = id => document.getElementById(id);
const kap = $('sahne'), katman = $('katman'), icerik = $('icerik');
const PANEL = panelKipi(location.pathname);
const sahne = sahneKur(kap);
if (PANEL && dusukGuc(innerWidth, 0)) sahne.dusukGuc(true);
let panelYas = null, panelAlindi = 0, dusukFps = 0, dusukGucAcik = PANEL && dusukGuc(innerWidth, 0);

let veri = null, yerlesim = null, hafiza = null;
let ajanlar = new Map();                 // anahtar -> ajan (hepsi)
let secili = null;                       // anahtar | 'bosta-listesi' | 'mudur' | 'danisman' | 'bekle:<id>' | null
let uzerinde = null;                     // imlecin altındaki ajan
let istenenSecim = new URLSearchParams(location.search).get('secili');
let otomatik = true, kirli = true, kapandi = false;
let gorunum = 'ofis';                    // 'ofis' | 'sema' | 'takvim'
let takvim = { hazir: false, hata: false, kayitlar: [], hatalar: [] };

/* ---------- metin yardımcıları ---------- */
const DURUM_AD = { calisiyor: 'Çalışıyor', bekliyor: 'Bekliyor', hazir: 'Hazır', uyuyor: 'Uyuyor', kapali: 'Kapalı' };
const renkSinifi = a => (a.durum === 'bosta' ? ((a.bosta_dk ?? 0) >= UZUN_BOSTA_DK ? 'uyuyor' : 'hazir')
  : a.durum === 'kapali' ? 'uyuyor' : a.durum);
const durumAd = a => DURUM_AD[a.durum === 'kapali' ? 'kapali' : renkSinifi(a)] || a.durum;
function sure(dk) {
  if (typeof dk !== 'number' || !isFinite(dk)) return '—';
  const d = Math.floor(dk);
  if (d < 1) return '<1 dk';
  if (d < 60) return `${d} dk`;
  if (d < 1440) return `${Math.floor(d / 60)} sa ${String(d % 60).padStart(2, '0')} dk`;
  return `${Math.floor(d / 1440)} gün ${Math.floor(d % 1440 / 60)} sa`;
}
function saat(iso, saniye) {
  const t = new Date(iso);
  if (!iso || isNaN(t)) return '—';
  const s = t.toLocaleTimeString('tr-TR', saniye ? undefined : { hour: '2-digit', minute: '2-digit' });
  return t.toDateString() === new Date().toDateString() ? s : `${t.toLocaleDateString('tr-TR', { day: 'numeric', month: 'short' })} ${s}`;
}
const ARAC_AD = { claude: 'Claude', codex: 'Codex', agy: 'Antigravity', antigravity: 'Antigravity', gemini: 'Gemini', deepseek: 'DeepSeek' };
const aracAd = a => (dotMu(a) ? 'Dot' : ARAC_AD[String(a.arac || '').toLowerCase()] || a.arac || '—');
const bilgisayarda = a => a.bilgisayar_kullaniyor === true && a.durum !== 'kapali';
const BILGISAYAR = 'bilgisayarı kullanıyor';
const hesapAd = h => ({ ana: 'Ana hesap', hesap2: 'Hesap 2' }[h] || (h && h !== '-' ? h : '—'));
const kisalt = (s, n = 80) => { s = String(s ?? ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
const ad = a => String(a.ad || aracAd(a));
// alt ajan adındaki ortak "tür:" öneki atılır, ayırt eden kısım kalır
const parcala = a => {
  const m = a.ust_oturum && a.ust_oturum !== a.oturum_id && /^([\w-]+):\s+(.+)$/.exec(ad(a));
  return m ? { rol: m[1], ad: kisaAd(m[2]) } : { rol: '', ad: kisaAd(ad(a)) };
};
// boşta sözlüğü üst şerit, panel ve tabelada aynıdır
function bostaMetni() {
  const b = [...ajanlar.values()].filter(a => a.durum === 'bosta');
  const hazir = b.filter(a => renkSinifi(a) === 'hazir').length;
  const d = yerlesim?.bostaDokum;
  // toplamın nerede olduğu: köşe (koltuk + pul) + müdür oturumları + boştaki alt ajanlar + bitmiş (boştaki) danışmalar
  const yer = !d || d.kose === b.length ? '' : [`köşede ${d.kose}`, d.mudur && `müdürde ${d.mudur}`, d.alt && `alt ajan ${d.alt}`, d.danisman && `biten danışma ${d.danisman}`]
    .filter(Boolean).join(', ');
  return { sayi: b.length, ayrinti: `(hazır ${hazir}, uyuyor ${b.length - hazir}${yer ? ' · ' + yer : ''})` };
}

// DOM kurucu: veri yalnız textContent ile basılır
function el(etiket, sinif, ...cocuk) {
  const e = document.createElement(etiket);
  if (sinif) e.className = sinif;
  for (const c of cocuk) if (c != null && c !== false) e.append(c instanceof Node ? c : String(c));
  return e;
}

/* ---------- sahne üstü etiketler ---------- */
const etiketler = new Map();             // anahtar -> {e, adi, arac, cip, is, durum, sure, simge}
function etiketAl(k) {
  let x = etiketler.get(k);
  if (x) return x;
  const nokta = el('i', 'nokta'), adi = el('span', 'ad'), arac = el('span', 'arac'), cip = el('span', 'cip'), is = el('span', 'is');
  const durum = el('span', 'durum'), sureAlani = el('span', 'sure');
  const cubuk = balonSatiriKur(el);
  const e = el('div', 'etiket', el('div', 'sira ust', nokta, adi), el('div', 'sira orta', is, arac, cip), el('div', 'sira alt', durum, sureAlani), cubuk.satir);
  e.dataset.id = k;
  e.addEventListener('click', () => sec(k));
  katman.append(e);
  etiketler.set(k, x = { e, adi, arac, cip, is, durum, sure: sureAlani, cubuk, simge: null });
  return x;
}
const simgeKur = tip => {
  const s = tip === 'soru' ? el('div', 'soru', '?') : el('div', 'zzz', el('span', '', 'z'), el('span', '', 'z'), el('span', '', 'Z'));
  katman.append(s);
  return s;
};
function yaz(dugum, metin) { if (dugum.textContent !== metin) dugum.textContent = metin; }

/* ---------- amblem rozetleri ve lejant ---------- */
function amblemTuvali(tur, iki, boy) {
  const c = document.createElement('canvas');
  c.width = c.height = boy;
  amblemCiz(c.getContext('2d'), tur, boy, iki);
  return c;
}
// Hesap 2 işareti tuvale değil HTML'e çizilir: rozet küçülse de en az IKI_PX kalır, halkası kontrastlıdır
const IKI_PX = 14;
const ikiIsareti = () => el('b', 'iki', '2');
// model etiketi/hapı: model_ad yoksa hiç yok; tam ham ad üzerine gelince
function modelHapi(a, sinif = 's-model') {
  if (!a?.model_ad) return null;
  const e = el('span', sinif, a.model_ad);
  e.dataset.tur = maskotTuru(a);
  e.title = a.model_ipucu || a.model || a.model_ad;
  return e;
}
// müdür tek maskot: en öndeki oturumun modeli, başka model varsa +n; ipucunda hepsi
function mudurModeli(uyeler) {
  const modelli = uyeler.map(u => u.ajan).filter(a => a.model_ad);
  if (!modelli.length) return null;
  const n = new Set(modelli.map(a => a.model_ad)).size - 1;
  return { arac: 'claude', model_ad: modelli[0].model_ad + (n ? ` +${n}` : ''),
    model_ipucu: modelli.map(a => `${kisaAd(ad(a))}: ${a.model || a.model_ad}`).join('\n') };
}
// rozet simgeleri SVG: emoji bazı sistemlerde kare (tofu) çıkar
const SVG_AD = 'http://www.w3.org/2000/svg';
const rozetSimgesi = cizgiler => {
  const v = document.createElementNS(SVG_AD, 'svg');
  v.setAttribute('viewBox', '0 0 16 16'); v.setAttribute('width', '13'); v.setAttribute('height', '13'); v.setAttribute('aria-hidden', 'true');
  v.style.cssText = 'vertical-align:-2px;margin-right:4px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linejoin:round;stroke-linecap:round';
  for (const d of cizgiler) { const p = document.createElementNS(SVG_AD, 'path'); p.setAttribute('d', d); v.append(p); }
  return v;
};
const EKRAN_SIMGESI = ['M2 3h12v8H2z', 'M6 14h4M8 11v3'], ZARF_SIMGESI = ['M2 3.5h12v9H2z', 'M2.5 4l5.5 4.5L13.5 4'];
const bilgisayarRozeti = a => (bilgisayarda(a) ? el('b', 'bilgisayar-rozeti', rozetSimgesi(EKRAN_SIMGESI), BILGISAYAR) : null);
const markaSimgesi = () => document.querySelector('header .marka-simge').cloneNode(true);
const mesajRozeti = a => (a.bekleyen_mesaj ? el('b', 'mesaj-rozeti', rozetSimgesi(ZARF_SIMGESI), `${a.bekleyen_mesaj} bekleyen mesaj`) : null);
const rozetler = new Map();              // anahtar -> {e, m, model, imza, iki}
const rozetSil = x => { x.e.remove(); x.m.remove(); };
// her yoklamada: model değişirse etiket de değişir
function modelYaz(k, a) {
  const x = rozetler.get(k);
  if (!x) return;
  x.model = a?.model_ad || '';
  yaz(x.m, x.model);
  x.m.title = x.model ? a.model_ipucu || a.model || x.model : '';
  if (!x.model) x.m.hidden = true;
}
function rozetAl(k, a) {
  const tur = maskotTuru(a), iki = a.hesap === 'hesap2', imza = tur + iki;
  let x = rozetler.get(k);
  if (x?.imza === imza) return;
  if (x) rozetSil(x);
  const e = el('div', 'amblem', amblemTuvali(tur, false, 96), iki && ikiIsareti());
  e.dataset.id = k;
  e.title = ARAC_ADI[tur] + (iki ? ' · Hesap 2' : '');
  e.addEventListener('click', () => sec(k));
  const m = el('div', 'model-etiketi');
  m.dataset.id = k; m.dataset.tur = tur; m.hidden = true;
  m.addEventListener('click', () => sec(k));
  katman.append(e, m);
  rozetler.set(k, { e, m, model: '', imza, iki });
}
const lejant = $('amblem-lejant');
for (const [tur, iki, yazi] of [['claude', false, 'Claude'], ['codex', false, 'Codex'], ['agy', false, 'Antigravity'],
  ['gemini', false, 'Gemini'], ['deepseek', false, 'DeepSeek'], ['dot', false, 'Dot'], ['claude', true, 'Hesap 2']])
  lejant.append(el('span', '', el('i', 'simge', amblemTuvali(tur, false, 56), iki && ikiIsareti()), yazi));
// sahnedeki öteki işaretler
{
  const cip = (s, h2) => el('span', 'cip' + (h2 ? ' h2' : ''), s);
  const ek = [[el('i', 'ok-simge', '→'), 'alt ajan', 'Yerdeki ok üst oturumdan alt ajanın masasına gider'],
    [el('i', 'cipler', cip('ana'), cip('H2', true)), 'ana / H2', 'Kart çipi: ana hesap ya da Hesap 2'],
    [el('i', 'soru-simge', '?'), 'onay bekliyor', 'Sarı soru işareti: ajan senden yanıt bekliyor']];
  for (const [simge, yazi, ipucu] of ek) { const s = el('span', 'ek', simge, yazi); s.title = ipucu; lejant.append(s); }
}

/* ---------- müdür kartı ---------- */
const mudurFazla = el('span', 'cip'), mudurOzet = el('span', 'ozet'), mudurIs = el('span', 'is');
const mudurKart = el('div', 'mudur-kart', el('div', 'sira', el('b', '', 'MÜDÜR'), mudurFazla), mudurOzet, mudurIs);
mudurKart.hidden = true;
mudurKart.addEventListener('click', () => sec(MUDUR));
katman.append(mudurKart);
let mudurSoru = null;
const sayim = (liste, d) => liste.filter(x => x.ajan.durum === d).length;
function mudurIcerigi() {
  const { oturumlar, durum } = yerlesim.mudur;
  const fazla = Math.max(0, oturumlar.length - MONITOR_SINIRI);
  yaz(mudurFazla, `+${fazla} ekran`); mudurFazla.hidden = !fazla;
  const c = sayim(oturumlar, 'calisiyor'), b = sayim(oturumlar, 'bekliyor');
  yaz(mudurOzet, !durum ? 'müdür yok' : `${oturumlar.length} oturum · ${c ? `${c} çalışıyor` : b ? `${b} bekliyor` : 'hepsi boşta'}`);
  const ilk = oturumlar[0]?.ajan;
  yaz(mudurIs, !ilk ? 'açık komuta oturumu yok' : ilk.durum !== 'bosta' ? kisalt(ilk.su_an || ilk.ad) : 'liste için tıkla');
  mudurIs.title = !ilk ? '' : ilk.durum !== 'bosta' ? String(ilk.su_an || ilk.ad || '') : 'Oturum listesi için tıkla';
  mudurOzet.title = mudurOzet.textContent;
  mudurKart.dataset.durum = durum || 'yok';
  if (durum) { rozetAl(MUDUR, { arac: 'claude', hesap: 'ana' }); modelYaz(MUDUR, mudurModeli(oturumlar)); }
  if ((durum === 'bekliyor') !== !!mudurSoru) {
    if (mudurSoru) { mudurSoru.remove(); mudurSoru = null; } else mudurSoru = simgeKur('soru');
  }
}

/* ---------- danışman kartı (balon) ---------- */
const danismanModel = el('span', 's-model'), danismanIs = el('span', 'is');
const danismanKart = el('div', 'danisman-kart', el('div', 'sira', el('b', '', 'Danışman · Fable'), danismanModel), danismanIs);
danismanModel.dataset.tur = 'fable';
danismanKart.hidden = true;
danismanKart.addEventListener('click', () => sec(DANISMAN));
katman.append(danismanKart);
function danismanIcerigi() {
  const d = yerlesim.danisman, a = d.kayit?.ajan;
  yaz(danismanModel, a?.model_ad || 'Fable 5.2');
  danismanModel.title = a?.model || '';
  yaz(danismanIs, kisalt(d.metin, 90) + (d.ek ? ` (+${d.ek})` : ''));
  danismanIs.title = d.metin;
  danismanKart.dataset.durum = d.durum;
  if (d.durum !== 'bos') rozetAl(DANISMAN, { arac: 'fable' });
}

/* ---------- bekleme odası ---------- */
const beklemeEtiketleri = new Map();     // anahtar -> {e, saat, adi}
const beklemeTabela = el('div', 'bekleme-tabela'), beklemeFazla = el('button', 'bekleme-fazla');
beklemeFazla.type = 'button';
beklemeTabela.addEventListener('click', () => gorunumSec('takvim'));
beklemeFazla.addEventListener('click', () => gorunumSec('takvim'));
katman.append(beklemeTabela, beklemeFazla);
let beklemeSayisi = 0, oncekiBekleme = new Map();
const takvimAnahtari = k => 'bekle:' + String(k.id ?? k.baslik ?? '');
const takvimKaydi = anahtar => takvim.kayitlar.find(k => takvimAnahtari(k) === anahtar);
// yerleşime koltukları ve saati gelip ayrılanları ekler
function beklemeHesapla(simdi = Date.now()) {
  const hepsi = bekleyenler(takvim.kayitlar, simdi);
  beklemeSayisi = hepsi.length;
  const liste = hepsi.slice(0, BEKLEME_SINIRI).map(({ kayit, zaman }) => ({
    anahtar: takvimAnahtari(kayit), arac: kayit.arac, hesap: kayit.hesap, kayit, zaman }));
  const simdiki = new Set(hepsi.map(x => takvimAnahtari(x.kayit)));
  yerlesim.gelen = new Set([...oncekiBekleme].filter(([k, zaman]) => !simdiki.has(k) && zaman <= simdi).map(([k]) => k));
  oncekiBekleme = new Map(liste.map(x => [x.anahtar, x.zaman]));
  yerlesim.bekleme = liste;
}
function beklemeIcerigi() {
  const var_ = new Set();
  for (const b of yerlesim.bekleme ?? []) {
    var_.add(b.anahtar);
    let x = beklemeEtiketleri.get(b.anahtar);
    if (!x) {
      const simge = el('i', 'simge'), saatYazi = el('b'), adi = el('span');
      const e = el('div', 'bekleme-etiket', el('div', 'sira', simge, saatYazi), adi);
      e.addEventListener('click', () => sec(b.anahtar));
      e.dataset.id = b.anahtar;
      katman.append(e);
      beklemeEtiketleri.set(b.anahtar, x = { e, saat: saatYazi, adi, simge, tur: '' });
    }
    const tur = maskotTuru(b);
    if (x.tur !== tur) { x.tur = tur; x.simge.replaceChildren(amblemTuvali(tur, false, 40)); }
    yaz(x.saat, saatKisa(b.zaman) + (sureKisa(b.kayit.sonraki) ? `·${sureKisa(b.kayit.sonraki)}` : ''));
    yaz(x.adi, String(b.kayit.baslik || '—'));
    x.e.title = `${saatKisa(b.zaman)}${baslamasina(b.kayit.sonraki) ? ` · ${baslamasina(b.kayit.sonraki)}` : ''} · ${b.kayit.baslik || '—'}\n${b.kayit.ne || ''}`;
  }
  for (const [k, x] of beklemeEtiketleri) if (!var_.has(k)) { x.e.remove(); beklemeEtiketleri.delete(k); }
  yaz(beklemeTabela, !takvim.hazir ? (takvim.hata ? 'Bekleme odası · veri yok' : 'Bekleme odası')
    : `Bekleme odası · ${beklemeSayisi || 'boş'}`);
}

const tabela = el('div', 'tabela'), fazlaDugme = el('button', 'fazla');
let fazlaSayisi = { gorunen: 0, n: 0 };     // kanıt betiği için: köşede görünen koltuk + pul
fazlaDugme.type = 'button';
tabela.addEventListener('click', () => sec('bosta-listesi'));
fazlaDugme.addEventListener('click', () => sec('bosta-listesi'));
katman.append(tabela, fazlaDugme);

function sahnedekiler() {
  if (!yerlesim) return [];
  return [
    ...yerlesim.masalar.map(m => ({ ...m, tip: 'masa' })),
    ...yerlesim.yardimcilar.map(m => ({ ...m, tip: 'yardimci' })),
    ...yerlesim.dinlenme.map(m => ({ ...m, tip: 'koltuk' })),
  ];
}

function etiketIcerigi() {
  const var_ = new Set();
  for (const o of sahnedekiler()) {
    var_.add(o.anahtar);
    const a = o.ajan, x = etiketAl(o.anahtar);
    const p = parcala(a);
    yaz(x.adi, p.ad);
    x.e.title = ad(a);
    x.e.style.setProperty('--masa', vurguRengi(a));
    yaz(x.arac, aracAd(a));
    const cip = a.hesap === 'hesap2' ? 'H2' : a.hesap === 'ana' ? 'ana' : '';
    yaz(x.cip, cip); x.cip.hidden = !cip; x.cip.classList.toggle('h2', cip === 'H2');
    const isTam = String(a.su_an || a.gorev || a.proje || '');
    yaz(x.is, kisalt(isTam));
    x.is.title = isTam; x.adi.title = ad(a);
    yaz(x.durum, bilgisayarda(a) ? BILGISAYAR : p.rol ? `${durumAd(a)} · ${p.rol}` : durumAd(a));
    x.durum.title = x.durum.textContent;
    yaz(x.sure, (!cubukluMu(a) && ilerlemeKisa(a)) || sure(o.tip === 'koltuk' ? a.bosta_dk ?? a.sure_dk : a.sure_dk));
    x.sinif = renkSinifi(a);
    rozetAl(o.anahtar, a);
    modelYaz(o.anahtar, a);
    const simge = o.tip === 'koltuk' ? (x.sinif === 'uyuyor' || o.anahtar === yerlesim.uyuyan ? 'zzz' : '') : a.durum === 'bekliyor' ? 'soru' : '';
    if ((x.simge?.className || '') !== simge) { x.simge?.remove(); x.simge = simge ? simgeKur(simge) : null; }
  }
  for (const [k, x] of etiketler) if (!var_.has(k)) { x.e.remove(); x.simge?.remove(); etiketler.delete(k); }
  mudurIcerigi();
  danismanIcerigi();
  beklemeIcerigi();
  if (yerlesim.mudur.durum) var_.add(MUDUR);
  if (yerlesim.danisman.durum !== 'bos') var_.add(DANISMAN);
  for (const [k, x] of rozetler) if (!var_.has(k)) { rozetSil(x); rozetler.delete(k); }
}

const kesisir = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
const kutu = (x, y, w, h) => ({ x0: x, y0: y, x1: x + w, y1: y + h });
const koy = (e, x, y) => { e.style.transform = `translate(${Math.round(x)}px,${Math.round(y)}px)`; };

// Sıra: müdür kartı, amblem rozetleri (hiç gizlenmez), zorunlu Zzz, simgeler, tabelalar, en son masa kartları.
// Dinlenme etiketi yalnız üzerine gelince ya da seçince.
function etiketYerlestir() {
  const W = kap.clientWidth, H = kap.clientHeight, k = sahne.gorus.k;
  const ekranda = b => b.x0 >= 2 && b.x1 <= W - 2 && b.y0 >= 2 && b.y1 <= H - 2;
  // ustler: HTML öğeleri; govdeler: maskot ve monitörler (rozet kendi maskotunun üstüne değebilir)
  const ustler = [...document.querySelectorAll('header > *'), lejant].map(e => e.getBoundingClientRect())
    .map(b => ({ x0: b.left, y0: b.top, x1: b.right, y1: b.bottom }));
  const liste = sahnedekiler();
  const maskotlar = new Map(liste.map(o => [o.anahtar, sahne.maskotEkran(o.anahtar)]));
  const mudurMaskot = sahne.maskotEkran(MUDUR), mudurMasa = sahne.monitorEkran(MUDUR);
  const danismanMaskot = sahne.maskotEkran(DANISMAN), danismanMasa = sahne.monitorEkran(DANISMAN);
  const govdeler = [...maskotlar.values(), mudurMaskot, mudurMasa, danismanMaskot, danismanMasa,
    ...(yerlesim.bekleme ?? []).map(b => sahne.maskotEkran(b.anahtar)),
    ...liste.map(o => sahne.monitorEkran(o.anahtar))].filter(Boolean);
  // bekleme odası dinlenme köşesinin hemen arkasında: rozet ve simgeler mümkünse koltuktakilere binmez
  const bekleyenKutulari = (yerlesim.bekleme ?? []).map(b => sahne.maskotEkran(b.anahtar)).filter(Boolean);
  const odaDisi = b => !bekleyenKutulari.some(d => kesisir(b, d));
  const serbest = b => !ustler.some(d => kesisir(b, d));
  const bos = b => ekranda(b) && serbest(b) && !govdeler.some(d => kesisir(b, d));
  const tut = (e, b) => { e.hidden = false; koy(e, b.x0, b.y0); ustler.push(b); return b; };

  // rozet başın hemen üstünde; boyu yakınlaştırmayla değişir ama okunur alt sınırın altına inmez
  const rozetYeri = new Map();
  const rozetKoy = (anahtar, oran, enAzPx, enCokPx, etiketSart = true) => {
    const x = rozetler.get(anahtar), bas = sahne.basEkran(anahtar);
    if (!x || !bas) return null;
    const boy = Math.round(Math.max(enAzPx, Math.min(enCokPx, k * oran))), cx = (bas.x0 + bas.x1) / 2;
    // model etiketi rozetin hemen altında: ikisi birlikte yer arar
    let me = 0, mb = 0;
    if (x.model) { x.m.hidden = false; me = x.m.offsetWidth; mb = x.m.offsetHeight + 2; }
    const dene = (en, yuk) => {
      const kaydir = [[0, 0], [0, -boy * .4], [-boy * .7, 0], [boy * .7, 0], [0, -boy], [-boy, -boy * .5], [boy, -boy * .5]];
      if (en > boy) kaydir.push([-en * .6, 0], [en * .6, 0], [0, -yuk], [-en, -yuk * .5], [en, -yuk * .5], [0, -yuk * 1.5]);
      return kaydir.map(([dx, dy]) => kutu(cx - en / 2 + dx, bas.y0 + 3 - yuk + dy, en, yuk));
    };
    let en = Math.max(boy, me), adaylar = dene(en, boy + mb);
    let b = adaylar.find(a => serbest(a) && ekranda(a) && odaDisi(a));
    if (!b && mb && !etiketSart) {
      // dinlenme köşesi sıkışıksa etiket gizlenir (üzerine gelince kart, panelde Model satırı)
      x.m.hidden = true; mb = 0; en = boy; adaylar = dene(boy, boy);
      b = adaylar.find(a => serbest(a) && ekranda(a) && odaDisi(a));
    }
    b ??= adaylar.find(a => serbest(a) && ekranda(a)) ?? adaylar.find(serbest);
    b ??= adaylar[0];
    if (mb) koy(x.m, b.x0 + (en - me) / 2, b.y0 + boy + 1);
    x.e.style.width = x.e.style.height = boy + 'px';
    if (x.iki) x.e.style.setProperty('--iki', Math.max(IKI_PX, Math.round(boy * .44)) + 'px');
    x.e.hidden = false;
    koy(x.e, b.x0 + (en - boy) / 2, b.y0);
    ustler.push(b);
    rozetYeri.set(anahtar, b);
    return b;
  };

  // müdür rozeti ve kartı: her zaman görünür
  const mudurRozet = rozetKoy(MUDUR, .72, 28, 52);
  {
    mudurKart.hidden = false;
    mudurKart.classList.toggle('secili', sahneSecimi(secili) === MUDUR);
    const w = mudurKart.offsetWidth, h = mudurKart.offsetHeight, m = mudurMaskot ?? mudurMasa;
    const cx = (m.x0 + m.x1) / 2, tavan = mudurRozet?.y0 ?? m.y0;
    const adaylar = [[0, 0], [-60, 0], [60, 0], [0, -20], [-110, 20], [110, 20]]
      .map(([dx, dy]) => kutu(cx - w / 2 + dx, tavan - h - 6 + dy, w, h));
    adaylar.push(kutu((mudurRozet?.x1 ?? m.x1) + 8, tavan, w, h), kutu((mudurRozet?.x0 ?? m.x0) - w - 8, tavan, w, h));
    tut(mudurKart, adaylar.find(b => ekranda(b) && serbest(b))
      ?? kutu(Math.max(2, Math.min(W - w - 2, cx - w / 2)), Math.max(2, tavan - h - 6), w, h));
  }
  // danışman kartı: masanın üstünde balon, her zaman görünür
  const danismanRozet = rozetKoy(DANISMAN, .5, 24, 40);
  if (danismanMasa) {
    danismanKart.hidden = false;
    danismanKart.classList.toggle('secili', sahneSecimi(secili) === DANISMAN);
    const w = danismanKart.offsetWidth, h = danismanKart.offsetHeight, m = danismanMaskot ?? danismanMasa;
    const cx = (m.x0 + m.x1) / 2, tavan = danismanRozet?.y0 ?? m.y0;
    const adaylar = [];
    for (const dy of [0, -18, -36, -56]) for (const dx of [0, -40, 40, -80, 80]) adaylar.push(kutu(cx - w / 2 + dx, tavan - h - 8 + dy, w, h));
    adaylar.push(kutu(danismanMasa.x1 + 8, tavan, w, h), kutu(danismanMasa.x0 - w - 8, tavan, w, h),
      kutu(cx - w / 2, danismanMasa.y1 + 4, w, h));
    tut(danismanKart, adaylar.find(bos) ?? adaylar.find(b => ekranda(b) && serbest(b))
      ?? kutu(Math.max(2, Math.min(W - w - 2, cx - w / 2)), Math.max(2, tavan - h - 8), w, h));
  }
  const beklemeTabelasiKoy = () => {
    const t = sahne.beklemeTabelasi, p = sahne.ekran(t.x, t.y, t.z);
    const KAYDIRMA = [];
    for (const dy of [0, -14, 20, -34, 42, 66]) for (const dx of [0, -50, 50, -100, 100, 160]) KAYDIRMA.push([dx, dy]);
    // dar ekranda oda küçülür: yukarıdakiler yetmezse daha uzak yerlere de bakılır (geniş ekranda ilk adaylar tutar)
    for (const dy of [-60, 90, -90, 120]) for (const dx of [0, -50, 50, -100, 100, -150, 150, -200, 200]) KAYDIRMA.push([dx, dy]);
    // tabela ile +N tek parça yer arar: pul her zaman etiketin hemen sağında
    const n = beklemeSayisi - (yerlesim.bekleme?.length ?? 0);
    yaz(beklemeFazla, `+${n}`);
    beklemeFazla.title = `${n} iş daha: takvimi aç`;
    beklemeTabela.hidden = false;
    beklemeFazla.hidden = !(n > 0);
    let tw = 0, th = 0, w = 0, h = 0, yer = null;
    const fw = n > 0 ? beklemeFazla.offsetWidth : 0, fh = n > 0 ? beklemeFazla.offsetHeight : 0;
    // önce tam yazı; sığmazsa (dar ekran) kısa yazı: "Bekleme · N"
    for (const kisa of [false, true]) {
      if (kisa && !takvim.hazir) break;
      if (kisa) yaz(beklemeTabela, `Bekleme · ${beklemeSayisi || 'boş'}`);
      tw = beklemeTabela.offsetWidth; th = beklemeTabela.offsetHeight;
      w = tw + (n > 0 ? fw + 3 : 0); h = Math.max(th, fh);
      yer = KAYDIRMA.map(([dx, dy]) => kutu(p.x - w / 2 + dx, p.y - h + dy, w, h)).find(bos);
      if (yer) break;
    }
    if (!yer && takvim.hazir) {
      // kalabalık dar sahne: odaya en yakın boş kutuyu ızgarada ara (önce hiçbir şeye binmeyen, olmazsa yalnız yazılara binmeyen)
      const izgara = [];
      for (let y = 2; y + h <= H - 2; y += 8) for (let x = 2; x + w <= W - 2; x += 8) izgara.push(kutu(x, y, w, h));
      const uzak = b => Math.hypot((b.x0 + b.x1) / 2 - p.x, (b.y0 + b.y1) / 2 - p.y);
      izgara.sort((a, b) => uzak(a) - uzak(b));
      yer = izgara.find(bos) ?? izgara.find(serbest) ?? null;
    }
    beklemeTabela.hidden = !yer;
    beklemeFazla.hidden = !yer || !(n > 0);
    if (yer) {
      koy(beklemeTabela, yer.x0, yer.y0 + (h - th) / 2);
      if (n > 0) koy(beklemeFazla, yer.x0 + tw + 3, yer.y0 + (h - fh) / 2);
      ustler.push(yer);
    }
  };
  if (W <= 600) beklemeTabelasiKoy();   // dar ekranda oda küçük: oda tabelası ilk yeri alır, etiketler kalan yere
  // bekleme etiketleri: saat ve kısa ad başın üstünde; sıkışırsa yalnız saat
  for (const b of yerlesim.bekleme ?? []) {
    const x = beklemeEtiketleri.get(b.anahtar), m = sahne.maskotEkran(b.anahtar);
    if (!x || !m) continue;
    x.e.hidden = false;
    x.e.classList.toggle('secili', secili === b.anahtar);
    let yer = null;
    // önce iki satırlık ad, sığmazsa tek satır, en son yalnız saat
    for (const boy of ['', 'tek', 'dar']) {
      x.e.classList.toggle('tek', boy === 'tek');
      x.e.classList.toggle('dar', boy === 'dar');
      const w = x.e.offsetWidth, h = x.e.offsetHeight, cx = (m.x0 + m.x1) / 2;
      const adaylar = [];
      for (const dy of [0, -8, -18, -30]) for (const dx of [0, -14, 14, -28, 28]) adaylar.push(kutu(cx - w / 2 + dx, m.y0 - h - 2 + dy, w, h));
      adaylar.push(kutu(m.x0 - w - 2, m.y0, w, h), kutu(m.x1 + 2, m.y0, w, h));
      yer = adaylar.find(bos);
      if (yer) break;
    }
    if (yer) tut(x.e, yer); else x.e.hidden = true;
  }
  if (W > 600) beklemeTabelasiKoy();

  // önce bütün rozetler yerini alır (masadakiler, arkadaki önce), sonra simgeler
  for (const o of [...liste].sort((a, b) => (a.tip === 'koltuk') - (b.tip === 'koltuk') || maskotlar.get(a.anahtar).y1 - maskotlar.get(b.anahtar).y1))
    rozetKoy(o.anahtar, o.tip === 'masa' ? .6 : .44, o.tip === 'masa' ? 26 : 21, o.tip === 'masa' ? 46 : 32, o.tip !== 'koltuk');

  // simgeler başın yanında durur; zorunlu olan (müdürün ?, en az bir Zzz) gizlenmez
  const simgeKoy = (e, anahtar, zorunlu) => {
    const bas = sahne.basEkran(anahtar), r = rozetYeri.get(anahtar);
    if (!bas) return;
    const zzz = e.className === 'zzz', boy = zzz ? 26 : 24, cx = (bas.x0 + bas.x1) / 2;
    const sag = [Math.max(bas.x1, r?.x1 ?? 0) + 1, bas.y0 - 6], sol = [Math.min(bas.x0, r?.x0 ?? 1e9) - boy - 1, bas.y0 - 4];
    const m = sahne.maskotEkran(anahtar);
    // başın yanı, olmazsa maskotun tamamının yanı (kalkan el simgenin altında kalmasın)
    const adaylar = [...(zzz ? [sag, sol] : [sol, sag]), [m.x0 - boy - 1, bas.y0], [m.x1 + 1, bas.y0]];
    for (const dy of [-8, -24, -40, 16, 36, -60, 56]) for (const dx of [0, -22, 22, -36, 36, -54, 54]) adaylar.push([cx - boy / 2 + dx, (r?.y0 ?? bas.y0) + dy]);
    const kutular = adaylar.map(([px, py]) => kutu(px, py - 3, boy, boy + 3));
    const acik = b => ekranda(b) && serbest(b);
    // zzz bekleme odasındaki maskota aitmiş gibi okunmasın: ona kendi başından belirgin uzak dursun
    const uzaklik = (a, b) => Math.hypot((a.x0 + a.x1 - b.x0 - b.x1) / 2, (a.y0 + a.y1 - b.y0 - b.y1) / 2);
    const kendinin = b => !zzz || bekleyenKutulari.every(d => uzaklik(b, d) > uzaklik(b, bas) * 1.25);
    const yer = kutular.find(b => bos(b) && kendinin(b)) ?? (zorunlu ? kutular.find(b => acik(b) && kendinin(b) && !kesisir(b, m)) : null) ?? kutular.find(b => bos(b) && kendinin(b)) ?? (zorunlu ? kutular.find(b => acik(b) && !govdeler.some(d => kesisir(b, d))) ?? kutular.find(b => acik(b) && !kesisir(b, m)) ?? kutular.find(acik) ?? kutular[0] : null);
    e.hidden = !yer;
    if (yer) { koy(e, yer.x0, yer.y0 + 3); ustler.push(yer); }
  };
  const zorunlu = etiketler.get(yerlesim.uyuyan)?.simge;
  if (zorunlu) simgeKoy(zorunlu, yerlesim.uyuyan, true);
  if (mudurSoru) simgeKoy(mudurSoru, MUDUR, true);
  for (const o of liste) {
    const x = etiketler.get(o.anahtar);
    if (x?.simge && o.anahtar !== yerlesim.uyuyan) simgeKoy(x.simge, o.anahtar, false);
  }

  // dinlenme tabelası ve +N rozeti
  const bostaSayisi = yerlesim.dinlenme.length + yerlesim.fazla.length;
  const sabit = (e, nokta, goster, kaydir) => {
    e.hidden = !goster;
    if (!goster) return;
    const w = e.offsetWidth, h = e.offsetHeight, p = sahne.ekran(nokta.x, nokta.y, nokta.z);
    const yer = kaydir.map(([dx, dy]) => kutu(p.x - w / 2 + dx, p.y - h / 2 + dy, w, h)).find(bos);
    e.hidden = !yer;
    if (yer) { koy(e, yer.x0, yer.y0); ustler.push(yer); }
  };
  // +N: köşedeki boşlardan ekranda görünmeyenler (koltuk dolu ya da kadraj dışında); varsa pul her zaman ekranda
  const gorunenKoltuk = yerlesim.dinlenme.filter(o => { const m = maskotlar.get(o.anahtar); return m && ekranda(m); }).length;
  const n = bostaSayisi - gorunenKoltuk;
  fazlaDugme.textContent = `+${n}`;
  fazlaDugme.title = `${n} boşta ajan daha: listeyi aç`;
  sabit(fazlaDugme, sahne.dinlenmeMerkezi, n > 0, [[0, 0], [0, 22], [30, 10], [-30, 10], [0, 44], [60, 30]]);
  if (n > 0 && fazlaDugme.hidden) {
    // köşe kadraj dışında ya da dolu: pul ekran içine, boş bir yere çekilir; yer yoksa yine de gösterilir
    const w = fazlaDugme.offsetWidth || 40, h = fazlaDugme.offsetHeight || 28, d0 = sahne.dinlenmeMerkezi, p = sahne.ekran(d0.x, d0.y, d0.z);
    const ust = (document.querySelector('header').offsetHeight || 60) + 4;
    const cx = Math.max(6, Math.min(W - w - 6, p.x - w / 2)), cy = Math.max(ust, Math.min(H - h - 50, p.y - h / 2));
    const adaylar = [];
    for (const dy of [0, 34, -34, 68, -68, 102, 136]) for (const dx of [0, 46, -46, 92, -92]) adaylar.push(kutu(cx + dx, cy + dy, w, h));
    const yer = adaylar.find(bos) ?? adaylar.find(b => ekranda(b) && serbest(b)) ?? adaylar.find(ekranda) ?? kutu(cx, cy, w, h);
    fazlaDugme.hidden = false;
    koy(fazlaDugme, yer.x0, yer.y0); ustler.push(yer);
  }
  fazlaSayisi = { gorunen: gorunenKoltuk, n: n > 0 ? n : 0 };
  tabela.textContent = `Dinlenme köşesi · ${bostaSayisi} ajan`;
  sabit(tabela, sahne.dinlenmeOnu, true, [[0, 12], [0, 34], [-70, 24], [70, 40], [0, 58], [0, -16]]);

  // seçim yerleşimi değiştirmez: seçili kart yalnız çerçeveyle vurgulanır
  const oncelik = o => (o.ajan.durum === 'bekliyor' ? 0 : o.tip === 'masa' ? 1 : 2);
  const masadakiler = liste.filter(o => o.tip !== 'koltuk')
    .sort((a, b) => oncelik(a) - oncelik(b) || maskotlar.get(a.anahtar).y0 - maskotlar.get(b.anahtar).y0);
  const KAYDIR = [];
  for (const dy of [0, -10, -22, -36, -50]) for (const dx of [0, -16, 16, -34, 34, -54, 54, -76, 76]) KAYDIR.push([dx, dy]);
  const yerBul = (o, boy, adaylar, alinan) => {
    const m = maskotlar.get(o.anahtar), cx = (m.x0 + m.x1) / 2, [w, h] = balonBoy(boy, o.ajan);
    const rz = rozetYeri.get(o.anahtar), tavan = Math.min(m.y0, rz?.y0 ?? m.y0);
    const kutular = adaylar.map(([dx, dy]) => kutu(cx - w / 2 + dx, tavan - h - 8 + dy, w, h));
    // üstte yer yoksa rozetin iki yanı
    if (rz) for (const dy of [0, -18, 18, -36]) kutular.push(kutu(rz.x1 + 5, rz.y1 - h + 6 + dy, w, h), kutu(rz.x0 - w - 5, rz.y1 - h + 6 + dy, w, h));
    // o da olmazsa daha aşağıdan, maskotun da dışından (bekleme odasının önündeki masa)
    if (rz) for (const dy of [22, 28, 36, 54, 72]) kutular.push(kutu(Math.max(rz.x1, m.x1) + 5, rz.y1 - h + 6 + dy, w, h), kutu(Math.min(rz.x0, m.x0) - w - 5, rz.y1 - h + 6 + dy, w, h));
    for (const b of kutular) {
      const dis = { x0: b.x0 - 1, y0: b.y0 - 1, x1: b.x1 + 1, y1: b.y1 + 6 };
      if (bos(dis) && !alinan.some(d => kesisir(dis, d))) {
        alinan.push(dis);
        return { boy, b, ok: Math.max(14, Math.min(w - 14, cx - b.x0)) };
      }
    }
    return null;
  };
  const BOYLAR = ['tam', 'kisa', 'mini'];
  const dene = tavan => {
    const alinan = [], sonuc = new Map();
    for (const o of masadakiler)
      for (const boy of BOYLAR.slice(BOYLAR.indexOf(tavan))) {
        const s = yerBul(o, boy, KAYDIR, alinan);
        if (s) { sonuc.set(o.anahtar, s); break; }
      }
    return { alinan, sonuc };
  };
  // kısaltma yalnız kalabalıkta: tam boyda açıkta kalan olursa daha küçük tavan denenir
  let secim = dene('tam');
  for (const tavan of ['kisa', 'mini']) {
    if (secim.sonuc.size === masadakiler.length) break;
    const aday = dene(tavan);
    if (aday.sonuc.size > secim.sonuc.size) secim = aday;
  }
  // dinlenme köşesi: seçili olan boş yer bulursa, üzerine gelinen her durumda gösterilir
  for (const o of liste.filter(o => o.tip === 'koltuk' && (o.anahtar === secili || o.anahtar === uzerinde))) {
    const m = maskotlar.get(o.anahtar), yan = (m.x1 - m.x0) / 2 + 101;
    let s = yerBul(o, 'tam', [...KAYDIR, [yan, 70], [-yan, 70], [0, -70], [yan, 130], [0, m.y1 - m.y0 + 82]], secim.alinan);
    if (!s && o.anahtar === uzerinde) {
      const [bw, bh] = balonBoy('tam', o.ajan), x = Math.max(2, Math.min(W - bw - 2, (m.x0 + m.x1) / 2 - bw / 2)), y = Math.max(2, m.y0 - bh - 8);
      s = { boy: 'tam', b: kutu(x, y, bw, bh), ok: (m.x0 + m.x1) / 2 - x, ipucu: true };
    }
    if (s) secim.sonuc.set(o.anahtar, s);
  }
  for (const o of liste) {
    const x = etiketler.get(o.anahtar), s = secim.sonuc.get(o.anahtar);
    x.e.hidden = !s;
    if (!s) continue;
    x.e.className = `etiket ${s.boy}${seritMi(o.ajan) && s.boy !== 'mini' ? ' cubuklu' : ''} ${x.sinif}${o.anahtar === secili ? ' secili' : ''}${s.ipucu ? ' ipucu' : ''}`;
    balonSatiriYaz(x.cubuk, o.ajan, s.boy);
    koy(x.e, s.b.x0, s.b.y0);
    x.e.style.setProperty('--ok', Math.round(s.ok) + 'px');
  }

  const bosYazi = $('bos');
  const masaYok = !yerlesim.masalar.length && !yerlesim.yardimcilar.length && yerlesim.mudur.durum !== 'calisiyor';
  bosYazi.hidden = !masaYok;
  if (masaYok) {
    bosYazi.textContent = veri?.hazir ? 'Şu an çalışan ajan yok' : 'Veriler toplanıyor…';
    const p = sahne.ekran(2.5, 0, 2.5);
    bosYazi.style.left = p.x + 'px'; bosYazi.style.top = p.y + 'px';
  }
  // masa kartlarının puanı (tam 3, kısa 2, mini 1): kadraj seçimi bunu kıyaslar
  return masadakiler.reduce((t, o) => t + 3 - (BOYLAR.indexOf(secim.sonuc.get(o.anahtar)?.boy ?? '') + 4) % 4, 0);
}

/* ---------- panel ---------- */
// kesilebilen metin: üzerine gelince tamamı görünür
const baslikla = (e, tam) => { e.title = String(tam ?? ''); return e; };
const satirlar = liste => el('div', 'liste', ...liste.map(({ anahtar, ajan }, i) => {
  const b = el('button', renkSinifi(ajan), el('i', 'nokta'), baslikla(el('span', '', (danismanMi(ajan) ? 'Danışman · ' : '') + parcala(ajan).ad), ad(ajan)),
    el('em', '', `${durumAd(ajan)} · ${sure(ajan.durum === 'bosta' ? ajan.bosta_dk ?? ajan.sure_dk : ajan.sure_dk)}`), mesajRozeti(ajan));
  b.type = 'button';
  b.title = ad(ajan);
  b.addEventListener('click', () => sec(anahtar));
  return b;
}));

const baslikli = (baslik, tam = baslik) => {
  const kapatDugme = el('button', 'kapat', '×');
  kapatDugme.type = 'button';
  kapatDugme.title = 'Seçimi kaldır';
  kapatDugme.addEventListener('click', () => sec(null));
  return el('div', 'kimlik', baslikla(el('h2', '', baslik), tam), kapatDugme);
};

const sonKlasor = yol => String(yol || '').split(/[\\/]/).filter(Boolean).pop() || '—';
const mudurSatirlari = liste => el('div', 'oturumlar', ...liste.map(({ anahtar, ajan }) => {
  const b = el('button', renkSinifi(ajan),
    el('div', 'sira', el('i', 'nokta'), baslikla(el('span', 'ad', kisaAd(ad(ajan))), ad(ajan)),
      ajan.hesap === 'hesap2' && baslikla(el('b', 'cip h2', '2'), 'Hesap 2'),
      el('em', '', `${durumAd(ajan)} · ${sure(ajan.durum === 'bosta' ? ajan.bosta_dk ?? ajan.sure_dk : ajan.sure_dk)}`)),
    baslikla(el('div', 'alt', `${sonKlasor(ajan.proje)} · ${kisalt(ajan.su_an || '—')}`), `${ajan.proje || '—'} · ${ajan.su_an || '—'}`));
  b.type = 'button';
  b.title = ad(ajan);
  b.addEventListener('click', () => sec(anahtar));
  return b;
}));

const KAYIT_AD = { bekliyor: 'Bekliyor', kuyrukta: 'Kuyrukta', gonderildi: 'Gönderildi', hata: 'Hata', iptal: 'İptal edildi' };
const iptalEdilen = new Set(), iptalHatasi = new Map();    // kayıt kimliğine göre
// kayıtlar yeniden eskiye; mesaj ve sonuç yalnız metin olarak basılır
const kuyrukListesi = (kayitlar, isGoster) => el('ul', 'kuyruk', ...[...kayitlar].reverse().map(r => {
  const sira = el('div', 'sira', el('b', '', KAYIT_AD[r.durum] || r.durum), el('em', '', (isGoster ? `${r.is_adi} · ` : '') + saat(r.eklendi)));
  if (r.durum === 'bekliyor' && komutAcik) {
    const b = el('button', 'iptal-dugme', 'İptal');
    b.type = 'button';
    b.disabled = iptalEdilen.has(r.id);
    b.addEventListener('click', () => iptalEt(r.id));
    sira.append(b);
  }
  const sonuc = r.sonuc || (r.durum === 'bekliyor' ? 'iş bitince gönderilecek' : '');
  const e = el('li', 'kayit ' + r.durum, sira, el('p', 'mesaj', r.mesaj), sonuc && el('p', 'sonuc', sonuc),
    r.durum === 'bekliyor' && iptalHatasi.has(r.id) && el('p', 'iptal-hata', iptalHatasi.get(r.id)));
  e.dataset.kayit = r.id;
  return e;
}));

let panelImzasi = '';
function panelCiz() {
  const parcalar = [];
  const gorunen = [...ajanlar].map(([anahtar, ajan]) => ({ anahtar, ajan })).filter(x => x.ajan.durum !== 'kapali');
  const a = ajanlar.get(secili);
  const planli = String(secili).startsWith('bekle:') ? takvimKaydi(secili) : null;
  if (planli) {
    // salt okunur: takvimde düzenleme ve çalıştırma yok
    const k = planli, dl = el('dl');
    for (const [alanAdi, v] of [['Kaynak', KAYNAK_AD[k.kaynak] || k.kaynak || '—'], ['Araç', TAKVIM_ARAC_AD[k.arac] || k.arac || '—'],
      ['Hesap', TAKVIM_HESAP_AD[k.hesap] || '—'], ['Model', k.model || '—'], ['Müdür', k.mudur || '—'], ['Tekrar', k.tekrar || '—'],
      ['Sonraki', saat(k.sonraki) + (vaktiGecmis(k) ? ' (vakti geçmiş)' : '') + (baslamasina(k.sonraki) ? ` · ${baslamasina(k.sonraki)}` : '')], ['Son çalışma', saat(k.son)], ['Sonuç', k.sonuc || '—'], ['Etkin', k.etkin ? 'Evet' : 'Hayır']])
      dl.append(el('dt', '', alanAdi), el('dd', '', v));
    parcalar.push(baslikli(String(k.baslik || '—')), el('p', 'suan', String(k.ne || '—')), dl,
      el('p', 'ipucu-satiri', 'Salt okunur kayıt.'));
  } else if (a) {
    const r = renkSinifi(a);
    if (sahneSecimi(secili) === MUDUR) {
      const geri = el('button', 'geri', '‹ Müdür oturumları');
      geri.type = 'button';
      geri.addEventListener('click', () => sec(MUDUR));
      parcalar.push(geri);
    }
    parcalar.push(baslikli(kisaAd(ad(a)), ad(a)),
      el('div', r, el('span', 'rozet', el('i', 'nokta'), `${durumAd(a)} · ${sure(a.sure_dk)}`)));
    const bilgisayar = bilgisayarRozeti(a);
    if (bilgisayar) parcalar.push(bilgisayar);
    const rozet = mesajRozeti(a);
    if (rozet) parcalar.push(rozet);
    if (a.su_an) parcalar.push(baslikla(el('p', 'suan', kisalt(a.su_an)), a.su_an));
    if (a.kuyruk?.length) parcalar.push(el('h3', '', 'MESAJ KUYRUĞU'), kuyrukListesi(a.kuyruk));
    const dl = el('dl');
    for (const [k, v] of [['Araç', aracAd(a)], ...(a.model_ad ? [['Model', modelHapi(a)]] : []), ['Hesap', hesapAd(a.hesap)], ['Proje', a.proje || '—'],
      ['Durum', durumAd(a) + (a.durum === 'bosta' && a.bosta_dk != null ? ` (${sure(a.bosta_dk)})` : '')],
      ['Başladı', saat(a.basladi)], ['Son etkinlik', saat(a.son_etkinlik)], ['Süre', sure(a.sure_dk)], ...ilerlemeSatirlari(a).filter(([ad]) => ad !== 'Başladı' && ad !== 'Süre'), ['Görev', a.gorev || '—']])
      dl.append(el('dt', '', k), el('dd', '', v));
    parcalar.push(dl);
    const ust = a.ust_oturum && [...ajanlar].find(([k, x]) => k !== secili && x.oturum_id === a.ust_oturum);
    if (ust) parcalar.push(el('h3', '', 'ÜST OTURUM'), satirlar([{ anahtar: ust[0], ajan: ust[1] }]));
    const alt = [...ajanlar].filter(([k, x]) => k !== secili && a.oturum_id && x.ust_oturum === a.oturum_id)
      .map(([anahtar, ajan]) => ({ anahtar, ajan }));
    parcalar.push(el('h3', '', `ALT AJANLAR (${alt.length})`), alt.length ? satirlar(alt) : el('p', 'alt-yazi', 'Yok'));
  } else if (secili === MUDUR && yerlesim) {
    const o = yerlesim.mudur.oturumlar;
    parcalar.push(baslikli('Müdür'), el('p', 'alt-yazi', 'Senin konuştuğun komuta oturumları'),
      el('p', 'alt-yazi', o.length ? `${o.length} oturum · ${sayim(o, 'calisiyor')} çalışıyor · ${sayim(o, 'bekliyor')} bekliyor` : 'Müdür yok: açık komuta oturumu bulunmuyor'),
      mudurSatirlari(o));
  } else if (secili === DANISMAN && yerlesim) {
    const d = yerlesim.danisman;
    parcalar.push(baslikli('Danışman · Fable'), el('p', 'alt-yazi', 'Müdür olmayan Fable danışmaları'),
      el('p', 'suan', d.metin), d.hepsi.length ? satirlar(d.hepsi) : el('p', 'alt-yazi', 'Kayıt yok'));
  } else if (secili === 'bosta-listesi') {
    const liste = yerlesim ? [...yerlesim.dinlenme, ...yerlesim.fazla] : [];
    liste.sort((x, y) => (x.ajan.bosta_dk ?? 1e9) - (y.ajan.bosta_dk ?? 1e9));
    const uyuyan = liste.filter(x => renkSinifi(x.ajan) === 'uyuyor').length;
    parcalar.push(baslikli('Dinlenme köşesi'), el('p', 'alt-yazi', `${liste.length} ajan (hazır ${liste.length - uyuyan}, uyuyor ${uyuyan})`), satirlar(liste));
  } else {
    const say = r => gorunen.filter(x => renkSinifi(x.ajan) === r).length;
    const b = bostaMetni();
    parcalar.push(el('h2', '', 'Ofis özeti'), el('div', 'alt-yazi', `${gorunen.length} ajan izleniyor`),
      el('div', 'alt-yazi', `Boşta ${b.sayi} ${b.ayrinti}`),
      el('div', 'ipucu-satiri', 'Masaya ya da karta tıklayınca ayrıntılar burada açılır.'),
      el('div', 'sayilar', ...['calisiyor', 'bekliyor', 'hazir', 'uyuyor'].map(r =>
        el('div', 'sayi ' + r, el('b', '', say(r)), el('span', '', DURUM_AD[r])))),
      el('h3', '', 'RENKLER'),
      el('div', 'lejant', ...[['calisiyor', 'klavye başında'], ['bekliyor', 'el kaldırmış, yanıt bekliyor'],
        ['hazir', 'boşta, dinlenme köşesinde'], ['uyuyor', `boşta, ${UZUN_BOSTA_DK} dakikadan uzun`]].map(([r, not]) =>
        el('div', r, el('i', 'nokta'), el('span', '', DURUM_AD[r] + ' ', el('em', '', '· ' + not))))));
    // işi ekrandan düşmüş bekleyen mesaj da buradan iptal edilebilir
    const kuyrukta = (veri?.kuyruk ?? []).filter(r => r.durum === 'bekliyor');
    if (kuyrukta.length) parcalar.push(el('h3', '', `BEKLEYEN MESAJLAR (${kuyrukta.length})`), kuyrukListesi(kuyrukta, true));
    const bekleyen = gorunen.filter(x => x.ajan.durum === 'bekliyor');
    if (bekleyen.length) parcalar.push(el('h3', '', 'SENİ BEKLEYENLER'), satirlar(bekleyen));
    const calisan = gorunen.filter(x => x.ajan.durum === 'calisiyor');
    parcalar.push(el('h3', '', 'ÇALIŞANLAR'), calisan.length ? satirlar(calisan) : el('p', 'alt-yazi', 'Yok'));
  }
  for (const h of veri?.hatalar ?? []) parcalar.push(baslikla(el('p', 'hata-notu', 'Okunamayan kaynak: ' + kisalt(h, 120)), String(h)));
  // değişmediyse dokunma: kaydırma ve imleç yerinde kalsın
  const kap_ = el('div', '', ...parcalar);
  const imza = kap_.innerHTML + secili;
  if (imza === panelImzasi) return;
  panelImzasi = imza;
  const konum = icerik.scrollTop;
  icerik.replaceChildren(...parcalar);
  icerik.scrollTop = konum;
}

// sahnede vurgulanacak istasyon: komuta oturumlarının hepsi müdür masasıdır
function sahneSecimi(k) {
  if (k === DANISMAN || yerlesim?.danisman.hepsi.some(x => x.anahtar === k)) return DANISMAN;
  if (yerlesim?.bekleme?.some(x => x.anahtar === k)) return k;
  if (k === MUDUR || yerlesim?.mudur.oturumlar.some(x => x.anahtar === k)) return MUDUR;
  return ajanlar.has(k) ? k : null;
}
function sec(k) {
  secili = k;
  icerik.scrollTop = 0;
  sahne.sec(sahneSecimi(k));
  sema.sec(k);
  panelCiz();
  komutCiz();
  if (gorunum === 'takvim') takvimGorunumu();
  kirli = true;
}

/* ---------- komut kutusu: panelin yenilenmesinden bağımsız, yazılan silinmez ---------- */
const metinKutusu = $('komut-metin'), gonderDugme = $('komut-gonder'), onay = $('onay');
let belirtec = '', komutAcik = false, kutuKimligi = null, bekleyenKomut = null, gonderiliyor = false;
const taslaklar = new Map(), sonuclar = new Map();   // oturum_id -> yazılan / son sonuç
async function belirtecAl() {
  if (!belirtecIstenir(PANEL)) { komutCiz(); return; }   // panelde CSRF veri yanıtıyla gelir
  try {
    const r = await fetch('api/belirtec', { cache: 'no-store' });
    const d = await r.json();
    belirtec = String(d.belirtec || '');
    komutAcik = r.ok && d.komut_acik === true;
  } catch { komutAcik = false; }
  komutCiz();
}
const isAdaylari = a => !!a && a.hesap === 'hesap2' && !a.ust_oturum && !!a.oturum_id;
const isAdlari = new Map();              // oturum_id -> iş adı; iş bitince `gorev` alanı düşse de kutu açık kalır
const komutaUygun = a => isAdaylari(a) && isAdlari.has(a.oturum_id);
// her kuyruk kaydı tek ajana bağlanır: önce o adla çalışan iş, yoksa aynı oturum
function kuyruguDagit(liste, kayitlar) {
  const adaylar = liste.filter(isAdaylari);
  for (const a of adaylar) { a.kuyruk = []; if (a.gorev) isAdlari.set(a.oturum_id, a.gorev); }
  const klasor = y => sonKlasor(y).toLowerCase();
  for (const r of kayitlar) {
    const a = adaylar.find(x => x.durum !== 'kapali' && x.gorev === r.is_adi && klasor(x.proje) === klasor(r.proje))
      ?? adaylar.find(x => x.oturum_id === r.oturum_id);
    if (!a) continue;
    a.kuyruk.push(r);
    isAdlari.set(a.oturum_id, a.gorev || r.is_adi);
  }
  for (const a of adaylar) a.bekleyen_mesaj = a.kuyruk.filter(r => r.durum === 'bekliyor').length;
}
function komutCiz() {
  // takvim salt okunurdur: orada mesaj kutusu yoktur
  document.querySelector('.komut-kutu').hidden = gorunum === 'takvim' || String(secili).startsWith('bekle:');
  const a = ajanlar.get(secili), uygun = komutaUygun(a), etkin = uygun && komutAcik;
  const kimlik = uygun ? a.oturum_id : null;
  if (kimlik !== kutuKimligi) {
    // her işin taslağı ayrı: bir işe yazılan başka işe gitmez
    if (kutuKimligi) taslaklar.set(kutuKimligi, metinKutusu.value);
    kutuKimligi = kimlik;
    metinKutusu.value = (kimlik && taslaklar.get(kimlik)) || '';
  }
  metinKutusu.disabled = !etkin;
  metinKutusu.placeholder = etkin ? 'Bu işe mesaj yaz…' : uygun ? 'Komut gönderme kapalı' : 'Mesaj için bir gorev.py işi seç';
  gonderDugme.disabled = !etkin || gonderiliyor || !metinKutusu.value.trim();
  yaz(gonderDugme, gonderiliyor ? 'Ekleniyor…' : 'Kuyruğa ekle');
  yaz($('komut-not'), !uygun ? (a ? 'Yalnız gorev.py işlerine mesaj gönderilir' : 'Bir gorev.py işi seç')
    : komutAcik ? `Hedef iş: ${isAdlari.get(a.oturum_id)} · mesaj iş bitince gider` : 'Kapalı: sunucu komut göndermeden açılmış');
  const sonuc = kimlik && sonuclar.get(kimlik), alan = $('komut-sonuc');
  alan.hidden = !sonuc;
  yaz(alan, sonuc ? sonuc.metin : '');
  alan.classList.toggle('hata', !!sonuc && !sonuc.tamam);
}
metinKutusu.addEventListener('input', komutCiz);
gonderDugme.addEventListener('click', () => {
  const a = ajanlar.get(secili), mesaj = metinKutusu.value.trim();
  if (!komutaUygun(a) || !komutAcik || !mesaj) return;
  const gorev = isAdlari.get(a.oturum_id);
  bekleyenKomut = { oturum_id: a.oturum_id, gorev, mesaj };
  $('onay-metin').textContent = `Bu mesaj iş bitince ${gorev} işine gidecek, hesap 2 limitini harcar.`;
  $('onay-mesaj').textContent = mesaj;
  onay.showModal();
});
$('onay-vazgec').addEventListener('click', () => onay.close());
$('onay-tamam').addEventListener('click', async () => {
  const k = bekleyenKomut;
  bekleyenKomut = null;
  onay.close();
  if (!k || gonderiliyor) return;
  gonderiliyor = true;
  komutCiz();
  let sonuc;
  try {
    const { r, d } = await postala(komutEkleAdresi(PANEL), { oturum_id: k.oturum_id, mesaj: k.mesaj });
    sonuc = r.ok && d.tamam !== false && !d.hata ? { tamam: true, metin: `Kuyruğa eklendi: ${d.is || k.gorev}` }
      : { tamam: false, metin: `Kuyruğa eklenemedi: ${d.hata || r.status}` };
  } catch { sonuc = { tamam: false, metin: 'Kuyruğa eklenemedi: sunucuya ulaşılamadı' }; }
  gonderiliyor = false;
  sonuclar.set(k.oturum_id, sonuc);
  if (sonuc.tamam) {
    taslaklar.delete(k.oturum_id);
    if (kutuKimligi === k.oturum_id) metinKutusu.value = '';
  }
  komutCiz();
  yokla();
});
async function postala(yol, govde) {
  const r = await fetch(yol, {
    method: 'POST', headers: { [PANEL ? 'X-CSRF' : 'X-Ofis-Belirtec']: belirtec, 'Content-Type': 'application/json' },
    body: JSON.stringify(PANEL && yol === komutEkleAdresi(true) ? { hedef: govde.oturum_id, mesaj: govde.mesaj } : govde),
  });
  if (r.status === 403) belirtecAl();
  return { r, d: await r.json().catch(() => ({})) };
}
async function iptalEt(id) {
  if (iptalEdilen.has(id)) return;
  iptalEdilen.add(id);
  iptalHatasi.delete(id);
  panelCiz();
  try {
    const { r, d } = await postala(komutIptalAdresi(PANEL), { id });
    if (!r.ok || d.tamam === false || d.hata) iptalHatasi.set(id, `İptal edilemedi: ${d.hata || r.status}`);
  } catch { iptalHatasi.set(id, 'İptal edilemedi: sunucuya ulaşılamadı'); }
  iptalEdilen.delete(id);
  panelCiz();
  yokla();
}
belirtecAl();

/* ---------- veri ---------- */
function uygula(yeni) {
  const ilk = !veri?.hazir;
  veri = yeni;
  const liste = Array.isArray(yeni.ajanlar) ? yeni.ajanlar : [];
  const k = anahtarlar(liste);
  ajanlar = new Map(liste.map((a, i) => [k[i], a]));
  kuyruguDagit(liste, Array.isArray(yeni.kuyruk) ? yeni.kuyruk : []);
  yerlesim = yerlestir(liste, hafiza);
  hafiza = yerlesim.durum;
  beklemeHesapla();
  // gizli görünüm çizilmez; sekmeye dönünce son veriyle kurulur
  if (gorunum === 'ofis') sahne.guncelle(yerlesim, ilk);
  if (istenenSecim && yeni.hazir) {
    const hedef = istenenSecim === 'ilk'
      ? [...yerlesim.masalar].sort((a, b) => (a.ajan.durum !== 'calisiyor') - (b.ajan.durum !== 'calisiyor'))[0]?.anahtar
        ?? yerlesim.yardimcilar[0]?.anahtar
      : istenenSecim;
    istenenSecim = null;
    if (hedef) secili = hedef;
  }
  if (secili && !['bosta-listesi', MUDUR, DANISMAN].includes(secili) && !ajanlar.has(secili) && !takvimKaydi(secili)) secili = null;
  sahne.sec(sahneSecimi(secili));
  sema.sec(secili);

  const gorunen = liste.filter(a => a.durum !== 'kapali');
  for (const d of ['calisiyor', 'bekliyor', 'bosta']) $('say-' + d).textContent = gorunen.filter(a => a.durum === d).length;
  $('say-ayrinti').textContent = bostaMetni().ayrinti;
  const masa = yerlesim.masalar.length + yerlesim.yardimcilar.length;
  $('altbaslik').textContent = yeni.hazir ? `${masa} masa · ${gorunen.length} ajan` : 'veriler toplanıyor…';
  $('saat-deger').textContent = yeni.hazir ? saat(yeni.zaman, true) : '—';
  seritSigdir();
  gorunumuCiz();
  panelCiz();
  komutCiz();
}
function gorunumuCiz() {
  if (!veri) return;
  if (gorunum === 'sema') {
    sema.ciz([...ajanlar.values()], !!veri.hazir);
    if (veri.hazir) window.__semaHazir = true;
  } else if (gorunum === 'takvim') {
    takvimGorunumu();
  } else {
    etiketIcerigi();
    kirli = true;
  }
}

/* ---------- takvim: seyrek yoklama; uç yoksa sayfanın geri kalanı etkilenmez ---------- */
const TAKVIM_MS = 60000;
let takvimZamanlayici = 0, takvimIstegi = false, takvimGeldi = false;
function takvimGorunumu() {
  takvimCiz($('takvim'), takvim, secili, { el, sec, amblem: a => el('i', 's-amblem', amblemTuvali(maskotTuru(a), false, 48)) });
  if (takvim.hazir) window.__takvimHazir = true;
}
async function takvimYokla() {
  clearTimeout(takvimZamanlayici);
  if (PANEL || kapandi || document.hidden || takvimIstegi) return;   // panelde takvim /api/ajanlar-veri yanıtıyla gelir
  takvimIstegi = true;
  try {
    const r = await fetch('api/takvim', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
    if (!r.ok) throw new Error(r.status);
    const d = await r.json();
    if (!Array.isArray(d.kayitlar)) throw new Error('bicim');
    takvim = { hazir: true, hata: false, kayitlar: d.kayitlar.filter(Boolean), hatalar: Array.isArray(d.hatalar) ? d.hatalar : [] };
  } catch { takvim = { ...takvim, hata: true }; }
  takvimIstegi = false;
  if (kapandi) return;
  takvimSonrasi();
  takvimZamanlayici = setTimeout(takvimYokla, TAKVIM_MS);
}
function takvimSonrasi() {
  if (yerlesim) {
    beklemeHesapla();
    if (gorunum === 'ofis') sahne.guncelle(yerlesim, !takvimGeldi);
    takvimGeldi = true;
    sahne.sec(sahneSecimi(secili));
    gorunumuCiz();
    panelCiz();
  } else if (gorunum === 'takvim') takvimGorunumu();
}
function panelTakvimi(t) {
  if (t && Array.isArray(t.kayitlar)) {
    takvim = { hazir: true, hata: false, kayitlar: t.kayitlar.filter(Boolean), hatalar: Array.isArray(t.hatalar) ? t.hatalar : [] };
  } else takvim = { ...takvim, hata: true };
  takvimSonrasi();
}

let zamanlayici = 0, istek = null, sonZaman = null, sonYeni = performance.now(), hazirKare = 0;
async function yokla() {
  clearTimeout(zamanlayici);
  if (kapandi || document.hidden || istek) return;
  istek = new AbortController();
  const iptal = setTimeout(() => istek?.abort(), 8000);
  let bekle = YOKLAMA_MS;
  try {
    const r = await fetch(veriAdresi(PANEL), { cache: 'no-store', signal: istek.signal });
    if (!r.ok) throw new Error(r.status);
    let d = await r.json();
    if (PANEL) {
      const p = panelYaniti(d);
      panelYas = p.yas_sn; panelAlindi = performance.now();
      belirtec = p.csrf; komutAcik = !!p.csrf;
      d = p.durum;
      if (!kapandi) { uygula(d); panelTakvimi(p.takvim); komutCiz(); panelTazelik(); }
    } else {
      if (!d.hazir) bekle = 800;
      if (d.zaman !== sonZaman) { sonZaman = d.zaman; sonYeni = performance.now(); }
      if (!kapandi) uygula(d);
    }
  } catch { /* kopma uyarısı zaman aşımından gelir */ }
  clearTimeout(iptal);
  istek = null;
  if (!kapandi && !document.hidden) zamanlayici = setTimeout(yokla, bekle);
}
// panel kipi: veri PC'den gelir; yaş sunucudan bildirilir, aradaki süre eklenir
function panelTazelik() {
  const yas = panelYas === null ? null : panelYas + (performance.now() - panelAlindi) / 1000;
  const m = tazelikMetni(yas), pc = yas === null || yas >= PC_KAPALI_SN;
  $('tazelik').hidden = false;
  yaz($('tazelik'), m);
  $('uyari').textContent = 'PC kapalı olabilir: ofis verisi eski';
  $('uyari').hidden = kapandi || document.hidden || !pc;
}
setInterval(() => {
  if (PANEL) return panelTazelik();
  $('uyari').hidden = kapandi || document.hidden || performance.now() - sonYeni <= KOPMA_MS;
}, 1000);

/* ---------- görünüm: sığdır, kaydır, yakınlaştır ---------- */
function sigdirHedefi(odaDahil = !dar) {
  const W = kap.clientWidth, H = kap.clientHeight, n = sahne.icerik(odaDahil, [...ajanlar.values()].some(a => a.model_ad) ? 16 : 0);
  const ust = (document.querySelector('header').offsetHeight || 60) + 2, alt = 8, yan = 6;
  const olc = k => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const b of n) {
      x0 = Math.min(x0, b.u0 * k - b.l); x1 = Math.max(x1, b.u1 * k + b.r);
      y0 = Math.min(y0, -b.w1 * k - b.t); y1 = Math.max(y1, -b.w0 * k);
    }
    return { x0, x1, y0, y1 };
  };
  let a = 8, z = 82;
  for (let i = 0; i < 24; i++) {
    const k = (a + z) / 2, b = olc(k);
    if (b.x1 - b.x0 <= W - 2 * yan && b.y1 - b.y0 <= H - ust - alt) a = k; else z = k;
  }
  const b = olc(a);
  return { u: (b.x0 + b.x1) / 2 / a, w: -((b.y0 + b.y1) / 2 - (ust - alt) / 2) / a, k: a };
}
// Bütün oda kadraja girer; bu yüzden herhangi bir masa kartı küçülecekse eski sıkı kadraj kullanılır.
let dar = false, kadrajImzasi = '';
function kadrajSec() {
  const masalar = [...yerlesim.masalar, ...yerlesim.yardimcilar];
  const imza = [kap.clientWidth, kap.clientHeight, document.querySelector('header').offsetHeight,
    ...masalar.map(m => m.yuva + m.ajan.durum + (m.ajan.model_ad || '')), yerlesim.mudur.durum].join('|');
  if (imza === kadrajImzasi) return;
  kadrajImzasi = imza;
  const onceki_ = { ...sahne.gorus };
  const puan = odaDahil => {
    Object.assign(sahne.gorus, sigdirHedefi(odaDahil));
    sahne.kameraYaz();
    return etiketYerlestir();
  };
  const odali = puan(true);
  dar = odali < 3 * masalar.length && puan(false) > odali;
  Object.assign(sahne.gorus, onceki_);
  sahne.kameraYaz();
  kirli = true;
}
const enAz = () => Math.min(14, sigdirHedefi(true).k);
function yakinlastir(carpan, px, py) {
  const g = sahne.gorus, W = kap.clientWidth, H = kap.clientHeight;
  const k = Math.max(enAz(), Math.min(190, g.k * carpan));
  g.u += (px - W / 2) * (1 / g.k - 1 / k);
  g.w -= (py - H / 2) * (1 / g.k - 1 / k);
  g.k = k;
  otomatik = false;
  sahne.kameraYaz();
  kirli = true;
}
kap.addEventListener('wheel', e => {
  e.preventDefault();
  yakinlastir(Math.exp(-e.deltaY * .0013), e.clientX, e.clientY);
}, { passive: false });

let surukleme = null;
kap.addEventListener('pointerdown', e => {
  if (e.button !== 0 || e.target !== sahne.tuval) return;
  surukleme = { x: e.clientX, y: e.clientY, tasindi: false };
  sahne.tuval.setPointerCapture(e.pointerId);
});
kap.addEventListener('pointermove', e => {
  if (!surukleme) {
    if (e.target === sahne.tuval && yerlesim) {
      const k = sahne.vur(e.clientX, e.clientY);
      kap.classList.toggle('ustunde', !!k);
      if (k !== uzerinde) { uzerinde = k; kirli = true; }
    }
    return;
  }
  const dx = e.clientX - surukleme.x, dy = e.clientY - surukleme.y;
  if (!surukleme.tasindi && Math.hypot(dx, dy) < 5) return;
  surukleme = { x: e.clientX, y: e.clientY, tasindi: true };
  kap.classList.add('surukle');
  sahne.gorus.u -= dx / sahne.gorus.k;
  sahne.gorus.w += dy / sahne.gorus.k;
  otomatik = false;
  sahne.kameraYaz();
  kirli = true;
});
kap.addEventListener('pointerup', e => {
  if (surukleme && !surukleme.tasindi && yerlesim) sec(sahne.vur(e.clientX, e.clientY));
  surukleme = null;
  kap.classList.remove('surukle');
});
kap.addEventListener('pointerleave', () => { uzerinde = null; kirli = true; });
kap.addEventListener('pointercancel', () => { surukleme = null; kap.classList.remove('surukle'); });
$('sigdir').addEventListener('click', () => { otomatik = true; });

/* ---------- sekmeler: Ofis (3D) ve Şema; aynı yoklama verisi ---------- */
const sema = semaKur($('sema'), $('sema-yuzde'), {
  el, sec, ad, parcala, aracAd, durumAd, sure, ilerlemeKisa, cubukKur, cubukYaz, modelHapi, mudurModeli, mesajRozeti, markaSimgesi, bilgisayarRozeti,
  amblem: a => el('i', 's-amblem', amblemTuvali(maskotTuru(a), false, 48), a.hesap === 'hesap2' && ikiIsareti()),
});
$('sema-uzak').addEventListener('click', () => sema.yakinlastir(1 / 1.2));
$('sema-yakin').addEventListener('click', () => sema.yakinlastir(1.2));
$('sema-sigdir').addEventListener('click', () => sema.sigdir());

const GORUNUM_ANAHTARI = 'ajanOfisi.gorunum';
const hashGorunumu = () => ({ '#ofis': 'ofis', '#sema': 'sema', '#takvim': 'takvim' }[location.hash]);
function kayitliGorunum() {
  try {
    const g = localStorage.getItem(GORUNUM_ANAHTARI);
    return g === 'sema' || g === 'takvim' ? g : 'ofis';
  } catch { return 'ofis'; }
}
function gorunumSec(g) {
  gorunum = g;
  try { localStorage.setItem(GORUNUM_ANAHTARI, g); } catch { /* depolama kapalıysa yalnız hash kalır */ }
  if (location.hash !== '#' + g) history.replaceState(null, '', '#' + g);
  document.body.dataset.gorunum = g;
  $('sahne').hidden = g !== 'ofis';
  $('sema').hidden = g !== 'sema';
  $('takvim').hidden = g !== 'takvim';
  komutCiz();
  for (const b of document.querySelectorAll('.sekmeler button')) b.setAttribute('aria-selected', String(b.dataset.gorunum === g));
  seritSigdir();
  semaKonumu();
  if (g === 'ofis') {
    boyutla();
    if (yerlesim) { sahne.guncelle(yerlesim, true); sahne.sec(sahneSecimi(secili)); }
  }
  gorunumuCiz();
  donguAyarla();
}
// Üst şerit tek satır: "Ofisi kapat" sağ kenardan taşıyorsa adımlar sırayla uygulanır (ölçüme dayalı).
// Kısalanın bilgisi kendi title'ında, tümden gizlenenin bilgisi "…" hapının title'ında kalır.
const SERIT_ADIMLARI = ['ayrinti', 'saat-on', 'lejant', 'saat', 'bosta', 'bekliyor', 'calisiyor', 'baslik', 'sigdir', 'yakinlik', 'sik'];
function seritSigdir() {
  const serit = document.querySelector('header'), fazla = $('serit-fazla');
  const hap = s => serit.querySelector('.hap.' + s);
  const gizlenen = {
    lejant: () => gorunum === 'sema' && 'Renkler: turuncu çalışıyor, sarı bekliyor, yeşil hazır, gri uyuyor',
    saat: () => `son güncelleme ${$('saat-deger').textContent}`,
    bosta: () => gorunum === 'ofis' && `Boşta ${$('say-bosta').textContent} ${$('say-ayrinti').textContent}`,
    bekliyor: () => gorunum === 'ofis' && `Bekliyor ${$('say-bekliyor').textContent}`,
    calisiyor: () => gorunum === 'ofis' && `Çalışıyor ${$('say-calisiyor').textContent}`,
  };
  serit.classList.remove(...SERIT_ADIMLARI.map(a => 'kis-' + a));
  fazla.hidden = true;
  const bilgi = [];
  const sag = serit.getBoundingClientRect().right - parseFloat(getComputedStyle(serit).paddingRight);
  // sağdaki son görünür parça (panelde "Ofisi kapat" gizli olduğundan o ölçülemez); dar ekranda şerit sarıldığı için taşma olmaz
  const son = () => [...serit.children].reverse().find(e => e.getClientRects().length);
  for (const a of SERIT_ADIMLARI) {
    const e = son();
    if (!e || e.getBoundingClientRect().right <= sag + .5) break;
    serit.classList.add('kis-' + a);
    const b = gizlenen[a]?.();
    if (b) { bilgi.push(b); fazla.hidden = false; fazla.title = bilgi.join('\n'); }
  }
  hap('hazir').title = `Boşta ${$('say-bosta').textContent} ${$('say-ayrinti').textContent}`;
  $('saat').title = `son güncelleme ${$('saat-deger').textContent}`;
}
// şema, üst şeridin altından başlar
function semaKonumu() {
  $('sema').style.top = $('takvim').style.top = document.querySelector('header').offsetHeight + 'px';
}
for (const b of document.querySelectorAll('.sekmeler button')) b.addEventListener('click', () => gorunumSec(b.dataset.gorunum));
addEventListener('hashchange', () => { const g = hashGorunumu(); if (g && g !== gorunum) gorunumSec(g); });
addEventListener('keydown', e => {
  if (e.key !== 'Escape' || onay.open) return;       // onay penceresini tarayıcı kapatır
  if (e.target === metinKutusu) metinKutusu.blur(); else sec(null);
});

if (!eskiSaatGorunur(PANEL)) $('saat').hidden = true;
if (!kapatGorunur(PANEL)) { $('ofisi-kapat').hidden = true; $('ofisi-kapat').style.display = 'none'; }
$('ofisi-kapat').addEventListener('click', async () => {
  if (PANEL) return;
  if (!confirm('Ofis kapatılsın mı? Yerel sunucu duracak. Ajanlar etkilenmez.')) return;
  try {
    const r = await fetch('api/kapat', { method: 'POST', headers: { 'X-Ajan-Ofisi': '1' } });
    if (!r.ok) throw new Error(r.status);
  } catch {
    alert('Sunucu kapatılamadı.');
    return;
  }
  kapandi = true;
  clearTimeout(zamanlayici);
  clearTimeout(takvimZamanlayici);
  istek?.abort();
  cancelAnimationFrame(kare);
  $('uyari').hidden = true;
  $('kapandi').hidden = false;
});

/* ---------- çizim döngüsü ---------- */
let kare = 0, onceki = 0, kareSayisi = 0, olcumBasi = 0;
const olcum = window.__olcum = { fps: 0, cizim: 0, kare: 0 };
// 3D döngüsü yalnız sayfa görünürken ve Ofis sekmesinde döner
function donguAyarla() {
  cancelAnimationFrame(kare);
  if (document.hidden || kapandi || gorunum !== 'ofis') return;
  onceki = 0; olcumBasi = 0; kareSayisi = 0;
  kare = requestAnimationFrame(dongu);
}
function dongu(t) {
  kare = requestAnimationFrame(dongu);
  const dt = onceki ? Math.min(.1, (t - onceki) / 1000) : .016;
  onceki = t;
  if (yerlesim) {
    if (otomatik) {
      kadrajSec();
      const g = sahne.gorus, h = sigdirHedefi();
      const fark = Math.abs(h.u - g.u) + Math.abs(h.w - g.w) + Math.abs(h.k - g.k) / 10;
      if (fark > .002) {
        const o = hazirKare && fark > .02 ? 1 - Math.exp(-dt * 7) : 1;
        g.u += (h.u - g.u) * o; g.w += (h.w - g.w) * o; g.k += (h.k - g.k) * o;
        sahne.kameraYaz();
        kirli = true;
      }
    }
    sahne.ciz(t / 1000, dt);
    if (kirli) { kirli = false; etiketYerlestir(); }
    if (veri.hazir && ++hazirKare === 3) window.__hazir = true;
  }
  kareSayisi++;
  olcum.kare++;
  if (t - olcumBasi >= 1000) {
    if (olcumBasi) {
      olcum.fps = Math.round(kareSayisi * 1000 / (t - olcumBasi)); olcum.cizim = sahne.cizimSayisi();
      if (PANEL && !dusukGucAcik && dusukGuc(innerWidth, olcum.fps) && ++dusukFps >= 3) { dusukGucAcik = true; sahne.dusukGuc(true); }
      else if (!dusukGuc(innerWidth, olcum.fps)) dusukFps = 0;
    }
    kareSayisi = 0; olcumBasi = t;
  }
}
window.__maskotlar = () => [...sahnedekiler().map(o => o.anahtar), ...(yerlesim?.mudur.durum ? [MUDUR] : []),
  ...(yerlesim && yerlesim.danisman.durum !== 'bos' ? [DANISMAN] : [])]
  .map(k => ({ ad: k, ...sahne.maskotEkran(k) }));
window.__monitorlar = () => sahnedekiler().filter(o => o.tip !== 'koltuk')
  .map(o => ({ ad: o.anahtar, ...sahne.monitorEkran(o.anahtar) }));
window.__ikiler = () => sahne.ikiEkran();
window.__bekleyenler = () => (yerlesim?.bekleme ?? []).map(b => ({ ad: b.anahtar, ...sahne.maskotEkran(b.anahtar) }));
window.__bekleme = () => ({ toplam: beklemeSayisi, koltuk: yerlesim?.bekleme?.length ?? 0 });
window.__ekranlar = () => sahne.mudurEkranlari();
window.__isimlik = () => sahne.isimlikEkran();
// model etiketi görünmesi gereken maskotlar (dinlenme köşesinde sıkışınca gizlenebilir)
window.__modeller = () => [...sahnedekiler().filter(o => o.tip !== 'koltuk' && o.ajan.model_ad).map(o => o.anahtar),
  ...(yerlesim?.mudur.durum && mudurModeli(yerlesim.mudur.oturumlar) ? [MUDUR] : [])];
window.__oda = () => ({ ...sahne.odaEkran(), dar });
window.__sayilar = () => ({
  masa: yerlesim?.masalar.length, yardimci: yerlesim?.yardimcilar.length,
  dinlenme: yerlesim?.dinlenme.length, fazla: yerlesim?.fazla.length,
  mudur: yerlesim?.mudur.oturumlar.length,
});
// üst şeritteki Boşta sayısı = köşede görünen koltuk + pul + müdür + alt ajan
window.__bosta = () => ({ bar: Number($('say-bosta').textContent), ayrinti: $('say-ayrinti').textContent,
  ...fazlaSayisi, pul: fazlaDugme.hidden ? null : fazlaDugme.textContent, ...yerlesim?.bostaDokum });

function boyutla() {
  if (!kap.clientWidth || !kap.clientHeight) return;    // gizli sekmede boyut 0'dır
  sahne.boyutla(kap.clientWidth, kap.clientHeight);
  kirli = true;
}
new ResizeObserver(boyutla).observe(kap);
new ResizeObserver(() => { seritSigdir(); semaKonumu(); }).observe(document.querySelector('header'));

document.addEventListener('visibilitychange', () => {
  clearTimeout(zamanlayici);
  if (document.hidden || kapandi) { cancelAnimationFrame(kare); istek?.abort(); return; }
  takvimYokla();
  sonYeni = performance.now();            // gizliyken geçen süre kopma sayılmaz
  $('uyari').hidden = true;
  donguAyarla();
  // iptal edilen istek hâlâ kapanıyor olabilir
  zamanlayici = setTimeout(yokla, istek ? 100 : 0);
});
gorunumSec(PANEL ? varsayilanSekme(innerWidth, location.hash, (() => { try { return localStorage.getItem(GORUNUM_ANAHTARI); } catch { return null; } })())
  : hashGorunumu() || kayitliGorunum());
if (!document.hidden) { yokla(); takvimYokla(); }
