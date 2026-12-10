"""Canlı ofisin kanıt kareleri: py -3.14 kanit.py [taban_url] [cikti_klasoru]"""
import datetime
import base64
import io
import json
import math
import os
import pathlib
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

KOK = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(KOK))
from toplayici import model_kisa_ad  # noqa: E402

JS = """() => {
  const r = e => { const b = e.getBoundingClientRect(); return {x0:b.left,y0:b.top,x1:b.right,y1:b.bottom}; };
  const kes = (a,b) => a.x0 < b.x1-.5 && b.x0 < a.x1-.5 && a.y0 < b.y1-.5 && b.y0 < a.y1-.5;
  const gorunur = s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length);
  const etiket = gorunur('.etiket').map(e => ({ad:'etiket ' + e.querySelector('.ad').textContent, ...r(e)}));
  const ek = gorunur('.tabela,.fazla,.soru,.zzz,header > *,.mudur-kart,#amblem-lejant,.danisman-kart,.bekleme-etiket,.bekleme-tabela,.bekleme-fazla')
    .map(e => ({ad:e.id || e.className || e.tagName, ...r(e)}));
  const rozet = gorunur('.amblem').map(e => ({ad:'rozet ' + e.dataset.id.slice(0,8), ...r(e)}));
  const mas = [...window.__maskotlar(), ...window.__bekleyenler()].map(m => ({...m, ad:'maskot ' + m.ad.slice(0,12)}));
  const cakisma = [], tasma = [];
  const hepsi = [...etiket, ...ek];
  hepsi.forEach((a,i) => {
    hepsi.slice(i+1).forEach(b => { if (kes(a,b)) cakisma.push(`${a.ad} x ${b.ad}`); });
    mas.forEach(m => { if (kes(a,m)) cakisma.push(`${a.ad} x ${m.ad}`); });
  });
  // amblem rozeti kendi maskotunun başına değer; kart, tabela ve diğer rozetlerle çakışamaz
  rozet.forEach((a,i) => [...hepsi, ...rozet.slice(i+1)].forEach(b => { if (kes(a,b)) cakisma.push(`${a.ad} x ${b.ad}`); }));
  // model etiketi: kart, tabela, her rozet ve diğer etiketlerle çakışamaz
  const model = gorunur('.model-etiketi').map(e => ({ad:'model ' + e.textContent + ' ' + e.dataset.id.slice(0,8), ...r(e)}));
  model.forEach((a,i) => [...hepsi, ...rozet, ...model.slice(i+1)].forEach(b => { if (kes(a,b)) cakisma.push(`${a.ad} x ${b.ad}`); }));
  const sahne = r(document.getElementById('sahne'));
  [...hepsi, ...mas, ...rozet, ...model].forEach(a => {
    if (a.x0 < sahne.x0-1 || a.y0 < sahne.y0-1 || a.x1 > sahne.x1+1 || a.y1 > sahne.y1+1) tasma.push(a.ad);
  });
  const aygit = [...window.__maskotlar(), ...window.__monitorlar()];
  const baskasi = [], tamsiz = [];
  gorunur('.etiket').forEach(e => aygit.forEach(m => {
    if (m.ad !== e.dataset.id && kes(r(e), m)) baskasi.push(`kart ${e.querySelector('.ad').textContent} x başka masa ${m.ad.slice(0,8)}`);
  }));
  const eksik = [];
  window.__modeller().forEach(k => {
    const e = document.querySelector(`.model-etiketi[data-id="${CSS.escape(k)}"]`);
    if (!e || !e.getClientRects().length || !e.title) eksik.push('model etiketi yok ' + k.slice(0,8));
  });
  window.__maskotlar().forEach(m => {
    if (!rozet.some(x => x.ad === 'rozet ' + m.ad.slice(0,8))) eksik.push('rozetsiz maskot ' + m.ad.slice(0,8));
  });
  if (!gorunur('.mudur-kart').length) eksik.push('müdür kartı yok');
  if (!gorunur('.danisman-kart').length) eksik.push('danışman kartı yok');
  const bk = window.__bekleme();
  if (gorunur('.bekleme-etiket').length !== bk.koltuk) eksik.push(`bekleme etiketi ${gorunur('.bekleme-etiket').length}/${bk.koltuk}`);
  if (bk.toplam > bk.koltuk && gorunur('.bekleme-fazla')[0]?.textContent !== `+${bk.toplam - bk.koltuk}`) eksik.push('bekleme +N yok');
  if (!gorunur('.bekleme-tabela').length) eksik.push('bekleme odası tabelası yok');
  if (document.title !== 'Codemr Süper Ajans') eksik.push('sayfa adı yanlış');
  if (window.__sayilar().dinlenme && !gorunur('.zzz').length) eksik.push('boşta var ama uyuyan (Zzz) görünmüyor');
  if (gorunur('#amblem-lejant canvas').length < 5) eksik.push('lejant eksik');
  if (gorunur('#amblem-lejant .ek').length < 3) eksik.push('lejant: ok / çip / soru işareti eksik');
  gorunur('.amblem .iki').forEach(e => [...hepsi, ...model].forEach(b => { if (kes(r(e), b)) cakisma.push(`2 işareti ${e.parentElement.dataset.id.slice(0,8)} x ${b.ad}`); }));
  // Hesap 2 işareti her rozette en az 12 px
  gorunur('.amblem .iki, #amblem-lejant .iki').forEach(e => { const q = r(e);
    if (Math.min(q.x1-q.x0, q.y1-q.y0) < 12) eksik.push(`H2 işareti ${Math.round(q.x1-q.x0)}px`); });
  // Boşta: görünen koltuk + pul + müdür + alt ajan = üst şerit; pul gerekiyorsa ekranda
  const bo = window.__bosta(), pul = document.querySelector('.fazla');
  if (bo.gorunen + bo.n + bo.mudur + bo.alt + bo.danisman !== bo.bar) eksik.push(`boşta toplamı tutmuyor: ${JSON.stringify(bo)}`);
  if (bo.n > 0) {
    const q = pul.getClientRects().length ? r(pul) : null, sh = r(document.getElementById('sahne'));
    if (!q || q.x0 < sh.x0 || q.y0 < sh.y0 || q.x1 > sh.x1 || q.y1 > sh.y1 || bo.pul !== '+' + bo.n) eksik.push(`+${bo.n} pulu ekranda değil`);
  }
  if (bo.bar !== bo.kose && !/müdürde|alt ajan|köşede|biten danışma/.test(bo.ayrinti)) eksik.push('şerit dökümü yok');
  const ipucu = document.querySelector('.ipucu-satiri');
  if (ipucu && r(ipucu).y1 > r(document.getElementById('icerik')).y1 + 1) eksik.push('panel ipucu kesik');
  window.__monitorlar().forEach(m => {
    const e = document.querySelector(`.etiket[data-id="${CSS.escape(m.ad)}"]`);
    if (!e || !e.getClientRects().length || !e.classList.contains('tam')) tamsiz.push(m.ad.slice(0,8));
  });
  const o = window.__oda();
  if (!o.dar && (o.x0 < -1 || o.y0 < -1 || o.x1 > sahne.x1-sahne.x0+1 || o.y1 > sahne.y1-sahne.y0+1)) tasma.push('oda kenarı');
  const ic = document.getElementById('icerik');
  if (ic.scrollWidth > ic.clientWidth) tasma.push('panel yatay');
  const yazilar = [...document.querySelectorAll('body *')].filter(e => !['SCRIPT','STYLE'].includes(e.tagName)
    && e.getClientRects().length && [...e.childNodes].some(n => n.nodeType===3 && n.textContent.trim()));
  const boylar = {};
  gorunur('.etiket').forEach(e => { const k = e.classList[1]; boylar[k] = (boylar[k]||0)+1; });
  return {...window.__sayilar(), bosta: window.__bosta(), etiket: etiket.length, maskot: mas.length, boylar,
          enKucukYazi: Math.min(...yazilar.map(e => parseFloat(getComputedStyle(e).fontSize))),
          cakisma, tasma, baskasi, tamsiz, eksik, rozet: rozet.length, model: model.length, enKucukRozet: Math.min(...rozet.map(x => x.x1-x.x0)), uyari: !document.getElementById('uyari').hidden};
}"""


def veri(satirlar):
    """satırlar: (kimlik, ad, arac, hesap, durum, su_an, dk[, ek]). Yazımlar toplayıcı çıktısıyla aynı."""
    simdi = datetime.datetime.now().astimezone()
    ajanlar = []
    for kimlik, ad, arac, hesap, durum, su_an, dk, *ek in satirlar:
        ajanlar.append({
            "ad": ad, "arac": arac, "hesap": hesap, "durum": durum, "su_an": su_an,
            "proje": "C:\\Ornek\\proje", "oturum_id": kimlik, "ust_oturum": None, "gorev": None, "etkilesimli": False,
            "basladi": (simdi - datetime.timedelta(minutes=dk)).isoformat(timespec="seconds"),
            "son_etkinlik": simdi.isoformat(timespec="seconds"), "sure_dk": dk, "bosta_dk": None,
            **(ek[0] if ek else {})})
    return {"zaman": simdi.isoformat(), "hazir": True, "hatalar": [], "ozet": {}, "ajanlar": ajanlar}


KOMUTA = {"etkilesimli": True}
KAPALI_NOTU = "Kapalı: sunucu komut göndermeden açılmış"
BASKA_NOTU = "Yalnız gorev.py işlerine mesaj gönderilir"


