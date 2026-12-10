# Kendi ajan ofisini kur: Claude Code için tek prompt

Boş bir klasörde Claude Code'u aç ve aşağıdaki kutunun tamamını yapıştır. Bu depodaki kodu indirmeden aynı mimariyi kendi bilgisayarına göre sıfırdan kurdurur. Hazır kodu kullanmak istersen `README.md`deki kurulum yeterli.

```text
Bu klasörde "Ajan Ofisi" adlı yerel bir web paneli kur. Amaç: bu bilgisayarda çalışan yapay zekâ kodlama ajanlarını (Claude Code oturumları ve alt ajanları; varsa Codex CLI, Gemini CLI / Antigravity) tek sayfada canlı göstermek. Her şey yalnız bu bilgisayarda kalır: ağa veri gönderme, model çağrısı yapma, ajanlara kendiliğinden mesaj gönderme, süreç öldürme.

## Kısıtlar
- Arka uç: Python (sürümü önce `py --version` / `python3 --version` ile öğren), YALNIZ standart kütüphane. Ön uç: derleme adımı olmayan saf ES modülleri + three.js (web/vendor/ altına three.module.js ve LICENSE dosyasını koy, CDN kullanma).
- İşletim sistemini öğren ve süreç listesini ona göre oku (Windows'ta ctypes ile, Linux/macOS'ta /proc ya da `ps`). Ortam değişkenlerini ve süreç belleğini OKUMA.
- Kod Türkçe ya da İngilizce adlandırılabilir ama tutarlı olsun. Her katman için test yaz (pytest + `node --test`), bitirmeden testleri çalıştır.
- Başlamadan önce bana bir plan göster (dosyalar, veri biçimi, durum kuralları) ve onayımı bekle. Sonra katman katman kur, her katmandan sonra testleri koş.

## Mimari (üç katman)

### 1) Toplayıcı (toplayici.py): ajan günlüklerini okur, tek bir JSON anlık görüntüsü üretir
- Kaynaklar (önce bu makinede gerçekten var mı bak, olmayanı sessizce atla, okunamayanı `hatalar` listesine yaz):
  - Claude Code: `~/.claude/sessions/<pid>.json` (açık oturum, durum: busy/idle/waiting), `~/.claude/projects/<proje>/<oturum>.jsonl` (son araç çağrısı ve asistan metni), alt ajanlar `.../<oturum>/subagents/agent-*.jsonl` + `.meta.json`. İsteğe bağlı ikinci hesap: `CLAUDE_CONFIG_DIR` ile ayrı klasör (adı ortam değişkeniyle ayarlanabilsin).
  - Codex: `~/.codex/sessions/**/rollout-*.jsonl`. Gemini / Antigravity: `~/.gemini/` altı. Biçimler belgelenmiş arayüz değil; dosyaları açıp gerçek yapıya bak, varsayım yapma.
- Büyük dosyayı baştan okuma: yalnız sonundan 64 KB oku, yarım satırı at. Anahtar/.key/çerez/kimlik dosyalarını hiç açma.
- Her ajan kaydı: `ad, arac, hesap, durum, su_an, proje, basladi, son_etkinlik, sure_dk, oturum_id, ust_oturum, model, etkilesimli, ilerleme`.
- Durum kuralları (sırayla): süreç yok → `kapali`; Claude kaydı waiting → `bekliyor`, idle → `bosta`; sonucu gelmemiş araç çağrısı + 60 sn sessiz → `bekliyor`; son yazım 60 sn'den yeni → `calisiyor`; 10 dk'dan eski → `bosta`; arada: tur bittiyse `bosta`, bitmediyse `calisiyor`. Kapalı oturum yalnız son 30 dk ve araç başına en çok 5 tane listelenir.
- "Şu an" metni araç adı + kısa hedef olsun (`Edit: sahne.js`, `Bash: pytest`); dosya içeriği, araç sonucu, alt ajan raporu ve ham komut satırı ASLA çıktıya girmesin.
- GİZLEME: her metni önce maskele sonra 80 karaktere kes. Desenler: `sk-…`, `AIza…`, `ghp_/gho_/github_pat_/xox…/hf_/npm_…`, `AKIA…`, JWT (`eyJ…`), `Bearer/Basic …`, URL içi `kullanici:parola@`, `password=/token:/api_key=` biçimli atamalar, `--token xyz` bayrakları, PRIVATE KEY blokları, 32+ karakter hex ve karışık harf+rakam uzun dizgeler. Düz metne ve dosya yollarına dokunmadığını da test et.
- İlerleme: ajanın günlüğündeki görev listesinden (TodoWrite, TaskCreate/TaskUpdate gibi araç çağrıları) `biten/toplam` çıkar. Liste yoksa yüzde UYDURMA; yalnız "süre: N dk" ya da yüzdesiz akan şerit göster.
- Tek başına da çalışsın: `toplayici.py` (JSON ekrana), `--cikti dosya.json`, `--izle`.

### 2) Yerel sunucu (sunucu.py)
- `ThreadingHTTPServer`, YALNIZ 127.0.0.1, port 8765 (doluysa 8766-8775; aynı uygulama zaten açıksa `/api/kimlik` ile anla ve onu kullan). `--ac` bayrağı tarayıcıyı açsın.
- Uçlar: `GET /api/durum` (son anlık görüntü), `GET /api/takvim` (zamanlanmış işler, salt okunur, 60 sn önbellek), `GET /api/belirtec`, `POST /api/komut`, `POST /api/komut/iptal`, `POST /api/kapat`, geri kalanı `web/` altından statik dosya.
- Toplayıcı arka plan iş parçacığında çalışsın: sayfa açıkken 3 sn, değilken 15 sn aralık.
- Güvenlik: Host başlığı yalnız `127.0.0.1:<port>` / `localhost:<port>`; POST'larda Origin denetimi ve rastgele belirteç başlığı (`X-Ofis-Belirtec`); yol gezinmesini (`..`, `%5c`, sürücü harfi, UNC) reddet; MIME türlerini elle eşle; gövde en çok 32 KB, mesaj en çok 2000 karakter.
- Komut kuyruğu (kuyruk.py, isteğe bağlı): kullanıcı bir arka plan işine mesaj yazar, mesaj diske kuyruğa girer, iş bitince `subprocess` ile `shell=False` olarak devam komutu çalıştırılır. Çalışma klasörü ve iş adı istemciden ALINMAZ, sunucu kendi kaydından bulur. Bekleyen mesaj iptal edilebilir. `--komut-kapali` bayrağı bu özelliği kapatır.

### 3) Web arayüzü (web/)
- Üç sekme: **Ofis (3D)**, **Şema**, **Takvim**; seçim adresteki `#ofis/#sema/#takvim` ve localStorage ile hatırlansın. Gizli sekmede 3D çizim dursun.
- Yerleşim mantığını DOM'dan ayrı, saf fonksiyonlar olarak yaz (yerlesim.js, sema-yerlesim.js, ilerleme.js) ve node testleriyle sına.
- 3D ofis (three.js): izometrik oda; araç başına renkli, kodla çizilmiş maskot (Claude turuncu, Codex koyu, Gemini mavi…), göğüste amblem ve isimlik. Müdür masası = benim doğrudan konuştuğum etkileşimli oturumlar (arka planda `-p`/SDK işleri ve alt ajanlar müdür değildir). Çalışan ve bekleyen ajan masaya oturur, bekleyen el kaldırır; alt ajan üst oturumunun yanındaki küçük yardımcı masaya; boştakiler dinlenme köşesinde, 30 dk'dan uzun boşta olanın üstünde "Zzz". Kalabalıkta fazlası "+N". Kartta araç, model, "şu an" ve ilerleme çubuğu. Tıklayınca sağ panelde ayrıntı.
- Şema: Sen → Müdür → araç grupları → alt ajan "EKİP" kartları; tekerlekle yakınlaştır, sürükle, "Sığdır". Nokta rengi: çalışıyor turuncu, bekliyor sarı, hazır yeşil, uyuyor gri.
- Takvim: son 12 saat, bugün, yarın, sonraki günler; yalnız okunur kaynaklardan (Claude zamanlanmış görevleri, işletim sisteminin görev zamanlayıcısı). Hiçbir görevi çalıştırma, değiştirme, silme.
- Üst şerit: çalışıyor / bekliyor / boşta sayıları ve "Son güncelleme N sn önce". Yoklama hata verirse sayfanın kalanı çalışmaya devam etsin.
- `index.html`de satır içi script kullanma; dış ağdan hiçbir şey yükleme.

## Bitti tanımı
- `py sunucu.py --ac` ile sayfa açılıyor ve bu bilgisayardaki gerçek ajanları doğru durumda gösteriyor. Bunu gerçek veriyle kontrol et: işletim sisteminin süreç listesini bağımsız olarak say ve toplayıcının sayılarıyla bir tablo halinde karşılaştır.
- Tüm pytest ve node testleri geçiyor; gizleme testleri sahte anahtarların çıktıda görünmediğini kanıtlıyor.
- Ofis ve Şema'dan birer ekran görüntüsü al (Playwright varsa), taşma ve üst üste binme var mı kendin bak.
- Kısa bir README yaz: kurulum, çalıştırma, okunan kaynaklar, gizlilik notu, bilinen eksikler (canlıda denenmeyen kaynakları açıkça yaz).
```

## İpuçları

- İş büyük; Claude Code'un plan kipinde başlatmak ve katman katman onaylamak iyi sonuç verir.
- `ajanlar/` klasöründeki alt ajan tanımlarını `~/.claude/agents/` altına kopyalarsan (ör. `kod-iscisi`, `Explore`) Claude işi bu işçilere bölebilir; ofiste de alt ajan masalarında görünürler.
