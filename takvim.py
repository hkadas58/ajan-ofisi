"""Zamanlanmis gorevler panosunun veri katmani: salt okunur, modelsiz, yalniz stdlib.

Hicbir gorev calistirilmaz, degistirilmez, silinmez. Cerez, Local Storage, kimlik ve belirtec dosyalari okunmaz.
"""
import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import toplayici

NE_MAX, BASLIK_MAX = 80, 100
ONBELLEK_SN, PS_SURE_SN, GECMIS_SAAT = 60, 30, 12
GUNLER = ('Pazar', 'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi')  # cron sirasi
AYLAR = ('Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran',
         'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık')


def _kayit(kimlik, baslik, ne, kaynak, **ek):
    k = {'id': kimlik, 'baslik': toplayici.kisalt(baslik, BASLIK_MAX), 'ne': toplayici.kisalt(ne, NE_MAX),
         'kaynak': kaynak, 'arac': 'claude', 'hesap': None, 'model': None, 'mudur': None, 'tekrar': None,
         'sonraki': None, 'son': None, 'sonuc': None, 'etkin': True}
    k.update(ek)
    return k


# ---------------------------------------------------------------- cron

def _alan(metin, alt, ust):
    degerler = set()
    for parca in metin.split(','):
        aralik, _, adim = parca.partition('/')
        n = int(adim) if adim else 1
        if aralik == '*':
            a, b = alt, ust
        elif '-' in aralik:
            a, b = (int(x) for x in aralik.split('-', 1))
        else:
            a = int(aralik)
            b = ust if adim else a
        if n < 1 or a < alt or b > ust or a > b:
            raise ValueError(metin)
        degerler.update(range(a, b + 1, n))
    return degerler


def cron_coz(ifade):
    """(dakika, saat, gun, ay, haftagunu) kumeleri; gecersizse ValueError."""
    p = str(ifade).split()
    if len(p) != 5:
        raise ValueError(ifade)
    dk, sa, gun, ay = (_alan(m, a, u) for m, (a, u) in zip(p, ((0, 59), (0, 23), (1, 31), (1, 12))))
    return dk, sa, gun, ay, {g % 7 for g in _alan(p[4], 0, 7)}


def cron_sonraki(ifade, simdi):
    """simdi'den sonraki ilk calisma (simdi ile ayni saat dilimi bicimi); yoksa None."""
    try:
        dk, sa, gun, ay, hg = cron_coz(ifade)
    except ValueError:
        return None
    p = str(ifade).split()
    gun_serbest, hg_serbest = p[2].startswith('*'), p[4].startswith('*')
    yerel = simdi.astimezone().replace(tzinfo=None)
    for i in range(366 * 5):
        d = yerel.date() + timedelta(days=i)
        g_uyar, h_uyar = d.day in gun, d.isoweekday() % 7 in hg
        # ikisi de kisitliysa cron VEYA uygular
        gun_uyar = (g_uyar and h_uyar) if (gun_serbest or hg_serbest) else (g_uyar or h_uyar)
        if d.month not in ay or not gun_uyar:
            continue
        for s in sorted(sa):
            for m in sorted(dk):
                t = datetime(d.year, d.month, d.day, s, m)
                if t > yerel:
                    return t.astimezone()
    return None