def sentetik():
    """Karma örnek: 5 araç, müdür (3 komuta oturumu, biri hesap 2), hesap 2, alt ajanlar, boşta ve uyuyanlar."""
    satirlar = [
        ("s-mud1", "Plan ve son kontrol", "claude", "ana", "calisiyor", "Read: brif.md", 72, KOMUTA),
        ("s-mud2", "Ajan Ofisi konuşması", "claude", "hesap2", "bosta", "tur bitti", 140, {**KOMUTA, "bosta_dk": 12}),
        ("s-mud3", "Kanal fikirleri", "claude", "ana", "bosta", "tur bitti", 300, {"etkilesimli": None, "bosta_dk": 95}),
        ("s-mudalt", "arastirmaci: kaynak taraması", "claude", "ana", "calisiyor", "Grep: notlar", 5, {"ust_oturum": "s-mud1"}),
        ("s-h2", "ustabasi-video", "claude", "hesap2", "calisiyor", "Agent: S5 sahnesi", 46, {"gorev": "ustabasi-video"}),
        ("s-alt1", "sahne-kurucu: S5 B6 düzeltme", "claude", "hesap2", "calisiyor", "Bash: node --check", 9, {"ust_oturum": "s-h2"}),
        ("s-alt2", "sahne-kurucu: S5 B7 düzeltme", "claude", "hesap2", "bekliyor", "Edit: sahne.js", 4, {"ust_oturum": "s-h2"}),
        ("s-codex", "kapak görseli", "codex", "-", "calisiyor", "16:9 görsel üretiyor", 6),
        ("s-agy", "belge özeti", "agy", "-", "calisiyor", "view_file: rapor.md", 11),
        ("s-gemini", "Gemini uygulaması", "gemini", "-", "calisiyor", "açık", 20),
        ("s-ds", "ürün açıklaması", "deepseek", "-", "calisiyor", "taslak yazıyor", 7),
        ("s-bek2", "render izleme", "claude", "hesap2", "bekliyor", "Bash: ffmpeg", 18, {"gorev": "render-izleme"}),
    ]
    for i, (arac, hesap, dk) in enumerate([("claude", "ana", 3), ("codex", "-", 8), ("agy", "-", 12), ("gemini", "-", 22),
                                           ("claude", "hesap2", 45), ("deepseek", "-", 90), ("claude", "ana", 130),
                                           ("claude", "ana", 200)]):
        satirlar.append((f"s-bos{i}", f"{arac} boşta {i + 1}", arac, hesap, "bosta", "tur bitti", dk + 5, {"bosta_dk": dk}))
    return veri(satirlar)


def sentetik_lejant():
    """Yakın plan: her araçtan bir masa, müdür el kaldırmış, iki uyuyan."""
    return veri([
        ("y-mud", "Komuta", "claude", "ana", "bekliyor", "onay bekliyor", 30, KOMUTA),
        ("y-h2", "ustabasi", "claude", "hesap2", "calisiyor", "Agent: sahne", 12, {"gorev": "ustabasi"}),
        ("y-codex", "kapak görseli", "codex", "-", "calisiyor", "görsel üretiyor", 6),
        ("y-agy", "belge özeti", "agy", "-", "calisiyor", "view_file", 11),
        ("y-gemini", "Gemini uygulaması", "gemini", "-", "calisiyor", "açık", 20),
        ("y-ds", "ürün açıklaması", "deepseek", "-", "calisiyor", "taslak", 7),
        ("y-bos1", "boşta bir", "deepseek", "-", "bosta", "tur bitti", 60, {"bosta_dk": 50}),
        ("y-bos2", "boşta iki", "gemini", "-", "bosta", "tur bitti", 20, {"bosta_dk": 5}),
    ])


def sentetik_sema():
    """Şema örneği: 2 müdür oturumu (biri hesap 2), 2 gorev işi + alt ajanlar, her araç, her durum, 1 kapalı."""
    return veri([
        ("m-1", "Plan ve son kontrol", "claude", "ana", "calisiyor", "Read: brif.md", 72, KOMUTA),
        ("m-2", "Ajan Ofisi konuşması", "claude", "hesap2", "bosta", "tur bitti", 140, {**KOMUTA, "bosta_dk": 12}),
        ("m-alt", "arastirmaci: kaynak taraması", "claude", "ana", "calisiyor", "Grep: notlar", 5, {"ust_oturum": "m-1"}),
        ("h-1", "ustabasi-video", "claude", "hesap2", "calisiyor", "Agent: S5 sahnesi", 46, {"gorev": "ustabasi-video"}),
        ("h-1a", "sahne-kurucu: S5 B6 düzeltme", "claude", "hesap2", "calisiyor", "Bash: node --check", 9, {"ust_oturum": "h-1"}),
        ("h-1b", "sahne-kurucu: S5 B7 düzeltme", "claude", "hesap2", "bekliyor", "Edit: sahne.js", 4, {"ust_oturum": "h-1"}),
        ("h-1c", "kare-denetci: S4 kareleri", "claude", "hesap2", "bosta", "tur bitti", 30, {"ust_oturum": "h-1", "bosta_dk": 8}),
        ("h-2", "render-izleme", "claude", "hesap2", "bekliyor", "Bash: ffmpeg -i bolum.mp4", 18, {"gorev": "render-izleme"}),
        ("h-2a", "kod-iscisi: betik düzeltme", "claude", "hesap2", "calisiyor", "Edit: render.py", 3, {"ust_oturum": "h-2"}),
        ("c-1", "sunucu testi", "claude", "hesap2", "calisiyor", "Bash: pytest", 2),
        ("c-2", "https://www.instagram.com/reel/DAbc123xyz/?igsh=ornek", "claude", "ana", "calisiyor", "WebFetch", 4),
        ("x-1", "kapak görseli", "codex", "-", "calisiyor", "16:9 görsel üretiyor", 6),
        ("x-2", "ikon taslağı", "codex", "-", "bosta", "tur bitti", 75, {"bosta_dk": 55}),
        ("a-1", "belge özeti", "agy", "-", "calisiyor", "view_file: rapor.md", 11),
        ("g-1", "Gemini uygulaması", "gemini", "-", "bosta", "açık", 200, {"bosta_dk": 180}),
        ("d-1", "ürün açıklaması", "deepseek", "-", "bosta", "taslak teslim edildi", 17, {"bosta_dk": 6}),
        ("k-1", "kapanan iş", "codex", "-", "kapali", "bitti", 40),
    ])


def modelli(satir_verisi, modeller):
    for a in satir_verisi["ajanlar"]:
        a["model"] = modeller.get(a["oturum_id"])
        a["model_ad"] = model_kisa_ad(a["model"])
    return satir_verisi


def sentetik_model():
    """Karma modeller: Fable, Opus, Sonnet, Haiku, Codex, Gemini, DeepSeek ve modelsiz bir ajan."""
    d = veri([
        ("o-mud1", "Plan ve son kontrol", "claude", "ana", "calisiyor", "Read: brif.md", 72, KOMUTA),
        ("o-mud2", "Kanal fikirleri", "claude", "ana", "bosta", "tur bitti", 140, {**KOMUTA, "bosta_dk": 12}),
        ("o-h2", "ustabasi-video", "claude", "hesap2", "calisiyor", "Agent: S5 sahnesi", 46, {"gorev": "ustabasi-video"}),
        ("o-alt1", "sahne-kurucu: S5 B6 düzeltme", "claude", "hesap2", "calisiyor", "Bash: node --check", 9, {"ust_oturum": "o-h2"}),
        ("o-alt2", "kod-iscisi: betik düzeltme", "claude", "hesap2", "bekliyor", "Edit: render.py", 4, {"ust_oturum": "o-h2"}),
        ("o-codex", "kapak görseli", "codex", "-", "calisiyor", "16:9 görsel üretiyor", 6),
        ("o-agy", "belge özeti", "agy", "-", "calisiyor", "view_file: rapor.md", 11),
        ("o-ds", "ürün açıklaması", "deepseek", "-", "calisiyor", "taslak yazıyor", 7),
        ("o-yok", "Gemini uygulaması", "gemini", "-", "calisiyor", "açık", 20),
        ("o-bos", "boşta ajan", "claude", "ana", "bosta", "tur bitti", 60, {"bosta_dk": 50}),
    ])
    return modelli(d, {
        "o-mud1": "claude-fable-5-2", "o-mud2": "claude-opus-5-5", "o-h2": "claude-opus-5-5",
        "o-alt1": "claude-sonnet-5-5", "o-alt2": "claude-haiku-4-5-20251001", "o-codex": "gpt-6.1-sol",
        "o-agy": "gemini-4-neon-high", "o-ds": "deepseek-v4-pro", "o-bos": "claude-sonnet-5-5"})


def sentetik_karma_modelli():
    return modelli(sentetik(), {"s-mud1": "claude-fable-5-2", "s-h2": "claude-opus-5-5", "s-alt1": "claude-sonnet-5-5",
                                "s-codex": "gpt-6.1-sol", "s-agy": "gemini-4-neon-high", "s-ds": "deepseek-v4-pro",
                                "s-bek2": "claude-opus-5-5"})


DOT = {"alt_tur": "dot", "bilgisayar_kullaniyor": True}


def sentetik_sema_modelli():
    d = sentetik_sema()
    d["ajanlar"] += veri([
        ("m-fab", "danisman: plan denetimi", "claude", "ana", "calisiyor", "Bölüm sırası izleyiciyi tutar mı, yoksa kanca zayıf mı?", 3,
         {"ust_oturum": "m-1", "ust_ad": "Plan ve son kontrol"}),
        ("x-dot", "Dot", "codex", "-", "calisiyor", "tarayıcıda form dolduruyor", 14, DOT),
    ])["ajanlar"]
    return modelli(d, {"m-fab": "claude-fable-5-2", "x-dot": "gpt-6-astra","m-1": "claude-fable-5-2", "h-1": "claude-opus-5-5", "h-1a": "claude-sonnet-5-5",
                                     "h-2": "claude-opus-5-5", "c-1": "claude-sonnet-5-5", "x-1": "gpt-6.1-sol",
                                     "a-1": "gemini-4-neon-high", "d-1": "deepseek-v4-pro"})


def sentetik_danisman():
    """Danışma çalışıyor, müdür de Fable (müdür masasında kalır), Dot bilgisayarda, boşta Fable köşeye gitmez."""
    d = veri([
        ("f-mud", "Plan ve son kontrol", "claude", "ana", "calisiyor", "Read: brif.md", 72, KOMUTA),
        ("f-h2", "ustabasi-video", "claude", "hesap2", "calisiyor", "Agent: S5 sahnesi", 46, {"gorev": "ustabasi-video"}),
        ("f-dan", "danisman: plan denetimi", "claude", "hesap2", "calisiyor", "Bölüm sırası izleyiciyi tutar mı, kanca zayıf mı?", 3,
         {"ust_oturum": "f-h2", "ust_ad": "ustabasi-video"}),
        ("f-eski", "danisman: ses seçimi", "claude", "ana", "bosta", "tur bitti", 90, {"ust_oturum": "f-mud", "bosta_dk": 40}),
        ("f-codex", "kapak görseli", "codex", "-", "calisiyor", "16:9 görsel üretiyor", 6),
        ("f-dot", "Dot", "codex", "-", "calisiyor", "tarayıcıda form dolduruyor", 14, DOT),
        ("f-bos", "boşta ajan", "claude", "ana", "bosta", "tur bitti", 60, {"bosta_dk": 50}),
    ])
    d = modelli(d, {"f-mud": "claude-fable-5-2", "f-h2": "claude-opus-5-5", "f-dan": "claude-fable-5-2",
                    "f-eski": "claude-fable-5-2", "f-codex": "gpt-6.1-sol", "f-dot": "gpt-6-astra", "f-bos": "claude-sonnet-5-5"})
    # son_etkinlik hepsinde ayni olunca "en yeni biten danisma" sirasi beraberlik kuralina kaliyordu: eski danisma 5 dk once bitsin
    for a in d["ajanlar"]:
        if a["oturum_id"] == "f-eski":
            a["son_etkinlik"] = (datetime.datetime.fromisoformat(a["son_etkinlik"]) - datetime.timedelta(minutes=5)).isoformat(timespec="seconds")
    return d


