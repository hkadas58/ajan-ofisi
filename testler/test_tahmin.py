"""Sahte log, sahte zaman: medyan secimi, %95 tavani, asim, veri yok."""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tahmin as t  # noqa: E402


def klasor(tmp_path, isler):
    """isler: (ad, tur, kullanilan, brif_karakter, dk)"""
    sinif, maliyet = [], []
    for i, (ad, tur, kul, kar, dk) in enumerate(isler):
        z = f'2026-12-0{1 + i % 8} 10:{i:02d}'
        sinif.append(json.dumps({'zaman': z, 'ad': ad, 'tur': tur, 'kullanilan': kul, 'brif_karakter': kar}))
        maliyet.append(f'2026-12-0{1 + i % 8}T10:{i + 5:02d}:00\t{ad}\t{dk}\t1.0\tx')
    (tmp_path / 'mudur-sinif.log').write_text('\n'.join(sinif), encoding='utf-8')
    (tmp_path / 'maliyet.log').write_text('\n'.join(maliyet), encoding='utf-8')
    return tmp_path


def test_gecmis_birlestirir(tmp_path):
    g = t.gecmis_oku(klasor(tmp_path, [('a', 'kod', 'sonnet', 1500, 10.0)]))
    assert g == [{'ad': 'a', 'tur': 'kod', 'mudur': 'sonnet', 'boyut': 'kucuk', 'dk': 10.0}]


def test_medyan_en_dar_kademe(tmp_path):
    isler = [('a', 'kod', 'sonnet', 1000, d) for d in (10, 20, 30)] + [('b', 'kod', 'opus', 9000, 100)] * 3
    g = t.gecmis_oku(klasor(tmp_path, isler))
    assert t.beklenen_sure(g, 'kod', 'sonnet', 'kucuk', 90) == (20, 'gecmis', 3)
    # boyut kademesinde yetmez (0 ornek) -> tur+mudur medyani
    assert t.beklenen_sure(g, 'kod', 'sonnet', 'buyuk', 90) == (20, 'gecmis', 3)
    # mudur bilinmiyorsa tur medyani (6 ornek: 10,20,30,100,100,100)
    assert t.beklenen_sure(g, 'kod', None, 'orta', 90) == (65, 'gecmis', 6)


def test_veri_yok_ust_sinirin_yarisi(tmp_path):
    assert t.gecmis_oku(tmp_path) == []
    assert t.beklenen_sure([], 'kod', 'sonnet', 'orta', 90) == (45, 'ust-yarisi', 0)
    assert t.beklenen_sure([{'tur': 'kod', 'mudur': 'sonnet', 'boyut': 'orta', 'dk': 5}], 'kod', 'sonnet', 'orta', 60) == (30, 'ust-yarisi', 0)


def test_tavan_95(tmp_path):
    i = t.hesapla(19.9, 20, 90)
    assert i['yuzde'] == 95 and i['asildi'] is False and i['kalan_dk'] == 1 and i['metin'] == '~1 dk kaldı'


def test_yuzde_ve_kalan():
    i = t.hesapla(5, 20, 90)
    assert (i['yuzde'], i['kalan_dk'], i['metin']) == (25, 15, '~15 dk kaldı')


def test_asim():
    i = t.hesapla(30, 20, 90)
    assert i['asildi'] and i['yuzde'] == 95 and i['kalan_dk'] is None and i['metin'] == 'tahmin aşıldı, üst sınır 90 dk'


def test_guven():
    assert t.hesapla(5, 20, 90, 'gecmis', 5, adim=2)['guven'] == 'orta'
    assert t.hesapla(5, 20, 90, 'gecmis', 5, son_etkinlik_sn=500)['guven'] == 'dusuk'
    assert t.hesapla(5, 20, 90, 'ust-yarisi', 0, adim=2)['guven'] == 'dusuk'


def test_sure_ve_baslamasina():
    assert t.sure_ilerleme(12.7) == {'tip': 'sure', 'gecen_dk': 12, 'metin': 'süre: 12 dk'}
    simdi = datetime(2026, 12, 9, 10, 0)
    assert t.baslamasina('2026-12-09T10:07:30', simdi) == 8
    assert t.baslamasina('2026-12-09T09:00:00', simdi) is None