def cron_turkce(ifade):
    try:
        dk, sa, gun, ay, hg = cron_coz(ifade)
    except ValueError:
        return f'cron: {ifade}'
    m, s, g, a, h = str(ifade).split()
    tum_gun = g == a == h == '*'
    if tum_gun:
        if m == s == '*':
            return 'her dakika'
        if s == '*' and re.fullmatch(r'\*/\d+', m):
            return f'{m[2:]} dakikada bir'
        if s == '*' and m.isdigit():
            return 'her saat başı' if int(m) == 0 else f'her saat :{int(m):02d}'
        if re.fullmatch(r'\*/\d+', s) and m.isdigit():
            return f'{s[2:]} saatte bir' + (f' (:{int(m):02d})' if int(m) else '')
    if len(dk) != 1 or len(sa) > 4:
        return f'cron: {ifade}'
    saatler = ', '.join(f'{x:02d}:{min(dk):02d}' for x in sorted(sa))
    if tum_gun:
        return f'her gün {saatler}'
    if g == a == '*':
        if hg == {1, 2, 3, 4, 5}:
            return f'hafta içi {saatler}'
        if hg == {0, 6}:
            return f'hafta sonu {saatler}'
        adlar = ', '.join(GUNLER[x] for x in sorted(hg, key=lambda x: (x - 1) % 7))
        return f'her {adlar} {saatler}'
    if h == '*' and g.isdigit():
        if a == '*':
            return f'her ayın {int(g)}. günü {saatler}'
        if a.isdigit():
            return f'her yıl {int(g)} {AYLAR[int(a) - 1]} {saatler}'
    return f'cron: {ifade}'


# ---------------------------------------------------------------- Claude zamanlanmis gorevleri

def skill_coz(metin):
    """SKILL.md -> (ad, aciklama, govde)."""
    m = re.match(r'\ufeff?---\s*\n(.*?)\n---[ \t]*\n?(.*)', metin.replace('\r\n', '\n'), re.S)
    if not m:
        baslik = re.search(r'^#+\s*(.+)$', metin, re.M)
        return (baslik.group(1).strip() if baslik else ''), '', metin
    bas = dict(re.findall(r'^(name|description):[ \t]*(.*)$', m.group(1), re.M))
    return bas.get('name', '').strip(' "\''), bas.get('description', '').strip(' "\''), m.group(2)


def calistiran(metin):
    """Komut metninden (SKILL.md govdesi, surec satiri) arac/hesap/model/mudur."""
    def bayrak(ad):
        m = re.search(r'--%s[ =]+["\']?([A-Za-z][\w.\-]{0,30})' % ad, metin)
        return m.group(1) if m else None

    isci = bayrak('isci')
    gorev = bool(re.search(r"""gorev\.py\\?["']?\s+--""", metin))  # yalniz anilmasi degil, cagrilmasi
    arac = 'codex' if isci == 'codex' or re.search(r'\bcodex(\.exe)?\s+exec\b', metin) else 'claude'
    return {'arac': arac, 'hesap': 'hesap2' if gorev and isci in (None, 'hesap2') else None,
            'model': bayrak('model') if gorev or arac == 'codex' else None,
            'mudur': bayrak('mudur') if gorev else None}


def _veri_kokleri(ev):
    yerel = ev / 'AppData' / 'Local'
    adaylar = [ev / 'AppData' / 'Roaming' / 'Claude', *yerel.glob('Claude-Data/*'),
               *yerel.glob('Packages/Claude_*/LocalCache/Roaming/Claude')]
    gorulen = {}
    for a in adaylar:
        try:
            gorulen.setdefault(os.path.normcase(a.resolve()), a)
        except OSError:
            pass
    return list(gorulen.values())


def _epoch(v):
    """Uygulama zamani: milisaniye sayisi ya da ISO metni."""
    if isinstance(v, bool) or v in (None, ''):
        return None
    if isinstance(v, (int, float)) or str(v).isdigit():
        return float(v) / 1000
    return toplayici.iso_epoch(v)


def _zaman(epoch):
    try:
        return toplayici.iso(epoch)
    except (OverflowError, OSError, ValueError):
        return None