def sentetik_biten_danisma():
    d = sentetik_danisman()
    for a in d["ajanlar"]:
        if a["oturum_id"] == "f-dan":
            a["durum"] = "kapali"
    return d


TAKVIM_METNI = "Haftalık rapor <img src=x onerror=window.__sizdi=1>"


def sentetik_takvim():
    """24 saat içinde 8 etkin iş (6 koltuk + 2), son 12 saatte çalışanlar, saati bilinmeyen, devre dışı, uzak tarih."""
    simdi = datetime.datetime.now().astimezone()
    an = lambda dk: None if dk is None else (simdi + datetime.timedelta(minutes=dk)).isoformat(timespec="seconds")
    kayitlar = []

    def ekle(kimlik, baslik, arac, sonraki=None, son=None, **ek):
        kayitlar.append({"id": kimlik, "baslik": baslik, "ne": ek.pop("ne", f"{baslik} işini çalıştırır"),
                         "kaynak": ek.pop("kaynak", "claude"), "arac": arac, "hesap": ek.pop("hesap", None),
                         "model": ek.pop("model", None), "mudur": ek.pop("mudur", None), "tekrar": ek.pop("tekrar", None),
                         "sonraki": an(sonraki), "son": an(son), "sonuc": ek.pop("sonuc", None), "etkin": ek.pop("etkin", True)})

    ekle("t1", "sabah özeti", "claude", 25, -23 * 60, hesap="ana", model="claude-sonnet-5-5", tekrar="her gün", mudur="Komuta")
    ekle("t2", "yedek alma", "otomasyon", 70, kaynak="windows", tekrar="her gün")
    ekle("t3", "kapak üretimi", "codex", 130, kaynak="gorev", model="gpt-6.1-sol")
    ekle("t4", TAKVIM_METNI, "claude", 260, hesap="hesap2", kaynak="bekleyen")
    ekle("t5", "fiyat çekme", "otomasyon", 400, kaynak="windows")
    ekle("t6", "yorum taraması", "claude", 620, hesap="ana")
    ekle("t7", "kanal ölçümü", "claude", 900, hesap="ana")
    ekle("t8", "gece derlemesi", "otomasyon", 1300, kaynak="windows")
    ekle("g1", "sunucu denetimi", "otomasyon", None, -95, kaynak="windows", sonuc="başarılı")
    ekle("g2", "video yükleme", "codex", None, -300, kaynak="gorev", sonuc="hata: kota")
    ekle("s1", "elle tetiklenen rapor", "claude", hesap="ana", ne="Saati yok, istek gelince çalışır")
    ekle("v1", "tek seferlik kaçan", "claude", -60, tekrar="bir kez")
    ekle("v2", "çok eski tek seferlik", "claude", -13 * 60, tekrar="bir kez")
    ekle("k1", "eski tarama", "otomasyon", 200, etkin=False, kaynak="windows")
    ekle("u1", "aylık fatura", "claude", 6 * 24 * 60, tekrar="her ay")
    return {"zaman": simdi.isoformat(), "kayitlar": kayitlar, "hatalar": []}


def takvim_yolla(sayfa):
    sayfa.route("**/api/takvim", lambda yol, _: yol.fulfill(content_type="application/json", body=json.dumps(sentetik_takvim())))


def danisman_denetimi(sayfa, taban):
    """Masa yanar ve soruyu yazar; boşta Fable köşede yok; Dot alt durumu; biten danışma saat ve üst adıyla."""
    hata = []
    kart = sayfa.locator(".danisman-kart")
    if kart.get_attribute("data-durum") != "calisiyor" or "kanca zayıf" not in kart.inner_text() or "Fable 5.2" not in kart.inner_text():
        hata.append(f"danışman kartı: {kart.inner_text()}")
    if sayfa.locator('.etiket[data-id="f-dan"], .etiket[data-id="f-eski"]').count():
        hata.append("Fable danışman normal masaya ya da köşeye de çizilmiş")
    if sayfa.locator('.etiket[data-id="f-dot"] .durum').text_content() != "bilgisayarı kullanıyor":
        hata.append("Dot kartında 'bilgisayarı kullanıyor' yok")
    if sayfa.locator('.amblem[data-id="f-dot"]').get_attribute("title") != "Dot":
        hata.append("Dot rozeti Codex'ten ayrılmıyor")
    calisanlar = sayfa.locator("#icerik .liste").last.inner_text()
    if "Danışman · plan denetimi" not in calisanlar or "biten danışma 1" not in sayfa.locator("#icerik").inner_text():
        hata.append(f"çalışan danışman listede adıyla yok ya da boşta dökümü: {calisanlar!r}")
    kart.click()
    if sayfa.locator("#icerik h2").first.text_content() != "Danışman · Fable":
        hata.append("danışman paneli açılmadı")
    sayfa.keyboard.press("Escape")
    sayfa.click('.amblem[data-id="f-dot"]')
    panel = sayfa.locator("#icerik").inner_text()
    if "bilgisayarı kullanıyor" not in panel or "gpt-6-astra" not in panel:
        hata.append("Dot panelinde alt durum ya da model yok")
    sayfa.keyboard.press("Escape")
    sayfa.unroute("**/api/durum")
    sayfa.route("**/api/durum", lambda yol, _: yol.fulfill(content_type="application/json", body=json.dumps(sentetik_biten_danisma())))
    try:
        sayfa.wait_for_function("document.querySelector('.danisman-kart').dataset.durum === 'bitti'", timeout=15000)
        metin = kart.locator(".is").text_content()
        if not (metin.startswith("son danışma: ") and metin.endswith(", ustabasi-video")):
            hata.append(f"biten danışma metni: {metin}")
    except Exception:
        hata.append("biten danışma masada görünmedi")
    return hata


def bekleme_karesi(sayfa, yol):
    """6 koltuk + +2; en yakın en önde; odaya yaklaşılmış kare. Tıklayınca salt okunur ayrıntı."""
    hata = []
    s = sayfa.evaluate(JS)
    hata += s["cakisma"] + s["tasma"] + s["eksik"]
    sira = sayfa.evaluate("window.__bekleyenler().map(m => [m.ad, m.y1])")
    if [a for a, _ in sira] != [f"bekle:t{i}" for i in range(1, 7)] or max(sira, key=lambda q: q[1])[0] != "bekle:t1":
        hata.append(f"bekleme sırası: {sira}")
    ek = sayfa.evaluate("""() => {
      const t = document.querySelector('.bekleme-tabela').getBoundingClientRect(), f = document.querySelector('.bekleme-fazla').getBoundingClientRect();
      const orta = r => [(r.left ?? r.x0) / 2 + (r.right ?? r.x1) / 2, (r.top ?? r.y0) / 2 + (r.bottom ?? r.y1) / 2];
      const uzak = (a, b) => Math.hypot(orta(a)[0] - orta(b)[0], orta(a)[1] - orta(b)[1]);
      const koltuk = window.__maskotlar(), oda = window.__bekleyenler();
      const yanlis = [...document.querySelectorAll('.zzz')].filter(z => z.getClientRects().length).map(z => z.getBoundingClientRect())
        .filter(z => Math.min(...oda.map(m => uzak(z, m))) < Math.min(...koltuk.map(m => uzak(z, m)))).length;
      return {ara: f.left - t.right, kayma: Math.abs((f.top + f.bottom) - (t.top + t.bottom)) / 2, yanlis,
              adli: [...document.querySelectorAll('.bekleme-etiket:not(.dar)')].filter(e => e.getClientRects().length).length};
    }""")
    tas = sayfa.evaluate("""() => [...document.querySelectorAll('.bekleme-etiket')].filter(e => e.getClientRects().length)
      .filter(e => [...e.querySelectorAll('b,span')].some(x => x.scrollWidth > x.clientWidth + 1) || e.scrollWidth > e.clientWidth + 1
        || e.querySelector('.sira').getBoundingClientRect().height > 16).map(e => e.dataset.id)""")
    if tas:
        hata.append(f"bekleme balonu metni taşıyor: {tas}")
    print(f"  bekleme: +N aralığı {ek['ara']:.0f}px, bekleme maskotuna yakın zzz {ek['yanlis']}, adlı etiket {ek['adli']}/6")
    if not 0 <= ek["ara"] <= 5 or ek["kayma"] > 2 or ek["yanlis"] or ek["adli"] < 4:
        hata.append(f"bekleme tabelası/zzz/etiket: {ek}")
    olc = """() => { const a = [...window.__bekleyenler()],
      e = [...document.querySelectorAll('.bekleme-etiket,.bekleme-tabela,.bekleme-fazla')].filter(x => x.getClientRects().length)
        .map(x => x.getBoundingClientRect()).map(r => ({x0:r.left,y0:r.top,x1:r.right,y1:r.bottom}));
      const h = [...a, ...e];
      return {x0: Math.min(...h.map(q => q.x0)) - 30, y0: Math.max(0, Math.min(...h.map(q => q.y0)) - 20),
              x1: Math.max(...h.map(q => q.x1)) + 30, y1: Math.max(...h.map(q => q.y1)) + 30}; }"""
    # odayı sahne ortasına sürükle, sonra yaklaş
    for _ in range(2):
        k = sayfa.evaluate(olc)
        sayfa.mouse.move(900, 800)
        sayfa.mouse.down()
        sayfa.mouse.move(900 + 640 - (k["x0"] + k["x1"]) / 2, 800 + 520 - (k["y0"] + k["y1"]) / 2, steps=4)
        sayfa.mouse.up()
        sayfa.mouse.move(640, 520)
        if _ == 0:
            sayfa.mouse.wheel(0, -math.log(1.9) / .0013)
        sayfa.wait_for_timeout(500)
    sayfa.mouse.move(1300, 20)
    sayfa.keyboard.press("Escape")  # kısa sürükleme tıklama sayılmış olabilir: seçim sahneyi soldurmasın
    sayfa.wait_for_timeout(600)
    k = sayfa.evaluate(olc)
    sayfa.screenshot(path=str(yol), clip={"x": max(0, k["x0"]), "y": k["y0"], "width": min(1280, k["x1"]) - max(0, k["x0"]),
                                          "height": min(1000, k["y1"]) - k["y0"]})
    sayfa.click('.bekleme-etiket[data-id="bekle:t4"]')
    if sayfa.locator("#icerik h2").first.text_content() != TAKVIM_METNI or sayfa.locator("#icerik img").count() \
            or not sayfa.locator(".komut-kutu").is_hidden() or sayfa.evaluate("window.__sizdi === 1"):
        hata.append("bekleme ayrıntısı: metin olarak basılmadı ya da salt okunur değil")
    return hata


