"""ajan-ofisi.ico uretir, masaustune "Codemr Süper Ajans.lnk" koyar, eski "Ajan Ofisi.lnk"yi kaldirir. py -3.14 kisayol_kur.py"""
import json
import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

PROJE = Path(__file__).resolve().parent
IKON = PROJE / 'ajan-ofisi.ico'
BOYLAR = (16, 32, 48, 256)
AD, ESKI_AD = 'Codemr Süper Ajans', 'Ajan Ofisi'


def piksel(x, y):
    """0..1 koordinatta renk: koyu yuvarlak kare, uc ajan (bas + govde), masa."""
    dx, dy = max(abs(x - .5) - .30, 0), max(abs(y - .5) - .30, 0)
    if dx * dx + dy * dy > .19 ** 2:
        return (0, 0, 0, 0)
    for mx, my, renk in ((.24, .46, (95, 211, 141)), (.50, .36, (255, 196, 61)), (.76, .46, (94, 177, 255))):
        if (x - mx) ** 2 + (y - my) ** 2 <= .095 ** 2:
            return (*renk, 255)
        if my + .11 <= y <= .70 and (x - mx) ** 2 / .12 ** 2 + (y - .70) ** 2 / (.70 - my - .11) ** 2 <= 1:
            return (*renk, 255)
    if .10 <= x <= .90 and .70 <= y <= .77:
        return (232, 236, 244, 255)
    return (32, 40, 62, 255)


def png(boy):
    n = 3 if boy < 256 else 2  # kenar yumusatma icin alt ornek
    satirlar = bytearray()
    for j in range(boy):
        satirlar.append(0)
        for i in range(boy):
            ornek = [piksel((i + (a + .5) / n) / boy, (j + (b + .5) / n) / boy) for a in range(n) for b in range(n)]
            alfa = sum(o[3] for o in ornek)
            satirlar += bytes(round(sum(o[k] * o[3] for o in ornek) / alfa) if alfa else 0 for k in range(3))
            satirlar.append(round(alfa / len(ornek)))

    def parca(tur, veri):
        return struct.pack('>I', len(veri)) + tur + veri + struct.pack('>I', zlib.crc32(tur + veri))

    return (b'\x89PNG\r\n\x1a\n' + parca(b'IHDR', struct.pack('>IIBBBBB', boy, boy, 8, 6, 0, 0, 0))
            + parca(b'IDAT', zlib.compress(bytes(satirlar), 9)) + parca(b'IEND', b''))


def ico(boylar=BOYLAR):
    resimler = [png(b) for b in boylar]
    veri = struct.pack('<HHH', 0, 1, len(boylar))
    konum = 6 + 16 * len(boylar)
    for boy, r in zip(boylar, resimler):
        veri += struct.pack('<BBBBHHII', boy % 256, boy % 256, 0, 0, 1, 32, len(r), konum)
        konum += len(r)
    return veri + b''.join(resimler)


# Yollar ortam degiskeniyle gecer; tirnak ve Turkce karakter sorunu olmaz. Yazdiktan sonra geri okur.
BETIK = r'''
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$masaustu = [Environment]::GetFolderPath('Desktop')
$yol = Join-Path $masaustu "$env:AO_AD.lnk"
$kabuk = New-Object -ComObject WScript.Shell
$k = $kabuk.CreateShortcut($yol)
$k.TargetPath = $env:AO_HEDEF
$k.Arguments = $env:AO_ARG
$k.WorkingDirectory = $env:AO_KLASOR
$k.IconLocation = "$env:AO_IKON,0"
$k.Description = $env:AO_AD
$k.Save()
$eski = Join-Path $masaustu "$env:AO_ESKI.lnk"
if (Test-Path -LiteralPath $eski) { Remove-Item -LiteralPath $eski }
$o = $kabuk.CreateShortcut($yol)
@{yol=$yol; hedef=$o.TargetPath; arguman=$o.Arguments; klasor=$o.WorkingDirectory; ikon=$o.IconLocation} | ConvertTo-Json -Compress
'''


def main():
    pythonw = Path(sys.executable).with_name('pythonw.exe')
    if sys.version_info[:2] != (3, 14) or not pythonw.is_file():
        print('Python 3.14 ile çalıştırın: py -3.14 kisayol_kur.py')
        return 1
    IKON.write_bytes(ico())
    istenen = {'hedef': str(pythonw), 'arguman': f'"{PROJE / "sunucu.py"}" --ac',
               'klasor': str(PROJE), 'ikon': f'{IKON},0'}
    ortam = {**os.environ, 'AO_HEDEF': istenen['hedef'], 'AO_ARG': istenen['arguman'],
             'AO_KLASOR': istenen['klasor'], 'AO_IKON': str(IKON), 'AO_AD': AD, 'AO_ESKI': ESKI_AD}
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', BETIK],
                       env=ortam, capture_output=True, timeout=30)
    if r.returncode:
        print(r.stderr.decode('utf-8', 'replace'))
        return 1
    okunan = json.loads(r.stdout.decode('utf-8-sig'))
    print(json.dumps(okunan, ensure_ascii=False, indent=2))
    farkli = [a for a, d in istenen.items() if os.path.normcase(okunan[a]) != os.path.normcase(d)]
    print('UYUŞMAYAN: ' + ', '.join(farkli) if farkli else 'doğrulandı')
    return 1 if farkli else 0


if __name__ == '__main__':
    sys.exit(main())
