"""Dot kaydi: sahte genel durum sqlite'i, sahte surecler, sahte saat."""
import json
import os
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dot_kaynak  # noqa: E402
import toplayici as t  # noqa: E402

SIMDI = 1_800_000_000.0


@pytest.fixture(autouse=True)
def temiz():
    dot_kaynak.sifirla()
    yield
    dot_kaynak.sifirla()


def db(ev, son_once=30, ad='', duraklatildi=False, cikti='rapor.pdf', profil=True):
    f = ev / '.codex/.codex-global-state.sqlite'
    f.parent.mkdir(parents=True, exist_ok=True)
    f.unlink(missing_ok=True)
    c = sqlite3.connect(f)
    c.execute('create table settings(scope text, key text, value text)')
    satirlar = {'aeon-last-activity-v1:oda-1': int((SIMDI - son_once) * 1000),
                'aeon-last-activity-v1:oda-2': int((SIMDI - 9000) * 1000),
                'orbit-outputs-v1': [{'artifact': {'name': 'eski.txt', 'producedAtMs': 1}},
                                     {'artifact': {'name': cikti, 'producedAtMs': 2}}],
                'prompt-history': {'x': ['GIZLI-ISTEM']}}
    if profil:
        satirlar['cloud-aeon-profiles-v1:["h","u"]'] = {'p1': {'status': 'available', 'profile': {
            'display_name': ad, 'is_primary': True, 'is_paused': duraklatildi, 'model_preference': None,
            'messaging_room_preview': 'GIZLI-MESAJ'}}}
    c.executemany('insert into settings values (?,?,?)', [('global', k, json.dumps(v)) for k, v in satirlar.items()])
    c.commit()
    c.close()
    return f


def surecler(cpu_pc=1.0, cpu_komut=1.0, komut_yasi=5000):
    def s(pid, ppid, ad, komut='', yas=5000, cpu=0.0):
        return t.Surec(pid, ppid, ad, komut, SIMDI - yas, cpu)
    return [s(1, 0, 'ChatGPT.exe'),
            s(2, 1, 'codex.exe', 'codex.exe app-server'),
            s(3, 1, 'codex.exe', 'codex.exe -c a=b exec-server'),
            s(4, 1, 'codex-computer-use-swift.exe', cpu=cpu_pc),
            s(5, 3, 'pwsh.exe', yas=komut_yasi, cpu=cpu_komut),
            s(6, 3, 'conhost.exe', yas=1)]


def topla(ev, liste=None, simdi=SIMDI):
    g = t.Toplayici(ev, surecler() if liste is None else liste, simdi, lambda f: False).topla()
    assert g['hatalar'] == []
    return g['ajanlar']


def test_yeni_etkinlik_calisiyor_ve_tek_kayit(tmp_path):
    db(tmp_path)
    (k,) = topla(tmp_path)
    assert (k['ad'], k['arac'], k['alt_tur'], k['durum']) == ('Codex · Dot', 'codex', 'dot', 'calisiyor')
    assert k['su_an'] == 'Dot çalışıyor · son çıktı: rapor.pdf'
    assert k['model'] is None and k['bilgisayar_kullaniyor'] is False and k['sure_dk'] == 0.0
    assert k['son_etkinlik'] == t.iso(SIMDI - 30)
    assert 'GIZLI' not in json.dumps(k)


def test_ad_ve_maske(tmp_path):
    db(tmp_path, ad='Asistan', cikti='token=abc999.txt')
    (k,) = topla(tmp_path)
    assert k['ad'] == 'Dot · Asistan' and 'abc999' not in k['su_an']


def test_bosta_cift_kayit_yok(tmp_path):
    db(tmp_path, son_once=600)
    (k,) = topla(tmp_path)
    assert (k['alt_tur'], k['durum'], k['bosta_dk']) == ('dot', 'bosta', 10.0)


@pytest.mark.parametrize('ek', [{'son_once': 4000}, {'profil': False}])
def test_eski_etkinlik_ya_da_profil_yok_uygulama_kaydi(tmp_path, ek):
    db(tmp_path, **ek)
    (k,) = topla(tmp_path)
    assert k['ad'] == 'Codex uygulaması' and k['durum'] == 'bosta' and 'alt_tur' not in k


def test_uygulama_kapaliysa_kayit_yok(tmp_path):
    db(tmp_path)
    assert topla(tmp_path, []) == []


def test_duraklatilmis(tmp_path):
    db(tmp_path, duraklatildi=True)
    (k,) = topla(tmp_path)
    assert k['durum'] == 'bosta' and k['su_an'].startswith('Dot duraklatıldı')


def test_bilgisayar_kullanimi_cpu_artisiyla(tmp_path):
    db(tmp_path, son_once=900)
    (k,) = topla(tmp_path, surecler(cpu_pc=1.0))
    assert k['bilgisayar_kullaniyor'] is False and k['durum'] == 'bosta'  # surec var olmasi yetmez
    (k,) = topla(tmp_path, surecler(cpu_pc=2.0), SIMDI + 5)
    assert k['bilgisayar_kullaniyor'] is True and k['durum'] == 'calisiyor'
    assert k['su_an'] == 'Dot çalışıyor · bilgisayarı kullanıyor'
    (k,) = topla(tmp_path, surecler(cpu_pc=2.0), SIMDI + 120)  # sinyal soner
    assert k['bilgisayar_kullaniyor'] is False and k['durum'] == 'bosta'


def test_kucuk_cpu_artisi_sayilmaz(tmp_path):
    db(tmp_path, son_once=900)
    topla(tmp_path, surecler(cpu_pc=1.0))
    (k,) = topla(tmp_path, surecler(cpu_pc=1.05), SIMDI + 5)
    assert k['durum'] == 'bosta'


def test_komut_cpu_ve_yeni_komut(tmp_path):
    db(tmp_path, son_once=900)
    topla(tmp_path, surecler(cpu_komut=1.0))
    (k,) = topla(tmp_path, surecler(cpu_komut=3.0), SIMDI + 5)
    assert k['su_an'] == 'Dot çalışıyor · bu bilgisayarda komut yürütüyor' and not k['bilgisayar_kullaniyor']
    dot_kaynak.sifirla()
    (k,) = topla(tmp_path, surecler(komut_yasi=10))
    assert k['durum'] == 'calisiyor'


def test_profil_yokken_yerel_etkinlik(tmp_path):
    (k,) = topla(tmp_path, surecler(komut_yasi=10))
    assert k['ad'] == 'Codex uygulaması' and k['durum'] == 'calisiyor' and 'alt_tur' not in k


def test_degismeyen_db_yeniden_okunmaz(tmp_path, monkeypatch):
    f = db(tmp_path)
    assert dot_kaynak.bilgi_oku(f)['cikti'] == 'rapor.pdf'
    monkeypatch.setattr(dot_kaynak.sqlite3, 'connect', lambda *a, **k: pytest.fail('yeniden okundu'))
    assert dot_kaynak.bilgi_oku(f)['cikti'] == 'rapor.pdf'


def test_bozuk_db_son_basarili_okuma(tmp_path):
    f = db(tmp_path)
    dot_kaynak.bilgi_oku(f)
    f.write_bytes(b'bozuk' * 100)
    os.utime(f, (SIMDI, SIMDI))
    assert dot_kaynak.bilgi_oku(f)['cikti'] == 'rapor.pdf'
