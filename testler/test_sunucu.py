import http.client
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import kuyruk  # noqa: E402
import sunucu  # noqa: E402

GORUNTU = {'zaman': 'z', 'ozet': {'calisiyor': 1}, 'hatalar': [], 'ajanlar': [{'ad': 'Çalışan'}]}

TAKVIM = {'zaman': 'z', 'kayitlar': [{'id': 'a', 'baslik': 'Günaydın'}], 'hatalar': []}


class Saat:
    t = 1000.0

    def __call__(self):
        return self.t


class SahteOlay:
    """Beklemez: bekleme surelerini kaydeder, her beklemede sahte saati ilerletir."""

    def __init__(self, saat, adimlar=()):
        self.saat, self.adimlar = saat, list(adimlar)
        self.bekleme, self.kurulu, self.y = [], False, None

    def set(self):
        self.kurulu = True

    def clear(self):
        self.kurulu = False

    def wait(self, sure):
        self.bekleme.append(sure)
        if not self.kurulu:
            self.saat.t += sure
        if self.adimlar:
            self.adimlar.pop(0)(self.y)
        else:
            self.y.dur.set()


# ---------------------------------------------------------------- HTTP

@pytest.fixture
def ortam(tmp_path):
    web = tmp_path / 'web'
    (web / 'js').mkdir(parents=True)
    (web / 'index.html').write_text('<p>ofis</p>', encoding='utf-8')
    (web / 'js' / 'a.js').write_text('1', encoding='utf-8')
    (web / 'js' / 'b.mjs').write_text('2', encoding='utf-8')
    (tmp_path / 'gizli.txt').write_text('SIR', encoding='utf-8')
    y = sunucu.Yenileyici(topla=lambda: dict(GORUNTU), saat=Saat())
    k = kuyruk.Kuyruk(tmp_path / 'kuyruk', tmp_path / 'gorevler',
                      baslat=lambda *a: pytest.fail('calistirici cagrilmamali'))
    tk = sunucu.takvim.Takvim(uret=lambda: dict(TAKVIM), saat=Saat())
    s = sunucu.Sunucu(0, y, web, gunluk=tmp_path / 'komutlar.log', komut_kuyrugu=k, gorev_takvimi=tk)
    t = threading.Thread(target=s.serve_forever, args=(0.01,), daemon=True)
    t.start()
    yield s, y, t
    s.shutdown()
    s.server_close()


def iste(s, yol, yontem='GET', basliklar=None, host=None, govde=None):
    port = s.server_address[1]
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        c.request(yontem, yol, body=govde, headers={'Host': host or f'127.0.0.1:{port}', **(basliklar or {})})
        r = c.getresponse()
        return r.status, r.getheader('Content-Type'), r.read()
    finally:
        c.close()


def koken(s, ad='127.0.0.1'):
    return {'Origin': f'http://{ad}:{s.server_address[1]}'}


def test_durum_hazir_olmadan_ve_sonra(ortam):
    s, y, _ = ortam
    d = json.loads(iste(s, '/api/durum')[2])
    assert d['hazir'] is False and d['ajanlar'] == [] and set(d) == {'zaman', 'ozet', 'hatalar', 'ajanlar', 'hazir', 'kuyruk'}
    assert y.son_istek is not None and y.uyandir.is_set()
    y.tur()
    assert json.loads(iste(s, '/api/durum?x=1')[2]) == {**GORUNTU, 'hazir': True, 'kuyruk': []}


def test_takvim_ucu(ortam):
    s, y, _ = ortam
    kod, tur, govde = iste(s, '/api/takvim')
    assert kod == 200 and tur.startswith('application/json') and json.loads(govde) == TAKVIM
    assert y.son_istek is None  # ana yoklamayi hizlandirmaz
    assert iste(s, '/api/takvim', host='kotu.example')[0] == 403
    s.takvim = sunucu.takvim.Takvim(uret=lambda: 1 / 0)
    kod, _, govde = iste(s, '/api/takvim')
    assert kod == 500 and json.loads(govde) == {'hata': 'takvim: ZeroDivisionError'}