def takvim_denetimi(sayfa, yol):
    hata = []
    bolum = lambda s: sayfa.locator(f"#takvim .t-bolum.{s} .t-kart").count()
    toplam = bolum("bugun") + bolum("yarin")
    if bolum("gecmis") != 2 or toplam != 8 or bolum("saatsiz") != 1 or bolum("kapali") != 1 or bolum("ileri") != 1:
        hata.append(f"takvim bölümleri: geçmiş {bolum('gecmis')} bugün+yarın {toplam} saatsiz {bolum('saatsiz')} "
                    f"kapalı {bolum('kapali')} ileri {bolum('ileri')}")
    if bolum("kacan") != 1 or sayfa.locator('#takvim [data-takvim="v2"]').count():
        hata.append(f"vakti geçmiş bölümü: {bolum('kacan')}")
    if sayfa.locator("#takvim .t-kart.gecmis.hata .t-cip.sonuc.hata").count() != 1 or sayfa.locator("#takvim .t-cip.sonuc.iyi").count() != 1:
        hata.append("hata/başarılı sonuç rengi ayrılmıyor")
    sayfa.click('#takvim .t-kart[data-takvim="t1"]:not(.gecmis)')
    panel = sayfa.locator("#icerik").inner_text()
    if "her gün" not in panel or "Komuta" not in panel or "claude-sonnet-5-5" not in panel:
        hata.append("takvim ayrıntı paneli eksik")
    if sayfa.locator("#icerik button").count() != 1 or not sayfa.locator(".komut-kutu").is_hidden():
        hata.append("takvim ayrıntısında düzenleme/çalıştırma öğesi var")
    s = sayfa.evaluate("""() => {
      const kap = document.getElementById('takvim'), k = kap.getBoundingClientRect(), hata = [];
      const kartlar = [...kap.querySelectorAll('.t-kart')].map(e => e.getBoundingClientRect());
      const kes = (a,b) => a.left < b.right-.5 && b.left < a.right-.5 && a.top < b.bottom-.5 && b.top < a.bottom-.5;
      kartlar.forEach((a,i) => { if (kartlar.slice(i+1).some(b => kes(a,b))) hata.push('takvim kartı çakışması');
        if (a.right > k.right + .5 || a.left < k.left - .5) hata.push('takvim kartı taşıyor'); });
      if (kap.scrollWidth > kap.clientWidth) hata.push('takvim yatay kayıyor');
      kap.querySelectorAll('.t-cip, .t-saat').forEach(e => { const r = e.getBoundingClientRect(), c = e.closest('.t-kart').getBoundingClientRect();
        if (r.right > c.right + .5 || r.bottom > c.bottom + .5) hata.push('takvim kartı içi taşma: ' + e.textContent); });
      if (kap.querySelector('img') || window.__sizdi) hata.push('takvim metni HTML olarak basıldı');
      const ic = document.getElementById('icerik');
      if (ic.scrollWidth > ic.clientWidth) hata.push('panel yatay');
      return hata;
    }""")
    sayfa.screenshot(path=str(yol))
    # uç hata verirse sayfa bozulmaz
    sayfa.unroute("**/api/takvim")
    sayfa.route("**/api/takvim", lambda y, _: y.fulfill(status=500, content_type="application/json", body="{}"))
    sayfa.goto(sayfa.url.split("#")[0] + "?y=1#takvim")
    sayfa.wait_for_function("document.querySelector('#takvim .t-not')?.textContent.startsWith('Takvim verisi alınamadı')", timeout=15000)
    sayfa.click(".sekmeler [data-gorunum=ofis]")
    sayfa.wait_for_function("window.__hazir === true && document.querySelector('.bekleme-tabela').textContent.endsWith('veri yok')",
                            timeout=60000)
    return hata + s


KUYRUK_MESAJI = "S5 B7'de kamerayı biraz geri al <b>x</b>"


def kayit(kimlik, oturum, is_adi, durum, sonuc, mesaj):
    return {"id": kimlik, "oturum_id": oturum, "is_adi": is_adi, "proje": "C:\\Ornek\\proje", "tur": "kod",
            "mesaj": mesaj, "eklendi": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "durum": durum, "sonuc": sonuc}


def sentetik_kuyruk():
    d = sentetik_model()
    d["kuyruk"] = [
        kayit("q1", "o-h2", "ustabasi-video", "iptal", "", "eski istek"),
        kayit("q2", "o-h2", "ustabasi-video", "hata", "gönderilmedi: hedef oturum değişmiş", "testleri de koş"),
        kayit("q3", "o-h2", "ustabasi-video", "gonderildi", "tamamlandı: 12 test geçti", "raporu kısalt"),
        kayit("q4", "o-h2", "ustabasi-video", "bekliyor", "iş çalışıyor; bitince gönderilecek", KUYRUK_MESAJI),
    ]
    return d


def kuyruk_denetimi(sayfa, gidenler, durum):
    """Panelde kayıtlar, rozetler, İptal isteği; mesaj yalnız metin olarak basılır."""
    hata = []
    if sayfa.locator("#icerik .kayit").count() != 4 or sayfa.locator("#icerik .iptal-dugme").count() != 1:
        return ["panelde 4 kayıt ve 1 İptal beklenirdi"]
    bekleyen = sayfa.locator("#icerik .kayit.bekliyor")
    if bekleyen.locator(".mesaj").text_content() != KUYRUK_MESAJI or bekleyen.locator(".mesaj b").count():
        hata.append("mesaj metin olarak basılmadı")
    for sinif, metin in (("gonderildi", "tamamlandı: 12 test geçti"), ("hata", "gönderilmedi")):
        if metin not in sayfa.locator(f"#icerik .kayit.{sinif}").inner_text():
            hata.append(f"{sinif}: sonuç yok")
    rozet = "1 bekleyen mesaj"  # simge SVG; metinde emoji yok
    if sayfa.locator(".skart.ajan .mesaj-rozeti").all_text_contents() != [rozet]:
        hata.append("şema kartında bekleyen mesaj rozeti yok")
    if not sayfa.locator("#icerik > .mesaj-rozeti").count():
        hata.append("panelde bekleyen mesaj rozeti yok")
    kutu = sayfa.locator("#komut-metin")
    if kutu.is_disabled():
        hata.append("çalışan işte komut kutusu kapalı")
    sayfa.locator("#icerik .iptal-dugme").click()
    try:
        sayfa.wait_for_function("!document.querySelector('#icerik .iptal-dugme') && !document.querySelector('.skart .mesaj-rozeti')",
                                timeout=15000)
    except Exception:
        hata.append("iptal sonrası düğme ya da rozet kalktı sayılmadı")
    if gidenler != [({"id": "q4"}, "sahte-belirtec", "application/json")]:
        hata.append(f"iptal isteği sözleşmeye uymuyor: {gidenler}")
    sayfa.keyboard.press("Escape")
    if sayfa.locator("#icerik .liste .mesaj-rozeti").count():
        hata.append("iptal sonrası panel satırında rozet kaldı")
    durum["ver"] = sentetik_kuyruk  # yeniden bekleyen: panel satırı rozeti
    try:
        sayfa.wait_for_selector("#icerik .liste .mesaj-rozeti", timeout=15000)
    except Exception:
        hata.append("panel satırında bekleyen mesaj rozeti yok")
    return hata


def iki_yerleri(sayfa):
    """Her H2 kendi monitörüne bitişik ve en yakını o; başka monitör, maskot, rozet, model etiketi, kart, isimlik, H2 ile çakışmaz."""
    return sayfa.evaluate("""() => {
      const kes = (a,b) => a.x0 < b.x1-.5 && b.x0 < a.x1-.5 && a.y0 < b.y1-.5 && b.y0 < a.y1-.5;
      const r = e => { const b = e.getBoundingClientRect(); return {x0:b.left,y0:b.top,x1:b.right,y1:b.bottom}; };
      // dikdörtgen x monitör gövdesi (köşelerin dışbükey örtüsü), ayıran eksen sınaması
      const govdede = (k, n) => {
        const d = [[k.x0,k.y0],[k.x1,k.y0],[k.x1,k.y1],[k.x0,k.y1]], eksen = [[1,0],[0,1]];
        n.forEach(a => n.forEach(b => eksen.push([a[1]-b[1], b[0]-a[0]])));
        return eksen.every(([x,y]) => {
          const boy = Math.hypot(x,y);
          if (boy < 1e-6) return true;
          const iz = s => s.map(p => (p[0]*x + p[1]*y) / boy), a = iz(d), b = iz(n);
          return Math.min(...a) < Math.max(...b) - .5 && Math.min(...b) < Math.max(...a) - .5;
        });
      };
      const uzak = (a,b) => Math.hypot((a.x0+a.x1-b.x0-b.x1)/2, (a.y0+a.y1-b.y0-b.y1)/2);
      const ikiler = window.__ikiler(), ekranlar = window.__ekranlar(), hata = [];
      const diger = [['maskot', window.__maskotlar().find(q => q.ad === 'mudur')], ['isimlik', window.__isimlik()],
        ...[...document.querySelectorAll('.amblem,.model-etiketi,.mudur-kart,.etiket,.danisman-kart,.bekleme-etiket,.bekleme-tabela,header > *')].filter(e => e.getClientRects().length)
          .map(e => [e.id || e.className, r(e)])];
      ikiler.forEach((q, n) => {
        const k = q.yuz, ad = `H2 (ekran ${q.i})`;
        if (!govdede(k, ekranlar[q.i].govde)) hata.push(ad + ' kendi ekranına bitişik değil');
        ekranlar.forEach((e, i) => {
          if (i !== q.i && (govdede(k, e.govde) || uzak(k, e) <= uzak(k, ekranlar[q.i]))) hata.push(`${ad} x ekran ${i}`);
        });
        ikiler.slice(n + 1).forEach(p => { if (kes(k, p.yuz)) hata.push(`${ad} x H2 (ekran ${p.i})`); });
        diger.forEach(([ne, p]) => { if (p && kes(k, p)) hata.push(`${ad} x ${ne}`); });
      });
      return hata;
    }""")


