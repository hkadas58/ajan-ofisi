// Saf şema yerleşimi: ajan listesi -> kartlar (x, y, w, h) ve bağlantı yolları. DOM yok.
import { anahtarlar, mudurMu, danismanMi, danismanMasasi, UZUN_BOSTA_DK } from './yerlesim.js';

export const KART = { en: 208, boy: 100 };
export const MUDUR_LISTE = 3;                 // müdür kartındaki satır; fazlası +N
export const EKIP_LISTE = 4;
const GIRINTI = 12;                           // sütun omurgasının payı
const EKIP_GIRINTI = 14;
const GRUP_ARA = 10, ALT_SUTUN_ARA = 6, KART_ARA = 14, EKIP_ARA = 12, BASLIK_BOY = 24, PAY = 16;
const MUDUR_EN = 288, SEN = { en: 200, boy: 78 };
// EKİP satırı iki satırlık ad taşır
const SATIR = 20, EKIP_SATIR = 34, FAZLA = 19;
const EKIP_MODEL = 18, MESAJ_SATIRI = 20;      // model hapı ve bekleyen mesaj rozetinin ek payı
const MARKA = { en: 270, boy: 34 };
const DANISMAN_BOY = 108, YAN_ARA = 44;

export const GRUPLAR = [
  ['h2', 'CLAUDE · HESAP 2 İŞLERİ'], ['claude', 'CLAUDE AJANLARI'], ['codex', 'CODEX'],
  ['agy', 'ANTIGRAVITY'], ['gemini', 'GEMINI'], ['deepseek', 'DEEPSEEK'], ['diger', 'DİĞER'],
];

export const renk = a => (a.durum === 'bosta' ? ((a.bosta_dk ?? 0) >= UZUN_BOSTA_DK ? 'uyuyor' : 'hazir')
  : a.durum === 'kapali' ? 'uyuyor' : a.durum);
const SIRA = { calisiyor: 0, bekliyor: 1, hazir: 2, uyuyor: 3 };
const ortakDurum = uyeler => uyeler.map(u => renk(u.ajan)).sort((a, b) => (SIRA[a] ?? 4) - (SIRA[b] ?? 4))[0] ?? 'uyuyor';

export function grubu(a) {
  const x = String(a.arac || '').toLowerCase();
  if (x.includes('claude')) return a.hesap === 'hesap2' ? 'h2' : 'claude';
  if (x.includes('codex')) return 'codex';
  if (x.includes('agy') || x.includes('antigravity')) return 'agy';
  if (x.includes('gemini')) return 'gemini';
  if (x.includes('deepseek')) return 'deepseek';
  return 'diger';
}

