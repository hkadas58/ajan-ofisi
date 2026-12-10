"""Ajan ofisi veri toplayici: yerel dosya ve sureclerden anlik JSON goruntu. Ag cagrisi yok, yalniz okur.

    py -3.14 toplayici.py [--izle] [--cikti dosya.json]
"""
import argparse
import ctypes
import json
import os
import re
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

import adim
import dot_kaynak
import tahmin

CALISIYOR_SN = 60
BOSTA_SN = 600
KAPALI_PENCERE_SN = 30 * 60       # kapali oturum bu kadar suredir sessizse listelenmez
BITEN_ALT_PENCERE_SN = 15 * 60    # biten alt ajan bu kadar gorunur
KAPALI_TAVAN = 5                  # arac basina en cok kapali kayit
SU_AN_MAX = 80
# Isteğe bağlı ikinci Claude hesabı: CLAUDE_CONFIG_DIR ile ayrı klasörde çalışan oturumlar 'hesap2' sayılır.
# Klasör adı AJAN_OFISI_HESAP2_KLASOR ile değiştirilebilir; klasör yoksa yalnız ana hesap okunur.
HESAP2_KLASOR = os.environ.get('AJAN_OFISI_HESAP2_KLASOR') or '.claude-hesap2'
HESAPLAR = (('ana', '.claude'), ('hesap2', HESAP2_KLASOR))
FILETIME_EPOCH = 116444736000000000


# ---------------------------------------------------------------- maskeleme

_SIR_ADI = r'(?:api[_-]?key|access[_-]?key|key|token|secret|password|passwd|pwd|parola|sifre|şifre|authorization|cookie)'
_DEGER = r'(?:"[^"]*"?|\'[^\']*\'?|[^\s"\'&;,]+)'
_MASKE = [
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*', re.S), '***'),
    (re.compile(r'(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}'), r'\1 ***'),
    (re.compile(r'sk-[A-Za-z0-9_-]{6,}'), '***'),
    (re.compile(r'AIza[0-9A-Za-z_-]{10,}'), '***'),
    (re.compile(r'(?:gh[pousr]_|github_pat_|xox[abprs]-|ya29\.|hf_|npm_)[A-Za-z0-9_.-]{8,}'), '***'),
    (re.compile(r'AKIA[0-9A-Z]{12,}'), '***'),
    (re.compile(r'eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]*)?'), '***'),
    (re.compile(r'(://)[^/\s:@]+:[^/\s@]+@'), r'\1***@'),
    # OPENAI_API_KEY=..., "token": "...", password: ...
    (re.compile(r'(?i)([A-Za-z0-9_-]*' + _SIR_ADI + r'[A-Za-z0-9_-]*["\']?\s*[=:]\s*)' + _DEGER), r'\1***'),
    # --token xyz, -password xyz
    (re.compile(r'(?i)(--?[A-Za-z0-9_-]*' + _SIR_ADI + r'[A-Za-z0-9_-]*\s+)' + _DEGER), r'\1***'),
    (re.compile(r'\b[0-9a-fA-F]{32,}\b'), '***'),
]
_UZUN = re.compile(r'[A-Za-z0-9+/_=-]{32,}')


def _uzun_mu(m):
    s = m.group(0)
    for parca in s.split('/'):  # yol parcalari ayri degerlendirilir
        if len(parca) < 32 or not re.search(r'\d', parca):
            continue
        karisik = re.search(r'[a-z]', parca) and re.search(r'[A-Z]', parca)
        if karisik or not re.search(r'[-_]', parca):
            return '***'
    if len(s) >= 40 and ('+' in s or s.endswith('=')):
        return '***'
    return s


def maskele(metin):
    s = str(metin or '')
    for kalip, yerine in _MASKE:
        s = kalip.sub(yerine, s)
    return _UZUN.sub(_uzun_mu, s)


def kisalt(metin, n=SU_AN_MAX):
    """Once maskele, sonra kes: yarim kalmis anahtar desene uymayip sizmasin."""
    s = ' '.join(maskele(str(metin or '')[:4000]).split())
    return s if len(s) <= n else s[:n - 1] + '…'


# ---------------------------------------------------------------- dosya okuma

def son_satirlar(yol, boyut=65536):
    """Dosyanin yalniz son `boyut` baytindaki tam satirlar."""
    with open(yol, 'rb') as f:
        f.seek(0, 2)
        uzunluk = f.tell()
        bas = max(0, uzunluk - boyut)
        f.seek(max(0, bas - 1))
        veri = f.read()
    if bas:
        # ilk '\n' oncesi yarim satirdir (bas satir basindaysa o bayt '\n' olur ve bos parca atilir)
        veri = veri.split(b'\n', 1)[1] if b'\n' in veri else b''
    return veri.decode('utf-8', 'replace').splitlines()


def son_kayitlar(yol, ilgili, ilk=65536, tavan=4 * 1024 * 1024):
    """Sondan buyuyen pencerede `ilgili(kayit)` dogru olan JSON kayitlari."""
    boyut = ilk
    try:
        toplam = os.path.getsize(yol)
        while True:
            kayitlar = []
            for s in son_satirlar(yol, boyut):
                if s.startswith('{"type":"api-request'):
                    continue
                try:
                    d = json.loads(s)
                except ValueError:
                    continue
                if isinstance(d, dict) and ilgili(d):
                    kayitlar.append(d)
            if len(kayitlar) >= 2 or boyut >= toplam or boyut >= tavan:
                return kayitlar
            boyut *= 4
    except OSError:
        return []


def bas_metin(yol, boyut=16384):
    try:
        with open(yol, 'rb') as f:
            return f.read(boyut).decode('utf-8', 'replace')
    except OSError:
        return ''


def alan(metin, ad):
    """Kirpilmis JSON basindan tek metin alani."""
    m = re.search(r'"%s"\s*:\s*("(?:[^"\\]|\\.)*")' % re.escape(ad), metin)
    try:
        return json.loads(m.group(1)) if m else ''
    except ValueError:
        return ''


def json_oku(yol, tavan=1024 * 1024):
    try:
        if os.path.getsize(yol) > tavan:
            return {}
        d = json.loads(Path(yol).read_text(encoding='utf-8', errors='replace'))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def mtime(yol):
    try:
        return os.path.getmtime(yol)
    except OSError:
        return 0.0


def iso_epoch(s):
    try:
        s = re.sub(r'(\.\d{6})\d+', r'\1', str(s))
        return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
    except ValueError:
        return None


def iso(t):
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec='seconds') if t else None