def iki_pikselleri(sayfa):
    """Her H2 karede baştan sona görünür: ekran kırpıntısı işaretin kendi dokusuyla dört dikey dilimde ayrı ayrı örtüşür."""
    hata = []
    kutular = sayfa.evaluate("window.__ikiler()")
    kare = Image.open(io.BytesIO(sayfa.screenshot())).convert("L")
    boyut = (48, 32)
    for q in kutular:
        k = q["yuz"]
        doku = Image.open(io.BytesIO(base64.b64decode(q["doku"].split(",")[1]))).convert("RGBA")
        zemin = Image.new("RGBA", doku.size, (128, 128, 128, 255))
        beklenen = Image.alpha_composite(zemin, doku).convert("L").resize(boyut, Image.BOX)
        gorulen = kare.resize(boyut, Image.BILINEAR, box=(k["x0"], k["y0"], k["x1"], k["y1"]))
        # yalnız düz ak ve düz koyu bölgeler (kenar yumuşatması sayılmaz)
        ak, koyu = beklenen.filter(ImageFilter.MinFilter(3)), beklenen.filter(ImageFilter.MaxFilter(3))
        oranlar = []
        for dilim in range(4):
            n = yanlis = 0
            for x in range(dilim * 12, dilim * 12 + 12):
                for y in range(boyut[1]):
                    if ak.getpixel((x, y)) > 230:
                        n, yanlis = n + 1, yanlis + (gorulen.getpixel((x, y)) < 170)
                    elif koyu.getpixel((x, y)) < 60:
                        n, yanlis = n + 1, yanlis + (gorulen.getpixel((x, y)) > 150)
            oranlar.append(yanlis / max(1, n))
        if max(oranlar) > .08:
            hata.append(f"H2 (ekran {q['i']}) tam görünmüyor, soldan sağa uymayan oran: {[round(o, 2) for o in oranlar]}")
    return hata


def iki_denetimi(sayfa):
    """3D müdür masasındaki hesap 2 işareti: yerinde, yeterince büyük ve karede tamamı görünüyor."""
    kutular = sayfa.evaluate("window.__ikiler()")
    if len(kutular) != 1:
        return [f"müdür masasında 1 adet 'H2' işareti beklenirdi: {len(kutular)}"]
    k = kutular[0]["yuz"]
    en, boy = k["x1"] - k["x0"], k["y1"] - k["y0"]
    if en < 24 or boy < 12:
        return [f"'H2' işareti küçük: {en:.0f}x{boy:.0f}px"]
    return iki_yerleri(sayfa) + iki_pikselleri(sayfa)


def sentetik_alti(sira):
    """Altı komuta oturumu, yalnız biri hesap 2: işaret her ekranda tek tek denensin."""
    satirlar = [(f"a-mud{i}", f"komuta {i + 1}", "claude", "hesap2" if i == sira else "ana", "calisiyor", "Read: brif.md",
                 70 - i, KOMUTA) for i in range(6)]
    return modelli(veri(satirlar), {f"a-mud{i}": "claude-opus-5-5" for i in range(6)})


def alti_ekran_denetimi(tarayici, taban):
    hata, gorulen = [], set()
    for sira in range(6):
        sayfa = tarayici.new_page(viewport={"width": 1600, "height": 1000})
        sayfa.on("pageerror", lambda e: hata.append(str(e)))
        sayfa.route("**/api/durum", lambda yol, _, d=sentetik_alti(sira): yol.fulfill(content_type="application/json", body=json.dumps(d)))
        takvim_yolla(sayfa)
        sayfa.goto(taban)
        sayfa.wait_for_function("window.__hazir === true", timeout=60000)
        sayfa.wait_for_timeout(1500)
        gorulen |= {q["i"] for q in sayfa.evaluate("window.__ikiler()")}
        hata += iki_denetimi(sayfa)
        sayfa.close()
    if gorulen != set(range(6)):
        hata.append(f"H2 altı ekranın hepsinde denenemedi: {sorted(gorulen)}")
    return hata


SEMA_JS = """() => {
  const kap = document.getElementById('sema').getBoundingClientRect();
  const k = new DOMMatrix(getComputedStyle(document.querySelector('.sema-tuval')).transform).a;
  const kartlar = [...document.querySelectorAll('.skart')].map(e => ({e, ad: e.innerText.replace(/\\s+/g, ' ').slice(0, 40), r: e.getBoundingClientRect()}));
  const kes = (a,b) => a.left < b.right-.5 && b.left < a.right-.5 && a.top < b.bottom-.5 && b.top < a.bottom-.5;
  const cakisma = [], tasma = [];
  kartlar.forEach((a,i) => {
    kartlar.slice(i+1).forEach(b => { if (kes(a.r,b.r)) cakisma.push(`${a.ad} x ${b.ad}`); });
    if (a.r.left < kap.left-1 || a.r.right > kap.right+1 || a.r.top < kap.top-1 || a.r.bottom > kap.bottom+1) tasma.push('ekran dışı: ' + a.ad);
    if ([...a.e.children].some(c => c.getBoundingClientRect().bottom > a.r.bottom + .5)) tasma.push('kart içi kesik: ' + a.ad);
  });
  // model hapı ve mesaj rozeti: kartın içinde, kesilmeden, komşu yazıya binmeden
  document.querySelectorAll('.s-model, .skart .mesaj-rozeti, .skart .bilgisayar-rozeti').forEach(e => {
    const q = e.getBoundingClientRect(), kart = e.closest('.skart');
    if (!kart) return;
    const c = kart.getBoundingClientRect(), ad = 'hap ' + e.textContent;
    if (q.left < c.left-.5 || q.right > c.right+.5 || q.top < c.top-.5 || q.bottom > c.bottom+.5 || (e.scrollWidth > e.clientWidth+1 && !e.title)) tasma.push(ad);
    if (e.matches('.s-model') && e.getClientRects().length > 1) tasma.push('iki satır ' + ad);
    const satir = e.closest('.s-satir, .s-ust');
    if (satir) {
      const sr = satir.getBoundingClientRect();
      if (q.bottom > sr.bottom+.5 || q.right > sr.right+.5) tasma.push('satır dışı ' + ad);
      satir.querySelectorAll('.s-ad, .s-durum, .s-tur, em, .cip').forEach(o => { if (kes(q, o.getBoundingClientRect())) cakisma.push(`${ad} x ${o.textContent}`); });
    }
  });
  document.querySelectorAll('.skart .s-ust > *').forEach(e => {
    if (e.getBoundingClientRect().right > e.closest('.skart').getBoundingClientRect().right - 4) tasma.push('kart üst satırı taşıyor: ' + e.textContent);
  });
  const serit = [...document.querySelectorAll('header > *')].filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect());
  serit.forEach((a,i) => { if (serit.slice(i+1).some(b => kes(a,b)) || a.right > kap.right + 1) tasma.push('üst şerit'); });
  const ic = document.getElementById('icerik');
  if (ic.scrollWidth > ic.clientWidth) tasma.push('panel yatay');
  const yazi = [...document.querySelectorAll('.skart, .skart *')].filter(e => e.getClientRects().length
    && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && !e.classList.contains('iki'))
    .map(e => parseFloat(getComputedStyle(e).fontSize));
  return {kart: kartlar.length, ajan: document.querySelectorAll('.skart.ajan').length, ekip: document.querySelectorAll('.skart.ekip').length,
          olcek: k, enKucukYazi: Math.min(...yazi) * k, cakisma, tasma, uyari: !document.getElementById('uyari').hidden};
}"""


