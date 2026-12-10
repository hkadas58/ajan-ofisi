// Takvim: saf süzgeçler (bekleme odası, zaman çizelgesi) ve salt okunur Takvim görünümü.
// Veri GET /api/takvim; bu dosya içe aktarılırken DOM'a dokunmaz (node testi).
const SAAT = 3600000;
export const BEKLEME_SINIRI = 6;
export const BEKLEME_SAATI = 24;
export const GECMIS_SAATI = 12;

const an = iso => { const t = typeof iso === 'string' ? Date.parse(iso) : NaN; return Number.isFinite(t) ? t : null; };
const kimlik = k => String(k.id ?? k.baslik ?? '');
const sirala = (x, y) => x.zaman - y.zaman || kimlik(x.kayit).localeCompare(kimlik(y.kayit));
const gunu = (t, ek = 0) => { const d = new Date(t); d.setDate(d.getDate() + ek); return d.toDateString(); };
const gecerli = kayitlar => (Array.isArray(kayitlar) ? kayitlar.filter(k => k && typeof k === 'object') : []);

/** önümüzdeki 24 saatin etkin işleri, en yakını önde */
export function bekleyenler(kayitlar, simdi = Date.now()) {
  return gecerli(kayitlar).map(kayit => ({ kayit, zaman: an(kayit.sonraki) }))
    .filter(x => x.kayit.etkin && x.zaman != null && x.zaman > simdi && x.zaman <= simdi + BEKLEME_SAATI * SAAT)
    .sort(sirala);
}

/** tek seferlik iş vakti geçtiği halde o vakitten sonra çalışmamış */
export function vaktiGecmis(kayit, simdi = Date.now()) {
  const sonraki = an(kayit.sonraki), son = an(kayit.son);
  return !!kayit.etkin && kayit.tekrar === 'bir kez' && sonraki != null && sonraki <= simdi && !(son != null && son >= sonraki);
}

/** sonuç metninin rengi: 'hata' | 'iyi' | '' */
export const sonucTuru = sonuc => (/^hata/i.test(sonuc || '') ? 'hata' : /^(başarılı|tamam)/i.test(sonuc || '') ? 'iyi' : '');

/** Takvim sekmesinin bölümleri; her öğe {kayit, zaman, gecikti?} */
export function takvimBol(kayitlar, simdi = Date.now()) {
  const b = { gecmis: [], bugun: [], yarin: [], ileri: [], saatsiz: [], kapali: [], kacan: [] };
  const bugun = gunu(simdi), yarin = gunu(simdi, 1);
  for (const kayit of gecerli(kayitlar)) {
    const son = an(kayit.son), sonraki = an(kayit.sonraki);
    const calisti = son != null && son <= simdi && son >= simdi - GECMIS_SAATI * SAAT;
    if (calisti) b.gecmis.push({ kayit, zaman: son });
    if (!kayit.etkin) { if (!calisti) b.kapali.push({ kayit, zaman: sonraki ?? 0 }); continue; }
    if (sonraki == null) { if (!calisti) b.saatsiz.push({ kayit, zaman: 0 }); continue; }
    // tek seferlik ve vakti geçmiş: yaklaşan sayılmaz; 12 saatten eskisi gizlenir, çalışmışı yalnız "son 12 saat"te
    if (kayit.tekrar === 'bir kez' && sonraki <= simdi) {
      if (vaktiGecmis(kayit, simdi) && sonraki >= simdi - GECMIS_SAATI * SAAT) b.kacan.push({ kayit, zaman: sonraki });
      continue;
    }
    const oge = { kayit, zaman: sonraki, gecikti: sonraki <= simdi };
    if (gunu(sonraki) === bugun) b.bugun.push(oge);
    else if (gunu(sonraki) === yarin) b.yarin.push(oge);
    else if (sonraki > simdi) b.ileri.push(oge);
    else if (!calisti) b.saatsiz.push({ kayit, zaman: 0 });
  }
  for (const l of Object.values(b)) l.sort(sirala);
  return b;
}

const iki = n => String(n).padStart(2, '0');
export const saatKisa = t => { const d = new Date(t); return `${iki(d.getHours())}:${iki(d.getMinutes())}`; };
export const KAYNAK_AD = { claude: 'Claude zamanlaması', windows: 'Windows görevi', gorev: 'gorev.py işi', bekleyen: 'Bekleyen mesaj' };
export const TAKVIM_ARAC_AD = { claude: 'Claude', codex: 'Codex', otomasyon: 'Otomasyon' };
export const TAKVIM_HESAP_AD = { ana: 'Ana hesap', hesap2: 'Hesap 2' };

