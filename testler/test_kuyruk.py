"""Sahte calistirici, sahte saat, sahte gorevler klasoru. Gercek gorev.py cagrilmaz."""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kuyruk as ku  # noqa: E402
import sunucu  # noqa: E402

SIMDI = 1_900_000_000.0
BOS = {'ajanlar': [], 'hatalar': []}


class Surec:
    kod = None

    def poll(self):
        return self.kod


class Calistirici:
    def __init__(self):
        self.cagri, self.surecler, self.cikti = [], [], ''

    def __call__(self, cwd, ad, mesaj, tur, cikti):
        self.cagri.append((cwd, ad, mesaj, tur))
        Path(cikti).write_text(self.cikti, encoding='utf-8')
        self.surecler.append(Surec())
        return self.surecler[-1]


def dokum(gorevler, cwd, oturum, ad='is-a', saat='100000', hata=False, sira=0):
    gorevler.mkdir(parents=True, exist_ok=True)
    f = gorevler / f'{ad}-20270115-{saat}.log'
    satirlar = [{'type': 'gorev_meta', 'ad': ad, 'cwd': str(cwd), 'mudur': 'yok', 'model': 'sonnet'},
                {'type': 'system', 'subtype': 'init', 'session_id': oturum},
                {'type': 'result', 'is_error': hata, 'session_id': oturum}]
    f.write_text(''.join(json.dumps(s, separators=(',', ':')) + '\n' for s in satirlar), encoding='utf-8')
    os.utime(f, (SIMDI - 100 + sira, SIMDI - 100 + sira))
    return f


def kilit(gorevler, log, bitis=SIMDI + 600):
    f = gorevler / '.calisiyor-hesap2-4242'
    f.write_text(f'{bitis}\n{log}', encoding='utf-8')
    return f


@pytest.fixture
def ortam(tmp_path):
    g, c = tmp_path / 'gorevler', Calistirici()
    dokum(g, tmp_path, 'oturum-1')
    yeni = lambda: ku.Kuyruk(tmp_path / 'kuyruk', g, baslat=c, saat=lambda: SIMDI)
    return yeni(), c, g, tmp_path, yeni


def ekle(q, cwd, mesaj='devam et', oturum='oturum-1'):
    return q.ekle(oturum, mesaj, 'is-a', str(cwd), 'kod')


def durumlar(q):
    return [k['durum'] for k in q.kayitlar]


def test_ekle_iptal(ortam):
    q, c, _, kok, _ = ortam
    k = ekle(q, kok)
    assert k['durum'] == 'bekliyor' and q.iptal(k['id'])['durum'] == 'iptal' and q.iptal('yok') is None
    with pytest.raises(ValueError):
        q.iptal(k['id'])
    q.isle(BOS)
    assert c.cagri == []


def test_calisirken_gonderilmez_bitince_tam_bir_kez(ortam):
    q, c, g, kok, _ = ortam
    log = g / 'is-a-20270115-110000.log'  # suren kosu: dokum henuz yok
    k = kilit(g, log)
    ekle(q, kok)
    q.isle(BOS)
    assert c.cagri == [] and durumlar(q) == ['bekliyor']
    k.unlink()
    for ajan in ({'oturum_id': 'oturum-1', 'durum': 'calisiyor'}, {'oturum_id': 'oturum-1', 'durum': 'bekliyor'},
                 {'oturum_id': 'x', 'durum': 'bosta', '_gorev_ad': 'is-a', '_gorev_cwd': str(kok)}):
        q.isle({'ajanlar': [ajan]})
    q.isle({'ajanlar': [], 'hatalar': ['claude: OSError']})
    assert c.cagri == []
    for _ in range(3):
        q.isle(BOS)
    assert c.cagri == [(str(kok), 'is-a', 'devam et', 'kod')] and durumlar(q) == ['gonderildi']
    c.surecler[0].kod = 0
    q.isle(BOS)
    q.isle(BOS)
    assert len(c.cagri) == 1 and q.kayitlar[0]['sonuc'].startswith('tamamlandı')


def test_ayni_ise_sirayla_ve_oturum_tasinir(ortam):
    q, c, g, kok, _ = ortam
    ekle(q, kok, 'bir')
    ekle(q, kok, 'iki')
    yeni_log = g / 'is-a-20270115-120000.log'
    c.cikti = f'DEVAM: oturum-1 (is-a, 1 dk once)\ndokum: {yeni_log}\nbitti: 1 dk\n'
    q.isle(BOS)
    q.isle(BOS)
    assert [x[2] for x in c.cagri] == ['bir']
    dokum(g, kok, 'oturum-2', saat='120000', sira=10)  # --resume yeni kimlik verdi
    c.surecler[0].kod, c.cikti = 0, ''
    q.isle(BOS)
    assert [x[2] for x in c.cagri] == ['bir', 'iki'] and q.kayitlar[1]['oturum_id'] == 'oturum-2'