def sema_denetimi(sayfa, taban):
    """Karma şemada: 3D döngüsü durur, kartlar yeniden kullanılır, panel, yakınlaştırma, sekme hatırlama."""
    hata = []
    yenile = lambda: sayfa.expect_response("**/api/durum")
    baslik = lambda: sayfa.locator("#icerik h2").first.text_content()
    kare = sayfa.evaluate("window.__olcum.kare")
    sayfa.wait_for_timeout(600)
    if sayfa.evaluate("window.__olcum.kare") != kare:
        hata.append("Şema sekmesinde 3D döngüsü dönüyor")
    sayfa.evaluate("document.querySelectorAll('.skart').forEach(e => e.__iz = 1)")
    with yenile():
        pass
    sayfa.wait_for_timeout(200)
    if sayfa.evaluate("[...document.querySelectorAll('.skart')].some(e => !e.__iz)"):
        hata.append("yoklamada kartlar yeniden kuruldu")
    if "kapanan iş" in sayfa.locator("#sema").inner_text():
        hata.append("kapalı ajan şemada")
    danisman = sayfa.locator(".skart.danisman")
    if danisman.count() != 1 or "kanca zayıf" not in danisman.inner_text() or "Fable 5.2" not in danisman.inner_text():
        hata.append("şemada DANIŞMAN kartı yok ya da soru/model eksik")
    if sayfa.locator(".skart.ekip", has_text="plan denetimi").count():
        hata.append("Fable danışman EKİP kartında da var")
    dot = sayfa.locator(".skart.ajan", has_text="bilgisayarı kullanıyor")
    if dot.count() != 1 or "Dot" not in dot.inner_text() or "gpt-6-astra" not in dot.inner_text():
        hata.append("şemada Dot kartı eksik")
    if sayfa.locator(".skart.marka").inner_text().strip() != "Codemr Süper Ajans":
        hata.append("şema kökünün üstünde ad yok")

    sayfa.locator(".skart.ajan", has_text="ustabasi-video").click()
    if baslik() != "ustabasi-video" or sayfa.locator("#komut-not").text_content() != KAPALI_NOTU \
            or not sayfa.locator("#komut-gonder").is_disabled():
        hata.append("iş kartı paneli ya da komut kutusu yanlış")
    sayfa.locator(".skart.ekip .s-satir", has_text="S5 B7").click()
    if baslik() != "sahne-kurucu: S5 B7 düzeltme":
        hata.append("EKİP satırı alt ajanı açmadı")
    sayfa.locator(".skart.mudur .s-metin").click()
    if baslik() != "Müdür" or sayfa.locator("#icerik .oturumlar button").count() != 2 \
            or sayfa.locator("#icerik .oturumlar .cip.h2").count() != 1 or sayfa.locator(".skart.mudur .cip.h2").count() != 1:
        hata.append("müdür kartı: 2 oturum ve hesap 2 işareti beklenirdi")
    sayfa.keyboard.press("Escape")

    url = sayfa.locator(".skart.ajan .s-ad", has_text="instagram")
    if url.text_content() != "instagram.com/reel…" or "igsh=ornek" not in url.get_attribute("title"):
        hata.append("ham URL başlığı kısaltılmadı ya da title tam değil")
    kesik = sayfa.evaluate("[...document.querySelectorAll('.skart.ekip .s-satir .s-ad')]"
                           ".filter(e => e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1).map(e => e.textContent)")
    if kesik:
        hata.append(f"EKİP kartında kesik ad: {kesik}")
    sekme = "document.querySelector('.sekmeler').getBoundingClientRect().x"
    sema_x = sayfa.evaluate(sekme)

    durum = "[document.querySelector('.sema-tuval').style.transform, document.getElementById('sema-yuzde').textContent]"
    ilk = sayfa.evaluate(durum)
    sayfa.click("#sema-yakin")
    sayfa.mouse.move(40, 600)
    sayfa.mouse.down()
    sayfa.mouse.move(140, 640, steps=4)
    sayfa.mouse.up()
    degisen = sayfa.evaluate(durum)
    with yenile():
        pass
    sayfa.wait_for_timeout(200)
    if degisen == ilk or sayfa.evaluate(durum) != degisen:
        hata.append(f"yakınlaştırma/kaydırma korunmadı: {ilk} {degisen} {sayfa.evaluate(durum)}")
    sayfa.click("#sema-sigdir")
    if sayfa.evaluate(durum) != ilk:
        hata.append("Sığdır ilk görünüme dönmedi")

    sayfa.click(".sekmeler [data-gorunum=ofis]")
    sayfa.wait_for_function("window.__hazir === true", timeout=60000)
    sayfa.wait_for_timeout(2500)
    if abs(sayfa.evaluate(sekme) - sema_x) > .5:
        hata.append(f"sekme düğmesi kayıyor: şema {sema_x}, ofis {sayfa.evaluate(sekme)}")
    s = sayfa.evaluate(JS)
    boy = sayfa.evaluate("(() => { const k = document.getElementById('sahne'), c = k.querySelector('canvas'); "
                         "return [c.clientWidth, c.clientHeight, k.clientWidth, k.clientHeight]; })()")
    if boy[:2] != boy[2:] or s["cakisma"] or s["tasma"] or s["eksik"] or s["mudur"] != 2:
        hata.append(f"Şemadan 3D'ye dönüş: {boy} {s['cakisma'][:3]} {s['tasma'][:3]} {s['eksik'][:3]}")
    if not sayfa.url.endswith("#ofis"):
        hata.append("hash #ofis olmadı")
    sayfa.click(".sekmeler [data-gorunum=sema]")
    sayfa.goto(taban)  # hash yok: localStorage
    sayfa.wait_for_function("window.__semaHazir === true", timeout=60000)
    sayfa.goto(taban + "?x=1#ofis")  # hash önceliklidir
    sayfa.wait_for_function("window.__hazir === true", timeout=60000)
    if sayfa.locator("#sahne").is_hidden() or not sayfa.locator("#sema").is_hidden():
        hata.append("hash localStorage'a üstün gelmedi")
    return hata


def komut_denetimi(sayfa, gidenler, cikti):
    """Sahte uçlarla komut kutusu: etkin hâl, yenilemede korunma, onay, gönderim."""
    hata = []
    metin = "S5 B7'de kamerayı biraz geri al <b>x</b>"
    kutu = sayfa.locator("#komut-metin")
    if kutu.is_disabled() or kutu.get_attribute("maxlength") != "2000":
        return ["komut kutusu etkin değil ya da sınırsız"]
    kutu.click()
    kutu.type(metin)
    with sayfa.expect_response("**/api/durum"):  # bir yenileme geçsin
        pass
    if kutu.input_value() != metin or not sayfa.evaluate("document.activeElement.id === 'komut-metin'"):
        hata.append("yenileme kutunun içeriğini ya da odağını bozdu")
    sayfa.screenshot(path=str(cikti / "ofis-panel.png"))
    sayfa.click("#komut-gonder")
    beklenen = "Bu mesaj iş bitince ustabasi-video işine gidecek, hesap 2 limitini harcar."
    if sayfa.locator("#onay-metin").text_content() != beklenen or sayfa.locator("#onay-mesaj").text_content() != metin or gidenler:
        hata.append("onay penceresi yanlış ya da onaysız gönderildi")
    sayfa.click("#onay-vazgec")
    if gidenler:
        hata.append("vazgeçince gönderildi")
    sayfa.click("#komut-gonder")
    sayfa.click("#onay-tamam")
    try:
        sayfa.wait_for_function("document.getElementById('komut-sonuc').textContent === 'Kuyruğa eklendi: ustabasi-video'",
                                timeout=15000)
    except Exception:
        hata.append("sonuç panelde görünmedi")
    if gidenler != [({"oturum_id": "s-h2", "mesaj": metin}, "sahte-belirtec", "application/json")]:
        hata.append(f"POST sözleşmeye uymuyor: {gidenler}")
    return hata


def durum_denetimi(sayfa, taban):
    """Kapalı ve yakında hâlleri; müdür listesi."""
    hata = []
    for secim, beklenen in (("s-h2", KAPALI_NOTU), ("s-codex", BASKA_NOTU), ("s-alt1", BASKA_NOTU),
                            ("s-mud1", BASKA_NOTU), ("mudur", "Bir gorev.py işi seç")):
        sayfa.goto(taban + "?secili=" + secim)
        sayfa.wait_for_function("window.__hazir === true", timeout=60000)
        gorulen = sayfa.locator("#komut-not").text_content()
        if gorulen != beklenen or not sayfa.locator("#komut-metin").is_disabled() or not sayfa.locator("#komut-gonder").is_disabled():
            hata.append(f"{secim}: komut kutusu '{gorulen}'")
    if sayfa.locator(".oturumlar button").count() != 3:
        hata.append("müdür listesinde 3 oturum yok")
    return hata


def mudur_denetimi(sayfa, cikti):
    """Müdür kartına ve müdür maskotuna tıklayınca panelde oturum listesi açılır."""
    hata = []
    liste = "() => document.querySelector('#icerik h2')?.textContent === 'Müdür' && [...document.querySelectorAll('#icerik .oturumlar button')].filter(e => e.getClientRects().length).length"
    sayfa.click(".mudur-kart")
    sayfa.wait_for_timeout(400)
    if sayfa.evaluate(liste) != 3:
        hata.append("müdür kartına tıklayınca 3 oturumluk liste açılmadı")
    sayfa.mouse.move(1300, 20)
    sayfa.wait_for_timeout(500)
    sayfa.screenshot(path=str(cikti / "ofis-mudur.png"))
    hata += iki_denetimi(sayfa)
    sayfa.keyboard.press("Escape")
    sayfa.wait_for_timeout(300)
    m = sayfa.evaluate("() => window.__maskotlar().find(q => q.ad === 'mudur')")
    sayfa.mouse.click((m["x0"] + m["x1"]) / 2, m["y0"] * .4 + m["y1"] * .6)
    sayfa.wait_for_timeout(400)
    if sayfa.evaluate(liste) != 3:
        hata.append("müdür maskotuna tıklayınca liste açılmadı")
    return hata


def zoom_denetimi(sayfa):
    """Uzaklaşınca ve yaklaşınca rozet okunur boyda kalır, kart ve tabelalarla çakışmaz."""
    hata = []
    for yon, adim in (("uzak", 500), ("yakın", -900)):
        sayfa.mouse.move(600, 520)
        sayfa.mouse.wheel(0, adim)
        sayfa.wait_for_timeout(600)
        s = sayfa.evaluate("""() => {
          const g = q => [...document.querySelectorAll(q)].filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect());
          const kes = (a,b) => a.left < b.right-.5 && b.left < a.right-.5 && a.top < b.bottom-.5 && b.top < a.bottom-.5;
          const rozet = g('.amblem'), model = g('.model-etiketi'), diger = g('.etiket,.mudur-kart,.tabela,.danisman-kart,.bekleme-etiket,.bekleme-tabela'), bo = window.__bosta();
          const pul = g('.fazla')[0], sh = document.getElementById('sahne').getBoundingClientRect();
          const pulTamam = !bo.n || (!!pul && pul.left >= sh.left && pul.right <= sh.right && pul.top >= sh.top && pul.bottom <= sh.bottom
            && bo.gorunen + bo.n + bo.mudur + bo.alt + bo.danisman === bo.bar);
          return {pulTamam, n: bo.n, enKucuk: Math.min(...rozet.map(r => r.width)),
                  kart: [...rozet, ...model].filter(a => diger.some(b => kes(a,b))).length};
        }""")
        if s["enKucuk"] < 20 or s["kart"]:
            hata.append(f"{yon}: en küçük rozet {s['enKucuk']}px, kartla çakışan rozet {s['kart']}")
        if not s["pulTamam"]:
            hata.append(f"{yon}: +{s['n']} pulu ekranda değil ya da boşta toplamı tutmuyor")
    return hata