def kilit_tutuluyor(yol):
    """Codex/agy kilit dosyasi bayt araligi kilidi kullanir: okuma reddedilirse sahibi yasiyor."""
    try:
        with open(yol, 'rb') as f:
            f.read(1)
        return False
    except PermissionError:
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- model

_MODEL_ONBELLEK = {}  # dokum yolu -> son gorulen model: her turda bastan aranmasin


def model_adi(v):
    """Dokumden gelen ham model adi; model adina benzemiyorsa None."""
    if isinstance(v, str) and re.fullmatch(r'[\w./:\[\]() -]{1,80}', v.strip()):
        return v.strip()
    return None


def model_kisa_ad(model):
    if not model:
        return None
    s = re.sub(r'\[[^\]]*\]$', '', str(model).strip())
    s = re.sub(r'-\d{8}$', '', s)
    m = re.fullmatch(r'claude-(opus|sonnet|haiku|fable)-(\d{1,2})(?:-(\d{1,2}))?', s)
    if m:
        return f'{m.group(1).title()} {m.group(2)}' + (f'.{m.group(3)}' if m.group(3) else '')
    m = re.fullmatch(r'claude-(opus|sonnet|haiku|fable)-latest', s)  # surum henuz bilinmiyor
    if m:
        return m.group(1).title()
    s = s.rsplit('/', 1)[-1]
    return s if len(s) <= 18 else s[:17] + '…'


def _kayit_modeli(satirlar, isaret, al):
    for s in reversed(satirlar):
        if isaret not in s:
            continue
        try:
            m = model_adi(al(json.loads(s)))
        except (ValueError, AttributeError):
            continue
        if m and m != '<synthetic>':
            return m
    return None


def dokum_modeli(yol, bulunan, isaret, al):
    """`bulunan` kuyruk okumasindan geldiyse o; yoksa onbellek; o da yoksa dosya basina bir kez genis arama."""
    anahtar = str(yol)
    if not bulunan and anahtar not in _MODEL_ONBELLEK:
        try:
            bulunan = _kayit_modeli(son_satirlar(yol, 262144), isaret, al) \
                or _kayit_modeli(bas_metin(yol, 262144).splitlines(), isaret, al)
        except OSError:
            pass
    if bulunan or anahtar not in _MODEL_ONBELLEK:
        _MODEL_ONBELLEK[anahtar] = bulunan
    return _MODEL_ONBELLEK[anahtar]


def claude_modeli(yol, o):
    return dokum_modeli(yol, o.model, '"model"', lambda d: d['message'].get('model') if d.get('type') == 'assistant' else None)


def codex_modeli(yol):
    al = lambda d: d['payload'].get('model') if d.get('type') in ('turn_context', 'session_meta') else None
    try:
        bulunan = _kayit_modeli(son_satirlar(yol), '"turn_context"', al)
    except OSError:
        bulunan = None
    return dokum_modeli(yol, bulunan, '"model"', al)


def alt_modeli(yol, o):
    """Alt ajan modeli: dokumden; ilk yanit gelmediyse meta'dan (takma ad claude-<ad>-latest olur)."""
    m = claude_modeli(yol, o) or model_adi(json_oku(yol.with_name(yol.stem + '.meta.json')).get('model'))
    return f'claude-{m}-latest' if m in ('opus', 'sonnet', 'haiku', 'fable') else m


def fable_mi(model):
    return str(model or '').startswith('claude-fable-')


def ilk_istem(yol):
    """Alt ajan dokumunun ilk satirindaki istem (kisaltma ve maskeleme ekle() icinde)."""
    try:
        icerik = json.loads(bas_metin(yol, 65536).split('\n', 1)[0])['message']['content']
    except (ValueError, KeyError, TypeError):
        return ''
    if isinstance(icerik, list):
        icerik = ' '.join(str(b.get('text', '')) for b in icerik if isinstance(b, dict))
    return str(icerik)


# ---------------------------------------------------------------- gorev.py turu

TURLER = ('uretim', 'kod', 'genel', 'okuma')


def komut_turu(komut):
    """gorev.py komut satirindaki --tur; tirnakli mesajin icindeki sayilmaz."""
    m = re.search(r'(?:^|\s)--tur[\s=]+(%s)(?=\s|$)' % '|'.join(TURLER), _TIRNAKLI.sub('""', komut))
    return m.group(1) if m else None


def sinif_kaydi(gorevler, log):
    """mudur-sinif.log'dan bu dokumu acan cagrinin kaydi (ayni ad, ayni dakika). Bulunamazsa {}."""
    m = re.match(r'(.+)-(\d{8}-\d{6})$', Path(log).stem)
    if not m:
        return {}
    ad, an = m.group(1), datetime.strptime(m.group(2), '%Y%m%d-%H%M%S')
    try:
        satirlar = son_satirlar(Path(gorevler) / 'mudur-sinif.log', 1024 * 1024)
    except OSError:
        return {}
    aday = []
    for s in satirlar:
        try:
            d = json.loads(s)
            fark = (an - datetime.strptime(d['zaman'], '%Y-%m-%d %H:%M')).total_seconds()
        except (ValueError, KeyError, TypeError):
            continue
        if d.get('ad') == ad and -60 < fark < 180:
            aday.append((abs(fark), d))
    return min(aday, key=lambda x: x[0])[1] if aday else {}


def is_turu(gorevler, log):
    tur = sinif_kaydi(gorevler, log).get('tur')
    return tur if tur in TURLER else None


# ---------------------------------------------------------------- durum

def durum_belirle(surec_var, yas_sn, arac_bekliyor=False, tur_bitti=False, kayit=None):
    """kayit: Claude surec kaydindaki status (busy|idle|waiting|shell) ya da None."""
    if not surec_var:
        return 'kapali'
    if kayit == 'waiting':
        return 'bekliyor'
    if kayit == 'idle':
        return 'bosta'
    if arac_bekliyor and (yas_sn >= CALISIYOR_SN):
        return 'bekliyor'
    if yas_sn < CALISIYOR_SN:
        return 'calisiyor'
    if yas_sn > BOSTA_SN:
        return 'bosta'
    if kayit == 'busy':
        return 'calisiyor'
    return 'bosta' if tur_bitti else 'calisiyor'


# ---------------------------------------------------------------- dokum ozetleri

