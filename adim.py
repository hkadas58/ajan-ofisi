"""Is adimlari (saf, modelsiz): bir Claude oturum dokumunden gorev listesi, acilan alt ajan sayisi ve asama.

Gorev listesi: TodoWrite (tam liste her cagrida), TaskCreate/TaskUpdate (artimli) ve Claude masaustu
update_plan (mcp__ccd_turn__update_plan: items tam liste | advance | done/start 1 tabanli) + wrap_up (hepsi bitti) arac cagrilari.
Asama: plan -> isciler -> test -> denetim -> commit/canli; sirasi dokumdeki SON isaretli olaya gore.
Dokum artimli okunur (kaldigi bayttan), tam liste bellekte tutulur; ham metin saklanmaz."""
import json
import re
from pathlib import Path

ASAMALAR = ('plan', 'işçiler', 'test', 'denetim', 'commit/canlı')
ALT_ARACLAR = ('Agent', 'Task')
_TEST = re.compile(r'pytest|node\s+--test|npm\s+(run\s+)?test|unittest|py(\s+-3(\.\d+)?)?\s+-m\s+(pytest|unittest)', re.I)
_CANLI = re.compile(r'git\s+commit|git\s+push|docker\s+compose|\bscp\b|\brsync\b', re.I)
_DURUM = {'completed': 'bitti', 'in_progress': 'suruyor', 'pending': 'bekliyor'}
_ONBELLEK = {}
AD_MAX = 80


def _kisa(m, n=AD_MAX):
    m = re.sub(r'\s+', ' ', str(m or '')).strip()
    return m if len(m) <= n else m[:n - 1] + '…'


class Durum:
    def __init__(self):
        self.offset = 0
        self.gorevler = []      # [{id, ad, durum, aktif}]
        self.sayac = 0
        self.alt_acilan = 0
        self.asama = None
        self.bekleyen = {}      # tool_use_id -> ('create', ad, aktif)


def _plan_guncelle(st, gir):
    """update_plan: {items:[{content,status}]} tam liste; {advance:true}; {done:[1 tabanli], start:n}."""
    liste = gir.get('items')
    if isinstance(liste, list):
        st.gorevler = [{'id': str(i + 1), 'ad': _kisa(x.get('content') or x.get('step') or x.get('subject')),
                        'durum': _DURUM.get(x.get('status'), 'bekliyor'), 'aktif': _kisa(x.get('activeForm'))}
                       for i, x in enumerate(liste) if isinstance(x, dict)]
        st.sayac = len(st.gorevler)
        return
    g = st.gorevler
    if gir.get('advance'):
        for x in g:
            if x['durum'] == 'suruyor':
                x['durum'] = 'bitti'
        sonraki = next((x for x in g if x['durum'] == 'bekliyor'), None)
        if sonraki:
            sonraki['durum'] = 'suruyor'
        return
    for n in gir.get('done') if isinstance(gir.get('done'), list) else []:
        if isinstance(n, int) and 1 <= n <= len(g):
            g[n - 1]['durum'] = 'bitti'
    n = gir.get('start')
    if isinstance(n, int) and 1 <= n <= len(g):
        for x in g:
            if x['durum'] == 'suruyor':
                x['durum'] = 'bekliyor'
        g[n - 1]['durum'] = 'suruyor'


def _aktif_ad(g):
    return g.get('aktif') or g['ad']