def yakin_cek(sayfa, yol):
    """Amblemlere yaklaşır: bütün maskotlar kadrajda kalacak en yakın görünüm, lejant sabit."""
    olc = """() => { const a = window.__maskotlar();
      return {x0: Math.min(...a.map(q => q.x0)), x1: Math.max(...a.map(q => q.x1)),
              y0: Math.min(...a.map(q => q.y0)), y1: Math.max(...a.map(q => q.y1))}; }"""
    en, boy = 1440 - 320, 900

    def ortala():
        m = sayfa.evaluate(olc)
        sayfa.mouse.move(60, 700)
        sayfa.mouse.down()
        sayfa.mouse.move(60 + en / 2 - (m["x0"] + m["x1"]) / 2, 700 + boy / 2 - (m["y0"] + m["y1"]) / 2, steps=4)
        sayfa.mouse.up()
        return m

    m = ortala()
    carpan = min((en - 90) / (m["x1"] - m["x0"]), (boy - 300) / (m["y1"] - m["y0"]))
    sayfa.mouse.move(en / 2, boy / 2)
    sayfa.mouse.wheel(0, -math.log(carpan) / .0013)
    sayfa.wait_for_timeout(300)
    ortala()
    sayfa.mouse.move(1300, 20)
    sayfa.wait_for_timeout(1200)
    sayfa.screenshot(path=str(yol))


def sunucu_ac(gecici):
    """Ayrı portta geçici sunucu; kuyruk boş geçici klasörde, gorev.py yerine boş betik. Açık sunucuya dokunmaz."""
    sahte = pathlib.Path(gecici) / "sahte_gorev.py"
    sahte.write_text("print('sahte gorev.py: hiçbir şey gönderilmedi')\n", encoding="utf-8")
    ortam = {**os.environ, "AJAN_OFISI_GOREV_PY": str(sahte), "AJAN_OFISI_KUYRUK": str(pathlib.Path(gecici) / "kuyruk")}
    s = subprocess.Popen([sys.executable, "-c", "import sys, sunucu; sys.exit(sunucu.main([], portlar=range(8790, 8800)))"],
                         cwd=KOK, env=ortam, stdout=subprocess.PIPE, text=True)
    taban = s.stdout.readline().strip()
    if not taban.startswith("http://127.0.0.1:"):
        s.kill()
        sys.exit("Geçici sunucu açılamadı (8790-8799 dolu olabilir)")
    return s, taban


def birlestir(parcalar, yol):
    resimler = [Image.open(io.BytesIO(p)).convert("RGB") for p in parcalar]
    tuval = Image.new("RGB", (max(r.width for r in resimler), sum(r.height for r in resimler)), "white")
    y = 0
    for r in resimler:
        tuval.paste(r, (0, y))
        y += r.height
    tuval.save(yol)


def model_karesi(sayfa, taban, yol):
    """3D ve şema tek karede; model değişince etiket güncellenir, modelsiz ajanda etiket yoktur."""
    s = sayfa.evaluate(JS)
    hata = s["cakisma"] + s["tasma"] + s["eksik"] + s["baskasi"]
    beklenen = {"Fable 5.2 +1", "Opus 5.5", "Sonnet 5.5", "Haiku 4.5", "gpt-6.1-sol", "gemini-4-neon-high", "deepseek-v4-pro"}
    gorulen = set(sayfa.locator(".model-etiketi:visible").all_text_contents())
    if beklenen - gorulen:
        hata.append(f"3D'de eksik model etiketi: {beklenen - gorulen}")
    if sayfa.locator('.model-etiketi[data-id="o-yok"]:visible').count():
        hata.append("modelsiz ajanda etiket var")
    ust = sayfa.screenshot()
    sayfa.click('.model-etiketi[data-id="o-h2"]')
    satir = sayfa.locator("#icerik dd .s-model")
    if satir.text_content() != "Opus 5.5" or satir.get_attribute("title") != "claude-opus-5-5":
        hata.append("panelde Model satırı yok ya da ham ad title'da değil")
    sayfa.click(".sekmeler [data-gorunum=sema]")
    sayfa.wait_for_function("window.__semaHazir === true", timeout=60000)
    sayfa.wait_for_timeout(1500)
    t = sayfa.evaluate(SEMA_JS)
    hata += t["cakisma"] + t["tasma"]
    haplar = set(sayfa.locator(".skart .s-model").all_text_contents())
    if (beklenen - haplar) or sayfa.locator(".skart.ekip .s-model").count() != 2:
        hata.append(f"şemada eksik model hapı: {beklenen - haplar}")
    if t["enKucukYazi"] < 11:
        hata.append(f"şemada yazı çok küçük: {t['enKucukYazi']:.1f}px")
    birlestir([ust, sayfa.screenshot()], yol)
    return hata, s["model"], len(haplar)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1 and sys.argv[1] != "-":
        return cek(sys.argv[1].rstrip("/") + "/")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        sunucu_sureci, taban = sunucu_ac(gecici)
        try:
            return cek(taban)
        finally:
            sunucu_sureci.kill()
            sunucu_sureci.wait()


SERIT_JS = """() => {
  const h = document.querySelector('header'), hr = h.getBoundingClientRect();
  const c = [...h.children].filter(e => e.getClientRects().length), r = c.map(e => e.getBoundingClientRect());
  const kapat = document.getElementById('ofisi-kapat').getBoundingClientRect(), fazla = document.getElementById('serit-fazla');
  return {yukseklik: h.offsetHeight, ustler: [...new Set(r.map(q => Math.round(q.top)))], kapatBoy: Math.round(kapat.height),
          sagBosluk: Math.round(hr.right - kapat.right), enSag: Math.round(Math.max(...r.map(q => q.right)) - kapat.right),
          cakisan: r.filter((q, i) => i && q.left < r[i-1].right - .5).length,
          kisilan: [...h.classList].map(s => s.slice(4)), title: fazla.hidden ? '' : fazla.title,
          bosta: document.querySelector('header .hap.hazir').title};
}"""


def sentetik_uzun():
    """Uzun sayaç metni: üç haneli sayılar ve Boşta dökümü (köşede, müdürde, alt ajan)."""
    d = sentetik()
    kalip = {a["oturum_id"]: a for a in d["ajanlar"]}
    for kimlik, n in (("s-bos0", 130), ("s-codex", 110), ("s-bek2", 105), ("s-mud3", 12), ("s-mudalt", 14)):
        for i in range(n):
            ek = {"oturum_id": f"{kimlik}-{i}"}
            if kimlik == "s-mudalt":
                ek["durum"] = "bosta"
            d["ajanlar"].append({**kalip[kimlik], **ek})
    return d


def serit_denetimi(tarayici, taban, cikti):
    """Üst şerit her genişlikte tek satır, "Ofisi kapat" sağda; 1280 px'te iki görünümün şeridi serit-dar.png'ye."""
    hata, parcalar = [], []
    sayfa = tarayici.new_page(viewport={"width": 1600, "height": 900})
    sayfa.on("pageerror", lambda e: hata.append(str(e)))
    sayfa.route("**/api/durum", lambda yol, _: yol.fulfill(content_type="application/json", body=json.dumps(sentetik_uzun())))
    takvim_yolla(sayfa)
    sayfa.goto(taban + "#ofis")
    sayfa.wait_for_function("window.__hazir === true", timeout=60000)
    for en in (1920, 1600, 1280, 1024, 800, 1600, 1280):
        sayfa.set_viewport_size({"width": en, "height": 900})
        for gorunum in ("ofis", "sema", "takvim"):
            sayfa.click(f".sekmeler [data-gorunum={gorunum}]")
            sayfa.wait_for_timeout(700)
            s = sayfa.evaluate(SERIT_JS)
            print(f"serit {en} {gorunum}: yükseklik={s['yukseklik']} top={s['ustler']} kapat sağ boşluk={s['sagBosluk']}px "
                  f"boy={s['kapatBoy']} kısalan={s['kisilan']}")
            if (len(s["ustler"]) != 1 or s["yukseklik"] > 80 or s["kapatBoy"] > 36 or abs(s["sagBosluk"] - 18) > 1
                    or s["enSag"] > 0 or s["cakisan"]):
                hata.append(f"şerit {en} {gorunum}: {s}")
            if gorunum == "ofis" and "uyuyor" not in s["bosta"] + s["title"]:
                hata.append(f"şerit {en}: Boşta ayrıntısı title'da yok")
            if en == 1280 and len(parcalar) < 2:
                parcalar.append(sayfa.screenshot(clip={"x": 0, "y": 0, "width": en - 320, "height": s["yukseklik"]}))
    birlestir(parcalar, cikti / "serit-dar.png")
    print(f"serit-dar: hata={len(hata)} {hata[:4]}")
    print("  ->", cikti / "serit-dar.png")
    sayfa.close()
    return hata