def test_kimlik_aralik_baslatmaz(ortam):
    s, y, _ = ortam
    d = json.loads(iste(s, '/api/kimlik')[2])
    assert d == {'uygulama': 'ajan-ofisi', 'pid': sunucu.os.getpid()}
    assert y.son_istek is None
    assert sunucu.bizim_mi(s.server_address[1])


def test_statik_ve_mime(ortam):
    s = ortam[0]
    assert iste(s, '/') == (200, 'text/html; charset=utf-8', b'<p>ofis</p>')
    assert iste(s, '/js/a.js')[1].startswith('text/javascript')
    assert iste(s, '/js/b.mjs')[1].startswith('text/javascript')
    assert iste(s, '/yok.js')[0] == 404
    assert iste(s, '/js')[0] == 404


@pytest.mark.parametrize('yol', ['/../gizli.txt', '/%2e%2e/gizli.txt', '/js/..%2f..%2fgizli.txt',
                                 '/..%5cgizli.txt', '/C:/Windows/win.ini', '//127.0.0.1/c$/x', '/%00'])
def test_klasor_disina_cikilamaz(ortam, yol):
    kod, _, govde = iste(ortam[0], yol)
    assert kod == 404 and b'SIR' not in govde


@pytest.mark.parametrize('host', ['kotu.example', '127.0.0.1', '127.0.0.1:1', 'localhost.kotu:8765'])
def test_kotu_host_403(ortam, host):
    s = ortam[0]
    for yol in ('/', '/api/durum', '/api/kimlik'):
        assert iste(s, yol, host=host)[0] == 403
    assert iste(s, '/api/kapat', 'POST', {'X-Ajan-Ofisi': '1', **koken(s)}, host=host)[0] == 403
    assert iste(s, '/api/belirtec', host=host)[0] == 403
    assert iste(s, '/api/komut', 'POST', {**koken(s), 'X-Ofis-Belirtec': s.belirtec}, host=host)[0] == 403
    assert iste(s, '/api/kimlik', host=f'localhost:{s.server_address[1]}')[0] == 200


def test_kapat(ortam):
    s, _, t = ortam
    assert iste(s, '/api/kapat', 'POST', govde=b'x')[0] == 403
    assert iste(s, '/api/kapat', 'POST', {'X-Ajan-Ofisi': '0', **koken(s)})[0] == 403
    assert iste(s, '/api/kapat', 'POST', {'X-Ajan-Ofisi': '1'})[0] == 403  # Origin yok
    assert iste(s, '/api/kapat', 'POST', {'X-Ajan-Ofisi': '1', 'Origin': 'http://kotu.example'})[0] == 403
    assert iste(s, '/api/kapat')[0] == 404  # GET kapatmaz
    assert t.is_alive()
    kod, _, govde = iste(s, '/api/kapat', 'POST', {'X-Ajan-Ofisi': '1', **koken(s)})
    assert kod == 200 and json.loads(govde) == {'tamam': True}
    t.join(5)
    assert not t.is_alive()


def test_ayni_porta_ikinci_sunucu_baglanamaz(ortam):
    with pytest.raises(OSError):
        sunucu.Sunucu(ortam[0].server_address[1], ortam[1])


# ---------------------------------------------------------------- komut

@pytest.fixture
def komutlu(ortam, tmp_path):
    s, y, _ = ortam
    ortak = {'hesap': 'hesap2', 'gorev': 'is-a', '_gorev_ad': 'is-a', '_gorev_cwd': str(tmp_path),
             '_gorev_tur': 'kod'}
    y.topla = lambda: {'ajanlar': [
        {**ortak, 'oturum_id': 'iyi'},
        {**ortak, 'oturum_id': 'ana', 'hesap': 'ana'},
        {**ortak, 'oturum_id': 'gorevsiz', 'gorev': None},
        {**ortak, 'oturum_id': 'alt', 'ust_oturum': 'iyi'},
        {**ortak, 'oturum_id': 'klasorsuz', '_gorev_cwd': str(tmp_path / 'yok')},
        {**ortak, 'oturum_id': 'goreli', '_gorev_cwd': '.'},
        {**ortak, 'oturum_id': 'tursuz', '_gorev_tur': None},
    ]}
    return s, s.kuyruk.kayitlar, tmp_path


