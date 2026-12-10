"""Ajan Ofisi yerel sunucusu: web/ statik dosyalari ve /api/*. Yalniz 127.0.0.1, yalniz stdlib."""
import argparse
import hmac
import http.client
import json
import os
import secrets
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import kuyruk
import takvim
import toplayici

try:  # isteğe bağlı uzak panel aynası; açık sürümde yok, yoksa sessizce atlanır
    import panel_ayna
except ImportError:
    panel_ayna = None

UYGULAMA = 'ajan-ofisi'
ADRES = '127.0.0.1'
PORTLAR = range(8765, 8776)
WEB = Path(__file__).resolve().parent / 'web'
HIZLI_SN, YAVAS_SN, ETKIN_SN = 3, 15, 10
KOMUT_LOG = Path(__file__).resolve().parent / 'komutlar.log'
MESAJ_MAX, GOVDE_MAX = 2000, 32768

# Windows kaydi .js icin yanlis MIME verebildigi icin mimetypes kullanilmaz
TURLER = {
    '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
    '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
    '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png',
    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif',
    '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.woff': 'font/woff', '.txt': 'text/plain; charset=utf-8',
    '.glb': 'model/gltf-binary', '.wasm': 'application/wasm',
}


def goruntu_al():
    return toplayici.Toplayici().topla(ic=True)  # ic alanlar /api/durum'da ayiklanir


class KomutHatasi(Exception):
    def __init__(self, kod, neden):
        super().__init__(neden)
        self.kod, self.neden = kod, neden


def govde_coz(govde, *alanlar):
    try:
        veri = json.loads(govde.decode('utf-8'))
        return [veri[a] for a in alanlar]
    except (ValueError, KeyError, TypeError, RecursionError):
        raise KomutHatasi(400, 'geçersiz istek gövdesi') from None


def mesaj_coz(govde):
    oturum, mesaj = govde_coz(govde, 'oturum_id', 'mesaj')
    if not isinstance(oturum, str) or not oturum or not isinstance(mesaj, str):
        raise KomutHatasi(400, 'oturum_id ve mesaj metin olmalı')
    if not mesaj.strip():
        raise KomutHatasi(400, 'mesaj boş olamaz')
    if len(mesaj) > MESAJ_MAX:
        raise KomutHatasi(400, f'mesaj en çok {MESAJ_MAX} karakter olabilir')
    try:
        mesaj.encode('utf-8')
    except UnicodeEncodeError:
        raise KomutHatasi(400, 'mesajda geçersiz karakter var') from None
    if '\0' in mesaj:
        raise KomutHatasi(400, 'mesajda geçersiz karakter var')
    return oturum, mesaj


def hedef_bul(goruntu, oturum, gorevler):
    """(is adi, cwd, tur): yalniz sunucunun kendi toplayici verisi ve gorev.py dokumlerinden gelir.
    Eksik kalan alan bos doner; kuyruk onu 'hata' olarak kaydeder."""
    adaylar = [k for k in goruntu.get('ajanlar', []) if k.get('oturum_id') == oturum]
    for k in adaylar:
        if k.get('hesap') == 'hesap2' and k.get('gorev') and not k.get('ust_oturum'):
            tur = k.get('_gorev_tur')
            if not tur:
                eski = kuyruk.is_bul(gorevler, oturum)
                tur = eski[2] if eski else None
            return k.get('_gorev_ad') or '', k.get('_gorev_cwd') or '', tur
    if any(k.get('ust_oturum') or k.get('hesap') == 'ana' for k in adaylar):
        raise KomutHatasi(403, 'komut yalnız gorev.py işlerine gönderilir')
    bulunan = kuyruk.is_bul(gorevler, oturum)  # bitmis is: kilit yok, dokumden
    if bulunan:
        return bulunan
    if adaylar:
        raise KomutHatasi(403, 'komut yalnız gorev.py işlerine gönderilir')
    raise KomutHatasi(404, 'oturum bulunamadı')


