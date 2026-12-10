"""Dokumden gorev listesi / alt ajan / asama: TodoWrite, TaskCreate+TaskUpdate, artimli okuma."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adim  # noqa: E402


def kayit(ad, kimlik, **girdi):
    return {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': kimlik, 'name': ad, 'input': girdi}]}}


def sonuc(kimlik, metin):
    return {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': kimlik, 'content': metin}]}}


def yaz(yol, kayitlar, ekle=False):
    with open(yol, 'a' if ekle else 'w', encoding='utf-8', newline='') as f:
        f.write(''.join(json.dumps(k) + '\n' for k in kayitlar))
    return yol


def test_todowrite_son_liste_gecerli(tmp_path):
    y = yaz(tmp_path / 'a.jsonl', [
        kayit('TodoWrite', 't1', todos=[{'content': 'plan', 'status': 'in_progress', 'activeForm': 'plan yapiliyor'}]),
        kayit('TodoWrite', 't2', todos=[{'content': 'plan', 'status': 'completed'}, {'content': 'kod', 'status': 'in_progress', 'activeForm': 'kod yaziliyor'},
                                        {'content': 'test', 'status': 'pending'}])])
    o = adim.ozet(adim.oku(y))
    assert (o['biten'], o['toplam'], o['yuzde'], o['su_an']) == (1, 3, 33, 'kod yaziliyor')


def test_tum_adimlar_bitse_de_calisirken_yuzde_95(tmp_path):
    y = yaz(tmp_path / 'b.jsonl', [kayit('TodoWrite', 't', todos=[{'content': 'a', 'status': 'completed'}])])
    o = adim.ozet(adim.oku(y))
    assert (o['biten'], o['toplam'], o['yuzde'], o['su_an']) == (1, 1, 95, None)


def test_task_create_update_ve_silme(tmp_path):
    y = yaz(tmp_path / 'c.jsonl', [
        kayit('TaskCreate', 'c1', subject='ilk', activeForm='ilk yapiliyor'), sonuc('c1', 'Task #1 created'),
        kayit('TaskCreate', 'c2', subject='ikinci'), sonuc('c2', 'Task #2 created'),
        kayit('TaskCreate', 'c3', subject='ucuncu'), sonuc('c3', 'Task #3 created'),
        kayit('TaskUpdate', 'u1', taskId='1', status='completed'),
        kayit('TaskUpdate', 'u2', taskId='2', status='in_progress'),
        kayit('TaskUpdate', 'u3', taskId='3', status='deleted')])
    o = adim.ozet(adim.oku(y))
    assert (o['biten'], o['toplam'], o['su_an']) == (1, 2, 'ikinci')


def test_asama_son_olaya_gore_ve_alt_ajan_sayisi(tmp_path):
    y = yaz(tmp_path / 'd.jsonl', [kayit('Agent', 'a1', subagent_type='kod-iscisi'), kayit('Agent', 'a2', subagent_type='kare-denetci'),
                                    kayit('Bash', 'b1', command='py -3.14 -m pytest -q')])
    st = adim.oku(y)
    assert st.asama == 'test' and st.alt_acilan == 2
    yaz(y, [kayit('Bash', 'b2', command='git commit -m x')], ekle=True)
    assert adim.oku(y).asama == 'commit/canlı'
    o = adim.ozet(adim.oku(y), calisan_alt=1, calisan_adlar=['kare-denetci: x'])
    assert (o['alt_acilan'], o['alt_calisan'], o['alt_biten']) == (2, 1, 1) and 'yuzde' not in o


def test_artimli_okuma_yarim_satir_bekler(tmp_path):
    y = tmp_path / 'e.jsonl'
    tam = json.dumps(kayit('TodoWrite', 't', todos=[{'content': 'a', 'status': 'pending'}])) + '\n'
    y.write_text(tam + tam[:30], encoding='utf-8')
    assert len(adim.oku(y).gorevler) == 1
    y.write_text(tam + json.dumps(kayit('TodoWrite', 't2', todos=[{'content': 'a', 'status': 'completed'}, {'content': 'b', 'status': 'pending'}])) + '\n', encoding='utf-8')
    assert adim.ozet(adim.oku(y))['toplam'] == 2


def test_dosya_yok_bos_durum(tmp_path):
    o = adim.ozet(adim.oku(tmp_path / 'yok.jsonl'))
    assert o['asama'] is None and 'yuzde' not in o and o['alt_acilan'] == 0


def test_update_plan_items_advance_done_start_wrap_up(tmp_path):
    p = 'mcp__ccd_turn__update_plan'
    y = yaz(tmp_path / 'p.jsonl', [
        kayit(p, 'p1', intro='x', items=[{'content': 'bir', 'status': 'in_progress'}, {'content': 'iki', 'status': 'pending'},
                                         {'content': 'uc', 'status': 'pending'}, {'content': 'dort', 'status': 'pending'}])])
    o = adim.ozet(adim.oku(y))
    assert (o['biten'], o['toplam'], o['su_an'], o['adim']) == (0, 4, 'bir', True)
    yaz(y, [kayit(p, 'p2', advance=True)], ekle=True)
    o = adim.ozet(adim.oku(y))
    assert (o['biten'], o['su_an']) == (1, 'iki')
    yaz(y, [kayit(p, 'p3', done=[2], start=4)], ekle=True)
    o = adim.ozet(adim.oku(y))
    assert (o['biten'], o['su_an'], o['yuzde']) == (2, 'dort', 50)
    yaz(y, [kayit('mcp__ccd_turn__wrap_up', 'w0', ask='soru?')], ekle=True)
    assert adim.ozet(adim.oku(y))['biten'] == 2  # soru: bitmedi
    yaz(y, [kayit('mcp__ccd_turn__wrap_up', 'w1', recap='bitti')], ekle=True)
    o = adim.ozet(adim.oku(y))
    assert (o['biten'], o['toplam'], o['yuzde']) == (4, 4, 95)


def test_asama_no(tmp_path):
    y = yaz(tmp_path / 'a.jsonl', [kayit('Bash', 'b1', command='py -3 -m pytest -q')])
    o = adim.ozet(adim.oku(y))
    assert (o['asama'], o['asama_no'], o['asama_toplam']) == ('test', 3, 5)
