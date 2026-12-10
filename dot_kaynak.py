"""ChatGPT/Codex masaustu uygulamasindaki Dot (ic ad: aeon/orbit) icin yerel izler. Salt okur, ag yok.

Dot bulutta calisir; bu bilgisayarda gorev basligi ya da adim dokumu yoktur. Okunabilenler:
- ~/.codex/.codex-global-state.sqlite: Dot profili, son etkinlik zamani, son uretilen dosyanin adi
- surecler: exec-server altindaki komutlar ve bilgisayar kullanimi sureclerinin CPU artisi
"""
import json
import os
import sqlite3
from pathlib import Path

ETKINLIK_SN = 120        # veritabanindaki son etkinlik bu kadar yeniyse calisiyor
SINYAL_SN = 60           # yerel surec sinyali bu kadar gecerli (titremesin)
ORNEK_MIN_SN = 2         # daha sik ornek CPU oranini anlamsizlastirir
ORNEK_MAX_SN = 120       # daha eski ornekle kiyas yapilmaz
CPU_ALT_SN = 0.15        # en az bu kadar CPU saniyesi
CPU_ORAN = 0.02          # ve gecen surenin en az %2'si (bir cekirdek)

_ONBELLEK = {}           # db yolu -> ((mtime_ns, boyut), bilgi)
_SORGU = ("select key, value from settings where key like 'aeon-last-activity-v1:%' "
          "or key like 'cloud-aeon-profiles-v1:%' or key = 'orbit-outputs-v1'")


def coz(satirlar):
    """settings satirlarindan yalniz gereken alanlar; Dot profili yoksa None. Mesaj metni alinmaz."""
    son, cikti, cikti_zamani, profil = 0.0, '', 0, None
    for anahtar, ham in satirlar:
        try:
            v = json.loads(ham)
            if anahtar.startswith('aeon-last-activity'):
                son = max(son, v / 1000)
            elif anahtar.startswith('cloud-aeon'):
                for x in v.values():
                    p = x.get('profile') or {}
                    if profil is None or p.get('is_primary'):
                        profil = p
            else:
                for x in v:
                    a = x.get('artifact') or {}
                    if (a.get('producedAtMs') or 0) > cikti_zamani:
                        cikti_zamani, cikti = a['producedAtMs'], str(a.get('name') or '')
        except (ValueError, TypeError, AttributeError):
            continue  # bicim degismis olabilir: o anahtar atlanir
    if profil is None:
        return None
    return {'ad': str(profil.get('display_name') or '').strip(), 'model': profil.get('model_preference'),
            'duraklatildi': bool(profil.get('is_paused') or profil.get('is_admin_paused')),
            'son': son or None, 'cikti': cikti}


def bilgi_oku(db):
    """Dosya degismediyse onbellekten; kilitliyse son basarili okuma."""
    try:
        st = os.stat(db)
    except OSError:
        return None
    imza = (st.st_mtime_ns, st.st_size)
    eski = _ONBELLEK.get(str(db))
    if eski and eski[0] == imza:
        return eski[1]
    try:
        c = sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True, timeout=0.05)
        try:
            bilgi = coz(c.execute(_SORGU).fetchall())
        finally:
            c.close()
    except sqlite3.Error:
        return eski[1] if eski else None
    _ONBELLEK[str(db)] = (imza, bilgi)
    return bilgi


def exec_server_mi(s):
    return s.ad.lower() == 'codex.exe' and 'exec-server' in s.komut


def bilgisayar_sureci_mi(s):
    ad = s.ad.lower()
    return ad == 'codex-computer-use-swift.exe' or (ad in ('node.exe', 'node_repl.exe') and 'cua_node' in s.komut.lower())


class Olcum:
    """Turlar arasi CPU ornegi. Ilk turda kiyas yoktur: yalniz yeni baslayan komut sayilir."""

    def __init__(self):
        self.ornek, self.ornek_zamani = {}, None
        self.son_bilgisayar = self.son_komut = 0.0
        self.seri_basi = None     # kesintisiz "calisiyor" ilk goruldugu an

    def olc(self, surecler, atalar, simdi):
        """(bilgisayar_kullaniyor, komut_yurutuyor)."""
        sunucular = {s.pid for s in surecler.values() if exec_server_mi(s)}
        altinda = {s.pid for s in surecler.values()
                   if s.ad.lower() != 'conhost.exe' and any(a.pid in sunucular for a in atalar(s.pid))}
        if any(0 <= simdi - surecler[p].baslangic < SINYAL_SN for p in altinda - sunucular):
            self.son_komut = simdi
        dt = None if self.ornek_zamani is None else simdi - self.ornek_zamani
        if dt is None or dt >= ORNEK_MIN_SN or dt < 0:
            bilgisayar = komut = 0.0
            yeni = {}
            for s in surecler.values():
                pc = bilgisayar_sureci_mi(s)
                if not pc and s.pid not in altinda:
                    continue
                yeni[s.pid] = (s.baslangic, s.cpu)
                onceki = self.ornek.get(s.pid)
                if onceki and onceki[0] == s.baslangic:
                    if pc:
                        bilgisayar += max(0.0, s.cpu - onceki[1])
                    else:
                        komut += max(0.0, s.cpu - onceki[1])
            if dt is not None and 0 < dt <= ORNEK_MAX_SN:
                esik = max(CPU_ALT_SN, CPU_ORAN * dt)
                if bilgisayar >= esik:
                    self.son_bilgisayar = simdi
                if komut >= esik:
                    self.son_komut = simdi
            self.ornek, self.ornek_zamani = yeni, simdi
        return (0 <= simdi - self.son_bilgisayar <= SINYAL_SN, 0 <= simdi - self.son_komut <= SINYAL_SN)


OLCUM = Olcum()


def sifirla():
    global OLCUM
    OLCUM = Olcum()
    _ONBELLEK.clear()
