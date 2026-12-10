import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import takvim  # noqa: E402

ALANLAR = {'id', 'baslik', 'ne', 'kaynak', 'arac', 'hesap', 'model', 'mudur', 'tekrar', 'sonraki', 'son', 'sonuc', 'etkin'}


def an(*a):
    return datetime(*a).astimezone()


SIMDI = an(2026, 12, 8, 22, 0)  # Sali


@pytest.mark.parametrize('ifade, beklenen', [
    ('30 21 * * *', 'her gün 21:30'), ('0 9,21 * * *', 'her gün 09:00, 21:00'),
    ('0 10 * * 1', 'her Pazartesi 10:00'), ('0 9 * * 1-5', 'hafta içi 09:00'),
    ('0 9 * * 6,0', 'hafta sonu 09:00'), ('0 9 * * 7', 'her Pazar 09:00'),
    ('*/15 * * * *', '15 dakikada bir'), ('* * * * *', 'her dakika'), ('0 * * * *', 'her saat başı'),
    ('5 * * * *', 'her saat :05'), ('0 */3 * * *', '3 saatte bir'),
    ('0 9 1 * *', 'her ayın 1. günü 09:00'), ('0 9 5 12 *', 'her yıl 5 Aralık 09:00'),
    ('bozuk', 'cron: bozuk'), ('99 * * * *', 'cron: 99 * * * *'),
])
def test_cron_turkce(ifade, beklenen):
    assert takvim.cron_turkce(ifade) == beklenen


@pytest.mark.parametrize('ifade, beklenen', [
    ('30 21 * * *', an(2026, 12, 9, 21, 30)), ('30 22 * * *', an(2026, 12, 8, 22, 30)),
    ('0 22 * * *', an(2026, 12, 9, 22, 0)), ('0 10 * * 1', an(2026, 12, 14, 10, 0)),
    ('0 9 10 * 1', an(2026, 12, 10, 9, 0)),  # gun VEYA haftagunu
    ('0 0 30 2 *', None), ('x', None),
])
def test_cron_sonraki(ifade, beklenen):
    assert takvim.cron_sonraki(ifade, SIMDI) == beklenen


def skill(ev, ad, aciklama, govde='', klasor='.claude'):
    d = ev / klasor / 'scheduled-tasks' / ad
    d.mkdir(parents=True)
    (d / 'SKILL.md').write_text(f'---\nname: {ad}\ndescription: {aciklama}\n---\n\n{govde}\n', encoding='utf-8')
    return d / 'SKILL.md'


def ms(t):
    return int(t.timestamp() * 1000)


def test_claude_gorevleri(tmp_path):
    ev = tmp_path
    gonder = skill(ev, 'gonder', 'iş yollar token=gizli123456',
                   'py gorev.py --cwd x --tur kod --mudur sonnet --model opus')
    skill(ev, 'artik', 'silinmiş görev')
    skill(ev, 'h2-isi', 'yalnız başlık', klasor='.claude-hesap2')
    (ev / 'disarida' / 'x').mkdir(parents=True)
    (ev / 'disarida' / 'x' / 'SKILL.md').write_text('---\ndescription: OKUNMAMALI\n---\n', encoding='utf-8')
    kayit = ev / 'AppData' / 'Local' / 'Claude-Data' / 'paket' / 'claude-code-sessions' / 'hesapno1234' / 'org'
    kayit.mkdir(parents=True)
    (kayit / 'scheduled-tasks.json').write_text(json.dumps({'scheduledTasks': [
        {'id': 'gonder', 'displayName': 'Gönder', 'cronExpression': '30 21 * * *', 'enabled': True,
         'filePath': str(gonder), 'lastRunAt': '2026-12-08T18:31:00.000Z'},
        {'id': 'tek', 'fireAt': ms(an(2026, 12, 8, 23, 5)), 'enabled': True,
         'filePath': str(ev / 'disarida' / 'x' / 'SKILL.md')},
        {'id': 'bitmis', 'fireAt': ms(an(2026, 12, 8, 8, 0)), 'enabled': False,
         'lastRunAt': ms(an(2026, 12, 8, 8, 1))},
    ]}), encoding='utf-8')
    hatalar = []
    k = {x['id']: x for x in takvim.claude_gorevleri(ev, SIMDI, hatalar)}
    assert not hatalar
    assert set(k) == {'claude:hesapno1:gonder', 'claude:hesapno1:tek', 'claude:hesapno1:bitmis',
                      'claude:hesap2:h2-isi'}
    g = k['claude:hesapno1:gonder']
    assert set(g) == ALANLAR and g['baslik'] == 'Gönder' and 'gizli123456' not in g['ne']
    assert (g['hesap'], g['mudur'], g['model'], g['arac']) == ('hesap2', 'sonnet', 'opus', 'claude')
    assert g['tekrar'] == 'her gün 21:30' and datetime.fromisoformat(g['sonraki']) == an(2026, 12, 9, 21, 30)
    assert datetime.fromisoformat(g['son']).utcoffset() is not None
    t = k['claude:hesapno1:tek']
    assert t['tekrar'] == 'bir kez' and datetime.fromisoformat(t['sonraki']) == an(2026, 12, 8, 23, 5)
    assert 'OKUNMAMALI' not in t['ne'] and t['hesap'] is None
    assert k['claude:hesapno1:bitmis']['sonraki'] is None and k['claude:hesapno1:bitmis']['etkin'] is False
    h = k['claude:hesap2:h2-isi']
    assert (h['tekrar'], h['sonraki'], h['hesap']) == ('saat bilinmiyor', None, 'hesap2')


