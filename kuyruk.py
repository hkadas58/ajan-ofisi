"""Komut kuyrugu: mesaj hemen gonderilmez; hedef gorev.py isi bitince `gorev.py --devam` ile iletilir."""
import json
import os
import re
import secrets
import subprocess
import threading
import time
from pathlib import Path

import toplayici

TUTULAN = 200  # biten (bekliyor olmayan) en cok bu kadar kayit saklanir
SURUYOR = 'çalışıyor'
CIKIS_ANLAMI = {1: 'hata', 2: 'DEVAM YOK ya da kullanım hatası', 3: 'limit', 4: 'yarım kaldı', 5: 'limit giriş kapısı'}
GORUNEN = ('id', 'oturum_id', 'is_adi', 'tur', 'eklendi', 'durum', 'sonuc')


def varsayilan_klasor():
    return Path(os.environ.get('AJAN_OFISI_KUYRUK') or Path(__file__).resolve().parent / 'kuyruk')


def gorev_komutu(cwd, ad, mesaj, tur):
    gorev = os.environ.get('AJAN_OFISI_GOREV_PY') or str(
        Path(os.environ.get('USERPROFILE') or Path.home()) / '.claude/skills/agent-orkestrasyon/gorev.py')
    # --metin=...: '-' ile baslayan mesaj argparse'ta bayrak sanilmasin
    return ['py', '-3', gorev, '--cwd', cwd, '--devam', ad, f'--metin={mesaj}', '--tur', tur]


def gorev_baslat(cwd, ad, mesaj, tur, cikti, popen=subprocess.Popen):
    """gorev.py'yi beklemeden baslatir, surec nesnesini doner. DETACHED_PROCESS degil: alt surecler konsol acar."""
    komut = gorev_komutu(cwd, ad, mesaj, tur)
    if not Path(komut[2]).is_file():
        raise FileNotFoundError(komut[2])
    with open(cikti, 'wb') as f:
        return popen(komut, shell=False, cwd=cwd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                     close_fds=True, env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)
                     | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))


# ---------------------------------------------------------------- gorev.py dokumleri

def ad_kok(ad):
    return re.sub(r'-\d+$', '', ad)


def yol_norm(p):
    return os.path.normcase(os.path.abspath(str(p)))


def log_cwd(bas):
    return toplayici.alan(bas, 'cwd') if '"gorev_meta"' in bas else ''


def kilitler(gorevler, simdi):
    """Suresi gecmemis .calisiyor-* kilitleri: [(log yolu)]."""
    sonuc = []
    for k in Path(gorevler).glob('.calisiyor-*'):
        try:
            satir = k.read_text(encoding='utf-8').splitlines()
            if float(satir[0]) > simdi and satir[1].strip():
                sonuc.append(Path(satir[1].strip()))
        except (OSError, ValueError, IndexError):
            pass
    return sonuc


def log_adi(log):
    m = re.match(r'^(.+)-(\d{8}-\d{6})$', log.stem)
    return m.group(1) if m else ''


def is_calisiyor(gorevler, ad, cwd, simdi):
    for log in kilitler(gorevler, simdi):
        if ad_kok(log_adi(log)) != ad_kok(ad):
            continue
        diger = log_cwd(toplayici.bas_metin(log, 65536))
        if not diger or yol_norm(diger) == yol_norm(cwd):  # klasoru henuz okunamayan kilit de bekletir
            return True
    return False


def devam_secimi(gorevler, ad, cwd, simdi):
    """gorev.py devam_bul_ayrinti'nin salt okur kopyasi: `--devam ad` bu cwd'de hangi oturumu surdurur?"""
    canli = {yol_norm(f) for f in kilitler(gorevler, simdi)}
    aday = []
    for f in Path(gorevler).glob('*.log'):
        if ad_kok(log_adi(f)) != ad_kok(ad) or yol_norm(f) in canli:
            continue
        degisim = toplayici.mtime(f)
        if degisim and degisim <= simdi:
            aday.append((degisim, f))
    for _, f in sorted(aday, reverse=True):
        try:
            satirlar = f.read_text(encoding='utf-8', errors='replace').splitlines()
        except OSError:
            continue
        kayitlar = []
        for s in satirlar:
            try:
                o = json.loads(s)
            except ValueError:
                kayitlar.append({})
                continue
            kayitlar.append(o if isinstance(o, dict) else {})
        meta = next((o for o in kayitlar[:80] if o.get('type') == 'gorev_meta'), {})
        init = next((o for o in kayitlar[:80] if o.get('type') == 'system' and o.get('subtype') == 'init'), {})
        lcwd = meta.get('cwd') or init.get('cwd')
        if not lcwd or yol_norm(lcwd) != yol_norm(cwd):
            continue
        sonuclar = [o for o in kayitlar if o.get('type') == 'result']
        oturum = next((o['session_id'] for o in reversed(kayitlar) if o.get('session_id')), None)
        if sonuclar and oturum and not sonuclar[-1].get('is_error'):
            return oturum
    return None


