// Şema görünümü: HTML kartlar + SVG bağlantılar, yakınlaştırma ve kaydırma. Yerleşim sema-yerlesim.js'te.
import { semaYerlestir, renk, MUDUR_LISTE, EKIP_LISTE } from './sema-yerlesim.js';
import { MUDUR, DANISMAN } from './yerlesim.js';

const SVG = 'http://www.w3.org/2000/svg';
const EN_AZ = .2, EN_COK = 2, SIGDIR_EN_COK = 1.25, DAR_EN = 600, DAR_EN_OKUNUR = .5;

/** y: ofis.js'in metin ve DOM yardımcıları; sec: sağ paneli açan seçim fonksiyonu */
export function semaKur(kap, yuzde, y) {
  const { el, sec, ad, parcala, aracAd, durumAd, sure, ilerlemeKisa, cubukKur, cubukYaz, amblem, modelHapi, mudurModeli, mesajRozeti, markaSimgesi, bilgisayarRozeti } = y;
  const tuval = el('div', 'sema-tuval');
  const cizgiler = document.createElementNS(SVG, 'svg');
  cizgiler.setAttribute('class', 'sema-cizgi');
  const bos = el('div', 'sema-bos');
  tuval.append(cizgiler);
  kap.append(tuval, bos);

  const kartlar = new Map(), yollar = new Map();   // id -> öğe; yoklamalar arasında yeniden kullanılır
  const gorus = { x: 0, y: 0, k: 1 };
  let otomatik = true, boyut = null, secili = null, ilk = true;

  const sureMetni = a => ilerlemeKisa(a) || sure(a.durum === 'bosta' ? a.bosta_dk ?? a.sure_dk : a.sure_dk);
  const ipuclu = (e, tam) => { e.title = String(tam ?? ''); return e; };
  const ust = (tur, durum, hap) => el('div', 's-ust', el('i', 'nokta'), tur && el('span', 's-tur', tur), hap, durum && el('span', 's-durum', durum));
  const dugme = (e, k) => {
    e.type = 'button';
    e.dataset.sec = k;
    return e;
  };
  // müdür satırında hap adın yanında, EKİP satırında adın altında durur (ad daralmasın)
  const satir = ({ anahtar, ajan }, mudurda) => {
    const isim = el('span', 's-ad', parcala(ajan).ad), hap = modelHapi(ajan);
    return dugme(ipuclu(el('button', `s-satir ${renk(ajan)}${hap && !mudurda ? ' modelli' : ''}`, el('i', 'nokta'),
      mudurda ? isim : el('span', 's-kol', isim, hap), mudurda && hap, mudurda && ajan.hesap === 'hesap2' && el('b', 'cip h2', '2'),
      el('em', '', sureMetni(ajan))), `${ad(ajan)} · ${durumAd(ajan)} · ${ajan.su_an || '—'}`), anahtar);
  };
  const liste = (uyeler, sinir, mudurda) => [
    ...uyeler.slice(0, sinir).map(u => satir(u, mudurda)),
    uyeler.length > sinir && el('div', 's-fazla', `+${uyeler.length - sinir} daha`),
  ];

  const ilerlemeCubugu = a => { const c = cubukKur(el); cubukYaz(c, a); return c.kap.hidden ? null : c.kap; };
  // kartın içeriği; imza değişmedikçe DOM'a dokunulmaz
  function icerik(d) {
    if (d.tip === 'marka') return [markaSimgesi(), el('span', '', 'Codemr Süper Ajans')];
    if (d.tip === 'danisman') {
      const m = d.masa, a = m.kayit?.ajan;
      const durum = { calisiyor: 'çalışıyor', bekliyor: 'bekliyor', bitti: 'bitti', bos: 'boşta' }[m.durum];
      return [ust('DANIŞMAN', durum),
        el('div', 's-baslik', amblem({ arac: 'fable' }), el('span', 's-ad', 'Fable'), modelHapi({ arac: 'fable', model: a?.model, model_ad: a?.model_ad || 'Fable 5.2' })),
        ipuclu(el('div', 's-balon', m.metin + (m.ek ? ` (+${m.ek})` : '')), m.metin)];
    }
    if (d.tip === 'sen') return [ust('YÖNETİCİ'), el('div', 's-baslik', 'Sen'),
      el('div', 's-metin', d.bekleyen ? `${d.bekleyen} ajan yanıtını bekliyor` : 'karar ve onay')];
    if (d.tip === 'grup') return [el('span', '', `${d.ad} · ${d.sayi}`)];
    if (d.tip === 'mudur') {
      const say = durum => d.uyeler.filter(u => u.ajan.durum === durum).length;
      const c = say('calisiyor'), b = say('bekliyor');
      return [ust('ANA OTURUM', d.uyeler.length ? '' : 'oturum yok', modelHapi(mudurModeli(d.uyeler))),
        el('div', 's-baslik', amblem({ arac: 'claude' }), el('span', 's-ad', 'Müdür')),
        el('div', 's-metin', d.uyeler.length ? `${d.uyeler.length} oturum · ${c ? `${c} çalışıyor` : b ? `${b} bekliyor` : 'hepsi boşta'}` : 'açık komuta oturumu yok'),
        ...liste(d.uyeler, MUDUR_LISTE, true)];
    }
    if (d.tip === 'ekip') return [ust(`EKİP · ${d.uyeler.length}`), el('div', 's-baslik', 'Alt ajanlar'), ...liste(d.uyeler, EKIP_LISTE, false)];
    const a = d.ajan;
    const baslik = (d.grup === 'h2' && a.gorev) || parcala(a).ad;
    const is = String(a.su_an || a.gorev || a.proje || '—');
    const hap = modelHapi(a);
    return [ust(hap ? '' : 'AJAN', durumAd(a), hap),
      el('div', 's-baslik', amblem(a), ipuclu(el('span', 's-ad', baslik), ad(a))),
      el('div', 's-arac', el('span', '', aracAd(a) + (a.hesap === 'hesap2' ? ' · Hesap 2' : '')), el('em', '', sureMetni(a))),
      ipuclu(el('div', 's-metin', is), is),
      ilerlemeCubugu(a),
      bilgisayarRozeti(a),
      mesajRozeti(a)];
  }
  const imzasi = d => JSON.stringify([d.tip, d.ad, d.sayi, d.bekleyen, d.grup, d.masa && [d.masa.durum, d.masa.metin, d.masa.ek],
    ...[d.ajan, ...(d.uyeler ?? []).map(u => u.ajan)].filter(Boolean)
      .map(a => [a.ad, a.arac, a.hesap, a.durum, renk(a), a.su_an, a.gorev, a.proje, sureMetni(a), a.model, a.model_ad, a.bekleyen_mesaj, a.alt_tur, a.bilgisayar_kullaniyor, a.ilerleme?.yuzde, a.ilerleme?.metin]),
    (d.uyeler ?? []).map(u => u.anahtar)]);
  const hedefi = d => (d.tip === 'ajan' ? d.anahtar : d.tip === 'danisman' ? DANISMAN : d.tip === 'mudur' ? MUDUR : d.tip === 'ekip' ? (d.ust === 'mudur' ? MUDUR : d.ust) : null);

  const secilir = tip => tip !== 'grup' && tip !== 'marka';
  function kartAl(id) {
    let x = kartlar.get(id);
    if (x) return x;
    const e = el('div', 'skart yeni');
    x = { e, imza: '', hedef: null };
    e.addEventListener('click', olay => {
      const satir = olay.target.closest('[data-sec]');
      if (secilir(x.tip)) sec(satir ? satir.dataset.sec : x.hedef);
    });
    e.addEventListener('keydown', olay => {
      if (olay.target === e && (olay.key === 'Enter' || olay.key === ' ') && secilir(x.tip)) { olay.preventDefault(); sec(x.hedef); }
    });
    tuval.append(e);
    kartlar.set(id, x);
    return x;
  }

  function secimiBoya() {
    for (const x of kartlar.values()) {
      x.e.classList.toggle('secili', secili != null && x.hedef === secili && (x.tip === 'ajan' || x.tip === 'mudur' || x.tip === 'danisman'));
      for (const s of x.e.querySelectorAll('[data-sec]')) s.classList.toggle('secili', s.dataset.sec === secili);
    }
  }

  function ciz(ajanlar, hazir) {
    const s = semaYerlestir(hazir ? ajanlar : []);
    boyut = { en: s.en, boy: s.boy };
    kap.classList.toggle('ilk', ilk);          // ilk çizimde kartlar uçarak gelmesin
    const kalan = new Set(s.dugumler.map(d => d.id));
    for (const d of s.dugumler) {
      const x = kartAl(d.id), imza = imzasi(d);
      x.tip = d.tip;
      x.hedef = hedefi(d);
      if (imza !== x.imza) {
        x.imza = imza;
        x.e.replaceChildren(...icerik(d).filter(Boolean));
        const soluk = secilir(d.tip) && d.tip !== 'sen' && (d.durum === 'hazir' || d.durum === 'uyuyor');
        x.e.className = `skart ${d.tip} ${d.durum || ''}${soluk ? ' soluk' : ''}${x.e.classList.contains('yeni') ? ' yeni' : ''}`;
        if (secilir(d.tip)) { x.e.setAttribute('role', 'button'); x.e.tabIndex = 0; }
      }
      Object.assign(x.e.style, { transform: `translate(${d.x}px,${d.y}px)`, width: d.w + 'px', height: d.h + 'px' });
    }
    for (const [id, x] of kartlar) if (!kalan.has(id)) { x.e.remove(); kartlar.delete(id); }

    const yolKalan = new Set(s.baglar.map(b => b.id));
    for (const b of s.baglar) {
      let p = yollar.get(b.id);
      if (!p) { yollar.set(b.id, p = document.createElementNS(SVG, 'path')); cizgiler.append(p); }
      if (p.getAttribute('d') !== b.d) { p.setAttribute('d', b.d); p.style.d = `path("${b.d}")`; }
    }
    for (const [id, p] of yollar) if (!yolKalan.has(id)) { p.remove(); yollar.delete(id); }
    cizgiler.setAttribute('width', s.en);
    cizgiler.setAttribute('height', s.boy);
    Object.assign(tuval.style, { width: s.en + 'px', height: s.boy + 'px' });

    bos.textContent = !hazir ? 'Veriler toplanıyor…' : s.dugumler.length > 4 || s.dugumler.some(d => (d.tip === 'mudur' || d.tip === 'danisman') && d.uyeler.length) ? '' : 'Şu an gösterilecek ajan yok';
    bos.hidden = !bos.textContent;
    secimiBoya();
    if (otomatik) sigdirUygula(); else yaz();
    // yeni kartlar bir sonraki karede belirir
    requestAnimationFrame(() => requestAnimationFrame(() => {
      for (const x of kartlar.values()) x.e.classList.remove('yeni');
      if (hazir) { ilk = false; kap.classList.remove('ilk'); }
    }));
  }

  function yaz() {
    tuval.style.transform = `translate(${gorus.x}px,${gorus.y}px) scale(${gorus.k})`;
    kap.style.backgroundPosition = `${gorus.x}px ${gorus.y}px`;
    kap.style.backgroundSize = `${22 * gorus.k}px ${22 * gorus.k}px`;
    yuzde.textContent = Math.round(gorus.k * 100) + '%';
  }
  function sigdirUygula() {
    const W = kap.clientWidth, H = kap.clientHeight;
    if (!W || !H || !boyut) return;
    const dar = W <= DAR_EN;      // dar ekran: genişliğe sığdır ama okunur kal (EN_OKUNUR altına inme), kalanı kaydırılır
    const sigar = Math.min(SIGDIR_EN_COK, (W - 16) / boyut.en, dar ? Infinity : (H - 16) / boyut.boy);
    gorus.k = dar ? Math.max(sigar, DAR_EN_OKUNUR) : sigar;
    gorus.x = dar && gorus.k > sigar ? 8 : Math.round((W - boyut.en * gorus.k) / 2);
    gorus.y = dar ? 8 : Math.round(Math.max(8, Math.min(40, (H - boyut.boy * gorus.k) / 2)));
    yaz();
  }
  function yakinlastir(carpan, px = kap.clientWidth / 2, py = kap.clientHeight / 2) {
    const k = Math.max(Math.min(EN_AZ, gorus.k), Math.min(EN_COK, gorus.k * carpan));
    gorus.x = px - (px - gorus.x) * k / gorus.k;
    gorus.y = py - (py - gorus.y) * k / gorus.k;
    gorus.k = k;
    otomatik = false;
    yaz();
  }

  kap.addEventListener('wheel', e => {
    e.preventDefault();
    const r = kap.getBoundingClientRect();
    yakinlastir(Math.exp(-e.deltaY * .0013), e.clientX - r.left, e.clientY - r.top);
  }, { passive: false });
  // sürükleme kartın üstünden de başlar; 5 px'den az oynayan basış tıklamadır
  let surukleme = null, tasindi = false;
  kap.addEventListener('pointerdown', e => {
    tasindi = false;
    if (e.button === 0) surukleme = { x: e.clientX, y: e.clientY, id: e.pointerId };
  });
  kap.addEventListener('pointermove', e => {
    if (!surukleme) return;
    const dx = e.clientX - surukleme.x, dy = e.clientY - surukleme.y;
    if (!tasindi && Math.hypot(dx, dy) < 5) return;
    if (!tasindi) { tasindi = true; kap.setPointerCapture(surukleme.id); kap.classList.add('surukle'); }
    surukleme.x = e.clientX; surukleme.y = e.clientY;
    gorus.x += dx; gorus.y += dy;
    otomatik = false;
    yaz();
  });
  const birak = () => { surukleme = null; kap.classList.remove('surukle'); };
  kap.addEventListener('pointerup', birak);
  kap.addEventListener('pointercancel', birak);
  kap.addEventListener('click', e => { if (tasindi) { e.stopPropagation(); tasindi = false; } }, true);
  // odaklanan kart kabı kendiliğinden kaydırmasın: konum yalnız gorus'tan gelir
  kap.addEventListener('scroll', () => { kap.scrollTop = 0; kap.scrollLeft = 0; });
  new ResizeObserver(() => { if (otomatik) sigdirUygula(); }).observe(kap);

  return {
    ciz,
    yakinlastir,
    sigdir() { otomatik = true; sigdirUygula(); },
    sec(k) { secili = k; secimiBoya(); },
    gorus,
  };
}