def gorev(ad, exe='pythonw.exe', arg='', yazar='PC\\ben', **ek):
    return {'ad': ad, 'yazar': yazar, 'durum': 'Ready', 'eylemler': [{'exe': exe, 'arg': arg}], 'tetikler': [], **ek}


def test_windows_gorevleri():
    liste = [
        gorev('KasaYedek', r'C:\Py\pyw.exe', r'"C:\x\yedek.py" --token SUPERSIR --hedef D:\gizli',
              tetikler=[{'tur': 'MSFT_TaskDailyTrigger', 'bas': '2026-11-01T21:30:00+03:00', 'gunAra': 1}],
              son='2026-12-08T21:30:01.1234567+03:00', sonraki='2026-12-09T21:30:00+03:00', kod=0),
        gorev('Hatali', 'powershell', '-Command "& C:\\a\\b.ps1 -Parola abc"', durum='Disabled',
              son='2026-12-01T10:00:00+03:00', sonraki='2026-12-09T10:00:00+03:00', kod=1),
        gorev('HicCalismadi', 'codex.exe', 'exec "gizli istem"', son='1999-11-30T00:00:00', kod=267011),
        gorev('Opera GX scheduled Autoupdate 1', 'opera_autoupdate.exe'),
        gorev('OneDrive Startup Task-S-1', 'OneDriveLauncher.exe', yazar='Microsoft Corporation'),
        gorev('NvDriverUpdateCheckDaily_{X}', 'nvcontainer.exe', yazar='NVIDIA Corporation'),
        gorev('update-S-1-5-21', 'Updater.exe'),
    ]
    k = {x['baslik']: x for x in takvim.windows_gorevleri(liste)}
    assert set(k) == {'KasaYedek', 'Hatali', 'HicCalismadi'}
    a = k['KasaYedek']
    assert set(a) == ALANLAR and a['ne'] == 'yedek.py' and a['arac'] == 'otomasyon'
    assert (a['tekrar'], a['sonuc'], a['etkin']) == ('her gün 21:30', 'başarılı', True)
    b = k['Hatali']
    assert (b['ne'], b['sonuc'], b['etkin'], b['sonraki']) == ('b.ps1', 'hata (kod 1)', False, None)
    c = k['HicCalismadi']
    assert (c['arac'], c['son'], c['sonuc'], c['ne']) == ('codex', None, None, 'codex.exe')
    dokum = json.dumps(k, ensure_ascii=False)
    assert 'SUPERSIR' not in dokum and 'abc' not in dokum and 'gizli' not in dokum


@pytest.mark.parametrize('tetik, beklenen', [
    ({'tur': 'MSFT_TaskWeeklyTrigger', 'bas': '2026-01-01T09:00:00', 'gunler': 2 | 1}, 'her Pazartesi, Pazar 09:00'),
    ({'tur': 'MSFT_TaskTimeTrigger', 'aralik': 'PT15M'}, '15 dakikada bir'),
    ({'tur': 'MSFT_TaskTimeTrigger'}, 'bir kez'), ({'tur': 'MSFT_TaskLogonTrigger'}, 'oturum açılınca'),
])
def test_tetik_turkce(tetik, beklenen):
    assert takvim.tetik_turkce(tetik) == beklenen