/** y: {el, sec, amblem}. Metinler yalnız textContent ile basılır; düzenleme ve çalıştırma düğmesi yoktur. */
export function takvimCiz(kap, veri, secili, y, simdi = Date.now()) {
  const { el, sec, amblem } = y;
  const parcalar = [];
  const tarih = t => new Date(t).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short', weekday: 'short' });
  const kart = (oge, sinif) => {
    const k = oge.kayit, arac = TAKVIM_ARAC_AD[k.arac] || k.arac || '—';
    const gun = sinif === 'ileri' || (sinif === 'gecmis' && gunu(oge.zaman) !== gunu(simdi));
    const saat = !oge.zaman ? '—' : (gun ? `${new Date(oge.zaman).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short' })} ` : '') + saatKisa(oge.zaman);
    const cip = (yazi, s = '') => yazi && el('span', 't-cip ' + s, yazi);
    const tur = sinif === 'gecmis' ? sonucTuru(k.sonuc) : '';
    const b = el('button', `t-kart ${sinif}${tur === 'hata' ? ' hata' : ''}${'bekle:' + kimlik(k) === secili ? ' secili' : ''}`,
      el('span', 't-saat', saat),
      el('span', 't-govde',
        el('span', 't-baslik', amblem({ arac: k.arac }), el('span', 't-ad', k.baslik || '—')),
        k.ne && el('span', 't-ne', k.ne),
        el('span', 't-cipler', cip(arac), cip(TAKVIM_HESAP_AD[k.hesap]), cip(k.model), cip(k.mudur && `müdür: ${k.mudur}`),
          cip(k.tekrar), cip(oge.gecikti && sinif !== 'gecmis' && 'saati geçti', 'uyari'), cip(!k.etkin && 'devre dışı'),
          cip(sinif === 'kacan' && 'vakti geçmiş'),
          cip(sinif === 'gecmis' && `sonuç: ${k.sonuc || 'bilinmiyor'}`, `sonuc ${tur}`))));
    b.type = 'button';
    b.dataset.takvim = kimlik(k);
    b.title = [k.baslik, k.ne, oge.zaman ? `${tarih(oge.zaman)} ${saatKisa(oge.zaman)}` : ''].filter(Boolean).join('\n');
    b.addEventListener('click', () => sec('bekle:' + kimlik(k)));
    return b;
  };
  const bolum = (baslik, liste, sinif, bos) => (liste.length || bos) && el('section', 't-bolum ' + sinif,
    el('h2', '', `${baslik} · ${liste.length}`), ...(liste.length ? liste.map(o => kart(o, sinif)) : [el('p', 't-bos', bos)]));

  if (!veri.hazir) parcalar.push(el('p', 't-not', veri.hata ? 'Takvim verisi alınamadı; 60 saniyede bir yeniden denenir.' : 'Takvim yükleniyor…'));
  else {
    if (veri.hata) parcalar.push(el('p', 't-not', 'Takvim güncellenemedi; son alınan liste gösteriliyor.'));
    const b = takvimBol(veri.kayitlar, simdi);
    parcalar.push(el('div', 't-gunler',
      el('div', 't-sutun', bolum(`Son ${GECMIS_SAATI} saat`, b.gecmis, 'gecmis'),
        bolum(`Bugün, ${tarih(simdi)}`, b.bugun, 'bugun', 'Bugün için başka iş yok'), bolum('Vakti geçmiş', b.kacan, 'kacan')),
      el('div', 't-sutun', bolum('Yarın', b.yarin, 'yarin', 'Yarın için iş yok'), bolum('Sonraki günler', b.ileri, 'ileri')),
      (b.saatsiz.length || b.kapali.length) && el('div', 't-sutun',
        bolum('Saati bilinmeyenler', b.saatsiz, 'saatsiz'), bolum('Devre dışı', b.kapali, 'kapali'))));
  }
  for (const h of veri.hatalar ?? []) parcalar.push(el('p', 't-not hata', 'Okunamayan kaynak: ' + String(h).slice(0, 160)));
  const yeni = el('div', 't-ic', ...parcalar);
  // değişmediyse dokunma: kaydırma yerinde kalsın
  const imza = yeni.innerHTML;
  if (kap.dataset.imza === imza) return;
  kap.dataset.imza = imza;
  const konum = kap.scrollTop;
  kap.replaceChildren(yeni);
  kap.scrollTop = konum;
}