def gonder(s, veri=None, belirtec=None, basliklar=None, ham=None):
    b = {'Content-Type': 'application/json', 'X-Ofis-Belirtec': s.belirtec if belirtec is None else belirtec,
         **koken(s), **(basliklar or {})}
    govde = ham if ham is not None else json.dumps(veri or {'oturum_id': 'iyi', 'mesaj': 'devam et'}).encode()
    kod, _, cevap = iste(s, '/api/komut', 'POST', {a: v for a, v in b.items() if v is not None}, govde=govde)
    return kod, json.loads(cevap)


def test_belirtec(ortam):
    s = ortam[0]
    d = json.loads(iste(s, '/api/belirtec')[2])
    assert d == {'belirtec': s.belirtec, 'komut_acik': True} and len(s.belirtec) >= 32
    s.komut_acik = False
    assert json.loads(iste(s, '/api/belirtec')[2])['komut_acik'] is False


def test_komut_kapaliyken_503(komutlu):
    s, cagri, kok = komutlu
    s.komut_acik = False
    assert gonder(s) == (503, {'hata': 'Komut gönderme kapalı (--komut-kapali).'})
    assert gonder(s, belirtec='yanlis')[0] == 403  # guvenlik denetimleri once gelir
    assert cagri == [] and not (kok / 'komutlar.log').exists()


def test_komut_kuyruga_girer_ve_loglanir(komutlu):
    s, kayitlar, kok = komutlu
    mesaj = '-x ilk satır\nikinci token=cokgizli ' + 'a ' * 100
    veri = {'oturum_id': 'iyi', 'mesaj': mesaj, 'cwd': r'C:\Windows', 'is_adi': 'baska', 'tur': 'okuma'}  # yok sayilir
    kod, d = gonder(s, veri)
    assert kod == 200 and d['tamam'] is True and d['is'] == 'is-a' and d['kayit']['durum'] == 'bekliyor'
    k, = kayitlar
    assert (k['is_adi'], k['cwd'], k['tur'], k['mesaj']) == ('is-a', str(kok), 'kod', mesaj)
    listede = json.loads(iste(s, '/api/durum')[2])['kuyruk']
    assert listede == [d['kayit']] and 'cokgizli' not in json.dumps(listede)
    assert gonder(s, basliklar={**koken(s, 'localhost'), 'Content-Type': 'application/json; charset=utf-8'})[0] == 200
    satirlar = (kok / 'komutlar.log').read_text(encoding='utf-8').splitlines()
    assert len(satirlar) == 2
    _, ad, ozet = satirlar[0].split('\t')
    assert ad == 'is-a' and ozet.startswith('-x ilk satır ikinci token=***') and len(ozet) <= 80
    assert 'cokgizli' not in satirlar[0]


@pytest.mark.parametrize('oturum, beklenen', [('yok', 404), ('ana', 403), ('gorevsiz', 403), ('alt', 403)])
def test_komut_hedef_reddi(komutlu, oturum, beklenen):
    s, kayitlar, _ = komutlu
    kod, d = gonder(s, {'oturum_id': oturum, 'mesaj': 'm'})
    assert kod == beklenen and isinstance(d['hata'], str) and kayitlar == []


@pytest.mark.parametrize('oturum, neden', [('klasorsuz', 'klasör'), ('goreli', 'klasör'), ('tursuz', '--tur')])
def test_komut_eksik_bilgi_hata_kaydi(komutlu, oturum, neden):
    s, kayitlar, _ = komutlu
    kod, d = gonder(s, {'oturum_id': oturum, 'mesaj': 'm'})
    assert kod == 409 and neden in d['hata'] and d['kayit']['durum'] == 'hata'
    assert [k['durum'] for k in kayitlar] == ['hata']


def iptal_et(s, kimlik, belirtec=None):
    b = {'Content-Type': 'application/json', 'X-Ofis-Belirtec': belirtec or s.belirtec, **koken(s)}
    kod, _, cevap = iste(s, '/api/komut/iptal', 'POST', b, govde=json.dumps({'id': kimlik}).encode())
    return kod, json.loads(cevap)