@pytest.mark.parametrize('komut', [
    'bash -c "until [ $(date +%H%M) -ge 2320 ]; do sleep 60; done; py gorev.py --mudur sonnet --token SIR1"',
    'bash -c "sleep $(( $(date -d \'23:20\' +%s) - $(date +%s) )); py gorev.py --mudur sonnet"',
    "powershell -Command \"Start-Sleep -Seconds ((Get-Date '23:20') - (Get-Date)).TotalSeconds; py gorev.py --mudur sonnet\"",
])
def test_bekleyen(komut):
    s = {'komut': 'bash -c "source /x/snapshot-bash-1.sh; ' + komut, 'bas': an(2026, 12, 8, 21, 0).isoformat()}
    k, = takvim.bekleyen_isler([s, dict(s)], SIMDI)  # ic ice kabuk tek kayit
    assert set(k) == ALANLAR and k['baslik'] == 'gorev.py' and 'SIR1' not in json.dumps(k)
    assert (k['hesap'], k['mudur'], k['kaynak']) == ('hesap2', 'sonnet', 'bekleyen')
    assert datetime.fromisoformat(k['sonraki']) == an(2026, 12, 8, 23, 20)
    assert takvim.bekleyen_isler([s], an(2026, 12, 8, 23, 30)) == []  # bekleme bitti


def test_bekleyen_uydurmaz():
    for komut in ('sleep 30; py gorev.py', 'until [ -f a.md ]; do sleep 30; done', 'date -d "23:20"; py gorev.py',
                  'until [ $(date +%H%M) -ge 2320 ]; do sleep 5; done'):
        assert takvim.bekleyen_coz(komut, SIMDI, SIMDI) is None
    ertesi = takvim.bekleyen_coz('until [ $(date +%H%M) -ge 0300 ]; do sleep 9; done; ./yolla.sh', SIMDI, SIMDI)
    assert ertesi == ('yolla.sh', an(2026, 12, 9, 3, 0))


def kayit(ad, sonraki=None, son=None, etkin=True):
    iso = lambda s: None if s is None else (SIMDI + timedelta(hours=s)).isoformat()
    return takvim._kayit(ad, ad, '', 'claude', sonraki=iso(sonraki), son=iso(son), etkin=etkin)


def test_yaklasan_ve_siralama():
    liste = [kayit('yok'), kayit('uzak', 25), kayit('yakin', 23), kayit('simdi', 1), kayit('kacan', -2),
             kayit('kapali', 1, etkin=False), kayit('calisti', son=-11, etkin=False), kayit('eski', son=-13)]
    assert [k['id'] for k in takvim.yaklasan(liste, SIMDI)] == ['yakin', 'simdi', 'kacan', 'calisti']
    assert 'uzak' in [k['id'] for k in takvim.yaklasan(liste, SIMDI, saat=48)]
    sirali = [k['id'] for k in takvim.sirala(liste)]
    assert sirali[:5] == ['kacan', 'kapali', 'simdi', 'yakin', 'uzak']


def test_topla_kaynak_hatasi_digerlerini_dusurmez(tmp_path):
    def ps(betik):
        if betik == takvim.PS_GOREVLER:
            raise OSError('C:\\gizli\\yol')
        return []
    skill(tmp_path, 'a', 'b')
    v = takvim.topla(tmp_path, SIMDI, ps)
    assert v['hatalar'] == ['windows: OSError'] and [k['kaynak'] for k in v['kayitlar']] == ['claude']
    assert datetime.fromisoformat(v['zaman']) == SIMDI


def test_onbellek():
    saat, sayac = [100.0], []
    t = takvim.Takvim(uret=lambda: sayac.append(1) or len(sayac), saat=lambda: saat[0])
    assert (t.al(), t.al()) == (1, 1)
    saat[0] += 59
    assert t.al() == 1
    saat[0] += 1
    assert t.al() == 2


def test_ps_kabuksuz_ve_penceresiz(monkeypatch):
    gorulen = {}

    class R:
        returncode, stdout = 0, b'{"ad":"x"}'

    monkeypatch.setattr(takvim.subprocess, 'run', lambda k, **kw: gorulen.update(kw, komut=k) or R())
    assert takvim.ps_calistir('x') == [{'ad': 'x'}]
    assert gorulen['shell'] is False and isinstance(gorulen['komut'], list)
    assert gorulen['creationflags'] == getattr(takvim.subprocess, 'CREATE_NO_WINDOW', 0)