def claude_gorevleri(ev, simdi, hatalar):
    ev = Path(ev)
    klasorler = [(hesap, ev / klasor / 'scheduled-tasks') for hesap, klasor in toplayici.HESAPLAR]
    ham = {}
    for kok in _veri_kokleri(ev):
        for f in kok.glob('claude-code-sessions/*/*/scheduled-tasks.json'):
            liste = toplayici.json_oku(f).get('scheduledTasks')
            if not isinstance(liste, list):
                hatalar.append('claude: scheduled-tasks.json okunamadı')
                continue
            zaman = toplayici.mtime(f)
            for g in liste:
                if not isinstance(g, dict) or not g.get('id'):
                    continue
                anahtar = (f.parent.parent.name, str(g['id']))
                if anahtar not in ham or zaman > ham[anahtar][0]:
                    ham[anahtar] = (zaman, g)

    kayitlar, kullanilan = [], set()
    for (hesap_no, kimlik), (_, g) in ham.items():
        dosya = Path(str(g.get('filePath') or ''))
        # JSON'daki yol yalniz bilinen gorev klasorlerinin icindeyse okunur
        if not (dosya.name == 'SKILL.md' and '..' not in dosya.parts
                and any(dosya.is_relative_to(k) for _, k in klasorler)):
            dosya = klasorler[0][1] / Path(kimlik).name / 'SKILL.md'
        kullanilan.add(os.path.normcase(dosya))
        ad, aciklama, govde = skill_coz(toplayici.bas_metin(dosya))
        etkin = g.get('enabled') is True
        son, bir_kez = _epoch(g.get('lastRunAt')), _epoch(g.get('fireAt'))
        cron = g.get('cronExpression')
        tekrar, sonraki = None, None
        if cron:
            tekrar = cron_turkce(cron)
            t = cron_sonraki(cron, simdi) if etkin else None
            sonraki = t.isoformat(timespec='seconds') if t else None
        elif bir_kez:
            tekrar = 'bir kez'
            if etkin and not (son and son >= bir_kez):
                sonraki = _zaman(bir_kez)
        kayitlar.append(_kayit(f'claude:{hesap_no[:8]}:{kimlik}', g.get('displayName') or ad or kimlik,
                               aciklama, 'claude', tekrar=tekrar, sonraki=sonraki, son=_zaman(son),
                               etkin=etkin, **calistiran(govde)))

    # Kayit dosyasi hic bulunamayan klasor: yalniz SKILL.md basligi. Kaydi olan klasordeki
    # artik SKILL.md'ler silinmis gorevlerdir, listelenmez.
    for hesap, klasor in klasorler:
        dosyalar = sorted(klasor.glob('*/SKILL.md'))
        if any(os.path.normcase(d) in kullanilan for d in dosyalar):
            continue
        for dosya in dosyalar:
            ad, aciklama, govde = skill_coz(toplayici.bas_metin(dosya))
            ek = calistiran(govde)
            ek['hesap'] = ek['hesap'] or hesap
            kayitlar.append(_kayit(f'claude:{hesap}:{dosya.parent.name}', ad or dosya.parent.name, aciklama,
                                   'claude', tekrar='saat bilinmiyor', **ek))
    return kayitlar


# ---------------------------------------------------------------- PowerShell (salt okur)

PS_GOREVLER = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$l = @(foreach($t in Get-ScheduledTask -TaskPath '\'){
  if($t.TaskPath -ne '\'){ continue }
  $i = $null; try { $i = $t | Get-ScheduledTaskInfo } catch {}
  [pscustomobject]@{
    ad=$t.TaskName; durum=[string]$t.State; yazar=$t.Author; aciklama=$t.Description
    eylemler=@($t.Actions | ForEach-Object { @{exe=$_.Execute; arg=$_.Arguments} })
    tetikler=@($t.Triggers | ForEach-Object { @{tur=$_.CimClass.CimClassName; bas=$_.StartBoundary; etkin=$_.Enabled
      gunAra=$_.DaysInterval; haftaAra=$_.WeeksInterval; gunler=$_.DaysOfWeek; aralik=$_.Repetition.Interval} })
    son=$(if($i -and $i.LastRunTime){$i.LastRunTime.ToString('o')})
    sonraki=$(if($i -and $i.NextRunTime){$i.NextRunTime.ToString('o')})
    kod=$(if($i){$i.LastTaskResult})
  }
})
ConvertTo-Json -InputObject $l -Depth 5 -Compress
"""

PS_SURECLER = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$l = @(Get-CimInstance Win32_Process -Filter "Name='bash.exe' or Name='sh.exe' or Name='powershell.exe' or Name='pwsh.exe' or Name='cmd.exe'" |
  Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match 'sleep' } |
  ForEach-Object { @{pid=$_.ProcessId; komut=$_.CommandLine; bas=$(if($_.CreationDate){$_.CreationDate.ToString('o')})} })
ConvertTo-Json -InputObject $l -Depth 3 -Compress
"""


def ps_calistir(betik):
    """PowerShell ciktisindaki JSON listesi; pencere acilmaz, kabuk kullanilmaz."""
    # -Command icindeki cift tirnak komut satiri kacisina takilmasin diye -EncodedCommand
    r = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand',
                        base64.b64encode(betik.encode('utf-16-le')).decode('ascii')],
                       capture_output=True, timeout=PS_SURE_SN, shell=False, stdin=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if r.returncode:
        raise OSError(f'powershell çıkış kodu {r.returncode}')
    veri = json.loads(r.stdout.decode('utf-8-sig', 'replace') or '[]')
    return veri if isinstance(veri, list) else [veri]