def cek(taban):
    cikti = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else KOK / "kanit"
    cikti.mkdir(parents=True, exist_ok=True)
    kotu = False
    with sync_playwright() as p:
        tarayici = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        kareler = (("ofis-canli", "", None, (1600, 1000), 1),
                   ("ofis-panel", "?secili=s-h2", sentetik, (1600, 1000), 1),
                   ("ofis-karma", "", sentetik_karma_modelli, (1600, 1000), 1),
                   ("ofis-lejant-yakin", "", sentetik_lejant, (1440, 900), 1),
                   ("ofis-mudur", "", sentetik, (1600, 1000), 1),
                   ("komut-halleri", "", sentetik, (1600, 1000), 1),
                   ("sema-canli", "#sema", None, (1600, 1000), 1),
                   ("sema-karma", "#sema", sentetik_sema_modelli, (1600, 1000), 1),
                   ("sekmeler", "#sema", sentetik_sema_modelli, (1600, 1000), 2),
                   ("model-etiketi", "#ofis", sentetik_model, (1600, 1000), 1),
                   ("komut-kuyruk", "?secili=o-h2#sema", sentetik_kuyruk, (1600, 1000), 1),
                   ("ofis-danisman", "#ofis", sentetik_danisman, (1600, 1000), 1),
                   ("bekleme-odasi", "#ofis", sentetik_danisman, (1600, 1000), 1),
                   ("takvim", "#takvim", sentetik_danisman, (1600, 1000), 1))
        for ad, sorgu, uret, (en, boy), olcek in kareler:
            sayfa = tarayici.new_page(viewport={"width": en, "height": boy}, device_scale_factor=olcek)
            hatalar, dis = [], []
            sayfa.on("pageerror", lambda e: hatalar.append(str(e)))
            # swiftshader'ın ekran görüntüsü alırken verdiği sürücü uyarıları sayfa hatası değildir
            # (sayfa kendi başına blitFramebuffer çağırmaz)
            sayfa.on("console", lambda m: m.type in ("error", "warning")
                     and not any(x in m.text for x in ("GPU stall", "glBlitFramebuffer"))
                     and hatalar.append(m.text))
            sayfa.on("request", lambda q: urlsplit(q.url).scheme in ("http", "https", "ws", "wss")
                     and urlsplit(q.url).hostname != "127.0.0.1" and dis.append(q.url))
            gidenler = []

            def komut(yol, _, ad=ad, gidenler=gidenler, hatalar=hatalar):
                # hiçbir karede istek gerçek sunucuya gitmez
                if ad != "ofis-panel":
                    hatalar.append("beklenmeyen komut isteği")
                    return yol.abort()
                q = yol.request
                gidenler.append((q.post_data_json, q.headers.get("x-ofis-belirtec"), q.headers.get("content-type")))
                yol.fulfill(content_type="application/json", body=json.dumps({"tamam": True, "is": "ustabasi-video"}))

            durum = {"ver": uret}

            def iptal(yol, _, ad=ad, gidenler=gidenler, hatalar=hatalar, durum=durum):
                if ad != "komut-kuyruk":
                    hatalar.append("beklenmeyen iptal isteği")
                    return yol.abort()
                q = yol.request
                gidenler.append((q.post_data_json, q.headers.get("x-ofis-belirtec"), q.headers.get("content-type")))

                def iptalli():
                    d = sentetik_kuyruk()
                    d["kuyruk"][-1].update(durum="iptal", sonuc="")
                    return d
                durum["ver"] = iptalli
                yol.fulfill(content_type="application/json", body=json.dumps({"tamam": True}))

            sayfa.route("**/api/komut", komut)
            sayfa.route("**/api/komut/iptal", iptal)
            if uret:
                takvim_yolla(sayfa)
                sayfa.route("**/api/durum", lambda yol, _, durum=durum: yol.fulfill(
                    content_type="application/json", body=json.dumps(durum["ver"]())))
                sayfa.route("**/api/belirtec", lambda yol, _, acik=ad in ("ofis-panel", "model-etiketi", "komut-kuyruk"): yol.fulfill(
                    content_type="application/json", body=json.dumps({"belirtec": "sahte-belirtec", "komut_acik": acik})))
            sayfa.goto(taban + sorgu)
            sema = sorgu.endswith("#sema")
            hazir = "__semaHazir" if sema else "__takvimHazir" if sorgu.endswith("#takvim") else "__hazir"
            try:
                sayfa.wait_for_function(f"window.{hazir} === true", timeout=60000)
                # iki yoklama geçsin: canlı güncelleme de denetlensin
                sayfa.wait_for_timeout(7000)
            except Exception:
                print(ad, "sayfa hazır olmadı:", hatalar)
                return 1
            ek = []
            if ad in ("bekleme-odasi", "takvim"):
                yol = cikti / f"{ad}.png"
                ek = (bekleme_karesi if ad == "bekleme-odasi" else takvim_denetimi)(sayfa, yol)
                if ad == "takvim":  # bilerek verilen 500 yanıtının konsol satırı
                    hatalar[:] = [h for h in hatalar if "status of 500" not in h]
                print(f"{ad}: hata={len(ek)} sayfa hatası={len(hatalar)} dış istek={len(dis)}")
                for satir in ek[:12] + hatalar[:5] + dis[:5]:
                    print("   -", satir)
                print("  ->", yol)
                kotu |= bool(ek or hatalar or dis)
                sayfa.close()
                continue
            if ad in ("model-etiketi", "komut-kuyruk"):
                yol = cikti / f"{ad}.png"
                if ad == "model-etiketi":
                    ek, n3, n2 = model_karesi(sayfa, taban, yol)
                    print(f"{ad}: 3D etiket={n3} şema farklı model={n2} hata={len(ek)} sayfa hatası={len(hatalar)} dış istek={len(dis)}")
                else:
                    t = sayfa.evaluate(SEMA_JS)
                    sayfa.screenshot(path=str(yol))
                    ek = t["cakisma"] + t["tasma"] + kuyruk_denetimi(sayfa, gidenler, durum)
                    print(f"{ad}: hata={len(ek)} sayfa hatası={len(hatalar)} dış istek={len(dis)}")
                for satir in ek[:12] + hatalar[:5] + dis[:5]:
                    print("   -", satir)
                print("  ->", yol)
                kotu |= bool(ek or hatalar or dis)
                sayfa.close()
                continue
            if ad == "sekmeler":
                # iki görünümün üst şeridi alt alta; sekme düğmeleri aynı yerde olmalı
                parcalar, yerler = [], []
                for gorunum in ("ofis", "sema", "takvim"):
                    sayfa.click(f".sekmeler [data-gorunum={gorunum}]")
                    sayfa.wait_for_timeout(1200)
                    yerler.append(sayfa.evaluate("JSON.stringify([...document.querySelectorAll('.sekmeler button')]"
                                                 ".map(e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }))"))
                    h = sayfa.evaluate("document.querySelector('header').offsetHeight")
                    parcalar.append(sayfa.screenshot(clip={"x": 0, "y": 0, "width": en - 320, "height": h}))
                birlestir(parcalar, cikti / f"{ad}.png")
                print(f"{ad}: düğme [x,y,en,boy] ofis={yerler[0]} şema={yerler[1]} takvim={yerler[2]} sayfa hatası={len(hatalar)} dış istek={len(dis)}")
                print("  ->", cikti / f"{ad}.png")
                kotu |= bool(hatalar or dis or len(set(yerler)) != 1)
                sayfa.close()
                continue
            if sema:
                sayfa.screenshot(path=str(cikti / f"{ad}.png"))
                s = sayfa.evaluate(SEMA_JS)
                if ad == "sema-karma":
                    ek = sema_denetimi(sayfa, taban)
                    # Sığdır'da metin okunur kalmalı
                    if s["enKucukYazi"] < 11:
                        ek.append(f"yazı çok küçük: {s['enKucukYazi']:.1f}px")
                print(f"{ad}: kart={s['kart']} ajan={s['ajan']} ekip={s['ekip']} ölçek={s['olcek']:.2f} en küçük yazı={s['enKucukYazi']:.1f}px")
                print(f"  çakışma={len(s['cakisma'])} taşma={len(s['tasma'])} sayfa hatası={len(hatalar)} dış istek={len(dis)} davranış hatası={len(ek)}")
                for satir in (s["cakisma"] + s["tasma"])[:8] + ek + hatalar[:5] + dis[:5]:
                    print("   -", satir)
                print("  ->", cikti / f"{ad}.png")
                kotu |= bool(s["cakisma"] or s["tasma"] or s["uyari"] or ek or hatalar or dis)
                sayfa.close()
                continue
            if ad == "komut-halleri":
                ek = durum_denetimi(sayfa, taban)
                print(f"komut kutusu kapalı/yakında hâlleri: hata={len(ek)} {ek} sayfa hatası={len(hatalar)} dış istek={len(dis)}")
                kotu |= bool(ek or hatalar or dis)
                sayfa.close()
                continue
            if ad == "ofis-mudur":
                ek = mudur_denetimi(sayfa, cikti)
                print(f"müdür listesi (kart ve maskot tıklaması): hata={len(ek)} {ek} sayfa hatası={len(hatalar)} dış istek={len(dis)}")
                print("  ->", cikti / f"{ad}.png")
                kotu |= bool(ek or hatalar or dis)
                sayfa.close()
                continue
            if ad != "ofis-panel":
                sayfa.screenshot(path=str(cikti / f"{ad}.png"))
            s = sayfa.evaluate(JS)
            olcum = sayfa.evaluate("window.__olcum")
            print(f"{ad}: masa={s['masa']} yardimci={s['yardimci']} dinlenme={s['dinlenme']} +{s['fazla']} "
                  f"etiket={s['etiket']}/{s['maskot']} {s['boylar']} en küçük yazı={s['enKucukYazi']}px")
            print(f"  çakışma={len(s['cakisma'])} taşma={len(s['tasma'])} sayfa hatası={len(hatalar)} "
                  f"dış istek={len(dis)} fps={olcum['fps']} draw call={olcum['cizim']} (swiftshader)")
            if ad == "ofis-panel":
                ek = komut_denetimi(sayfa, gidenler, cikti)
            print(f"  müdür oturumu={s['mudur']} rozet={s['rozet']} (en küçük {s['enKucukRozet']:.0f}px) eksik={len(s['eksik'])} komut hatası={len(ek)}")
            print(f"  kart x başka masanın maskotu/monitörü={len(s['baskasi'])} çalışan masada tam kart yok={len(s['tamsiz'])}")
            bo = s["bosta"]
            print(f"  boşta: şerit={bo['bar']} = köşede görünen {bo['gorunen']} + pul {bo['pul'] or '-'} + müdür {bo['mudur']} + alt {bo['alt']} {bo['ayrinti']}")
            for satir in (s["cakisma"] + s["tasma"] + s["baskasi"])[:8] + s["eksik"] + ek + hatalar[:5] + dis[:5]:
                print("   -", satir)
            # 16 masaya kadar her masada tam kart beklenir; daha kalabalıkta kısaltma serbest
            kotu |= bool(s["cakisma"] or s["tasma"] or s["baskasi"] or hatalar or dis or s["uyari"] or s["eksik"] or ek
                         or (s["tamsiz"] and s["masa"] + s["yardimci"] <= 16))
            if ad == "ofis-karma":
                ek_iki = iki_denetimi(sayfa)
                print(f"  hesap 2 işareti denetimi: hata={len(ek_iki)} {ek_iki}")
                kotu |= bool(ek_iki)
                ek_zoom = zoom_denetimi(sayfa)
                print(f"  yakınlaştırma denetimi: hata={len(ek_zoom)} {ek_zoom[:6]}")
                kotu |= bool(ek_zoom)
            if ad == "ofis-lejant-yakin":
                yakin_cek(sayfa, cikti / f"{ad}.png")
            if ad == "ofis-danisman":
                ek_dan = danisman_denetimi(sayfa, taban)
                print(f"  danışman ve Dot denetimi: hata={len(ek_dan)} {ek_dan}")
                kotu |= bool(ek_dan)
            print("  ->", cikti / f"{ad}.png")
            sayfa.close()
        ek_alti = alti_ekran_denetimi(tarayici, taban)
        print(f"H2 altı ekran tek tek: hata={len(ek_alti)} {ek_alti}")
        kotu |= bool(ek_alti)
        kotu |= bool(serit_denetimi(tarayici, taban, cikti))
        tarayici.close()
    return 1 if kotu else 0


if __name__ == "__main__":
    sys.exit(main())