class Yenileyici:
    """Anlik goruntuyu tek is parcaciginda uretir; bu yuzden turlar ust uste binmez."""

    def __init__(self, topla=goruntu_al, saat=time.monotonic, uyandir=None):
        self.topla = topla
        self.saat = saat
        self.uyandir = uyandir or threading.Event()
        self.dur = threading.Event()
        self.son_istek = None
        self.is_parcacigi = None
        self.sonra = None  # basarili turdan sonra goruntuyle cagrilir (komut kuyrugu)
        self.goruntu = {'zaman': toplayici.iso(time.time()),
                        'ozet': {'calisiyor': 0, 'bekliyor': 0, 'bosta': 0, 'kapali': 0},
                        'hatalar': [], 'ajanlar': [], 'hazir': False}

    def etkin(self):
        return self.son_istek is not None and self.saat() - self.son_istek <= ETKIN_SN

    def aralik(self):
        return HIZLI_SN if self.etkin() else YAVAS_SN

    def istek(self):
        bostaydi = not self.etkin()
        self.son_istek = self.saat()
        if bostaydi:
            self.uyandir.set()

    def tur(self):
        try:
            self.goruntu = {**self.topla(), 'hazir': True}
        except Exception as e:  # eski goruntu kalsin, hata gorunsun
            self.goruntu = {**self.goruntu, 'hatalar': [f'toplayici: {type(e).__name__}']}
            return
        if self.sonra:
            try:
                self.sonra(self.goruntu)
            except Exception as e:  # kuyruk hatasi toplayici dongusunu durdurmasin
                self.goruntu = {**self.goruntu, 'hatalar': [*self.goruntu.get('hatalar', []),
                                                            f'kuyruk: {type(e).__name__}']}

    def dongu(self):
        while not self.dur.is_set():
            self.uyandir.clear()  # tur sirasinda gelen uyandirma kaybolmaz
            self.tur()
            if self.dur.is_set():
                break
            self.uyandir.wait(self.aralik())

    def baslat(self):
        if self.is_parcacigi is None:
            self.is_parcacigi = threading.Thread(target=self.dongu, daemon=True)
            self.is_parcacigi.start()

    def durdur(self):
        self.dur.set()
        self.uyandir.set()