# ---------------------------------------------------------------- Windows Gorev Zamanlayici

_URETICI_AD = re.compile(r'(?i)updat|\b(onedrive|opera|nvidia|google|ubisoft|asus|adobe|microsoft|mozilla|firefox|brave)'
                         r'|^NvDriver|^MicrosoftEdge|^CCleaner')
_URETICI_YAZAR = re.compile(r'(?i)\b(microsoft|nvidia|google|asustek|asus|ubisoft|adobe|intel|opera|mozilla|'
                            r'advanced micro devices|realtek)\b')
_URETICI_EXE = re.compile(r'(?i)updat|onedrive|^nvcontainer|platform_experience_helper')
_BETIK = re.compile(r'(?i)([\w.\-]+\.(?:pyw|py|ps1|bat|cmd|vbs|mjs|js|sh))(?![\w.])')


def _exe_adi(yol):
    return re.split(r'[\\/]', str(yol or '').strip().strip('"'))[-1]


def uretici_mi(g):
    exeler = [_exe_adi(e.get('exe')) for e in g.get('eylemler') or []]
    return bool(_URETICI_AD.search(str(g.get('ad') or '')) or _URETICI_YAZAR.search(str(g.get('yazar') or ''))
                or any(_URETICI_EXE.search(e) for e in exeler))


def betik_adi(eylemler):
    """Komuttan yalniz betik (yoksa program) adi; arguman disari cikmaz."""
    for e in eylemler or []:
        m = _BETIK.search(f"{e.get('exe') or ''} {e.get('arg') or ''}")
        if m:
            return m.group(1)
    return next((_exe_adi(e.get('exe')) for e in eylemler or [] if e.get('exe')), '')


def _tarih(metin):
    """ISO metni -> yerel ISO; Gorev Zamanlayici'nin 'hic' degeri (1999) None."""
    t = toplayici.iso_epoch(metin) if metin else None
    return _zaman(t) if t and t > 978307200 else None


def _sure_turkce(iso_sure):
    m = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?)?', str(iso_sure or ''))
    if not m or not any(m.groups()):
        return None
    g, s, d = (int(x or 0) for x in m.groups())
    parca = [f'{n} {ad}' for n, ad in ((g, 'gün'), (s, 'saat'), (d, 'dakika')) if n]
    if len(parca) != 1:
        return ' '.join(parca) + ' arayla'
    return f'{g} günde bir' if g else f'{s} saatte bir' if s else f'{d} dakikada bir'