// başlığı ham URL olan oturum: alan adı + yolun ilk parçası; tam metin title'da kalır
export function kisaAd(s) {
  s = String(s ?? '');
  const m = /^\s*(?:https?:\/\/|www\.)([^\s/?#]+)([^\s?#]*)(.*)$/is.exec(s);
  if (!m) return s;
  const parcalar = m[2].split('/').filter(Boolean);
  const ilk = parcalar[0] ? '/' + (parcalar[0].length > 16 ? parcalar[0].slice(0, 15) : parcalar[0]) : '';
  const fazlasi = parcalar.length > 1 || (parcalar[0]?.length ?? 0) > 16 || m[3].trim() !== '';
  return m[1].replace(/^www\./i, '') + ilk + (fazlasi ? '…' : '');
}

const metin = v => (v == null ? '' : String(v));
const kararli = (x, y) => metin(x.ajan.basladi).localeCompare(metin(y.ajan.basladi)) || x.anahtar.localeCompare(y.anahtar);
// kart içi liste: çalışan ve bekleyen +N içinde kaybolmasın; aynı durumda sıra başlangıca göre sabit
const onceEtkin = (x, y) => (Math.min(SIRA[renk(x.ajan)] ?? 4, 2) - Math.min(SIRA[renk(y.ajan)] ?? 4, 2)) || kararli(x, y);
const listeBoyu = (n, sinir, satir = SATIR) => Math.min(n, sinir) * satir + (n > sinir ? FAZLA : 0);
const ekipBoyu = uyeler => 52 + listeBoyu(uyeler.length, EKIP_LISTE, EKIP_SATIR)
  + uyeler.slice(0, EKIP_LISTE).filter(u => u.ajan.model_ad).length * EKIP_MODEL + 8;
const mudurBoyu = n => 70 + listeBoyu(n, MUDUR_LISTE) + 8;
const y1 = v => Math.round(v * 10) / 10;

export function semaYerlestir(ajanlar, simdi = Date.now()) {
  const keys = anahtarlar(ajanlar);
  const gorunen = ajanlar.map((ajan, i) => ({ anahtar: keys[i], ajan })).filter(x => x.ajan.durum !== 'kapali');
  // Fable danışman ağaca girmez, müdürün yanındaki kendi kartında durur
  const acik = gorunen.filter(x => !danismanMi(x.ajan));
  const masa = danismanMasasi(ajanlar, simdi, keys);
  const komuta = acik.filter(x => mudurMu(x.ajan)).sort(onceEtkin);

  const cocukMu = a => !!a.ust_oturum && a.ust_oturum !== a.oturum_id;
  const kimlik = new Map();
  for (const x of acik) {
    const k = x.ajan.oturum_id;
    if (k && (!kimlik.has(k) || !cocukMu(x.ajan))) kimlik.set(k, x);
  }
  // alt ajanın bağlanacağı en üstteki görünen oturum; yoksa kendisi tek kart olur
  const kok = x => {
    const gorulen = new Set([x]);
    let u = x;
    while (cocukMu(u.ajan)) {
      const p = kimlik.get(u.ajan.ust_oturum);
      if (!p || gorulen.has(p)) break;
      gorulen.add(p);
      u = p;
    }
    return u;
  };
  const ekipler = new Map();                  // üst anahtar | 'mudur' -> üyeler
  const tekil = [];
  for (const x of acik) {
    if (mudurMu(x.ajan)) continue;
    const u = kok(x);
    if (u === x) { tekil.push(x); continue; }
    const k = mudurMu(u.ajan) ? 'mudur' : u.anahtar;
    if (!ekipler.has(k)) ekipler.set(k, []);
    ekipler.get(k).push(x);
  }
  for (const u of ekipler.values()) u.sort(onceEtkin);

  const dugumler = [], baglar = [];
  const sen = { id: 'sen', tip: 'sen', w: SEN.en, h: SEN.boy, durum: 'hazir', bekleyen: gorunen.filter(x => x.ajan.durum === 'bekliyor').length };
  const mudur = { id: 'mudur', tip: 'mudur', w: MUDUR_EN, h: mudurBoyu(komuta.length), durum: ortakDurum(komuta), uyeler: komuta };

  // gruplar: her kart (varsa ekibiyle) bir birim; uzun grup alt sütunlara bölünür
  const gruplar = GRUPLAR.map(([id, ad]) => ({
    id, ad,
    birimler: tekil.filter(x => grubu(x.ajan) === id).sort(kararli).map(x => {
      const ekip = ekipler.get(x.anahtar);
      const kart = KART.boy + (x.ajan.bekleyen_mesaj ? MESAJ_SATIRI : 0) + (x.ajan.bilgisayar_kullaniyor ? MESAJ_SATIRI : 0);
      return { x, ekip, kart, boy: kart + (ekip ? EKIP_ARA + ekipBoyu(ekip) : 0) };
    }),
  })).filter(g => g.birimler.length);
  const toplam = gruplar.reduce((t, g) => t + g.birimler.reduce((s, b) => s + b.boy + KART_ARA, 0), 0);
  const sinir = Math.max(640, Math.min(1500, Math.sqrt(toplam * 190)));
  for (const g of gruplar) {
    g.sutunlar = [];
    let boy = Infinity;
    for (const b of g.birimler) {
      if (boy + b.boy > sinir) { g.sutunlar.push([]); boy = 0; }
      g.sutunlar.at(-1).push(b);
      boy += b.boy + KART_ARA;
    }
    g.en = g.sutunlar.length * (GIRINTI + KART.en) + (g.sutunlar.length - 1) * ALT_SUTUN_ARA;
  }

  const genislik = gruplar.reduce((t, g) => t + g.en, 0) + Math.max(0, gruplar.length - 1) * GRUP_ARA;
  // en soldaki kart PAY'dan başlar: dar ağaçta müdür kartı gruplardan geniştir
  const ilkSol = PAY - Math.min(0, genislik / 2 - (MUDUR_EN / 2 + YAN_ARA + KART.en));
  const merkez = ilkSol + genislik / 2;
  const marka = { id: 'marka', tip: 'marka', x: merkez - MARKA.en / 2, y: PAY, w: MARKA.en, h: MARKA.boy };
  Object.assign(sen, { x: merkez - SEN.en / 2, y: PAY + MARKA.boy + 8 });
  Object.assign(mudur, { x: merkez - MUDUR_EN / 2, y: sen.y + SEN.boy + 32 });
  const danisman = { id: 'danisman', tip: 'danisman', x: mudur.x - YAN_ARA - KART.en, y: mudur.y, w: KART.en, h: DANISMAN_BOY,
    masa, uyeler: masa.kayit ? [masa.kayit] : [],
    durum: masa.durum === 'bitti' ? 'hazir' : masa.durum === 'bos' ? 'uyuyor' : masa.durum };
  dugumler.push(marka, sen, mudur, danisman);
  baglar.push({ id: 'sen-mudur', d: `M ${y1(merkez)} ${sen.y + sen.h} L ${y1(merkez)} ${mudur.y}` });
  baglar.push({ id: 'danisman', d: `M ${y1(mudur.x)} ${mudur.y + 36} L ${y1(danisman.x + danisman.w)} ${mudur.y + 36}` });

  let alt = Math.max(mudur.y + mudur.h, danisman.y + danisman.h);
  const mudurEkibi = ekipler.get('mudur');
  if (mudurEkibi) {
    const e = { id: 'ekip:mudur', tip: 'ekip', ust: 'mudur', x: mudur.x + mudur.w + 44, y: mudur.y, w: KART.en, h: ekipBoyu(mudurEkibi), durum: ortakDurum(mudurEkibi), uyeler: mudurEkibi };
    dugumler.push(e);
    const oy = mudur.y + 36;
    baglar.push({ id: e.id, d: `M ${y1(mudur.x + mudur.w)} ${oy} C ${y1(mudur.x + mudur.w + 22)} ${oy} ${y1(e.x - 22)} ${oy} ${y1(e.x)} ${oy}` });
    alt = Math.max(alt, e.y + e.h);
  }

  const grupY = alt + 62;
  let sol = ilkSol;
  for (const g of gruplar) {
    const baslik = { id: 'grup:' + g.id, tip: 'grup', x: sol, y: grupY, w: g.en, h: BASLIK_BOY, ad: g.ad, sayi: g.birimler.length };
    dugumler.push(baslik);
    const x1 = sol + g.en / 2, y0 = mudur.y + mudur.h, dal = Math.max(y0, grupY - 56);
    baglar.push({ id: baslik.id, d: `M ${y1(merkez)} ${y0} L ${y1(merkez)} ${dal} C ${y1(merkez)} ${dal + 34} ${y1(x1)} ${grupY - 34} ${y1(x1)} ${grupY}` });
    g.sutunlar.forEach((sutun, i) => {
      const sx = sol + i * (GIRINTI + KART.en + ALT_SUTUN_ARA), omurga = y1(sx + 5), kx = sx + GIRINTI;
      let y = grupY + BASLIK_BOY + KART_ARA;
      for (const { x, ekip, kart } of sutun) {
        const k = { id: 'a:' + x.anahtar, tip: 'ajan', anahtar: x.anahtar, ajan: x.ajan, grup: g.id, x: kx, y, w: KART.en, h: kart, durum: renk(x.ajan) };
        dugumler.push(k);
        const orta = y + 30;
        baglar.push({ id: k.id, d: `M ${omurga} ${grupY + BASLIK_BOY} L ${omurga} ${orta - 8} Q ${omurga} ${orta} ${y1(sx + 12)} ${orta} L ${y1(kx)} ${orta}` });
        y += kart;
        if (ekip) {
          y += EKIP_ARA;
          const e = { id: 'ekip:' + x.anahtar, tip: 'ekip', ust: x.anahtar, grup: g.id, x: kx + EKIP_GIRINTI, y, w: KART.en - EKIP_GIRINTI, h: ekipBoyu(ekip), durum: ortakDurum(ekip), uyeler: ekip };
          dugumler.push(e);
          const bx = y1(kx + 9);
          baglar.push({ id: e.id, d: `M ${bx} ${k.y + k.h} L ${bx} ${y + 18} Q ${bx} ${y + 26} ${y1(e.x)} ${y + 26}` });
          y += e.h;
        }
        y += KART_ARA;
      }
    });
    sol += g.en + GRUP_ARA;
  }

  return {
    dugumler, baglar,
    en: Math.max(...dugumler.map(d => d.x + d.w)) + PAY,
    boy: Math.max(...dugumler.map(d => d.y + d.h)) + PAY,
  };
}