class Isleyici(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *a):  # pythonw altinda stderr yok
        pass

    def gonder(self, kod, govde, tur):
        self.send_response(kod)
        self.send_header('Content-Type', tur)
        self.send_header('Content-Length', str(len(govde)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(govde)

    def json_gonder(self, veri, kod=200):
        self.gonder(kod, json.dumps(veri, ensure_ascii=False).encode('utf-8', 'replace'), TURLER['.json'])

    def hata(self, kod, neden=None):
        self.json_gonder({'hata': neden or kod}, kod)

    def host_uygun(self):
        port = self.server.server_address[1]
        return (self.headers.get('Host') or '').lower() in (f'127.0.0.1:{port}', f'localhost:{port}')

    def origin_uygun(self):
        port = self.server.server_address[1]
        return self.headers.get('Origin') in (f'http://127.0.0.1:{port}', f'http://localhost:{port}')

    def do_GET(self):
        if not self.host_uygun():
            return self.hata(403)
        yol = urlsplit(self.path).path
        if yol == '/api/durum':
            self.server.yenileyici.istek()
            return self.json_gonder({**toplayici.disari(self.server.yenileyici.goruntu),
                                     'kuyruk': self.server.kuyruk.liste()})
        if yol == '/api/takvim':
            try:
                return self.json_gonder(self.server.takvim.al())
            except Exception as e:
                return self.hata(500, f'takvim: {type(e).__name__}')
        if yol == '/api/belirtec':
            return self.json_gonder({'belirtec': self.server.belirtec, 'komut_acik': self.server.komut_acik})
        if yol == '/api/kimlik':
            return self.json_gonder({'uygulama': UYGULAMA, 'pid': os.getpid()})
        self.statik(yol)

    do_HEAD = do_GET

    def statik(self, yol):
        goreli = unquote(yol).lstrip('/') or 'index.html'
        if any(c in goreli for c in ('\\', ':', '\0')):  # surucu harfi, UNC, NTFS akisi
            return self.hata(404)
        try:
            kok = self.server.web.resolve()
            dosya = (kok / goreli).resolve()
            if not dosya.is_relative_to(kok) or not dosya.is_file():
                return self.hata(404)
            govde = dosya.read_bytes()
        except (OSError, ValueError):
            return self.hata(404)
        self.gonder(200, govde, TURLER.get(dosya.suffix.lower(), 'application/octet-stream'))

    def do_POST(self):
        try:  # okunmayan govde Windows'ta baglantiyi sifirlatir
            boy = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            boy = 0
        govde = self.rfile.read(boy) if 0 < boy <= 65536 else b''
        if not self.host_uygun() or not self.origin_uygun():
            return self.hata(403, 'istek bu sayfadan gelmiyor')
        yol = urlsplit(self.path).path
        if yol in ('/api/komut', '/api/komut/iptal'):
            try:
                self.denetle(boy)
                kod, cevap = self.komut(govde) if yol == '/api/komut' else self.iptal(govde)
            except KomutHatasi as e:
                return self.hata(e.kod, e.neden)
            except OSError:
                return self.hata(500, 'kuyruk yazılamadı')
            return self.json_gonder(cevap, kod)
        if yol != '/api/kapat':
            return self.hata(404)
        if self.headers.get('X-Ajan-Ofisi') != '1':
            return self.hata(403)
        self.json_gonder({'tamam': True})
        self.wfile.flush()
        threading.Thread(target=self.server.shutdown, daemon=True).start()

    def denetle(self, boy):
        belirtec = (self.headers.get('X-Ofis-Belirtec') or '').encode('utf-8', 'replace')
        if not hmac.compare_digest(belirtec, self.server.belirtec.encode('ascii')):
            raise KomutHatasi(403, 'belirteç geçersiz; sayfayı yenile')
        if self.headers.get_content_type() != 'application/json':
            raise KomutHatasi(415, 'içerik türü application/json olmalı')
        if boy > GOVDE_MAX:
            raise KomutHatasi(413, 'istek çok büyük')

    def komut(self, govde):
        if not self.server.komut_acik:
            raise KomutHatasi(503, 'Komut gönderme kapalı (--komut-kapali).')
        oturum, mesaj = mesaj_coz(govde)
        try:
            goruntu = self.server.yenileyici.topla()  # bayat goruntuye guvenilmez
        except Exception:
            raise KomutHatasi(503, 'oturum listesi okunamadı') from None
        ad, cwd, tur = hedef_bul(goruntu, oturum, self.server.kuyruk.gorevler)
        kayit = self.server.kuyruk.ekle(oturum, mesaj, ad, cwd, tur)
        satir = f'{time.strftime("%Y-%m-%d %H:%M:%S")}\t{toplayici.kisalt(ad)}\t{toplayici.kisalt(mesaj, 80)}\n'
        try:
            with open(self.server.gunluk, 'a', encoding='utf-8') as f:
                f.write(satir)
        except OSError:  # komut kuyrukta; kayit yazilamadi diye istemciye hata donulmez
            pass
        if kayit['durum'] == 'hata':
            return 409, {'hata': kayit['sonuc'], 'kayit': kayit}
        self.server.yenileyici.uyandir.set()  # is bostaysa hemen gonderilsin
        return 200, {'tamam': True, 'is': kayit['is_adi'], 'kayit': kayit}

    def iptal(self, govde):
        kimlik, = govde_coz(govde, 'id')
        try:
            kayit = self.server.kuyruk.iptal(kimlik)
        except ValueError:
            raise KomutHatasi(409, 'yalnız bekleyen komut iptal edilebilir') from None
        if not kayit:
            raise KomutHatasi(404, 'komut bulunamadı')
        return 200, {'tamam': True, 'kayit': kayit}


class Sunucu(ThreadingHTTPServer):
    allow_reuse_address = False  # Windows'ta True ayni porta iki sunucu baglatir
    allow_reuse_port = False
    daemon_threads = True

    def __init__(self, port, yenileyici, web=WEB, gunluk=KOMUT_LOG, komut_acik=True, komut_kuyrugu=None,
                 gorev_takvimi=None):
        self.takvim = gorev_takvimi or takvim.Takvim()  # ilk istege kadar sorgu yapmaz
        self.komut_acik = komut_acik
        self.yenileyici = yenileyici
        self.web = Path(web)
        self.gunluk = Path(gunluk)
        self.belirtec = secrets.token_urlsafe(32)  # her acilista yeni
        super().__init__((ADRES, port), Isleyici)
        self.kuyruk = komut_kuyrugu or kuyruk.Kuyruk()  # port alinamazsa kuyruga dokunulmaz

    def gonder_turu(self, goruntu):
        if self.komut_acik:
            self.kuyruk.isle(goruntu)

    def handle_error(self, request, client_address):  # kopan baglanti; pythonw'da yazacak yer yok
        pass


def bizim_mi(port, sure=1.0):
    c = http.client.HTTPConnection(ADRES, port, timeout=sure)  # vekil sunucu ayarini kullanmaz
    try:
        c.request('GET', '/api/kimlik')
        r = c.getresponse()
        return r.status == 200 and json.loads(r.read(4096)).get('uygulama') == UYGULAMA
    except (OSError, http.client.HTTPException, ValueError, AttributeError):
        return False
    finally:
        c.close()


def calisan_port(portlar=PORTLAR, sor=bizim_mi):
    portlar = list(portlar)
    with ThreadPoolExecutor(len(portlar)) as havuz:  # kapali portlar sirayla beklenmesin
        for port, evet in zip(portlar, havuz.map(sor, portlar)):
            if evet:
                return port
    return None


def kur(portlar, yenileyici, sor=bizim_mi, sinif=Sunucu):
    """(sunucu, None) ya da bizimki zaten calisiyorsa (None, port); port yoksa (None, None)."""
    port = calisan_port(portlar, sor)
    if port:
        return None, port
    for port in portlar:
        try:
            return sinif(port, yenileyici), None
        except OSError:
            if sor(port):  # ayni anda acilan oteki kopya bu portu aldi
                return None, port
    return None, None


def main(argv=None, portlar=PORTLAR, yenileyici=None, sor=bizim_mi, sinif=Sunucu, tarayici=webbrowser.open):
    for ad in ('stdout', 'stderr'):
        if getattr(sys, ad) is None:  # pythonw
            setattr(sys, ad, open(os.devnull, 'w', encoding='utf-8'))
    p = argparse.ArgumentParser(description='Ajan Ofisi yerel sunucusu')
    p.add_argument('--ac', action='store_true', help='tarayıcıda aç')
    p.add_argument('--komut-kapali', action='store_true', help='komut göndermeyi kapat (varsayılan açık)')
    a = p.parse_args(argv)
    yenileyici = yenileyici or Yenileyici()
    sunucu, var_olan = kur(portlar, yenileyici, sor, sinif)
    if sunucu is None:
        if var_olan and a.ac:
            tarayici(f'http://{ADRES}:{var_olan}/')
        return 0 if var_olan else 1
    sunucu.komut_acik = not a.komut_kapali
    yenileyici.sonra = sunucu.gonder_turu
    adres = f'http://{ADRES}:{sunucu.server_address[1]}/'
    print(adres, flush=True)
    yenileyici.baslat()
    ayna = None
    if panel_ayna is not None:
        ayna = panel_ayna.Ayna(lambda: yenileyici.goruntu, yenileyici.topla, sunucu.kuyruk, hedef_bul,
                               lambda: sunucu.komut_acik, yenileyici.uyandir.set, takvim_al=sunucu.takvim.al)
        ayna.baslat()
    if a.ac:
        tarayici(adres)  # soket dinliyor; istek serve_forever baslayinca karsilanir
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if ayna is not None:
            ayna.durdur()
        yenileyici.durdur()
        sunucu.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