def tetik_turkce(t):
    tur = str(t.get('tur') or '')
    tekrar = _sure_turkce(t.get('aralik'))
    if tekrar:
        return tekrar
    m = re.search(r'T(\d\d:\d\d)', str(t.get('bas') or ''))
    saat = f' {m.group(1)}' if m else ''
    if 'Daily' in tur:
        n = t.get('gunAra') or 1
        return ('her gün' if n == 1 else f'{n} günde bir') + saat
    if 'Weekly' in tur:
        maske = int(t.get('gunler') or 0)
        gunler = ', '.join(GUNLER[i % 7] for i in range(1, 8) if maske & (1 << (i % 7)))
        n = t.get('haftaAra') or 1
        if maske == 62 and n == 1:
            return 'hafta içi' + saat
        return (f'her {gunler}' if n == 1 else f'{n} haftada bir {gunler}') + saat
    if 'Monthly' in tur:
        return 'aylık' + saat
    if 'TimeTrigger' in tur:
        return 'bir kez'
    if 'Logon' in tur:
        return 'oturum açılınca'
    if 'Boot' in tur:
        return 'bilgisayar açılınca'
    return None


def _sonuc(kod):
    if kod is None or kod in (267008, 267011, 267045):  # hazir / hic calismadi / kuyrukta
        return None
    if kod == 267009:
        return 'çalışıyor'
    return 'başarılı' if kod == 0 else f'hata (kod {kod})'


def windows_gorevleri(liste):
    kayitlar = []
    for g in liste:
        if not isinstance(g, dict) or not g.get('ad') or uretici_mi(g):
            continue
        eylemler = g.get('eylemler') or []
        betik = betik_adi(eylemler)
        aciklama = str(g.get('aciklama') or '').strip()
        exe = _exe_adi(eylemler[0].get('exe') if eylemler else '').lower().removesuffix('.exe')
        tekrarlar = []
        for t in g.get('tetikler') or []:
            metin = tetik_turkce(t) if t.get('etkin') is not False else None
            if metin and metin not in tekrarlar:
                tekrarlar.append(metin)
        etkin = g.get('durum') != 'Disabled'
        son = _tarih(g.get('son'))
        kayitlar.append(_kayit(
            f"windows:{g['ad']}", g['ad'], f'{betik} · {aciklama}' if betik and aciklama else betik or aciklama,
            'windows', arac=exe if exe in ('claude', 'codex') else 'otomasyon',
            tekrar=toplayici.kisalt('; '.join(tekrarlar), NE_MAX) or None,
            sonraki=_tarih(g.get('sonraki')) if etkin else None, son=son,
            sonuc=_sonuc(g.get('kod')) if son else None, etkin=etkin))
    return kayitlar


# ---------------------------------------------------------------- saat bekleyen arka plan betikleri

_UYKU = re.compile(r'(?i)\bstart-sleep\b|\bsleep\s+["\']?[\d$(]')
_HEDEF = [
    # until [ $(date +%H%M) -ge 2320 ]
    re.compile(r'date \+%H:?%M[^;\n]{0,12}?(?:-ge|-gt|-lt|-le|<|>|>=)\s*\\?["\']?(?P<s>[0-2]\d):?(?P<d>[0-5]\d)(?!\d)'),
    # date -d "2026-12-09 23:20" +%s   /   Get-Date '23:20'
    re.compile(r'(?i)(?:\bdate\s+(?:-d|--date)|\bget-date(?:\s+-date)?)[ =]*\\*["\']'
               r'(?:(?P<t>\d{4}-\d\d-\d\d)[ T]|(?P<y>tomorrow )|today )?(?P<s>[0-2]?\d):(?P<d>[0-5]\d)'),
]


def bekleyen_coz(komut, basladi, simdi):
    """Surec komut satirindan (betik adi, hedef zaman); ikisi de acikca okunamiyorsa None."""
    if not _UYKU.search(komut):
        return None
    for kalip in _HEDEF:
        m = kalip.search(komut)
        if not m:
            continue
        betikler = _BETIK.findall(komut[m.end():])  # beklemeden SONRA calisacak betik
        if not betikler:
            return None
        g = m.groupdict()
        try:
            gun = datetime.fromisoformat(g['t']).date() if g.get('t') else basladi.astimezone().date()
            hedef = datetime(gun.year, gun.month, gun.day, int(g['s']), int(g['d'])).astimezone()
        except ValueError:
            return None
        if g.get('y') or (not g.get('t') and hedef < basladi):
            hedef += timedelta(days=1)
        if hedef <= simdi:  # bekleme bitmis
            return None
        return ('gorev.py' if 'gorev.py' in betikler else betikler[0]), hedef
    return None