def is_bul(gorevler, oturum):
    """Oturum kimliginden (is adi, cwd, tur): gorev_meta'li dokumlerden, en yeniden eskiye. Yoksa None."""
    bulunan = None
    for f in sorted(Path(gorevler).glob('*.log'), key=toplayici.mtime, reverse=True):
        bas = toplayici.bas_metin(f, 65536)
        if '"gorev_meta"' not in bas or toplayici.alan(bas, 'session_id') != oturum:
            continue
        ad, cwd = log_adi(f), log_cwd(bas)
        tur = toplayici.is_turu(gorevler, f)
        bulunan = bulunan or (ad, cwd, tur)
        if tur:  # --devam turu verilmeden surdurulmus olabilir: eski dokumdeki tur gecerli
            return bulunan[0], bulunan[1], tur
    return bulunan


# ---------------------------------------------------------------- kuyruk

class Kuyruk:
    def __init__(self, klasor=None, gorevler=None, baslat=gorev_baslat, saat=time.time):
        self.klasor = Path(klasor) if klasor else varsayilan_klasor()
        self.gorevler = Path(gorevler) if gorevler else Path.home() / '.claude' / 'gorevler'
        self.dosya = self.klasor / 'komutlar.json'
        self.baslat, self.saat = baslat, saat
        self.kilit = threading.RLock()
        self.surecler = {}  # id -> surec (yalniz bu sunucunun baslattiklari)
        self.kayitlar = self.oku()
        yarim = [k for k in self.kayitlar if k['durum'] == 'gonderildi' and k['sonuc'] == SURUYOR]
        for k in yarim:
            k['sonuc'] = f"sunucu yeniden başladı; sonuç izlenemedi (kuyruk/{k['id']}.log)"
        if yarim:
            self.yaz()

    def oku(self):
        try:
            veri = json.loads(self.dosya.read_text(encoding='utf-8'))
            if isinstance(veri, list):
                return [k for k in veri if isinstance(k, dict) and 'id' in k and 'durum' in k]
        except FileNotFoundError:
            return []
        except (OSError, ValueError):
            pass
        try:  # bozuk dosyanin ustune yazilmasin
            os.replace(self.dosya, self.dosya.with_name('komutlar.bozuk.json'))
        except OSError:
            pass
        return []

    def yaz(self):
        fazla = [k for k in self.kayitlar if k['durum'] != 'bekliyor' and k['id'] not in self.surecler][:-TUTULAN]
        for k in fazla:
            self.kayitlar.remove(k)
            (self.klasor / f"{k['id']}.log").unlink(missing_ok=True)
        self.klasor.mkdir(parents=True, exist_ok=True)
        gecici = self.dosya.with_name('komutlar.json.tmp')
        gecici.write_text(json.dumps(self.kayitlar, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(gecici, self.dosya)

    def ekle(self, oturum, mesaj, is_adi, cwd, tur, panel_id=None):
        neden = ''
        if not is_adi or is_adi.startswith('-'):
            neden = 'işin adı okunamadı'
        elif not cwd or not os.path.isabs(cwd) or not os.path.isdir(cwd):
            neden = 'işin klasörü okunamadı'
        elif not tur:
            neden = 'işin türü (--tur) bulunamadı'
        k = {'id': secrets.token_hex(6), 'oturum_id': oturum, 'is_adi': is_adi, 'cwd': cwd, 'tur': tur,
             'mesaj': mesaj, 'eklendi': toplayici.iso(self.saat()),
             'durum': 'hata' if neden else 'bekliyor', 'sonuc': neden}
        if panel_id is not None:
            k['panel_id'] = panel_id
        with self.kilit:
            self.kayitlar.append(k)
            self.yaz()
        return self.disari(k)

    def iptal(self, kimlik):
        """Doner: kayit; yoksa None. Yalniz bekliyor iptal edilir (degilse ValueError)."""
        with self.kilit:
            k = next((k for k in self.kayitlar if k['id'] == kimlik), None)
            if not k:
                return None
            if k['durum'] != 'bekliyor':
                raise ValueError(k['durum'])
            k['durum'], k['sonuc'] = 'iptal', ''
            self.yaz()
            return self.disari(k)

    def panel_kayit(self, panel_id):
        with self.kilit:
            return next((dict(k) for k in self.kayitlar if k.get('panel_id') == panel_id), None)

    def panel_durumlari(self):
        with self.kilit:
            return {k['panel_id']: k['durum'] for k in self.kayitlar if k.get('panel_id') is not None}

    def bekleyen_sayisi(self):
        with self.kilit:
            return sum(1 for k in self.kayitlar if k['durum'] == 'bekliyor')

    @staticmethod
    def disari(k):
        return {**{a: k.get(a) for a in GORUNEN}, 'is_adi': toplayici.kisalt(k.get('is_adi')),
                'proje': toplayici.maskele(k.get('cwd') or ''), 'mesaj': toplayici.kisalt(k.get('mesaj'), 200)}

    def liste(self):
        with self.kilit:
            return [self.disari(k) for k in self.kayitlar]

    # ---- gonderici (toplayici turundan sonra, tek is parcacigi)

    def isle(self, goruntu):
        with self.kilit:
            once = json.dumps(self.kayitlar)
            self.bitenler()
            # oturum durumlari okunamadiysa gonderme: calisan is bos sanilabilir
            if not any(h.startswith(('claude', 'gorev_esle', 'toplayici')) for h in goruntu.get('hatalar', [])):
                self.gonderilecekler(goruntu.get('ajanlar', []))
            if json.dumps(self.kayitlar) != once:
                self.yaz()

    @staticmethod
    def anahtar(k):
        return ad_kok(k['is_adi']), yol_norm(k['cwd'])

    def gonderilecekler(self, ajanlar):
        mesgul = {self.anahtar(k) for k in self.kayitlar if k['id'] in self.surecler}
        for k in self.kayitlar:
            if k['durum'] != 'bekliyor' or self.anahtar(k) in mesgul:
                continue
            mesgul.add(self.anahtar(k))  # ayni ise sirayla, turda en cok bir
            simdi = self.saat()
            if self.calisiyor(k, ajanlar, simdi):
                k['sonuc'] = 'iş çalışıyor; bitince gönderilecek'
                continue
            secilen = devam_secimi(self.gorevler, k['is_adi'], k['cwd'], simdi)
            if secilen != k['oturum_id']:
                k['durum'] = 'hata'
                k['sonuc'] = ('gönderilmedi: --devam için bitmiş oturum yok' if not secilen else
                              f'gönderilmedi: --devam başka oturumu seçerdi ({secilen[:8]})')
                continue
            k['durum'], k['sonuc'] = 'gonderildi', SURUYOR
            self.yaz()  # surecten once diske: cokerse ikinci kez gonderilmesin
            try:
                self.surecler[k['id']] = self.baslat(k['cwd'], k['is_adi'], k['mesaj'], k['tur'],
                                                     self.klasor / f"{k['id']}.log")
            except (OSError, ValueError):
                k['durum'], k['sonuc'] = 'hata', 'gorev.py başlatılamadı'

    def calisiyor(self, k, ajanlar, simdi):
        for a in ajanlar:
            if a.get('oturum_id') == k['oturum_id'] and a.get('durum') in ('calisiyor', 'bekliyor'):
                return True
            ad, cwd = a.get('_gorev_ad'), a.get('_gorev_cwd')  # yalniz sureci yasayan kilitte dolu
            if ad and ad_kok(ad) == ad_kok(k['is_adi']) and (not cwd or yol_norm(cwd) == yol_norm(k['cwd'])):
                return True
        return is_calisiyor(self.gorevler, k['is_adi'], k['cwd'], simdi)

    def bitenler(self):
        for kimlik, surec in list(self.surecler.items()):
            kod = surec.poll()
            if kod is None:
                continue
            del self.surecler[kimlik]
            k = next((k for k in self.kayitlar if k['id'] == kimlik), None)
            if k:
                self.sonuclandir(k, kod)

    def sonuclandir(self, k, kod):
        try:
            cikti = (self.klasor / f"{k['id']}.log").read_text(encoding='utf-8', errors='replace')
        except OSError:
            cikti = ''
        satirlar = [s.strip() for s in cikti.splitlines() if s.strip()]
        son = toplayici.kisalt(satirlar[-1], 200) if satirlar else 'çıktı yok'
        devam = re.search(r'^DEVAM: (\S+)', cikti, re.M)
        if kod != 0:
            k['durum'], k['sonuc'] = 'hata', f"çıkış {kod} ({CIKIS_ANLAMI.get(kod, 'bilinmiyor')}): {son}"
        elif re.search(r'^DEVAM BASARISIZ', cikti, re.M):
            k['durum'], k['sonuc'] = 'hata', 'oturum sürdürülemedi; mesaj bağlamsız yeni oturuma gitti'
        elif devam and not (k['oturum_id'] or '').startswith(devam.group(1)):
            k['durum'], k['sonuc'] = 'hata', f'mesaj başka oturuma gitti ({devam.group(1)})'
        else:
            k['sonuc'] = f'tamamlandı: {son}'
            self.oturum_tasi(k, cikti)

    def oturum_tasi(self, k, cikti):
        """--resume yeni oturum kimligi verdiyse ayni isin bekleyenleri ona tasinir."""
        m = re.search(r'^dokum: (.+)$', cikti, re.M)
        if not m:
            return
        try:
            son = toplayici.son_satirlar(m.group(1).strip())
        except OSError:
            return
        yeni = next((x for x in (toplayici.alan(s, 'session_id') for s in reversed(son)) if x), None)
        if yeni:
            for diger in self.kayitlar:
                if diger['durum'] == 'bekliyor' and diger['oturum_id'] == k['oturum_id'] \
                        and self.anahtar(diger) == self.anahtar(k):
                    diger['oturum_id'] = yeni
