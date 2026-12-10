// Saf yerleşim: ajan listesi -> masalar, yardımcılar, dinlenme köşesi. DOM ve three yok.
export const DINLENME_SINIRI = 6;
export const UZUN_BOSTA_DK = 30;
export const MUDUR = 'mudur';                        // müdür masasının sabit anahtarı
export const MONITOR_SINIRI = 6;                     // müdür masasındaki ekran sayısı; fazlası +N
const MUDUR_YANI = { sutun: .8, satir: -1 };         // müdür masasının ızgaradaki yeri: yardımcıları buraya yakın oturur
export const DANISMAN = 'danisman';                  // Fable danışman masasının sabit anahtarı
export const DANISMA_DK = 15;                         // biten danışma bu kadar süre masada yazar
const HATIRA_SINIRI = 200;

// Yuva numarasının ızgara yeri. Kare kabuk sırası: sayı artsa da eski yuvalar yerinden oynamaz.
export function yuvaKonumu(i) {
  const n = Math.floor(Math.sqrt(i)), j = i - n * n;
  return j < n ? { sutun: n, satir: j } : { sutun: j - n, satir: n };
}

const metin = v => (v == null ? '' : String(v));
const sirala = (a, b) => metin(a).localeCompare(metin(b));
// Kararlı sıralama: oturum kimliği (panelde karma) hiçbir yerde anahtar olmaz. Araç sırası, başlama, ad, sonra diğer alanlar.
const ARAC_SIRASI = ['claude', 'codex', 'antigravity', 'gemini', 'deepseek'];
const aracSirasi = a => { const i = ARAC_SIRASI.indexOf(metin(a.arac).toLowerCase()); return i < 0 ? ARAC_SIRASI.length : i; };
export const kararli = (a, b) => aracSirasi(a) - aracSirasi(b) || sirala(a.arac, b.arac)
  || sirala(a.basladi, b.basladi) || sirala(a.ad, b.ad) || sirala(a.hesap, b.hesap)
  || sirala(a.alt_tur, b.alt_tur) || sirala(a.model, b.model) || sirala(a.durum, b.durum);
const cocukMu = a => !!a.ust_oturum && a.ust_oturum !== a.oturum_id;
const masada = a => a.durum === 'calisiyor' || a.durum === 'bekliyor';

// Müdür = hangi hesapta olursa olsun kullanıcının doğrudan konuştuğu Claude oturumu.
// Ana hesapta etkilesimli null/yok ise dışlanmaz; diğer hesapta açıkça true olmalı (-p/sdk işi müdür değildir).
export const mudurMu = a => String(a.arac || '').toLowerCase() === 'claude'
  && (a.etkilesimli === true || (a.hesap === 'ana' && a.etkilesimli !== false))
  && !a.gorev && !a.ust_oturum && a.durum !== 'kapali';
const DURUM_SIRASI = { calisiyor: 0, bekliyor: 1 };

// Danışman = modeli Fable olan ve müdür olmayan her kayıt. Kapanan komuta oturumu danışman sayılmaz.
export const fableMi = a => /^claude-fable-/i.test(metin(a.model));
export const danismanMi = a => fableMi(a) && !mudurMu({ ...a, durum: 'bosta' });
export const dotMu = a => a.alt_tur === 'dot';

const saatDakika = t => { const d = new Date(t); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };

// durum: calisiyor | bekliyor | bitti (son DANISMA_DK) | bos
export function danismanMasasi(ajanlar, simdi = Date.now(), keys = anahtarlar(ajanlar)) {
  const hepsi = ajanlar.map((ajan, i) => ({ anahtar: keys[i], ajan })).filter(x => danismanMi(x.ajan));
  const yeniOnce = (x, y) => sirala(y.ajan.son_etkinlik, x.ajan.son_etkinlik) || kararli(x.ajan, y.ajan);
  const aktif = hepsi.filter(x => masada(x.ajan))
    .sort((x, y) => DURUM_SIRASI[x.ajan.durum] - DURUM_SIRASI[y.ajan.durum] || yeniOnce(x, y));
  if (aktif.length) {
    const a = aktif[0].ajan;
    return { durum: a.durum, kayit: aktif[0], aktif, hepsi, metin: metin(a.su_an || a.ad), ek: aktif.length - 1 };
  }
  const biten = hepsi.filter(x => simdi - Date.parse(x.ajan.son_etkinlik) <= DANISMA_DK * 60000).sort(yeniOnce)[0];
  if (!biten) return { durum: 'bos', kayit: null, aktif, hepsi, metin: 'Fable · boşta', ek: 0 };
  const a = biten.ajan;
  const ust = a.ust_ad || (a.ust_oturum && ajanlar.find(u => u !== a && u.oturum_id === a.ust_oturum && !cocukMu(u))?.ad) || a.ad || '';
  return { durum: 'bitti', kayit: biten, aktif, hepsi, ek: 0,
    metin: `son danışma: ${saatDakika(Date.parse(a.son_etkinlik))}${ust ? ', ' + ust : ''}` };
}