def bekleyen_isler(surecler, simdi):
    kayitlar = {}
    for s in surecler:
        komut = str(s.get('komut') or '')
        t = toplayici.iso_epoch(s.get('bas')) if s.get('bas') else None
        bulunan = bekleyen_coz(komut, datetime.fromtimestamp(t).astimezone() if t else simdi, simdi)
        if not bulunan:
            continue
        betik, hedef = bulunan
        ek = calistiran(komut)
        if betik != 'gorev.py' and ek['arac'] != 'codex':
            ek['arac'] = 'otomasyon'
        kimlik = f'bekleyen:{betik}:{hedef:%Y%m%d%H%M}'  # ic ice kabuklar tek kayit
        kayitlar[kimlik] = _kayit(kimlik, betik, f'{hedef:%H:%M} saatini bekliyor, sonra {betik} çalışacak',
                                  'bekleyen', tekrar='bir kez', sonraki=hedef.isoformat(timespec='seconds'), **ek)
    return list(kayitlar.values())


# ---------------------------------------------------------------- birlestirme

def _an(iso_metin):
    return datetime.fromisoformat(iso_metin) if iso_metin else None


def sirala(kayitlar):
    return sorted(kayitlar, key=lambda k: (k['sonraki'] is None,
                                           _an(k['sonraki']).timestamp() if k['sonraki'] else 0,
                                           k['baslik'].casefold()))


def yaklasan(kayitlar, simdi, saat=24):
    """Onumuzdeki `saat` icinde calisacaklar ve son 12 saatte calisanlar (ya da vakti kacanlar)."""
    alt, ust = simdi - timedelta(hours=GECMIS_SAAT), simdi + timedelta(hours=saat)
    sonuc = []
    for k in kayitlar:
        sonraki, son = _an(k.get('sonraki')), _an(k.get('son'))
        if (k.get('etkin') and sonraki and alt <= sonraki <= ust) or (son and alt <= son <= simdi):
            sonuc.append(k)
    return sonuc


def topla(ev=None, simdi=None, ps=ps_calistir):
    ev = Path(ev) if ev else Path.home()
    simdi = simdi or datetime.now().astimezone()
    hatalar, kayitlar = [], []
    for ad, uret in (('claude', lambda: claude_gorevleri(ev, simdi, hatalar)),
                     ('windows', lambda: windows_gorevleri(ps(PS_GOREVLER))),
                     ('bekleyen', lambda: bekleyen_isler(ps(PS_SURECLER), simdi))):
        try:
            kayitlar += uret()
        except Exception as e:  # bir kaynak patlarsa digerleri gorunsun; ham hata metni disari cikmaz
            hatalar.append(f'{ad}: {type(e).__name__}')
    return {'zaman': simdi.isoformat(timespec='seconds'), 'kayitlar': sirala(kayitlar), 'hatalar': hatalar}


class Takvim:
    """Pahali sorgulari onbellekler; yalniz /api/takvim istegini bekletir, ana yoklamayi degil."""

    def __init__(self, uret=topla, saat=time.monotonic, omur=ONBELLEK_SN):
        self.uret, self.saat, self.omur = uret, saat, omur
        self.kilit = threading.Lock()
        self.veri, self.alindi = None, 0.0

    def al(self):
        with self.kilit:  # es zamanli istekler tek sorgu yapar
            if self.veri is None or self.saat() - self.alindi >= self.omur:
                self.veri = self.uret()
                self.alindi = self.saat()
            return self.veri


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(topla(), ensure_ascii=False, indent=1))
