"""Sahte ev klasoru, sahte surec listesi, sahte saat. Gercek bekleme ve gercek surec yok."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toplayici as t  # noqa: E402

SIMDI = 1_800_000_000.0
CLAUDE_EXE = r'C:\x\claude-code\2\claude.exe --output-format stream-json'


def zaman(once_sn):
    return datetime.fromtimestamp(SIMDI - once_sn, timezone.utc).isoformat().replace('+00:00', 'Z')


def jsonl(yol, kayitlar, once_sn=0):
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(''.join(json.dumps(k, separators=(',', ':')) + '\n' for k in kayitlar), encoding='utf-8')
    os.utime(yol, (SIMDI - once_sn, SIMDI - once_sn))
    return yol


def arac(once, ad='Bash', kimlik='t1', **girdi):
    return {'type': 'assistant', 'timestamp': zaman(once), 'cwd': r'C:\proje',
            'message': {'stop_reason': 'tool_use', 'content': [
                {'type': 'tool_use', 'id': kimlik, 'name': ad, 'input': girdi or {'description': 'Testleri koş'}}]}}


def sonuc(once, kimlik='t1'):
    return {'type': 'user', 'timestamp': zaman(once),
            'message': {'content': [{'type': 'tool_result', 'tool_use_id': kimlik, 'content': 'GIZLI-CIKTI'}]}}


def metin(once, yazi='Bitti.', stop='end_turn'):
    return {'type': 'assistant', 'timestamp': zaman(once),
            'message': {'stop_reason': stop, 'content': [{'type': 'text', 'text': yazi}]}}


def kayit(ev, klasor, pid, sid, status, **ek):
    f = ev / klasor / 'sessions' / f'{pid}.json'
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({'pid': pid, 'sessionId': sid, 'status': status, 'cwd': r'C:\proje', 'name': f'ad-{sid}',
                             'startedAt': (SIMDI - 600) * 1000, **ek}), encoding='utf-8')


def surec(pid, ad='claude.exe', komut=CLAUDE_EXE, ppid=1, once=600):
    return t.Surec(pid, ppid, ad, komut, SIMDI - once)


def topla(ev, surecler, kilitli=lambda f: False):
    g = t.Toplayici(ev, surecler, SIMDI, kilitli).topla()
    assert g['hatalar'] == []
    return g['ajanlar']


# ---- maskeleme

@pytest.mark.parametrize('ham, sir', [
    ('curl -H "Authorization: Bearer abc123def456ghi"', 'abc123def456ghi'),
    ('anahtar sk-ant-api03-AbCdEf123456', 'AbCdEf123456'),
    ('AIzaSyA1234567890abcdefghijk', 'SyA1234567890'),
    ('git ghp_abcdefghij0123456789', 'abcdefghij0123456789'),
    ('OPENAI_API_KEY=cok-gizli-deger', 'cok-gizli-deger'),
    ('x?token=zzz999&a=1', 'zzz999'),
    ('{"password": "hunter two"}', 'hunter two'),
    ('mysql --password gizli123', 'gizli123'),
    ('git clone https://kul:parolam@host/r', 'parolam'),
    ('hash 0123456789abcdef0123456789abcdef', '0123456789abcdef'),
    ('veri QWxhZGRpbjpvcGVuIHNlc2FtZTEyMzQ1Njc4OTBBQkNE', 'QWxhZGRpbjpvcGVu'),
])
def test_maskele(ham, sir):
    assert sir not in t.maskele(ham)
    assert '***' in t.maskele(ham)


@pytest.mark.parametrize('temiz', [
    r'C:\Users\kullanici\Notlar\gorevler\ajan-ofisi-pilot-20261208.md',
    'C:/Users/kullanici/.claude/skills/agent-orkestrasyon/gorev.py',
    'Testleri koş ve raporu yaz',
])
def test_maskele_duz_metne_dokunmaz(temiz):
    assert t.maskele(temiz) == temiz


def test_kesmeden_once_maskele():
    s = t.kisalt('a ' * 34 + 'sk-ABCDEFGHIJKLMNOP123456')  # anahtar 80 sinirina denk gelir
    assert len(s) <= 80 and 'ABCD' not in s and 'sk-' not in s


def test_arac_ozeti_icerik_almaz():
    assert t.arac_ozeti('Write', {'file_path': r'C:\a\b.py', 'content': 'GIZLI'}) == 'Write: b.py'
    assert t.arac_ozeti('SubagentHandback', {'message': 'uzun rapor'}) == 'SubagentHandback'


# ---- tail

def test_son_satirlar_yalniz_son_kismi_okur(tmp_path):
    f = tmp_path / 'b.jsonl'
    f.write_bytes(b''.join(b'{"n":%d}\n' % i for i in range(10000)))
    s = t.son_satirlar(f, 100)
    assert s[-1] == '{"n":9999}' and len(s) < 12
    assert all(json.loads(x) for x in s)  # yarim satir yok


def test_son_satirlar_sinir_satir_basinda(tmp_path):
    f = tmp_path / 'b'
    f.write_bytes(b'aaaa\nbbbb\ncccc\n')
    assert t.son_satirlar(f, 10) == ['bbbb', 'cccc']
    assert t.son_satirlar(f, 1000) == ['aaaa', 'bbbb', 'cccc']


def test_son_kayitlar_pencereyi_buyutur(tmp_path):
    f = jsonl(tmp_path / 'c.jsonl', [arac(5), {'type': 'dolgu', 'x': 'y' * 200_000}])
    o = t.claude_ozet(f)
    assert o.su_an == 'Bash: Testleri koş' and o.arac_bekliyor


# ---- durum kurallari

@pytest.mark.parametrize('args, beklenen', [
    ((False, 1), 'kapali'),
    ((True, 10), 'calisiyor'),
    ((True, 10, True), 'calisiyor'),
    ((True, 90, True), 'bekliyor'),
    ((True, 3000, True), 'bekliyor'),
    ((True, 300, False, False), 'calisiyor'),
    ((True, 300, False, True), 'bosta'),
    ((True, 601), 'bosta'),
    ((True, 5, False, True, 'idle'), 'bosta'),
    ((True, 5, False, False, 'waiting'), 'bekliyor'),
    ((True, 300, False, True, 'busy'), 'calisiyor'),
])
def test_durum(args, beklenen):
    assert t.durum_belirle(*args) == beklenen


def test_ozet_sonuc_gelince_bekleme_biter(tmp_path):
    o = t.claude_ozet(jsonl(tmp_path / 'c.jsonl', [arac(100), sonuc(90)]))
    assert not o.arac_bekliyor and not o.tur_bitti and 'GIZLI' not in o.su_an
    o = t.claude_ozet(jsonl(tmp_path / 'd.jsonl', [arac(100), sonuc(90), metin(80)]))
    assert o.tur_bitti and o.su_an == 'Bitti.'


def test_codex_ozet(tmp_path):
    def p(tip, **ek):
        return {'type': 'response_item', 'timestamp': zaman(5), 'payload': {'type': tip, **ek}}
    f = jsonl(tmp_path / 'r.jsonl', [p('function_call', name='shell', call_id='1',
                                       arguments='{"command":["rg","token=abc999"]}')])
    o = t.codex_ozet(f)
    assert o.arac_bekliyor and o.su_an == 'shell: rg token=***'


def test_js_komutu():
    kod = '// @exec: {"max_output_tokens": 5}\nconst r = await tools.exec_command({cmd: "git status", w: 1});'
    assert t.js_komutu(kod) == 'git status'
    assert t.js_komutu('text("a")') == 'text("a")'


# ---- hesap ayrimi ve uctan uca

def test_hesap_ayrimi(tmp_path):
    kayit(tmp_path, '.claude', 10, 'aaa', 'idle')
    kayit(tmp_path, '.claude-hesap2', 11, 'bbb', 'busy')
    jsonl(tmp_path / '.claude/projects/p/aaa.jsonl', [metin(900)])
    jsonl(tmp_path / '.claude-hesap2/projects/p/bbb.jsonl', [arac(5)])
    a = {k['oturum_id']: k for k in topla(tmp_path, [surec(10), surec(11)])}
    assert (a['aaa']['hesap'], a['aaa']['durum'], a['aaa']['bosta_dk']) == ('ana', 'bosta', 15.0)
    assert (a['bbb']['hesap'], a['bbb']['durum'], a['bbb']['sure_dk']) == ('hesap2', 'calisiyor', 10.0)


def test_izin_bekleyen(tmp_path):
    kayit(tmp_path, '.claude', 10, 'aaa', 'waiting', waitingFor='permission prompt')
    jsonl(tmp_path / '.claude/projects/p/aaa.jsonl', [arac(200)])
    k = topla(tmp_path, [surec(10)])[0]
    assert k['durum'] == 'bekliyor' and k['su_an'].startswith('permission prompt bekliyor')


def test_eski_kayit_pid_yeniden_kullanilmis(tmp_path):
    kayit(tmp_path, '.claude', 10, 'aaa', 'busy', procStart=str(t.FILETIME_EPOCH))
    assert [k['oturum_id'] for k in topla(tmp_path, [surec(10)])] == [None]


def test_kapali_pencere_ve_hesaplar_arasi_kopya(tmp_path):
    jsonl(tmp_path / '.claude/projects/p/yeni.jsonl', [metin(120)], 120)
    jsonl(tmp_path / '.claude-hesap2/projects/p/yeni.jsonl', [metin(120)], 120)
    jsonl(tmp_path / '.claude/projects/p/eski.jsonl', [metin(4000)], 4000)
    kayit(tmp_path, '.claude', 10, 'canli', 'idle')
    jsonl(tmp_path / '.claude/projects/p/canli.jsonl', [metin(30)], 30)
    jsonl(tmp_path / '.claude-hesap2/projects/p/canli.jsonl', [metin(30)], 30)  # kopya kapali sayilmaz
    a = topla(tmp_path, [surec(10)])
    assert sorted((k['oturum_id'], k['durum'], k['hesap']) for k in a) == [
        ('canli', 'bosta', 'ana'), ('yeni', 'kapali', '-')]


def test_alt_ajanlar(tmp_path):
    kayit(tmp_path, '.claude-hesap2', 11, 'ust', 'busy')
    p = tmp_path / '.claude-hesap2/projects/p'
    jsonl(p / 'ust.jsonl', [arac(300, 'Agent')])
    jsonl(p / 'ust/subagents/agent-calisan.jsonl', [arac(5)])
    jsonl(p / 'ust/subagents/agent-biten.jsonl',
          [arac(130, 'SubagentHandback', message='rapor'), sonuc(120)])
    (p / 'ust/subagents/agent-calisan.meta.json').write_text(
        '{"agentType":"kod-iscisi","description":"Test yaz"}', encoding='utf-8')
    a = {k['oturum_id']: k for k in topla(tmp_path, [surec(11)])}
    assert a['calisan']['ad'] == 'kod-iscisi: Test yaz'
    assert (a['calisan']['durum'], a['calisan']['ust_oturum'], a['calisan']['hesap']) == ('calisiyor', 'ust', 'hesap2')
    assert a['biten']['durum'] == 'kapali'
    assert a['ust']['durum'] == 'calisiyor'  # alt ajan yazdikca ust de calisiyor


def gorev(ev, isci, pid, ad, ilk_satirlar):
    k = ev / '.claude/gorevler'
    log = jsonl(k / f'{ad}-20270115-100000.log', ilk_satirlar)
    f = k / f'.calisiyor-{isci}-{pid}'
    f.write_text(f'{SIMDI + 100}\n{log}', encoding='utf-8')
    os.utime(f, (SIMDI - 500, SIMDI - 500))


def test_gorev_isleri(tmp_path):
    kayit(tmp_path, '.claude-hesap2', 11, 'bbb', 'busy')
    jsonl(tmp_path / '.claude-hesap2/projects/p/bbb.jsonl', [arac(5)])
    gorev(tmp_path, 'hesap2', 20, 'isim-a',
          [{'type': 'gorev_meta', 'ad': 'isim-a', 'cwd': r'C:\proje'}, {'type': 'system', 'session_id': 'bbb'}])
    gorev(tmp_path, 'deepseek', 21, 'taslak-b', [])
    gorev(tmp_path, 'gemini', 99, 'olu-is', [])  # sureci yok
    surecler = [surec(11),
                surec(20, 'python.exe', 'python gorev.py --tasiyici-spec x'),
                surec(21, 'python.exe', r'python gorev.py --tasiyici-spec "C:\g\.tasiyici-22-1.json"'),
                surec(22, 'python.exe', r'python gorev.py --cwd C:\diger --brif b.md')]
    a = {k['ad']: k for k in topla(tmp_path, surecler)}
    assert set(a) == {'isim-a', 'taslak-b'}
    assert a['isim-a']['oturum_id'] == 'bbb' and a['isim-a']['hesap'] == 'hesap2'
    assert (a['taslak-b']['arac'], a['taslak-b']['proje'], a['taslak-b']['durum']) == ('deepseek', r'C:\diger', 'calisiyor')


@pytest.mark.parametrize('komut, d, beklenen', [
    (CLAUDE_EXE, {'entrypoint': 'claude-desktop', 'kind': 'interactive'}, True),
    ('claude.exe', {'entrypoint': 'cli', 'kind': 'interactive'}, True),
    # masaustunden baslatilan gorev.py isi: kayit etkilesimli der, komut satiri -p
    ('claude.exe -p --model opus', {'entrypoint': 'claude-desktop', 'kind': 'interactive'}, False),
    ('claude.exe --print', None, False),
    (CLAUDE_EXE, {'entrypoint': 'sdk-cli', 'kind': 'interactive'}, False),
    (r'claude.exe --append-system-prompt "ornek \"x\" -p kullan"', {'entrypoint': 'cli', 'kind': 'interactive'}, True),
    (CLAUDE_EXE, {'entrypoint': 'baska', 'kind': 'interactive'}, None),
    (CLAUDE_EXE, {'entrypoint': 'cli'}, None),
    ('', {'entrypoint': 'cli', 'kind': 'interactive'}, None),
    (CLAUDE_EXE, None, None),
])
def test_etkilesimli(komut, d, beklenen):
    assert t.etkilesimli_mi(komut, d) is beklenen


def test_etkilesimli_kayitlarda(tmp_path):
    kayit(tmp_path, '.claude', 10, 'aaa', 'busy', entrypoint='claude-desktop', kind='interactive')
    kayit(tmp_path, '.claude-hesap2', 11, 'bbb', 'busy', entrypoint='claude-desktop', kind='interactive')
    jsonl(tmp_path / '.claude/projects/p/aaa.jsonl', [arac(5)])
    jsonl(tmp_path / '.claude/projects/p/aaa/subagents/agent-alt.jsonl', [arac(5)])
    jsonl(tmp_path / '.claude/projects/p/kapali.jsonl', [metin(120)], 120)
    a = {k['oturum_id']: k['etkilesimli']
         for k in topla(tmp_path, [surec(10), surec(11, komut=CLAUDE_EXE + ' -p'), surec(12)])}
    assert a == {'aaa': True, 'bbb': False, 'alt': False, 'kapali': None, None: None}


def test_gorev_ic_alanlari(tmp_path):
    ad = 'uzun-' + 'is-' * 40
    kayit(tmp_path, '.claude-hesap2', 11, 'bbb', 'busy')
    gorev(tmp_path, 'hesap2', 20, ad,
          [{'type': 'gorev_meta', 'ad': ad, 'cwd': r'C:\proje'}, {'type': 'system', 'session_id': 'bbb'}])
    surecler = [surec(11), surec(20, 'python.exe', 'python gorev.py --tasiyici-spec x')]
    ic = t.Toplayici(tmp_path, surecler, SIMDI, lambda f: False).topla(ic=True)['ajanlar'][0]
    assert (ic['_gorev_ad'], ic['_gorev_cwd']) == (ad, r'C:\proje') and ic['gorev'] != ad
    assert not any(a.startswith('_') for a in topla(tmp_path, surecler)[0])


def test_codex_kilit_ve_surec(tmp_path):
    oid = '01a2563f-51ef-7381-bdd7-355e6704a2fc'
    jsonl(tmp_path / f'.codex/sessions/2027/01/15/rollout-x-{oid}.jsonl', [
        {'timestamp': zaman(100), 'type': 'session_meta', 'payload': {'cwd': r'C:\k', 'source': 'exec'}},
        {'timestamp': zaman(5), 'type': 'event_msg', 'payload': {'type': 'task_started'}}])
    (tmp_path / '.codex/thread-writer-locks').mkdir(parents=True)
    (tmp_path / f'.codex/thread-writer-locks/{oid}.lock').touch()
    s = [surec(30, 'codex.exe', 'codex.exe exec -C .', once=105)]
    a = topla(tmp_path, s, lambda f: True)
    assert len(a) == 1 and (a[0]['durum'], a[0]['proje']) == ('calisiyor', r'C:\k')
    assert [k['durum'] for k in topla(tmp_path, [], lambda f: False)] == ['kapali']


def test_agy_ve_surec_turleri(tmp_path):
    jsonl(tmp_path / '.gemini/antigravity/brain/k1/.system_generated/logs/transcript.jsonl', [
        {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': zaman(5),
         'tool_calls': [{'name': 'read_file', 'args': {'Path': r'C:\a\not.md'}}]}])
    (tmp_path / '.gemini/antigravity/presence').mkdir(parents=True)
    (tmp_path / '.gemini/antigravity/presence/k1.lock').touch()
    uyg = surec(40, 'Antigravity.exe', 'Antigravity.exe')
    k = topla(tmp_path, [uyg], lambda f: True)[0]
    assert (k['arac'], k['su_an'], k['durum']) == ('agy', 'read_file: not.md', 'calisiyor')
    assert t.arac_turu(surec(1, komut=r'"C:\Program Files\WindowsApps\Claude\app\Claude.exe"')) == 'claude-uygulama'
    assert t.arac_turu(surec(1, komut='claude.exe --type=renderer')) is None
    assert t.arac_turu(surec(1, 'node.exe', r'node C:\n\@anthropic-ai\claude-code\cli.js')) == 'claude'
    assert t.arac_turu(surec(1, 'node.exe', 'node server.js')) is None


def test_ham_komut_satiri_ciktida_yok(tmp_path):
    a = topla(tmp_path, [surec(10, komut=CLAUDE_EXE + ' --append-system-prompt GIZLIMETIN')])
    assert 'GIZLIMETIN' not in json.dumps(a)


def test_izle_sahte_uyku(tmp_path):
    cagri = []

    def uyu(sn):
        cagri.append(sn)
        if len(cagri) == 2:
            raise KeyboardInterrupt

    hedef = tmp_path / 'c.json'
    assert t.main(['--izle', '--cikti', str(hedef)], topla=lambda: {'n': len(cagri)}, uyu=uyu) == 0
    assert cagri == [3, 3] and json.loads(hedef.read_text(encoding='utf-8')) == {'n': 1}


# ---- model

@pytest.mark.parametrize('ham, kisa', [
    ('claude-opus-5-5', 'Opus 5.5'), ('claude-sonnet-5-5-20270101', 'Sonnet 5.5'), ('claude-haiku-5-5', 'Haiku 5.5'),
    ('claude-fable-5-2[1m]', 'Fable 5.2'), ('gpt-6.1-sol', 'gpt-6.1-sol'), ('sonnet', 'sonnet'),
    ('deepseek-ai/deepseek-v4.1-flash-1017', 'deepseek-v4.1-fla…'), (None, None),
])
def test_model_kisa_ad(ham, kisa):
    assert t.model_kisa_ad(ham) == kisa


def modelli(once, model):
    k = metin(once)
    k['message']['model'] = model
    return k


def test_claude_modeli(tmp_path):
    kayit(tmp_path, '.claude', 10, 'aaa', 'busy')
    p = tmp_path / '.claude/projects/p'
    jsonl(p / 'aaa.jsonl', [modelli(9, 'claude-opus-5-5'), modelli(5, '<synthetic>')])
    jsonl(p / 'aaa/subagents/agent-alt.jsonl', [modelli(5, 'claude-haiku-5-5')])
    jsonl(p / 'aaa/subagents/agent-yok.jsonl', [arac(5)])
    a = {k['oturum_id']: (k['model'], k['model_ad']) for k in topla(tmp_path, [surec(10)])}
    assert a == {'aaa': ('claude-opus-5-5', 'Opus 5.5'), 'alt': ('claude-haiku-5-5', 'Haiku 5.5'), 'yok': (None, None)}


def test_codex_ve_agy_modeli(tmp_path):
    oid = '01a2563f-51ef-7381-bdd7-355e6704a2fc'
    jsonl(tmp_path / f'.codex/sessions/2027/01/15/rollout-x-{oid}.jsonl', [
        {'timestamp': zaman(100), 'type': 'session_meta', 'payload': {'cwd': r'C:\k', 'source': 'exec'}},
        {'timestamp': zaman(90), 'type': 'turn_context', 'payload': {'model': 'gpt-6.1-sol'}},
        {'timestamp': zaman(5), 'type': 'event_msg', 'payload': {'type': 'task_started', 'dolgu': 'x' * 70000}}])
    jsonl(tmp_path / '.gemini/antigravity/brain/k1/.system_generated/logs/transcript.jsonl', [
        {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': zaman(5), 'content': 'a',
         'model': 'gemini-4-neon-high'}])
    a = {k['arac']: k['model'] for k in topla(tmp_path, [])}
    assert a == {'codex': 'gpt-6.1-sol', 'agy': 'gemini-4-neon-high'}


def test_gorev_modeli_ve_turu(tmp_path):
    gorev(tmp_path, 'hesap2', 20, 'is-a',
          [{'type': 'gorev_meta', 'ad': 'is-a', 'cwd': r'C:\proje', 'model': 'claude-opus-5-5'}])
    gorev(tmp_path, 'gemini', 21, 'oku-b', [])
    gorev(tmp_path, 'deepseek', 23, 'taslak-c', [])
    (tmp_path / '.claude/gorevler/.tasiyici-22-1.out').write_text(
        'secim: gemini (x)\ngemini / gemini-4-hydrogen-high basladi (salt okur): d\n', encoding='utf-8')
    surecler = [surec(20, 'python.exe', r'python gorev.py --cwd C:\proje --metin="bak --tur okuma" --tur kod'),
                surec(21, 'python.exe', r'python gorev.py --tasiyici-spec "C:\g\.tasiyici-22-1.json"'),
                surec(23, 'python.exe', r'python gorev.py --cwd C:\proje --isci deepseek')]
    a = {k['ad']: k for k in t.Toplayici(tmp_path, surecler, SIMDI, lambda f: False).topla(ic=True)['ajanlar']}
    assert {ad: k['model'] for ad, k in a.items()} == {
        'is-a': 'claude-opus-5-5', 'oku-b': 'gemini-4-hydrogen-high', 'taslak-c': None}
    assert (a['is-a']['_gorev_tur'], a['taslak-c']['_gorev_tur']) == ('kod', None)


# ---- Fable danismani

def alt(p, sid, ad, once, model=None, bitti=True, istem='Mimari A mi B mi?', takma=None, **meta):
    d = p / sid / 'subagents'
    if takma:
        meta['model'] = takma
    ilk = {'type': 'user', 'timestamp': zaman(once + 60), 'cwd': r'C:\proje', 'message': {'content': istem}}
    son = metin(once, 'Yanit: B', 'end_turn') if bitti else arac(once)
    if model:
        son['message']['model'] = model
    jsonl(d / f'agent-{ad}.jsonl', [ilk, son], once)
    (d / f'agent-{ad}.meta.json').write_text(json.dumps({'agentType': 'danisman', **meta}), encoding='utf-8')


def test_fable_alt_ajan_alanlari(tmp_path):
    kayit(tmp_path, '.claude-hesap2', 11, 'ust', 'busy')
    p = tmp_path / '.claude-hesap2/projects/p'
    jsonl(p / 'ust.jsonl', [arac(5)])
    alt(p, 'ust', 'soran', 300, 'claude-fable-5-2', description='Plan sorusu token=abc999')
    alt(p, 'ust', 'istemli', 300, 'claude-fable-5-2')
    alt(p, 'ust', 'yeni', 5, bitti=False, takma='fable')
    alt(p, 'ust', 'eski', 1000, 'claude-fable-5-2')
    a = {k['oturum_id']: k for k in topla(tmp_path, [surec(11)])}
    assert 'eski' not in a
    assert (a['soran']['durum'], a['soran']['model'], a['soran']['ust_ad']) == ('kapali', 'claude-fable-5-2', 'ad-ust')
    assert a['soran']['su_an'] == 'Plan sorusu token=***'
    assert a['istemli']['su_an'] == 'Mimari A mi B mi?'
    assert (a['yeni']['model'], a['yeni']['model_ad']) == ('claude-fable-latest', 'Fable')


def test_biten_danismalar_sayi_sinirina_takilmaz_ve_gorev_adi(tmp_path):
    kayit(tmp_path, '.claude-hesap2', 11, 'bbb', 'busy')
    p = tmp_path / '.claude-hesap2/projects/p'
    jsonl(p / 'bbb.jsonl', [arac(5)])
    for i in range(t.KAPALI_TAVAN + 3):
        alt(p, 'bbb', f'f{i}', 100 + i, 'claude-fable-5-2')
    gorev(tmp_path, 'hesap2', 20, 'is-adi',
          [{'type': 'gorev_meta', 'ad': 'is-adi', 'cwd': r'C:\proje'}, {'type': 'system', 'session_id': 'bbb'}])
    a = topla(tmp_path, [surec(11), surec(20, 'python.exe', 'python gorev.py --tasiyici-spec x')])
    altlar = [k for k in a if k.get('ust_oturum')]
    assert len(altlar) == t.KAPALI_TAVAN + 3 and {k['ust_ad'] for k in altlar} == {'is-adi'}


def test_ust_oturum_kapansa_da_danisma_gorunur(tmp_path):
    p = tmp_path / '.claude/projects/p'
    jsonl(p / 'kapanan.jsonl', [{**metin(60), 'cwd': r'C:\proje'}], 60)
    alt(p, 'kapanan', 'fable', 120, 'claude-fable-5-2')
    alt(p, 'kapanan', 'baska', 120, 'claude-sonnet-5-5')
    alt(p, 'kapanan', 'eski', 1000, 'claude-fable-5-2')
    a = {k['oturum_id']: k for k in topla(tmp_path, [])}
    assert set(a) == {'kapanan', 'fable'}
    assert (a['fable']['durum'], a['fable']['ust_oturum'], a['fable']['ust_ad']) == ('kapali', 'kapanan', 'proje')


def test_ilerleme_gorev_listesiz_cubuk_yok_tahmin_ikincil(tmp_path):
    k = tmp_path / '.claude/gorevler'
    k.mkdir(parents=True)
    (k / 'mudur-sinif.log').write_text(''.join(
        json.dumps({'zaman': f'2027-01-0{i} 10:00', 'ad': 'is-x', 'tur': 'kod', 'kullanilan': 'sonnet', 'brif_karakter': 1000}) + '\n'
        for i in (1, 2, 3)), encoding='utf-8')
    (k / 'maliyet.log').write_text(''.join(f'2027-01-0{i}T10:20:00\tis-x\t{d}\t1.0\tx\n' for i, d in ((1, 10), (2, 20), (3, 30))), encoding='utf-8')
    kayit(tmp_path, '.claude', 10, 'aaa', 'busy', entrypoint='claude-desktop', kind='interactive')
    jsonl(tmp_path / '.claude/projects/p/aaa.jsonl', [arac(5)])
    gorev(tmp_path, 'deepseek', 21, 'is-x', [])
    surecler = [surec(10), surec(21, 'python.exe', r'python gorev.py --cwd C:\p --tur kod --dakika 60 --brif b.md')]
    a = {x['ad']: x for x in topla(tmp_path, surecler)}
    i = a['is-x']['ilerleme']
    assert i['tip'] == 'sure' and 'yuzde' not in i           # gorev listesi yok: cubuk yok
    assert i['ust_dk'] == 60 and 'bitis_ust' in i             # sert ust sinir gercek veri
    assert i['sure_metin'].startswith(('~', 'tahmin')) and 'bitis_beklenen' in i  # gecmis medyani var: ikincil
    sure = [x['ilerleme'] for x in a.values() if x.get('arac') == 'claude' and x is not a['is-x']]
    assert sure and all(s['tip'] == 'sure' for s in sure)


def todo(once, liste, kimlik='td'):
    return arac(once, 'TodoWrite', kimlik, todos=[{'content': c, 'status': d, 'activeForm': c + ' yapiliyor'} for c, d in liste])


def test_ilerleme_adim_gorev_listesinden(tmp_path):
    kayit(tmp_path, '.claude-hesap2', 11, 'bbb', 'busy')
    jsonl(tmp_path / '.claude-hesap2/projects/p/bbb.jsonl', [
        todo(300, [('plan', 'completed'), ('kod', 'in_progress'), ('test', 'pending'), ('denetim', 'pending')]),
        arac(200, 'Agent', 'a1', subagent_type='kod-iscisi', description='kod'), sonuc(190, 'a1'),
        arac(100, 'Bash', 'b1', command='py -3.14 -m pytest -q'), sonuc(90, 'b1'), arac(5)])
    alt(tmp_path / '.claude-hesap2/projects/p', 'bbb', 'x1', 30, 'claude-sonnet-5-5', bitti=False, agentType='kod-iscisi', description='kod')
    gorev(tmp_path, 'hesap2', 20, 'isim-a',
          [{'type': 'gorev_meta', 'ad': 'isim-a', 'cwd': r'C:\proje'}, {'type': 'system', 'session_id': 'bbb'}])
    surecler = [surec(11), surec(20, 'python.exe', 'python gorev.py --tasiyici-spec x')]
    i = {k['ad']: k for k in topla(tmp_path, surecler)}['isim-a']['ilerleme']
    assert (i['tip'], i['biten'], i['toplam'], i['yuzde']) == ('adim', 1, 4, 25)
    assert i['su_an'] == 'kod yapiliyor' and i['metin'] == '1/4 · şu an: kod yapiliyor'
    assert i['asama'] == 'test' and i['alt_acilan'] == 1 and i['alt_calisan'] == 1


def test_ilerleme_asama_liste_yok(tmp_path):
    kayit(tmp_path, '.claude', 12, 'ccc', 'busy', entrypoint='claude-desktop', kind='interactive')
    jsonl(tmp_path / '.claude/projects/p/ccc.jsonl', [arac(20, 'Agent', 'a1', subagent_type='kare-denetci', description='kare'), arac(5)])
    a = topla(tmp_path, [surec(12)])
    i = [x for x in a if x['arac'] == 'claude' and not x.get('ust_oturum')][0]['ilerleme']
    assert i['tip'] == 'asama' and i['asama'] == 'denetim' and 'yuzde' not in i and i['metin'] == 'aşama 4/5 · denetim' and i['asama_no'] == 4


def test_ilerleme_update_plan_masaustu_oturumu(tmp_path):
    kayit(tmp_path, '.claude', 12, 'ddd', 'busy', entrypoint='claude-desktop', kind='interactive')
    jsonl(tmp_path / '.claude/projects/p/ddd.jsonl', [arac(20, 'mcp__ccd_turn__update_plan', 'u1', items=[
        {'content': 'a', 'status': 'completed'}, {'content': 'b', 'status': 'in_progress'}, {'content': 'c', 'status': 'pending'}])])
    a = topla(tmp_path, [surec(12)])
    i = [x for x in a if x['arac'] == 'claude' and not x.get('ust_oturum')][0]['ilerleme']
    assert (i['tip'], i['biten'], i['toplam'], i['su_an']) == ('adim', 1, 3, 'b')