// oturum_id anahtarlı; boş ya da tekrarlıysa yedek anahtar. Listedeki sıradan etkilenmez.
export function anahtarlar(ajanlar) {
  const gruplar = new Map();
  ajanlar.forEach((a, i) => {
    const k = metin(a.oturum_id) || ['yedek', a.arac, a.hesap, a.proje, a.basladi].map(metin).join('|');
    if (!gruplar.has(k)) gruplar.set(k, []);
    gruplar.get(k).push(i);
  });
  const sonuc = new Array(ajanlar.length);
  for (const [k, uyeler] of gruplar) {
    uyeler.sort((x, y) => {
      const a = ajanlar[x], b = ajanlar[y];
      return (cocukMu(a) - cocukMu(b)) || sirala(a.ust_oturum, b.ust_oturum)
        || sirala(a.basladi, b.basladi) || sirala(a.ad, b.ad);
    });
    uyeler.forEach((i, n) => { sonuc[i] = n ? `${k}#${n + 1}` : k; });
  }
  return sonuc;
}

export function yerlestir(ajanlar, onceki, simdi = Date.now()) {
  const eskiYuva = onceki?.yuvalar ?? {}, eskiKoltuk = onceki?.koltuklar ?? {};
  const hatira = { ...(onceki?.hatira ?? {}) };
  const keys = anahtarlar(ajanlar);
  const hepsi = ajanlar.map((ajan, i) => ({ anahtar: keys[i], ajan }));
  const komuta = hepsi.filter(x => mudurMu(x.ajan))
    .sort((x, y) => (DURUM_SIRASI[x.ajan.durum] ?? 2) - (DURUM_SIRASI[y.ajan.durum] ?? 2)
      || sirala(y.ajan.son_etkinlik, x.ajan.son_etkinlik) || kararli(x.ajan, y.ajan));
  const mudur = {
    oturumlar: komuta,
    durum: !komuta.length ? null : komuta.some(x => x.ajan.durum === 'calisiyor') ? 'calisiyor'
      : komuta.some(x => x.ajan.durum === 'bekliyor') ? 'bekliyor' : 'bosta',
  };
  const komutaKimlik = new Set(komuta.map(x => x.ajan.oturum_id).filter(Boolean));
  const mudurCocugu = x => cocukMu(x.ajan) && komutaKimlik.has(x.ajan.ust_oturum);
  const aktif = hepsi.filter(x => masada(x.ajan) && !mudurMu(x.ajan) && !danismanMi(x.ajan))
    .sort((x, y) => kararli(x.ajan, y.ajan));

  const yuvalar = {}, dolu = new Set();
  const otur = (k, i) => { yuvalar[k] = i; dolu.add(i); hatira[k] = i; };
  for (const { anahtar } of aktif) {
    const i = eskiYuva[anahtar];
    if (i !== undefined && !dolu.has(i)) otur(anahtar, i);
  }

  const ustler = new Map(aktif.filter(x => !cocukMu(x.ajan) && x.ajan.oturum_id)
    .map(x => [x.ajan.oturum_id, x.anahtar]));
  const ustAnahtar = x => (mudurCocugu(x) ? MUDUR : cocukMu(x.ajan) ? ustler.get(x.ajan.ust_oturum) ?? null : null);

  const ilkBos = () => { let i = 0; while (dolu.has(i)) i++; return i; };
  const enYakin = h => {
    const sinir = (Math.ceil(Math.sqrt(Math.max(0, ...dolu) + 1)) + 1) ** 2;
    let iyi = null, puan = Infinity;
    for (let i = 0; i < sinir; i++) {
      if (dolu.has(i)) continue;
      const p = yuvaKonumu(i);
      const q = Math.hypot(p.sutun - h.sutun, p.satir - h.satir) * 1000 + Math.max(p.sutun, p.satir) * 10 + i / 1000;
      if (q < puan) { puan = q; iyi = i; }
    }
    return iyi;
  };
  const yerVer = (x, ust) => {
    if (yuvalar[x.anahtar] !== undefined) return;
    const eski = hatira[x.anahtar];
    if (eski !== undefined && !dolu.has(eski)) otur(x.anahtar, eski);
    else otur(x.anahtar, ust === MUDUR ? enYakin(MUDUR_YANI) : ust != null ? enYakin(yuvaKonumu(yuvalar[ust])) : ilkBos());
  };
  for (const x of aktif.filter(mudurCocugu)) yerVer(x, MUDUR);
  // Sonra her üst oturum, hemen ardından kendi yardımcıları: aile yan yana düşer.
  const aile = (x, yani) => {
    yerVer(x, yani);
    for (const c of aktif) if (ustAnahtar(c) === x.anahtar) yerVer(c, x.anahtar);
  };
  const tepe = aktif.filter(x => !cocukMu(x.ajan));
  for (const x of tepe.filter(x => !dotMu(x.ajan))) {
    aile(x, null);
    // Dot, ilk Codex masasının hemen yanına oturur
    if (/codex/i.test(metin(x.ajan.arac))) for (const d of tepe.filter(d => dotMu(d.ajan))) aile(d, x.anahtar);
  }
  for (const x of tepe) aile(x, null);
  for (const x of aktif) yerVer(x, null);

  const kayit = x => ({ anahtar: x.anahtar, ajan: x.ajan, yuva: yuvalar[x.anahtar], ...yuvaKonumu(yuvalar[x.anahtar]) });
  const masalar = aktif.filter(x => !cocukMu(x.ajan)).map(kayit);
  const yardimcilar = aktif.filter(x => cocukMu(x.ajan)).map(x => ({ ...kayit(x), ustAnahtar: ustAnahtar(x) }));

  const bosta = hepsi.filter(x => x.ajan.durum === 'bosta' && !cocukMu(x.ajan) && !mudurMu(x.ajan) && !danismanMi(x.ajan))
    .sort((x, y) => (x.ajan.bosta_dk ?? Infinity) - (y.ajan.bosta_dk ?? Infinity)
      || sirala(y.ajan.son_etkinlik, x.ajan.son_etkinlik) || kararli(x.ajan, y.ajan));
  const koltuklar = {}, tutulan = new Set();
  for (const { anahtar } of bosta) {
    const k = eskiKoltuk[anahtar];
    if (k !== undefined && !tutulan.has(k)) { koltuklar[anahtar] = k; tutulan.add(k); }
  }
  let bos = 0;
  for (const { anahtar } of bosta) {
    if (koltuklar[anahtar] !== undefined) continue;
    while (tutulan.has(bos)) bos++;
    if (bos >= DINLENME_SINIRI) break;
    koltuklar[anahtar] = bos; tutulan.add(bos);
  }
  // uzun süredir boşta olan varsa en az biri koltukta görünür (+N içinde kaybolmasın)
  const uzun = x => (x.ajan.bosta_dk ?? 0) >= UZUN_BOSTA_DK;
  const enUzun = liste => liste.reduce((m, x) => (!m || (x.ajan.bosta_dk ?? 0) > (m.ajan.bosta_dk ?? 0) ? x : m), null);
  if (bosta.some(uzun) && !bosta.some(x => uzun(x) && koltuklar[x.anahtar] !== undefined)) {
    const giren = enUzun(bosta.filter(uzun));
    const cikan = [...bosta].reverse().find(x => koltuklar[x.anahtar] !== undefined);
    koltuklar[giren.anahtar] = koltuklar[cikan.anahtar];
    delete koltuklar[cikan.anahtar];
  }
  const dinlenme = bosta.filter(x => koltuklar[x.anahtar] !== undefined)
    .map(x => ({ anahtar: x.anahtar, ajan: x.ajan, koltuk: koltuklar[x.anahtar] }));
  const fazla = bosta.filter(x => koltuklar[x.anahtar] === undefined);
  // koltukta oturan varsa biri mutlaka Zzz ile uyur: en uzun süredir boşta olan
  const uyuyan = enUzun(bosta.filter(x => koltuklar[x.anahtar] !== undefined))?.anahtar ?? null;

  let sutun = 2, satir = 2;
  for (const i of dolu) {
    const p = yuvaKonumu(i);
    sutun = Math.max(sutun, p.sutun + 1); satir = Math.max(satir, p.satir + 1);
  }
  const fazlaHatira = Object.keys(hatira).length - HATIRA_SINIRI;
  if (fazlaHatira > 0)
    Object.keys(hatira).filter(k => yuvalar[k] === undefined).slice(0, fazlaHatira).forEach(k => delete hatira[k]);

  // üst şeritteki "Boşta" toplamının dökümü: köşe + müdür oturumları + boştaki alt ajanlar + danışman = toplam
  const bostaDokum = {
    toplam: hepsi.filter(x => x.ajan.durum === 'bosta').length,
    kose: bosta.length,
    mudur: komuta.filter(x => x.ajan.durum === 'bosta').length,
    alt: hepsi.filter(x => x.ajan.durum === 'bosta' && cocukMu(x.ajan) && !danismanMi(x.ajan)).length,
    danisman: hepsi.filter(x => x.ajan.durum === 'bosta' && danismanMi(x.ajan)).length,
  };

  return { mudur, danisman: danismanMasasi(ajanlar, simdi, keys), masalar, yardimcilar, dinlenme, fazla, uyuyan, bostaDokum, boyut: { sutun, satir }, durum: { yuvalar, koltuklar, hatira } };
}
