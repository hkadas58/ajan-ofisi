"""kanit/ilerleme-adim.png: karma veriyle 3D kartlar + şema + sağ panel (çubuk, süre, aşım). py -3.14 kanit_ilerleme.py"""
import datetime
import json
import pathlib
import sys
import tempfile

from playwright.sync_api import sync_playwright

import kanit

KOK = pathlib.Path(__file__).resolve().parent


def karma():
    d = kanit.sentetik()
    simdi = datetime.datetime.now().astimezone()
    iso = lambda dk: (simdi + datetime.timedelta(minutes=dk)).isoformat(timespec="seconds")  # noqa: E731

    def adim(biten, toplam, su_an, asama, alt=(0, 0, 0), gecen=12, **ek):
        yuzde = min(95, int(biten / toplam * 100))
        return {"tip": "adim", "biten": biten, "toplam": toplam, "yuzde": yuzde, "su_an": su_an, "asama": asama,
                "alt_acilan": alt[0], "alt_biten": alt[1], "alt_calisan": alt[2], "gecen_dk": int(gecen),
                "metin": f"{biten}/{toplam} · şu an: {su_an}" if su_an else f"{biten}/{toplam} adım", **ek}
    for a in d["ajanlar"]:
        if a["durum"] in ("calisiyor", "bekliyor") and not a.get("ust_oturum"):
            a["ilerleme"] = {"tip": "sure", "gecen_dk": int(a["sure_dk"]), "metin": f"süre: {int(a['sure_dk'])} dk"}
        if a["oturum_id"] == "s-h2":  # gorev.py isi: adim + gecmis medyani + ust sinir
            a["ilerleme"] = adim(3, 7, "kare denetimi", "denetim", (3, 2, 1), a["sure_dk"], ust_dk=90, basladi=iso(-a["sure_dk"]),
                                 bitis_ust=iso(90 - a["sure_dk"]), bitis_beklenen=iso(8), sure_metin="~8 dk", tahmin_asildi=False)
        if a["oturum_id"] == "s-bek2":  # tum adimlar bitmis, is hala suruyor: %95'te durur
            a["ilerleme"] = adim(5, 5, None, "commit/canlı", (2, 2, 0), a["sure_dk"])
        if a["oturum_id"] == "s-ds":  # gorev listesi yok: asama sirasi cubugu (n/5), uydurma sure yok
            a["ilerleme"] = {"tip": "asama", "asama": "test", "asama_no": 3, "gecen_dk": int(a["sure_dk"]),
                             "metin": "aşama 3/5 · test", "alt_acilan": 2, "alt_biten": 0, "alt_calisan": 2}
        if a["oturum_id"] == "s-codex":
            a["ilerleme"] = adim(1, 4, "plan yazılıyor", "plan", gecen=a["sure_dk"])
    return d


def main():
    cikti = KOK / "kanit"
    with tempfile.TemporaryDirectory() as g, sync_playwright() as p:
        sunucu, taban = kanit.sunucu_ac(g)
        try:
            tarayici = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            yollar, hatalar = [], []
            for ad, sorgu, hazir in (("ofis", "?secili=s-h2#ofis", "__hazir"), ("sema", "?secili=s-h2#sema", "__semaHazir")):
                s = tarayici.new_page(viewport={"width": 1600, "height": 1000})
                s.on("pageerror", lambda e: hatalar.append(str(e)))
                kanit.takvim_yolla(s)
                s.route("**/api/durum", lambda y: y.fulfill(content_type="application/json", body=json.dumps(karma())))
                s.route("**/api/belirtec", lambda y: y.fulfill(content_type="application/json",
                                                               body=json.dumps({"belirtec": "x", "komut_acik": False})))
                s.goto(taban + sorgu)
                s.wait_for_function(f"window.{hazir} === true", timeout=60000)
                s.wait_for_timeout(5000)
                n = s.evaluate("document.querySelectorAll('.ilerleme:not([hidden]), .skart .ilerleme').length")
                print(ad, "görünen çubuk:", n, "| panel satırı:", s.evaluate("[...document.querySelectorAll('aside dt')].map(e=>e.textContent).join(',')"))
                yol = pathlib.Path(g) / f"{ad}.png"
                s.screenshot(path=str(yol))
                yollar.append(yol.read_bytes())
                s.close()
            kanit.birlestir(yollar, cikti / "ilerleme-adim.png")
            kanit.birlestir(yollar, cikti / "cubuk-turleri.png")  # adim + asama + akan serit (bekleyen/bosta: serit yok)
            tarayici.close()
        finally:
            sunucu.kill()
    print("sayfa hataları:", hatalar)
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main())
