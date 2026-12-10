# Ajan Ofisi · Codemr Süper Ajans

Bilgisayarında çalışan yapay zekâ ajanlarını (Claude Code, Codex, Gemini / Antigravity, DeepSeek ve alt ajanlar) tek bir sayfada canlı gösteren yerel panel. Ajanlar 3D bir ofiste masalarda oturur: çalışan yazıyor, izin bekleyen el kaldırıyor, boştaki dinlenme köşesinde uyuyor. Aynı veri bir şema (ağaç) ve bir takvim görünümünde de var.

## Ekran

- **Ofis (3D):** three.js ile çizilen izometrik ofis. Müdür masası (senin konuştuğun oturumlar), ajan masaları, alt ajan yardımcı masaları, dinlenme köşesi, bekleme odası.
- **Şema:** Sen → Müdür → araç grupları → alt ajan ekipleri. Yakınlaştır, kaydır, sığdır.
- **Takvim:** zamanlanmış işler (Claude zamanlanmış görevleri, Windows Görev Zamanlayıcı); salt okunur.
- Her kartta durum, "şu an" ne yaptığı, model adı ve görev listesi varsa ilerleme çubuğu (`3/7`).

## Kurulum

Gereken: Windows 10/11 ve Python 3.14 (yalnız standart kütüphane, `pip install` gerekmez). Testler için `pytest` ve Node.js; ekran kanıtı betiği (`kanit.py`) için ayrıca Playwright ve Pillow.

    git clone <bu depo> ajan-ofisi
    cd ajan-ofisi
    py -3.14 sunucu.py --ac          # sunucuyu açar, tarayıcıda sayfayı açar

Adres `http://127.0.0.1:8765/` (doluysa 8766-8775). Kapatmak için sayfadaki **Ofisi kapat** düğmesi.

İsteğe bağlı:

    py -3.14 kisayol_kur.py          # ikon üretir, masaüstüne kısayol koyar
    py -3.14 toplayici.py            # yalnız veriyi JSON olarak ekrana basar
    py -3.14 sunucu.py --komut-kapali   # ajanlara mesaj kuyruğunu kapatır

Ortam değişkenleri: `AJAN_OFISI_HESAP2_KLASOR` (ikinci Claude hesabının ayar klasörü, varsayılan `.claude-hesap2`), `AJAN_OFISI_GOREV_PY` (kendi iş başlatıcı betiğin), `AJAN_OFISI_KUYRUK` (mesaj kuyruğu klasörü).

## Testler

    py -3.14 -m pytest -q testler
    node --test testler/*.mjs

## Klasörler

- `toplayici.py`, `adim.py`, `dot_kaynak.py`, `tahmin.py`, `takvim.py`: veriyi yerel dosyalardan okuyan katman.
- `sunucu.py`, `kuyruk.py`: yerel HTTP sunucusu ve mesaj kuyruğu.
- `web/`: arayüz (saf ES modülleri + three.js, derleme adımı yok).
- `ajanlar/`: örnek Claude Code alt ajan tanımları (`~/.claude/agents/` altına kopyalanır).
- `PROMPT.md`: kendi ajan ofisini Claude Code ile sıfırdan kurdurmak için tek bir prompt.
- `BENIOKU.md`: ayrıntılı teknik not (durum kuralları, kaynaklar, bilinen eksikler).

## Gizlilik

Her şey yalnız senin bilgisayarında çalışır. Sunucu yalnız `127.0.0.1`'i dinler, Host ve Origin başlıklarını denetler. Veri dışarı gönderilmez, model çağrısı yapılmaz, ajanlara kendiliğinden mesaj gitmez. Toplayıcı ajan günlüklerinin yalnız son kısmını okur; metinler ekrana gelmeden önce API anahtarı, belirteç ve parola desenlerine karşı maskelenir ve 80 karaktere kesilir. Maskeleme desen tabanlıdır, kesin güvence değildir: ekran görüntüsü paylaşırken yine de bak.

Okunan dosya biçimleri (Claude, Codex, Gemini günlükleri) belgelenmiş arayüz değildir; araçlar güncellenince bir kaynak bozulabilir, panel o kaynağı hata olarak gösterip çalışmaya devam eder.

## Lisans

MIT, bkz. `LICENSE`. three.js kendi MIT lisansıyla gelir (`web/vendor/LICENSE`).