def arac_ozeti(ad, girdi):
    """Arac adi + kisa aciklama. Dosya icerigi, rapor govdesi, mesaj metni alinmaz."""
    ek = ''
    if isinstance(girdi, dict):
        for k in ('description', 'toolSummary', 'toolAction', 'summary', 'file_path', 'Path', 'AbsolutePath',
                  'TargetFile', 'notebook_path', 'pattern', 'query', 'skill', 'url', 'command', 'cmd', 'CommandLine'):
            v = girdi.get(k)
            if isinstance(v, str) and v.strip():
                ek = v.strip().strip('"')
                if k in ('file_path', 'Path', 'AbsolutePath', 'TargetFile', 'notebook_path'):
                    ek = re.split(r'[\\/]', ek.rstrip('\\/'))[-1]
                break
    return kisalt(f'{ad}: {ek}' if ek else ad)


@dataclass
class Ozet:
    su_an: str = ''
    arac_bekliyor: bool = False
    tur_bitti: bool = False
    zaman: float = None
    model: str = None


def claude_ozet(yol):
    o, bekleyen, son_arac = Ozet(), {}, ''
    for d in son_kayitlar(yol, lambda d: d.get('type') in ('assistant', 'user') and not d.get('isMeta')):
        m = d.get('message') or {}
        icerik = m.get('content')
        bloklar = icerik if isinstance(icerik, list) else [{'type': 'text', 'text': icerik or ''}]
        o.zaman = iso_epoch(d.get('timestamp')) or o.zaman
        if d['type'] == 'assistant' and m.get('model') != '<synthetic>':
            o.model = model_adi(m.get('model')) or o.model
        for b in bloklar:
            if not isinstance(b, dict):
                continue
            t = b.get('type')
            if d['type'] == 'assistant':
                if t == 'tool_use':
                    bekleyen[b.get('id')] = o.su_an = arac_ozeti(b.get('name'), b.get('input'))
                    son_arac, o.tur_bitti = b.get('name'), False
                elif t == 'text' and str(b.get('text', '')).strip():
                    o.su_an = kisalt(b['text'])
                    o.tur_bitti = m.get('stop_reason') in ('end_turn', 'stop_sequence')
            elif t == 'tool_result':
                bekleyen.pop(b.get('tool_use_id'), None)
                o.tur_bitti = son_arac == 'SubagentHandback'
            elif t == 'text':
                kesildi = str(b.get('text', '')).startswith('[Request interrupted')
                o.tur_bitti = kesildi
                if kesildi:
                    bekleyen.clear()
    if bekleyen:
        o.arac_bekliyor, o.su_an = True, list(bekleyen.values())[-1]
    return o


def js_komutu(kod):
    """Codex 'exec' girdisi JS sarmalidir: ayar satirini at, varsa icindeki kabuk komutunu al."""
    kod = re.sub(r'^\s*//\s*@exec:[^\n]*\n', '', kod)
    m = re.search(r"""\bcmd["']?\s*:\s*(["'`])((?:\\.|(?!\1)[^\\])*)\1""", kod)
    return m.group(2) if m else kod


def codex_ozet(yol):
    o, bekleyen = Ozet(), {}
    for d in son_kayitlar(yol, lambda d: d.get('type') in ('response_item', 'event_msg')):
        p = d.get('payload') or {}
        t = p.get('type')
        o.zaman = iso_epoch(d.get('timestamp')) or o.zaman
        if t in ('function_call', 'custom_tool_call', 'local_shell_call'):
            girdi = p.get('arguments') or p.get('input') or p.get('action')
            if isinstance(girdi, str):
                try:
                    girdi = json.loads(girdi)
                except ValueError:
                    girdi = {'command': js_komutu(girdi)}
            if isinstance(girdi, dict) and isinstance(girdi.get('command'), list):
                girdi = {'command': ' '.join(map(str, girdi['command']))}
            o.su_an = arac_ozeti(p.get('name') or 'shell', girdi)
            bekleyen[p.get('call_id')] = o.su_an
            o.tur_bitti = False
        elif t in ('function_call_output', 'custom_tool_call_output', 'local_shell_call_output'):
            bekleyen.pop(p.get('call_id'), None)
        elif t == 'message' and p.get('role') == 'assistant':
            metin = ' '.join(str(b.get('text', '')) for b in p.get('content') or [] if isinstance(b, dict))
            if metin.strip():
                o.su_an = kisalt(metin)
        elif t in ('task_complete', 'turn_aborted'):
            o.tur_bitti = True
            bekleyen.clear()
        elif t in ('task_started', 'user_message'):
            o.tur_bitti = False
    if bekleyen:
        o.arac_bekliyor, o.su_an = True, list(bekleyen.values())[-1]
    return o


def agy_ozet(yol):
    o = Ozet()
    for d in son_kayitlar(yol, lambda d: 'type' in d and 'step_index' in d):
        o.zaman = iso_epoch(d.get('created_at')) or o.zaman
        o.model = model_adi(d.get('model')) or o.model
        cagrilar = d.get('tool_calls')
        if d['type'] == 'PLANNER_RESPONSE':
            if cagrilar:
                c = cagrilar[-1]
                o.su_an = arac_ozeti(c.get('name'), c.get('args'))
                o.arac_bekliyor, o.tur_bitti = True, False
            elif str(d.get('content', '')).strip():
                o.su_an = kisalt(d['content'])
                o.arac_bekliyor, o.tur_bitti = False, True
        else:
            o.arac_bekliyor = False
            if d['type'] == 'USER_INPUT':
                o.tur_bitti = False
    return o


# ---------------------------------------------------------------- surecler

@dataclass
class Surec:
    pid: int
    ppid: int
    ad: str
    komut: str = ''
    baslangic: float = 0.0
    cpu: float = 0.0         # toplam cekirdek + kullanici CPU saniyesi


_KOMUT_GEREKEN = re.compile(r'(?i)^(claude|codex|agy|antigravity|gemini|node|python|pythonw|py)[^\\]*\.exe$')