def _isle(d, st):
    m = d.get('message') or {}
    icerik = m.get('content')
    if not isinstance(icerik, list):
        return
    for b in icerik:
        if not isinstance(b, dict):
            continue
        t = b.get('type')
        if t == 'tool_use':
            ad, gir = b.get('name'), b.get('input') if isinstance(b.get('input'), dict) else {}
            if ad == 'TodoWrite':
                liste = gir.get('todos') if isinstance(gir.get('todos'), list) else []
                st.gorevler = [{'id': str(i + 1), 'ad': _kisa(x.get('content') or x.get('subject')),
                                'durum': _DURUM.get(x.get('status'), 'bekliyor'), 'aktif': _kisa(x.get('activeForm'))}
                               for i, x in enumerate(liste) if isinstance(x, dict)]
                st.sayac = len(st.gorevler)
            elif isinstance(ad, str) and ad.endswith('update_plan'):
                _plan_guncelle(st, gir)
            elif isinstance(ad, str) and ad.endswith('wrap_up') and 'recap' in gir:  # 'ask' = soru, is bitmedi
                for x in st.gorevler:
                    x['durum'] = 'bitti'
            elif ad == 'TaskCreate':
                st.sayac += 1
                st.gorevler.append({'id': str(st.sayac), 'ad': _kisa(gir.get('subject') or gir.get('description')),
                                    'durum': 'bekliyor', 'aktif': _kisa(gir.get('activeForm'))})
                st.bekleyen[b.get('id')] = st.gorevler[-1]
            elif ad == 'TaskUpdate':
                kim = str(gir.get('taskId', ''))
                g = next((x for x in st.gorevler if x['id'] == kim), None)
                if g:
                    if gir.get('status') == 'deleted':
                        st.gorevler.remove(g)
                    else:
                        g['durum'] = _DURUM.get(gir.get('status'), g['durum'])
                        if gir.get('subject'):
                            g['ad'] = _kisa(gir['subject'])
                        if gir.get('activeForm'):
                            g['aktif'] = _kisa(gir['activeForm'])
            elif ad in ALT_ARACLAR:
                st.alt_acilan += 1
                tur = str(gir.get('subagent_type') or '')
                st.asama = 'denetim' if tur == 'kare-denetci' else 'işçiler'
            elif ad in ('Bash', 'PowerShell'):
                komut = str(gir.get('command') or '')
                if _CANLI.search(komut):
                    st.asama = 'commit/canlı'
                elif _TEST.search(komut):
                    st.asama = 'test'
        elif t == 'tool_result':
            g = st.bekleyen.pop(b.get('tool_use_id'), None)
            if g:  # "Task #3 created" -> gercek kimlik
                c = b.get('content')
                c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or '')
                k = re.search(r'#(\d+)', c)
                if k:
                    g['id'] = k.group(1)


def oku(yol):
    """Dokumden Durum; dosya buyudukce kaldigi yerden, kuculdukse bastan."""
    yol = str(yol)
    try:
        boyut = Path(yol).stat().st_size
    except OSError:
        return Durum()
    st = _ONBELLEK.get(yol)
    if st is None or boyut < st.offset:
        st = _ONBELLEK[yol] = Durum()
    if boyut > st.offset:
        try:
            with open(yol, 'rb') as f:
                f.seek(st.offset)
                veri = f.read(boyut - st.offset)
        except OSError:
            return st
        son = veri.rfind(b'\n')
        if son >= 0:
            for s in veri[:son + 1].decode('utf-8', 'replace').splitlines():
                if '"tool_use"' not in s and '"tool_result"' not in s:
                    continue
                try:
                    d = json.loads(s)
                except ValueError:
                    continue
                if isinstance(d, dict):
                    _isle(d, st)
            st.offset += son + 1
    return st


def ozet(st, calisan_alt=0, calisan_adlar=()):
    """Durum -> ilerleme sozlugu parcasi (cubuk yalniz gorev listesi varsa)."""
    toplam = len(st.gorevler)
    biten = sum(1 for g in st.gorevler if g['durum'] == 'bitti')
    sur = next((g for g in st.gorevler if g['durum'] == 'suruyor'), None) \
        or next((g for g in st.gorevler if g['durum'] == 'bekliyor'), None)
    calisan = max(0, int(calisan_alt))
    acilan = max(st.alt_acilan, calisan)
    asama = st.asama or ('plan' if toplam else None)
    o = {'asama': asama, 'asama_no': ASAMALAR.index(asama) + 1 if asama in ASAMALAR else None, 'asama_toplam': len(ASAMALAR), 'alt_acilan': acilan, 'alt_calisan': calisan,
         'alt_biten': max(0, acilan - calisan), 'alt_adlar': [_kisa(a, 40) for a in list(calisan_adlar)[:4]]}
    if toplam:
        o.update({'biten': biten, 'toplam': toplam, 'su_an': _aktif_ad(sur) if sur else None,
                  'yuzde': min(95, int(biten / toplam * 100)), 'adim': True})
    return o
