"""Is ilerleme tahmini (saf, modelsiz). Gecmis gorev surelerinin medyanindan beklenen sure, yuzde, kalan dakika.

Gecmis kaynagi: <gorevler>/maliyet.log (zaman, ad, dakika ...) + mudur-sinif.log (ad, tur, brif_karakter, kullanilan).
Bitmeden %100 gosterilmez (tavan 95); beklenen asilirsa yuzde 95'te durur ve ust sinir yazilir."""
import json
import statistics
from datetime import datetime
from pathlib import Path

TAVAN = 95
EN_AZ_ORNEK = 3          # bir kademenin medyani icin en az kayit
VARSAYILAN_UST_DK = 90   # gorev.py --dakika varsayilani
ESIK_KUCUK, ESIK_ORTA = 2000, 5000  # brif karakter sinirlari
TAZE_SN = 120            # son etkinlik bu kadar yeniyse "canli" sayilir
_ONBELLEK = {}


def boyut_sinifi(karakter):
    if not isinstance(karakter, (int, float)):
        return None
    return 'kucuk' if karakter < ESIK_KUCUK else 'orta' if karakter < ESIK_ORTA else 'buyuk'


def _zaman(metin):
    for bicim in ('%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M:%S'):
        try:
            return datetime.strptime(str(metin)[:19 if 'T' in str(metin) else 16], bicim)
        except ValueError:
            continue
    return None


def _satirlar(yol):
    try:
        return Path(yol).read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return []


def gecmis_oku(klasor):
    """[{ad, tur, mudur, boyut, dk}] ; dosya imzasi degismedikce onbellekten."""
    klasor = Path(klasor)
    maliyet, sinif = klasor / 'maliyet.log', klasor / 'mudur-sinif.log'
    imza = []
    for f in (maliyet, sinif):
        try:
            st = f.stat()
            imza.append((st.st_mtime_ns, st.st_size))
        except OSError:
            imza.append(None)
    anahtar = str(klasor)
    if _ONBELLEK.get(anahtar, (None,))[0] == imza:
        return _ONBELLEK[anahtar][1]
    siniflar = []
    for s in _satirlar(sinif):
        try:
            d = json.loads(s)
            siniflar.append((_zaman(d['zaman']), d))
        except (ValueError, KeyError, TypeError):
            continue
    kayitlar = []
    for s in _satirlar(maliyet):
        alan = s.split('\t')
        if len(alan) < 3:
            continue
        try:
            dk, bitis = float(alan[2].replace(',', '.')), _zaman(alan[0])
        except ValueError:
            continue
        if dk <= 0:
            continue
        ad = alan[1]
        aday = [(bitis - z, d) for z, d in siniflar
                if d.get('ad') == ad and z and bitis and z <= bitis]
        d = min(aday, key=lambda x: x[0])[1] if aday else {}
        kayitlar.append({'ad': ad, 'tur': d.get('tur'), 'mudur': d.get('kullanilan'),
                         'boyut': boyut_sinifi(d.get('brif_karakter')), 'dk': dk})
    _ONBELLEK[anahtar] = (imza, kayitlar)
    return kayitlar


def beklenen_sure(gecmis, tur, mudur, boyut, ust_dk):
    """(dk, kaynak, ornek). Kademe: tur+mudur+boyut > tur+mudur > tur; hicbiri yetmezse ust sinirin yarisi."""
    for alanlar, ad in (((('tur', tur), ('mudur', mudur), ('boyut', boyut)), 'gecmis'),
                        ((('tur', tur), ('mudur', mudur)), 'gecmis'),
                        ((('tur', tur),), 'gecmis')):
        if any(v is None for _, v in alanlar):
            continue
        sureler = [g['dk'] for g in gecmis if all(g.get(k) == v for k, v in alanlar)]
        if len(sureler) >= EN_AZ_ORNEK:
            return statistics.median(sureler), ad, len(sureler)
    return ust_dk * 0.5, 'ust-yarisi', 0


def hesapla(gecen_dk, beklenen, ust_dk, kaynak='gecmis', ornek=0, adim=0, son_etkinlik_sn=None):
    """Saf hesap. yuzde <= TAVAN. Donus: yuzde, kalan_dk (asilinca None), asildi, guven, metin."""
    gecen_dk = max(0.0, float(gecen_dk))
    beklenen = max(1.0, float(beklenen))
    asildi = gecen_dk >= beklenen
    yuzde = TAVAN if asildi else min(TAVAN, int(gecen_dk / beklenen * 100))
    kalan = None if asildi else max(1, round(beklenen - gecen_dk))
    canli = bool(adim) or (son_etkinlik_sn is not None and son_etkinlik_sn <= TAZE_SN)
    guven = 'orta' if (kaynak == 'gecmis' and ornek >= EN_AZ_ORNEK and canli) else 'dusuk'
    metin = f'tahmin aşıldı, üst sınır {int(ust_dk)} dk' if asildi else f'~{kalan} dk kaldı'
    return {'tip': 'cubuk', 'yuzde': yuzde, 'kalan_dk': kalan, 'asildi': asildi, 'guven': guven,
            'beklenen_dk': round(beklenen, 1), 'ust_dk': int(ust_dk), 'gecen_dk': round(gecen_dk, 1), 'metin': metin}


def sure_ilerleme(gecen_dk):
    """Cubuksuz araclar (etkilesimli Claude, Codex, Dot, Antigravity): yalniz gecen sure."""
    dk = int(max(0, gecen_dk or 0))
    return {'tip': 'sure', 'gecen_dk': dk, 'metin': f'süre: {dk} dk'}


def baslamasina(sonraki, simdi):
    """Zamanlanmis is: 'baslamasina N dk' (dakika). Gecmisse None."""
    t = _zaman(sonraki) if isinstance(sonraki, str) else None
    if not t:
        return None
    fark = (t - simdi).total_seconds() / 60
    return None if fark < 0 else int(fark + .999)