def surecleri_oku():
    """Windows surec listesi (ctypes). Ortam degiskeni ve surec bellegi okunmaz."""
    from ctypes import wintypes as W

    class PE(ctypes.Structure):
        _fields_ = [('dwSize', W.DWORD), ('cntUsage', W.DWORD), ('pid', W.DWORD), ('heap', ctypes.c_size_t),
                    ('module', W.DWORD), ('threads', W.DWORD), ('ppid', W.DWORD), ('pri', W.LONG),
                    ('flags', W.DWORD), ('exe', W.WCHAR * 260)]

    class US(ctypes.Structure):
        _fields_ = [('Length', W.USHORT), ('Max', W.USHORT), ('Buffer', ctypes.c_void_p)]

    k = ctypes.WinDLL('kernel32', use_last_error=True)
    nt = ctypes.WinDLL('ntdll')
    k.CreateToolhelp32Snapshot.restype = W.HANDLE
    k.OpenProcess.restype = W.HANDLE
    k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
    for fn in (k.Process32FirstW, k.Process32NextW):
        fn.argtypes = [W.HANDLE, ctypes.POINTER(PE)]
    k.CloseHandle.argtypes = [W.HANDLE]
    k.GetProcessTimes.argtypes = [W.HANDLE] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4
    nt.NtQueryInformationProcess.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.ULONG, ctypes.POINTER(W.ULONG)]

    liste = []
    snap = k.CreateToolhelp32Snapshot(0x2, 0)
    e = PE()
    e.dwSize = ctypes.sizeof(PE)
    var = k.Process32FirstW(snap, ctypes.byref(e))
    while var:
        s = Surec(e.pid, e.ppid, e.exe)
        h = k.OpenProcess(0x1000, False, e.pid)  # QUERY_LIMITED_INFORMATION
        if h:
            z = [ctypes.c_ulonglong() for _ in range(4)]
            if k.GetProcessTimes(h, *[ctypes.byref(x) for x in z]):
                s.baslangic = (z[0].value - FILETIME_EPOCH) / 1e7
                s.cpu = (z[2].value + z[3].value) / 1e7
            if _KOMUT_GEREKEN.match(s.ad):
                n = W.ULONG(0)
                buf = ctypes.create_string_buffer(70000)
                if nt.NtQueryInformationProcess(h, 60, buf, len(buf), ctypes.byref(n)) == 0:
                    u = US.from_buffer(buf)
                    if u.Buffer:
                        s.komut = ctypes.wstring_at(u.Buffer, u.Length // 2)
            k.CloseHandle(h)
        liste.append(s)
        var = k.Process32NextW(snap, ctypes.byref(e))
    k.CloseHandle(snap)
    return liste


def arac_turu(s):
    """Ajan sureci turu; arayuz yardimci surecleri (--type=) sayilmaz."""
    ad, k = s.ad.lower(), s.komut.lower().replace('\\', '/')
    if '--type=' in k:
        return None
    if ad == 'claude.exe':
        return 'claude' if ('claude-code' in k or '--output-format' in k or '/windowsapps/' not in k) else 'claude-uygulama'
    if ad == 'node.exe':
        if re.search(r'@anthropic-ai/claude-code/(cli\.js|bin/)', k):
            return 'claude'
        if '@google/gemini-cli' in k:
            return 'gemini'
        return None
    if ad == 'codex.exe':
        if re.search(r'\sexec(\s|$)', k):
            return 'codex'
        return 'codex-uygulama' if 'app-server' in k else None
    if ad == 'agy.exe':
        return 'agy'
    if ad == 'antigravity.exe':
        return None if 'sidecar_sdk' in k else 'agy-uygulama'
    if ad in ('gemini.exe', 'geminiapplauncher.exe'):
        return 'gemini-uygulama'
    return None


def arg_degeri(komut, bayrak):
    m = re.search(r'(?:^|\s)%s[\s=]+("([^"]*)"|\S+)' % re.escape(bayrak), komut)
    return (m.group(2) if m.group(2) is not None else m.group(1)) if m else ''


_BASSIZ_BAYRAK = re.compile(r'(?<=\s)(?:-p|--print)(?=\s|$)')
_TIRNAKLI = re.compile(r'"(?:\\.|[^"\\])*"')


def etkilesimli_mi(komut, d=None):
    """Kullanicinin konustugu oturum mu (True), claude -p/SDK mi (False), belli degil mi (None).
    Once komut satiri: masaustunden baslatilan gorev.py isleri entrypoint/kind degerini miras aldigi icin
    oturum kaydinda 'claude-desktop'/'interactive' gorunur. Tirnakli degerlerin icindeki -p sayilmaz."""
    if _BASSIZ_BAYRAK.search(_TIRNAKLI.sub('""', komut)):
        return False
    d = d or {}
    giris = str(d.get('entrypoint') or '')
    if giris.startswith('sdk'):
        return False
    if komut and giris in ('claude-desktop', 'cli') and d.get('kind') == 'interactive':
        return True
    return None


def disari(goruntu):
    """'_' ile baslayan ic alanlar (tam yol, ham is adi) istemciye ve ciktiya gitmez."""
    return {**goruntu, 'ajanlar': [{a: v for a, v in k.items() if not a.startswith('_')}
                                   for k in goruntu.get('ajanlar', [])]}


def norm_yol(p):
    return os.path.normcase(os.path.normpath(p)) if p else ''


# ---------------------------------------------------------------- toplayici

class Toplayici:
    def __init__(self, ev=None, surecler=None, simdi=None, kilitli=kilit_tutuluyor):
        self.ev = Path(ev) if ev else Path.home()
        self.simdi = time.time() if simdi is None else simdi
        self.kilitli = kilitli
        liste = surecleri_oku() if surecler is None else surecler
        self.surec = {s.pid: s for s in liste}
        self.kayitlar = []

    def atalar(self, pid):
        gorulen = set()
        s = self.surec.get(pid)
        while s and s.pid not in gorulen:
            gorulen.add(s.pid)
            yield s
            ust = self.surec.get(s.ppid)
            if ust and ust.baslangic and s.baslangic and ust.baslangic > s.baslangic + 1:
                return  # pid yeniden kullanilmis
            s = ust

    def turler(self, tur):
        return [s for s in self.surec.values() if arac_turu(s) == tur]

    def ekle(self, ad, arac, hesap, durum, su_an, proje, basladi, son, oturum_id, **ek):
        bitis = self.simdi if durum in ('calisiyor', 'bekliyor') else son
        sure = round(max(0, bitis - basladi) / 60, 1) if basladi and bitis else None
        k = {'ad': kisalt(ad), 'arac': arac, 'hesap': hesap, 'durum': durum, 'su_an': kisalt(su_an) or 'henüz okunabilir eylem yok',
             'proje': maskele(proje), 'basladi': iso(basladi), 'son_etkinlik': iso(son), 'sure_dk': sure,
             'oturum_id': oturum_id, 'model': None,
             'bosta_dk': round(max(0, self.simdi - son) / 60, 1) if durum == 'bosta' and son else None}
        k.update(ek)
        k['model_ad'] = model_kisa_ad(k['model'])
        self.kayitlar.append(k)
        return k

    # ---- Claude Code

    def claude(self):
        canli_pid, canli_oturum = set(), set()
        dokumler = {}
        for hesap, klasor in HESAPLAR:
            for f in (self.ev / klasor / 'projects').glob('*/*.jsonl'):
                dokumler[(hesap, f.stem)] = f
        for hesap, klasor in HESAPLAR:
            for f in (self.ev / klasor / 'sessions').glob('*.json'):
                d = json_oku(f)
                pid, sid = d.get('pid'), d.get('sessionId')
                s = self.surec.get(pid)
                if not s or not sid or arac_turu(s) != 'claude':
                    continue
                try:  # procStart uymuyorsa kayit eski, pid baska surece gecmis
                    if abs((int(d['procStart']) - FILETIME_EPOCH) / 1e7 - s.baslangic) > 5:
                        continue
                except (KeyError, ValueError):
                    pass
                canli_pid.add(pid)
                canli_oturum.add((hesap, sid))
                self.claude_oturum(hesap, sid, d, dokumler.get((hesap, sid)))
        for s in self.turler('claude'):  # kaydi olmayan surec
            if s.pid in canli_pid:
                continue
            h2 = any(HESAP2_KLASOR in a.komut or 'gorev.py' in a.komut for a in self.atalar(s.pid))
            self.ekle(f'claude (pid {s.pid})', 'claude', 'hesap2' if h2 else 'ana', 'bosta',
                      'oturum kaydı yok; yalnız süreç görülüyor', '', s.baslangic, s.baslangic, None, pid=s.pid,
                      etkilesimli=etkilesimli_mi(s.komut))
        # yakin zamanda kapananlar; uygulama ayni dokumu iki hesaba da yazabildigi icin oturum kimligiyle tekillestir
        canli_sid = {sid for _, sid in canli_oturum}
        kopyalar = {}
        for (hesap, sid), f in dokumler.items():
            if sid not in canli_sid and self.simdi - mtime(f) <= KAPALI_PENCERE_SN:
                kopyalar.setdefault(sid, []).append((mtime(f), hesap, f))
        for sid, liste in kopyalar.items():
            _, hesap, f = max(liste)
            self.kapali_danismalar(sid, liste, Path(alan(bas_metin(f), 'cwd')).name or sid[:8])
            o = claude_ozet(f)
            if not o.zaman or self.simdi - o.zaman > KAPALI_PENCERE_SN:
                continue
            bas = bas_metin(f)
            cwd = alan(bas, 'cwd')
            self.ekle(Path(cwd).name or sid[:8], 'claude', hesap if len(liste) == 1 else '-', 'kapali', o.su_an, cwd,
                      iso_epoch(alan(bas, 'timestamp')), o.zaman, sid, etkilesimli=None, model=claude_modeli(f, o))

    def claude_oturum(self, hesap, sid, d, dokum):
        o = claude_ozet(dokum) if dokum else Ozet()
        basladi = (d.get('startedAt') or 0) / 1000 or None
        son = o.zaman or (d.get('statusUpdatedAt') or d.get('updatedAt') or 0) / 1000 or basladi
        altlar = self.alt_ajanlar(hesap, sid, d, dokum) if dokum else []
        son_alt = max((a for a, _ in altlar), default=0)
        kayit = d.get('status')
        yas = self.simdi - max(son or 0, son_alt)
        durum = durum_belirle(True, yas, o.arac_bekliyor, o.tur_bitti, kayit)
        aktif_alt = sum(1 for _, dr in altlar if dr in ('calisiyor', 'bekliyor'))
        su_an = o.su_an
        if kayit == 'waiting':
            su_an = f"{d.get('waitingFor') or 'yanıt'} bekliyor | {su_an}"
        elif aktif_alt and durum != 'calisiyor':
            durum, su_an = 'bekliyor', f'{aktif_alt} alt ajan bekliyor | {su_an}'
        self.ekle(d.get('name') or sid[:8], 'claude', hesap, durum, su_an, d.get('cwd', ''), basladi,
                  max(son or 0, son_alt) or None, sid, pid=d.get('pid'),
                  model=claude_modeli(dokum, o) if dokum else None, _dokum=str(dokum) if dokum else None,
                  etkilesimli=etkilesimli_mi(self.surec[d['pid']].komut, d))

    def alt_ajanlar(self, hesap, sid, ust, dokum):
        sonuc = []
        for f in (dokum.parent / sid / 'subagents').rglob('agent-*.jsonl'):
            degisim = mtime(f)
            if self.simdi - degisim > KAPALI_PENCERE_SN:
                continue
            o = claude_ozet(f)
            son = o.zaman or degisim
            yas = self.simdi - son
            if o.tur_bitti and not o.arac_bekliyor:
                if yas > BITEN_ALT_PENCERE_SN:
                    continue
                durum = 'kapali'
            elif yas > KAPALI_PENCERE_SN or (ust.get('status') == 'idle' and yas > BOSTA_SN):
                continue  # yarida kalmis dokum
            else:
                durum = durum_belirle(True, yas, o.arac_bekliyor)
            self.alt_ekle(f, o, hesap, sid, ust.get('name') or sid[:8], ust.get('cwd', ''), durum, son)
            sonuc.append((son, durum))
        return sonuc

    def kapali_danismalar(self, sid, kopyalar, ust_ad):
        """Ust oturum kapandiysa yalniz Fable danismalari BITEN_ALT_PENCERE_SN boyunca listede kalir."""
        gorulen = set()
        for _, hesap, dokum in sorted(kopyalar, reverse=True):
            for f in (dokum.parent / sid / 'subagents').rglob('agent-*.jsonl'):
                degisim = mtime(f)
                if f.stem in gorulen or self.simdi - degisim > BITEN_ALT_PENCERE_SN:
                    continue
                gorulen.add(f.stem)
                o = claude_ozet(f)
                son = o.zaman or degisim
                if self.simdi - son <= BITEN_ALT_PENCERE_SN and fable_mi(alt_modeli(f, o)):
                    self.alt_ekle(f, o, hesap, sid, ust_ad, alan(bas_metin(f), 'cwd'), 'kapali', son)

    def alt_ekle(self, f, o, hesap, sid, ust_ad, cwd, durum, son):
        meta = json_oku(f.with_name(f.stem + '.meta.json'))
        ad = f"{meta.get('agentType', 'alt ajan')}: {meta.get('description') or f.stem[6:14]}"
        model = alt_modeli(f, o)
        su_an = o.su_an
        if fable_mi(model):  # danisman masasi: sorulan soru, yanit metni degil
            su_an = meta.get('description') or ilk_istem(f) or su_an
        self.ekle(ad, 'claude', hesap, durum, su_an, cwd, iso_epoch(alan(bas_metin(f), 'timestamp')), son,
                  f.stem[6:], ust_oturum=sid, ust_ad=kisalt(ust_ad), etkilesimli=False, model=model)

    # ---- Codex

    def codex(self):
        kok = self.ev / '.codex'
        adlar = {}
        indeks = kok / 'session_index.jsonl'
        if indeks.is_file():
            for d in son_kayitlar(indeks, lambda d: 'id' in d, tavan=65536):
                adlar[d['id']] = d.get('thread_name')
        canli = {f.stem for f in (kok / 'thread-writer-locks').glob('*.lock') if self.kilitli(f)}
        oturumlar = []
        for f in (kok / 'sessions').glob('*/*/*/rollout-*.jsonl'):
            m = re.search(r'([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$', f.stem)
            oid = m.group(1) if m else f.stem
            son = mtime(f)
            if oid not in canli and self.simdi - son > KAPALI_PENCERE_SN:
                continue
            bas = bas_metin(f)
            oturumlar.append((oid, f, son, alan(bas, 'cwd'), iso_epoch(alan(bas, 'timestamp')), alan(bas, 'source')))
        surecler = self.turler('codex')
        eslesme = {}
        for s in sorted(surecler, key=lambda s: s.baslangic):  # exec sureci <-> rollout: baslama zamani
            aday = [(abs(b - s.baslangic), oid) for oid, _, _, _, b, kaynak in oturumlar
                    if oid in canli and oid not in eslesme and b and kaynak == 'exec' and -5 <= b - s.baslangic <= 180]
            if aday:
                eslesme[min(aday)[1]] = s.pid
        for oid, f, son, cwd, basladi, kaynak in oturumlar:
            o = codex_ozet(f)
            son = o.zaman or son
            yasiyor = oid in canli
            durum = durum_belirle(yasiyor, self.simdi - son, o.arac_bekliyor, o.tur_bitti)
            self.ekle(adlar.get(oid) or Path(cwd).name or oid[:8], 'codex', '-', durum, o.su_an, cwd, basladi, son,
                      oid, model=codex_modeli(f), **({'pid': eslesme[oid]} if oid in eslesme else {}))
        eslesen = set(eslesme.values())
        bosta_kilit = sum(1 for oid, *_, kaynak in oturumlar if oid in canli and kaynak == 'exec' and oid not in eslesme)
        for s in [s for s in surecler if s.pid not in eslesen][bosta_kilit:]:
            self.ekle(f'codex exec (pid {s.pid})', 'codex', '-', 'calisiyor', 'oturum dökümü eşlenemedi',
                      arg_degeri(s.komut, '-C'), s.baslangic, self.simdi, None, pid=s.pid)
        canli_uygulama = any(oid in canli and kaynak != 'exec' for oid, *_, kaynak in oturumlar)
        self.codex_uygulamasi(kok, canli_uygulama)

    def codex_uygulamasi(self, kok, canli_oturum_var):
        """Masaustu uygulamasi icin en cok bir ek kayit: Dot ya da 'Codex uygulamasi'."""
        uygulama = self.turler('codex-uygulama')
        acik = uygulama + [s for s in self.surec.values() if dot_kaynak.exec_server_mi(s)]
        if not acik:
            return
        olcum = dot_kaynak.OLCUM
        bilgisayar, komut = olcum.olc(self.surec, self.atalar, self.simdi)
        bilgi = dot_kaynak.bilgi_oku(kok / '.codex-global-state.sqlite')
        db_son = bilgi['son'] if bilgi else None
        son = max(db_son or 0, olcum.son_bilgisayar, olcum.son_komut) or None
        calisiyor = bilgisayar or komut or bool(db_son and self.simdi - db_son < dot_kaynak.ETKINLIK_SN)
        if bilgi and bilgi['duraklatildi']:
            calisiyor = False
        olcum.seri_basi = (olcum.seri_basi or self.simdi) if calisiyor else None
        durum = 'calisiyor' if calisiyor else 'bosta'
        yapilan = ('bilgisayarı kullanıyor' if bilgisayar else 'bu bilgisayarda komut yürütüyor' if komut else '')
        if bilgi and (calisiyor or (son and self.simdi - son <= KAPALI_PENCERE_SN)):
            bas = 'Dot çalışıyor' if calisiyor else 'Dot duraklatıldı' if bilgi['duraklatildi'] else 'Dot boşta'
            ek = yapilan if calisiyor and yapilan else f"son çıktı: {bilgi['cikti']}" if bilgi['cikti'] else ''
            self.ekle(f"Dot · {bilgi['ad']}" if bilgi['ad'] else 'Codex · Dot', 'codex', '-', durum,
                      f'{bas} · {ek}' if ek else bas, '', olcum.seri_basi, son, None, alt_tur='dot',
                      model=model_adi(bilgi['model']), bilgisayar_kullaniyor=bilgisayar)
        elif calisiyor:
            self.ekle('Codex uygulaması', 'codex', '-', durum, f'Codex uygulaması çalışıyor · {yapilan}', '',
                      olcum.seri_basi, son, None, bilgisayar_kullaniyor=bilgisayar)
        elif uygulama and not canli_oturum_var:
            ilk = min(s.baslangic for s in uygulama)
            self.ekle('Codex uygulaması', 'codex', '-', 'bosta', 'açık; canlı oturum kilidi yok', '', ilk, ilk, None)

    # ---- Antigravity / agy

    def agy(self):
        uygulama = self.turler('agy-uygulama')
        cli = self.turler('agy')
        eklenen = {'antigravity': 0, 'antigravity-cli': 0}
        for kok_ad in eklenen:
            kok = self.ev / '.gemini' / kok_ad
            canli = {f.stem for f in (kok / 'presence').glob('*.lock') if self.kilitli(f)}
            dokumler = {}
            for f in (kok / 'brain').glob('*/.system_generated/logs/transcript.jsonl'):
                oid = f.parents[2].name
                if oid in canli or self.simdi - mtime(f) <= KAPALI_PENCERE_SN:
                    dokumler[oid] = f
            bilgi = agy_bilgi(kok / 'conversation_summaries.db', set(dokumler) | canli)
            surec_var = bool(uygulama if kok_ad == 'antigravity' else cli)
            for oid in set(dokumler) | canli:
                f = dokumler.get(oid)
                o = agy_ozet(f) if f else Ozet()
                baslik, cwd, ajan = bilgi.get(oid, ('', '', ''))
                son = o.zaman or (mtime(f) if f else None)
                yas = self.simdi - son if son else float('inf')
                # uygulama ici alt ajanlar kilit tutmayabilir: yazmaya devam eden dokum canli sayilir
                yasiyor = oid in canli or (kok_ad == 'antigravity' and surec_var and not o.tur_bitti and yas <= BOSTA_SN)
                durum = durum_belirle(yasiyor, yas, o.arac_bekliyor, o.tur_bitti)
                self.ekle(ajan or baslik or Path(cwd).name or oid[:8], 'agy', '-', durum, o.su_an, cwd,
                          iso_epoch(alan(bas_metin(f), 'created_at')) if f else None, son, oid, kaynak=kok_ad,
                          model=dokum_modeli(f, o.model, '"model"', lambda d: d.get('model')) if f else None)
                eklenen[kok_ad] += yasiyor
        if uygulama and not eklenen['antigravity']:
            ilk = min(s.baslangic for s in uygulama)
            self.ekle('Antigravity uygulaması', 'agy', '-', 'bosta', 'açık; canlı konuşma yok', '', ilk, ilk, None)
        for s in cli[eklenen['antigravity-cli']:]:
            self.ekle(f'agy (pid {s.pid})', 'agy', '-', 'calisiyor', 'konuşma eşlenemedi; yalnız süreç',
                      '', s.baslangic, self.simdi, None, pid=s.pid)

    def gemini(self):
        for tur, ad in (('gemini', 'Gemini CLI'), ('gemini-uygulama', 'Gemini masaüstü uygulaması')):
            s = self.turler(tur)
            if s:
                ilk = min(x.baslangic for x in s)
                self.ekle(ad, 'gemini', '-', 'bosta', 'yalnız süreç: açık; ne yaptığı okunamıyor', '', ilk, ilk, None)

    # ---- gorev.py isleri

    def gorevler(self):
        isler = []
        for f in (self.ev / '.claude' / 'gorevler').glob('.calisiyor-*'):
            try:
                _, isci, pid = f.name.split('-', 2)
                pid = int(pid)
                satirlar = bas_metin(f, 2048).splitlines()
                log = Path(satirlar[1].strip())
            except (ValueError, IndexError):
                continue
            s = self.surec.get(pid)
            if not s or 'gorev.py' not in s.komut or (s.baslangic and s.baslangic > mtime(f) + 5):
                continue  # olmus ya da pid'i baskasina gecmis kilit
            m = re.match(r'(.*)-(\d{8}-\d{6})$', log.stem)
            ad = m.group(1) if m else log.stem
            basladi = datetime.strptime(m.group(2), '%Y%m%d-%H%M%S').timestamp() if m else s.baslangic
            bas = bas_metin(log, 65536)
            meta = '"gorev_meta"' in bas
            cwd = alan(bas, 'cwd') if meta else ''
            # tasiyici-<asil pid>: asil gorev.py komutunda --cwd/--tur durur (spec dosyasi okunmaz)
            t = re.search(r'\.tasiyici-(\d+)-', s.komut)
            asil = self.surec.get(int(t.group(1))) if t else s
            komut = asil.komut if asil and 'gorev.py' in asil.komut else ''
            cwd = cwd or arg_degeri(komut, '--cwd')
            sinif = sinif_kaydi(f.parent, log)
            tur = komut_turu(komut) or (sinif.get('tur') if sinif.get('tur') in TURLER else None)
            try:
                ust_dk = int(arg_degeri(komut, '--dakika') or tahmin.VARSAYILAN_UST_DK)
            except ValueError:
                ust_dk = tahmin.VARSAYILAN_UST_DK
            model = model_adi(alan(bas.split('\n', 1)[0], 'model')) if meta else None
            if not model:  # codex/gemini: tasiyici ciktisinin "<isci> / <model> basladi" basligi
                spec = re.search(r'\.tasiyici-\d+-\d+', s.komut)
                if spec:
                    m2 = re.search(r'(?m)^(?:codex|gemini) / (\S+) basladi',
                                   bas_metin(f.parent / (spec.group(0) + '.out'), 8192))
                    model = model_adi(m2.group(1)) if m2 else None
            isler.append({'isci': isci, 'pid': pid, 'ad': ad, 'basladi': basladi, 'cwd': cwd, 'tur': tur, 'model': model,
                          'oturum': alan(bas, 'session_id'), 'son': mtime(log) or basladi, 'log': str(log),
                          'ust_dk': ust_dk, 'mudur': sinif.get('kullanilan') or (alan(bas, 'mudur') if meta else None),
                          'boyut': tahmin.boyut_sinifi(sinif.get('brif_karakter'))})
        return isler

    def gorev_esle(self):
        """Suren gorevleri mevcut kayitlara bagla; baglanamayana kayit ac."""
        for g in self.gorevler():
            arac = {'hesap2': 'claude', 'codex': 'codex', 'gemini': 'gemini', 'neon': 'gemini',
                    'deepseek': 'deepseek'}.get(g['isci'], 'claude')
            altinda = {s.pid for s in self.surec.values() if any(a.pid == g['pid'] for a in self.atalar(s.pid))}
            hedef = None
            for k in self.kayitlar:
                if k.get('ust_oturum') or k['durum'] == 'kapali':
                    continue
                ayni = (g['oturum'] and k['oturum_id'] == g['oturum']) or k.get('pid') in altinda
                if not ayni and arac == 'gemini' and k.get('kaynak') == 'antigravity-cli':
                    ayni = norm_yol(k['proje']) == norm_yol(g['cwd'])
                if ayni:
                    hedef = k
                    break
            if hedef:
                hedef['gorev'] = kisalt(g['ad'])
                hedef['ad'] = kisalt(g['ad'])
                hedef['_gorev_ad'], hedef['_gorev_cwd'] = g['ad'], g['cwd']  # --devam icin ham ad ve tam yol
                hedef['_gorev_tur'] = g['tur']
                hedef['_gorev_ilerleme'] = g
                if not hedef.get('_dokum'):
                    hedef['_dokum'] = g['log']  # gorev.py gunlugu de ayni stream-json: gorev listesi/asama buradan okunur
                if not hedef['model']:
                    hedef['model'], hedef['model_ad'] = g['model'], model_kisa_ad(g['model'])
                if arac == 'gemini':
                    hedef['arac'] = 'gemini'
                for k in self.kayitlar:
                    if hedef['oturum_id'] and k.get('ust_oturum') == hedef['oturum_id']:
                        k['ust_ad'] = hedef['ad']
                continue
            self.ekle(g['ad'], arac, 'hesap2' if g['isci'] == 'hesap2' else '-', 'calisiyor',
                      f"gorev.py işi ({g['isci']}); ara adım okunamıyor", g['cwd'], g['basladi'], g['son'], None,
                      gorev=kisalt(g['ad']), pid=g['pid'], _gorev_ilerleme=g, _dokum=g['log'], _gorev_ad=g['ad'], _gorev_cwd=g['cwd'], _gorev_tur=g['tur'],
                      model=g['model'],
                      **({'etkilesimli': False} if arac == 'claude' else {}))

    def ilerleme_ekle(self):
        """Calisan/bekleyen kayda ilerleme. Ana olcu ADIM: oturum dokumundeki gorev listesi (biten/toplam), alt ajan ve asama.
        Liste yoksa cubuk yok (asama + gecen sure). Sure tahmini yalniz gorev.py isinde ve gecmis verisi varsa, ikincil."""
        gecmis = tahmin.gecmis_oku(self.ev / '.claude' / 'gorevler')
        altlar = {}
        for k in self.kayitlar:
            if k.get('ust_oturum') and k['durum'] in ('calisiyor', 'bekliyor'):
                altlar.setdefault(k['ust_oturum'], []).append(k['ad'])
        for k in self.kayitlar:
            if k.get('ust_oturum') or k['durum'] not in ('calisiyor', 'bekliyor'):
                continue
            g = k.get('_gorev_ilerleme')
            gecen = (max(0, self.simdi - g['basladi']) / 60) if g else k.get('sure_dk')
            if gecen is None:
                continue
            dokum = k.get('_dokum')
            calisan = altlar.get(k.get('oturum_id'), [])
            o = adim.ozet(adim.oku(dokum), len(calisan), calisan) if dokum else None
            if o and o.get('su_an'):
                o['su_an'] = maskele(o['su_an'])
            sure = tahmin.sure_ilerleme(gecen)
            if o and o.get('adim'):
                i = {**o, 'tip': 'adim', 'gecen_dk': sure['gecen_dk'],
                     'metin': f"{o['biten']}/{o['toplam']} · şu an: {o['su_an']}" if o['su_an'] else f"{o['biten']}/{o['toplam']} adım"}
            elif o and (o['asama'] or o['alt_acilan']):
                i = {**o, 'tip': 'asama', 'gecen_dk': sure['gecen_dk'],
                     'metin': f"aşama {o['asama_no'] or 2}/{o['asama_toplam']} · {o['asama'] or 'işçiler'}"}
                i['asama'] = o['asama'] or 'işçiler'
                i['asama_no'] = o['asama_no'] or 2
            else:
                i = sure
            if g:  # sert ust sinir gercek veri; beklenen yalniz gecmis medyani varsa
                i['basladi'], i['ust_dk'] = iso(g['basladi']), g['ust_dk']
                i['bitis_ust'] = iso(g['basladi'] + g['ust_dk'] * 60)
                bek, kaynak, ornek = tahmin.beklenen_sure(gecmis, g['tur'], g['mudur'], g['boyut'], g['ust_dk'])
                if kaynak == 'gecmis' and ornek >= tahmin.EN_AZ_ORNEK:
                    h = tahmin.hesapla(gecen, bek, g['ust_dk'], kaynak, ornek)
                    i['tahmin_dk'] = None if h['asildi'] else h['kalan_dk']
                    i['tahmin_asildi'] = h['asildi']
                    i['bitis_beklenen'] = iso(g['basladi'] + bek * 60)
                    i['sure_metin'] = 'tahmin aşıldı' if h['asildi'] else f"~{h['kalan_dk']} dk"
            k['ilerleme'] = i

    def topla(self, ic=False):
        hatalar = []
        for kaynak in (self.claude, self.codex, self.agy, self.gemini, self.gorev_esle, self.ilerleme_ekle):
            try:
                kaynak()
            except Exception as e:  # bir kaynak bozulursa digerleri yine gorunsun
                hatalar.append(f'{kaynak.__name__}: {type(e).__name__}')
        sira = {'calisiyor': 0, 'bekliyor': 1, 'bosta': 2, 'kapali': 3}
        self.kayitlar.sort(key=lambda k: k['son_etkinlik'] or '', reverse=True)
        kapali, ajanlar = {}, []
        for k in self.kayitlar:
            if k['durum'] == 'kapali' and not k.get('ust_oturum'):
                kapali[k['arac']] = kapali.get(k['arac'], 0) + 1
                if kapali[k['arac']] > KAPALI_TAVAN:
                    continue
            k.pop('kaynak', None)
            k.pop('pid', None)
            ajanlar.append(k)
        ajanlar.sort(key=lambda k: sira[k['durum']])
        ozet = {d: sum(1 for k in ajanlar if k['durum'] == d) for d in sira}
        goruntu = {'zaman': iso(self.simdi), 'ozet': ozet, 'hatalar': hatalar, 'ajanlar': ajanlar}
        return goruntu if ic else disari(goruntu)


def agy_bilgi(db, kimlikler):
    """conversation_summaries: yalniz baslik, calisma klasoru, ajan adi (salt okur)."""
    sonuc = {}
    if not db.is_file() or not kimlikler:
        return sonuc
    try:
        c = sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.2)
        try:
            soru = ('select conversation_id, title, workspace_uris, agent_name from conversation_summaries '
                    'where conversation_id in (%s)' % ','.join('?' * len(kimlikler)))
            for oid, baslik, alanlar, ajan in c.execute(soru, sorted(kimlikler)):
                try:
                    uri = json.loads(alanlar)[0]
                    cwd = os.path.normpath(unquote(re.sub(r'^file:///', '', uri)))
                except (ValueError, IndexError, TypeError):
                    cwd = ''
                sonuc[oid] = (baslik, cwd, ajan)
        finally:
            c.close()
    except sqlite3.Error:
        pass
    return sonuc


def yaz(goruntu, cikti):
    metin = json.dumps(goruntu, ensure_ascii=False, indent=2)
    if not cikti:
        print(metin, flush=True)
        return
    gecici = Path(str(cikti) + '.tmp')
    gecici.write_text(metin, encoding='utf-8')
    try:
        os.replace(gecici, cikti)  # okuyan yarim dosya gormesin
    except PermissionError:
        gecici.unlink(missing_ok=True)  # hedef o an acik; sonraki turda yazilir


def main(argv=None, topla=lambda: Toplayici().topla(), uyu=time.sleep):
    p = argparse.ArgumentParser(description='Yerel ajan ofisi anlık görüntüsü (JSON)')
    p.add_argument('--izle', action='store_true', help='her 3 sn yenile (Ctrl+C ile çık)')
    p.add_argument('--cikti', help='JSON dosyaya yazılır')
    a = p.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        while True:
            yaz(topla(), a.cikti)
            if not a.izle:
                return 0
            uyu(3)
    except KeyboardInterrupt:
        return 0


if __name__ == '__main__':
    sys.exit(main())