@pytest.mark.parametrize('kod, cikti, parca', [
    (2, 'DEVAM YOK: is-a adli oturum bulunamadi.\n', 'DEVAM YOK: is-a'),
    (5, 'KAPI: limit dolu\n', 'KAPI: limit dolu'),
    (0, 'DEVAM BASARISIZ, yeni oturum\nbitti\n', 'yeni oturum'),
    (0, 'DEVAM: ffffffff (is-a)\nbitti\n', 'başka oturuma'),
])
def test_basarisiz_gonderim_hata(ortam, kod, cikti, parca):
    q, c, _, kok, _ = ortam
    c.cikti = cikti
    ekle(q, kok)
    q.isle(BOS)
    c.surecler[0].kod = kod
    q.isle(BOS)
    assert durumlar(q) == ['hata'] and parca in q.kayitlar[0]['sonuc']


@pytest.mark.parametrize('hazirla, parca', [
    (lambda g, kok: dokum(g, kok, 'baska', ad='is-a-2', saat='130000', sira=5), 'başka oturumu'),
    (lambda g, kok: dokum(g, kok, 'oturum-1', hata=True), 'bitmiş oturum yok'),
])
def test_devam_yanlis_oturum_secerse_gonderilmez(ortam, hazirla, parca):
    q, c, g, kok, _ = ortam
    ekle(q, kok)
    hazirla(g, kok)
    q.isle(BOS)
    assert c.cagri == [] and durumlar(q) == ['hata'] and parca in q.kayitlar[0]['sonuc']


def test_yeniden_baslatmada_korunur(ortam):
    q, c, _, kok, yeni = ortam
    ekle(q, kok, 'bir')
    ekle(q, kok, 'iki')
    q.isle(BOS)
    q2 = yeni()
    assert durumlar(q2) == ['gonderildi', 'bekliyor'] and 'izlenemedi' in q2.kayitlar[0]['sonuc']
    assert q2.kayitlar[1]['mesaj'] == 'iki' and not list((kok / 'kuyruk').glob('*.tmp'))
    q2.isle(BOS)
    assert [x[2] for x in c.cagri] == ['bir', 'iki']  # 'bir' ikinci kez gitmez


@pytest.mark.parametrize('ad, cwd, tur', [('', 'kok', 'kod'), ('-x', 'kok', 'kod'), ('a', '', 'kod'), ('a', 'kok', None)])
def test_tur_ya_da_cwd_yoksa_hata(ortam, ad, cwd, tur):
    q, c, _, kok, _ = ortam
    assert q.ekle('oturum-1', 'm', ad, str(kok) if cwd else '', tur)['durum'] == 'hata'
    q.isle(BOS)
    assert c.cagri == []


def test_bitmis_is_dokumden_bulunur(ortam):
    _, _, g, kok, _ = ortam
    assert ku.is_bul(g, 'oturum-1') == ('is-a', str(kok), None)
    (g / 'mudur-sinif.log').write_text(
        json.dumps({'zaman': '2027-01-15 09:59', 'ad': 'is-a', 'tur': 'uretim'}) + '\n', encoding='utf-8')
    assert sunucu.hedef_bul(BOS, 'oturum-1', g) == ('is-a', str(kok), 'uretim')
    with pytest.raises(sunucu.KomutHatasi):
        sunucu.hedef_bul(BOS, 'yok', g)


def test_yenileyici_turunda_gonderici_cagrilir():
    gelen = []
    y = sunucu.Yenileyici(topla=lambda: {'ajanlar': [], 'hatalar': []})
    y.sonra = gelen.append
    y.tur()
    y.topla = lambda: 1 / 0
    y.tur()  # basarisiz turda bayat goruntuyle gonderilmez
    assert len(gelen) == 1


def test_gorev_baslat_arguman_listesi(tmp_path, monkeypatch):
    betik = tmp_path / 'sahte_gorev.py'
    monkeypatch.setenv('AJAN_OFISI_GOREV_PY', str(betik))
    cagri = []
    sahte = lambda komut, **kw: cagri.append((komut, kw))
    with pytest.raises(FileNotFoundError):
        ku.gorev_baslat(str(tmp_path), 'is-a', 'm', 'kod', tmp_path / 'c.log', popen=sahte)
    betik.write_text('', encoding='utf-8')
    ku.gorev_baslat(str(tmp_path), 'is-a', '--yeni & del x', 'okuma', tmp_path / 'c.log', popen=sahte)
    (komut, kw), = cagri
    assert komut == ['py', '-3', str(betik), '--cwd', str(tmp_path), '--devam', 'is-a',
                     '--metin=--yeni & del x', '--tur', 'okuma']
    assert kw['shell'] is False and kw['stdout'].name == str(tmp_path / 'c.log')