def test_iptal(komutlu):
    s, kayitlar, _ = komutlu
    kimlik = gonder(s)[1]['kayit']['id']
    assert iptal_et(s, kimlik, belirtec='yanlis')[0] == 403 and kayitlar[0]['durum'] == 'bekliyor'
    assert iste(s, '/api/komut/iptal', 'POST', koken(s), govde=b'{}')[0] == 403  # belirtecsiz
    assert iptal_et(s, 'yok')[0] == 404
    assert iptal_et(s, kimlik)[1]['kayit']['durum'] == 'iptal'
    assert iptal_et(s, kimlik)[0] == 409


@pytest.mark.parametrize('ek, beklenen', [
    ({'belirtec': 'yanlis'}, 403),
    ({'belirtec': 'ş'.encode().decode('latin-1')}, 403),
    ({'basliklar': {'X-Ofis-Belirtec': None}}, 403),
    ({'basliklar': {'Origin': None}}, 403),
    ({'basliklar': {'Origin': 'null'}}, 403),
    ({'basliklar': {'Origin': 'http://127.0.0.1:1'}}, 403),
    ({'basliklar': {'Content-Type': 'text/plain'}}, 415),
    ({'basliklar': {'Content-Type': None}}, 415),
    ({'ham': b'x' * 40000}, 413),
    ({'ham': b'{bozuk'}, 400),
    ({'ham': b'[1]'}, 400),
    ({'ham': b''}, 400),
    ({'veri': {'oturum_id': 'iyi'}}, 400),
    ({'veri': {'oturum_id': 5, 'mesaj': 'm'}}, 400),
    ({'veri': {'oturum_id': 'iyi', 'mesaj': ' \n '}}, 400),
    ({'veri': {'oturum_id': 'iyi', 'mesaj': 'a' * 2001}}, 400),
    ({'veri': {'oturum_id': 'iyi', 'mesaj': 'a\0b'}}, 400),
    ({'veri': {'oturum_id': 'iyi', 'mesaj': '\ud800'}}, 400),
])
def test_komut_guvenlik_reddi(komutlu, ek, beklenen):
    s, cagri, kok = komutlu
    kod, d = gonder(s, **ek)
    assert kod == beklenen and isinstance(d['hata'], str) and cagri == []
    assert not (kok / 'komutlar.log').exists()


def test_komut_siniri_ve_cors_yok(komutlu):
    s, cagri, _ = komutlu
    assert gonder(s, {'oturum_id': 'iyi', 'mesaj': '😀' * 2000})[0] == 200 and len(cagri) == 1
    port = s.server_address[1]
    for yontem, yol in (('GET', '/api/belirtec'), ('OPTIONS', '/api/komut')):
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        c.request(yontem, yol, headers={'Origin': 'http://kotu.example'})
        r = c.getresponse()
        r.read()
        assert not any(a.lower().startswith('access-control') for a, _ in r.getheaders())
        c.close()


def test_kuyruk_yazilamazsa_500(komutlu, monkeypatch):
    s, _, kok = komutlu

    def patla():
        raise OSError

    monkeypatch.setattr(s.kuyruk, 'yaz', patla)
    assert gonder(s) == (500, {'hata': 'kuyruk yazılamadı'})
    assert not (kok / 'komutlar.log').exists()


def test_durum_ic_alanlari_gizler(komutlu):
    s = komutlu[0]
    s.yenileyici.tur()
    d = json.loads(iste(s, '/api/durum')[2])
    assert d['ajanlar'] and not any(a.startswith('_') for k in d['ajanlar'] for a in k)


# ---------------------------------------------------------------- aralik ve dongu

def test_aralik_3_15():
    saat = Saat()
    y = sunucu.Yenileyici(topla=dict, saat=saat)
    assert y.aralik() == 15
    y.istek()
    assert y.aralik() == 3
    saat.t += 10
    assert y.aralik() == 3
    saat.t += 0.1
    assert y.aralik() == 15


