"""kanit/balon-cubuk.png: 3D ofiste balon altı adım çubuğu (tam/kısa/çubuksuz) + çakışma ve kesilme ölçümü. py -3.14 kanit_balon.py"""
import json
import pathlib
import sys
import tempfile

from playwright.sync_api import sync_playwright

import kanit
import kanit_ilerleme

KOK = pathlib.Path(__file__).resolve().parent
OLC = """() => [...document.querySelectorAll('.etiket:not([hidden])')].map(e => {
  const r = e.getBoundingClientRect(), s = e.querySelector('.iler-satir'), q = s && !s.hidden ? s.getBoundingClientRect() : null;
  const alt = e.querySelector('.alt'), a = alt && getComputedStyle(alt).display !== 'none' ? alt.getBoundingClientRect() : null;
  return {ad: e.querySelector('.ad')?.textContent, sinif: e.className, x0: r.left, y0: r.top, x1: r.right, y1: r.bottom,
    cubuk: !!q, tasma: q ? (q.bottom > r.bottom + 0.5 || q.right > r.right + 0.5) : false,
    ustuste: q && a ? q.top < a.bottom - 0.5 : false, yazi: e.querySelector('.iler-yazi')?.textContent || ''};
})"""


def main():
    veri = kanit_ilerleme.karma()
    for a in veri["ajanlar"]:  # kısa balonda da çubuk görünsün: sıkışık balonlardan birine görev listesi ver
        if "kaynak taraması" in json.dumps(a, ensure_ascii=False):
            a["ilerleme"] = {"tip": "adim", "biten": 2, "toplam": 6, "yuzde": 33, "su_an": "kaynakları tara", "asama": "işçiler",
                             "metin": "2/6 · şu an: kaynakları tara", "alt_acilan": 0, "alt_biten": 0, "alt_calisan": 0, "gecen_dk": 5}
    with tempfile.TemporaryDirectory() as g, sync_playwright() as p:
        sunucu, taban = kanit.sunucu_ac(g)
        try:
            t = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            hatalar = []
            for ad, vp in (("balon-cubuk", (1600, 1000)),):
                s = t.new_page(viewport={"width": vp[0], "height": vp[1]})
                s.on("pageerror", lambda e: hatalar.append(str(e)))
                kanit.takvim_yolla(s)
                s.route("**/api/durum", lambda y: y.fulfill(content_type="application/json", body=json.dumps(veri)))
                s.route("**/api/belirtec", lambda y: y.fulfill(content_type="application/json", body=json.dumps({"belirtec": "x", "komut_acik": False})))
                s.goto(taban + "#ofis")
                s.wait_for_function("window.__hazir === true", timeout=60000)
                s.wait_for_timeout(5000)
                o = s.evaluate(OLC)
                for e in o:
                    print(e["ad"], "|", e["sinif"], "| çubuk:", e["cubuk"], "| yazı:", e["yazi"], "| taşma:", e["tasma"], "| üstüste:", e["ustuste"])
                cak = [(a["ad"], b["ad"]) for i, a in enumerate(o) for b in o[i + 1:]
                       if a["x0"] < b["x1"] and b["x0"] < a["x1"] and a["y0"] < b["y1"] and b["y0"] < a["y1"]]
                print("çakışan balon çiftleri:", cak, "| tasma/üstüste:", [e["ad"] for e in o if e["tasma"] or e["ustuste"]])
                s.screenshot(path=str(KOK / "kanit" / f"{ad}.png"))
                s.close()
            t.close()
        finally:
            sunucu.kill()
    print("sayfa hataları:", hatalar)
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main())