def test_bostayken_istek_uyandirir_etkinken_uyandirmaz():
    saat = Saat()
    y = sunucu.Yenileyici(topla=dict, saat=saat)
    y.istek()
    assert y.uyandir.is_set()
    y.uyandir.clear()
    saat.t += 3
    y.istek()
    assert not y.uyandir.is_set()
    saat.t += 11
    y.istek()
    assert y.uyandir.is_set()


def test_dongu_beklemeleri():
    saat = Saat()
    olay = SahteOlay(saat, [lambda y: y.istek()] + [lambda y: None] * 4)
    y = sunucu.Yenileyici(topla=dict, saat=saat, uyandir=olay)
    olay.y = y
    y.dongu()
    # bosta 15, istek sonrasi 3'er sn; son istekten 10 sn gecince yine 15
    assert olay.bekleme == [15, 3, 3, 3, 3, 15]


def test_turlar_ust_uste_binmez():
    saat = Saat()
    olay = SahteOlay(saat, [lambda y: None])
    acik, en_cok, tur_sayisi = [0], [0], [0]

    def topla():
        acik[0] += 1
        en_cok[0] = max(en_cok[0], acik[0])
        tur_sayisi[0] += 1
        y.istek()  # tur surerken istek: yalniz olay kurulur, yeni tur baslamaz
        assert acik[0] == 1
        acik[0] -= 1
        return {}

    y = sunucu.Yenileyici(topla=topla, saat=saat, uyandir=olay)
    olay.y = y
    y.dongu()
    assert en_cok[0] == 1 and tur_sayisi[0] == 2


def test_baslat_tek_is_parcacigi():
    y = sunucu.Yenileyici(topla=dict)
    y.dur.set()
    y.baslat()
    ilk = y.is_parcacigi
    y.baslat()
    assert y.is_parcacigi is ilk
    ilk.join(5)


def test_tur_hatasi_eski_goruntuyu_korur():
    y = sunucu.Yenileyici(topla=lambda: dict(GORUNTU))
    y.tur()
    y.topla = lambda: 1 / 0
    y.tur()
    assert y.goruntu['ajanlar'] == GORUNTU['ajanlar'] and y.goruntu['hazir'] is True
    assert y.goruntu['hatalar'] == ['toplayici: ZeroDivisionError']


# ---------------------------------------------------------------- tek ornek

def hic_kurma(port, y):
    raise AssertionError('sunucu kurulmamali')


@pytest.mark.parametrize('argv, acilan', [(['--ac'], ['http://127.0.0.1:8767/']), ([], [])])
def test_calisan_varsa_yalniz_tarayici(argv, acilan):
    acik = []
    kod = sunucu.main(argv, sor=lambda p: p == 8767, sinif=hic_kurma, tarayici=acik.append)
    assert kod == 0 and acik == acilan


def test_port_doluysa_sonraki():
    denenen = []

    def sinif(port, y):
        denenen.append(port)
        if port < 8767:
            raise OSError
        return 'sunucu'

    assert sunucu.kur(sunucu.PORTLAR, None, sor=lambda p: False, sinif=sinif) == ('sunucu', None)
    assert denenen == [8765, 8766, 8767]


def test_ayni_anda_acilan_ikinci_kopya():
    baglandi = []

    def sinif(port, y):
        baglandi.append(port)  # oteki kopya tam bu sirada portu aldi
        raise OSError

    assert sunucu.kur(sunucu.PORTLAR, None, sor=lambda p: bool(baglandi), sinif=sinif) == (None, 8765)
    assert baglandi == [8765]


def test_bos_port_yoksa_hata():
    def sinif(port, y):
        raise OSError

    assert sunucu.main(['--ac'], sor=lambda p: False, sinif=sinif, tarayici=hic_kurma) == 1


def test_pythonw_cikti_yokken_patlamaz(monkeypatch):
    monkeypatch.setattr(sys, 'stdout', None)
    monkeypatch.setattr(sys, 'stderr', None)
    assert sunucu.main([], sor=lambda p: True, sinif=hic_kurma) == 0
    assert sys.stdout is not None and sys.stderr is not None
    sys.stdout.close()
    sys.stderr.close()
