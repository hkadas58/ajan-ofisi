# Codemr Süper Ajans

Kısa tanıtım ve kurulum için `README.md`. Bu belge ayrıntılı teknik nottur.

Bu bilgisayardaki ajanları izometrik bir ofiste canlı gösteren yerel web uygulaması. Çalışan ve bekleyen ajan masasında oturur, boştaki dinlenme köşesine geçer.

## Başlatma ve kapatma

Gereken: Windows 10/11, Python 3.14 (yalnız standart kütüphane; geliştirme ve testler 3.14 ile yapıldı). Masaüstü kısayolunu kurduysan ona çift tıkla ya da:

    py -3.14 sunucu.py --ac      # sunucuyu açar, sayfayı da açar
    py -3.14 kisayol_kur.py      # ikonu üretir, kısayolu kurar, eski "Ajan Ofisi.lnk"yi kaldırır

Port 8765 doluysa 8766-8775 arasından boş olanı kullanılır.

Kapatmak için sayfadaki **Ofisi kapat** düğmesine bas. Yalnız sekmeyi kapatırsan sunucu 15 sn aralıkla çalışmaya devam eder.

## Sekmeler

Sayfanın üstünde **Ofis (3D)**, **Şema** ve **Takvim** sekmeleri var. Seçim adresteki `#ofis` / `#sema` / `#takvim` ile ve tarayıcıda (localStorage) hatırlanır; adresteki önceliklidir. Gizli sekmede 3D çizim durur. Görünümler aynı yoklama verisini ve aynı sağ paneli kullanır.

## Şema

- Ağaç: **Sen** → **Müdür** → araç grupları (müdür olmayan tüm hesap 2 Claude ajanları, ana hesabın Claude ajanları, Codex, Antigravity, Gemini, DeepSeek). Boş grup çizilmez, kapalı oturum gösterilmez.
- Alt ajanlar üst kartın altındaki **EKİP · n** kartındadır; müdürünkiler müdür kartının yanında. Müdür kartında 3, EKİP kartında 4 ajan (ad en çok 2 satır, tamamı üzerine gelince); fazlası **+N**. Adı ham URL olan oturum alan adı ve kısa yolla yazılır (`instagram.com/reel…`).
- Nokta rengi: çalışıyor turuncu, bekliyor sarı, hazır (30 dk'dan kısa boşta) yeşil, uyuyor gri. Boştaki kart soluktur.
- Tekerlek ya da − / + ile yakınlaştır, sürükleyerek kaydır, **Sığdır** ile hepsini gör. Yakınlaştırma yoklamada sıfırlanmaz.
- Yerleşim `web/sema-yerlesim.js` (saf fonksiyon), çizim `web/sema.js`.

## Yerleşim kuralı

- **Müdür masası:** hangi hesapta olursa olsun senin doğrudan konuştuğun etkileşimli (masaüstü/terminal) Claude oturumları. gorev.py işi, alt ajan ve hesap 2'nin `-p`/sdk işi müdür sayılmaz. Hesap 2 oturumunun 3D müdür ekranının hemen yanında **H2**, panel listesinde ve şema kartında **2** yazar. Müdür dinlenmeye gitmez.
- Müdürler arkada camlı yüksek platformda tek maskot olarak durur: en çok 6 ekran, fazlası **+N**. Tıklayınca oturum listesi açılır. Oturum yoksa "müdür yok" yazar.
- Her maskotta kodla çizilen amblem var: baş üstü rozet, göğüs ve isimlik. Sol altta lejant bulunur; hesap 2'de **2** yazar.
- Çalışan ve bekleyen oturum masaya oturur; bekleyen el kaldırır.
- Alt ajan küçük yardımcı masasına, üst oturumunun yanına oturur.
- Boşta ajan varsa dinlenme köşesinde en az bir uyuyan maskot görünür; fazlası **+N**. 30 dakikadan uzun boşta olanın üstünde Zzz çıkar.
- Kapalı oturum gösterilmez.

## Danışman · Fable

Modeli `claude-fable-*` olan ve müdür olmayan her kayıt, müdür köşesinin solundaki mor-altın odadadır; şemada müdürün solunda DANIŞMAN kartı olur. Normal masaya ve dinlenme köşesine gitmez.

- Çalışırken ya da beklerken masa yanar, balonda sorulan soru yazar. Panelin **Çalışanlar** listesinde **Danışman · …** adıyla görünür.
- Biten danışma 15 dk "son danışma: SS:DD, üst ad" yazar, sonra "Fable · boşta". Üst özetteki boşta dökümünde **biten danışma N** diye sayılır.
- Mantık `web/yerlesim.js` (`danismanMasasi`).

## Dot

ChatGPT/Codex masaüstü uygulamasının sanal asistanı. Ayrı maskot ve rozetle Codex masasının yanında oturur; bilgisayarı kullanıyorsa öyle yazar. `dot_kaynak.py`, `~/.codex/.codex-global-state.sqlite` dosyasını ve süreçlerin CPU artışını salt okur.

- Çalışıyor sayılması: son etkinlik 120 sn'den yeni ya da son 60 sn'de yerel komut/bilgisayar kullanımı. 30 dk etkinlik yoksa yerine "Codex uygulaması" kaydı görünür.
- Süre, "çalışıyor" durumunun ilk görüldüğü andan sayılır.

## Bekleme odası ve Takvim

- **Bekleme odası:** dinlenme köşesinin arkasında; önümüzdeki 24 saatin etkin işleri (en yakın önde, 6 koltuk, fazlası tabelanın yanında **+N**). Saati gelen masalara yürür (yalnız görsel).
- **Takvim (`#takvim`):** son 12 saat (başarılı yeşil, hata kırmızı), bugün, yarın, sonraki günler, saati bilinmeyen, devre dışı. Vakti geçmiş ve çalışmamış tek seferlik iş soluk **Vakti geçmiş** bölümündedir; 12 saatten eskisi gizlenir.
- Salt okunurdur: hiçbir görev çalıştırılmaz, değiştirilmez, silinmez. `GET /api/takvim` 60 sn'de bir yoklanır; hata verirse sayfanın geri kalanı çalışır. Elle deneme: `py -3.14 takvim.py`.
- Kaynaklar: Claude masaüstünün `scheduled-tasks.json` ve `SKILL.md` dosyaları; Windows Görev Zamanlayıcı (yalnız kök klasör, üretici görevleri süzülür); `sleep` ile açık bir saati bekleyip betik çalıştıracak kabuk süreçleri.
- Kod: `takvim.py` (veri), `web/takvim.js` (süzme ve çizim).

## Komut gönderme (varsayılan açık, mesaj kuyruğu)

`gorev.py` bu depoda yoktur: arka planda `claude -p` işleri başlatan ve `~/.claude/gorevler/` altına kilit (`.calisiyor-<işçi>-<pid>`) ve stream-json günlük yazan kendi iş başlatıcın olarak düşünülmüştür. Yoksa toplayıcı bu kaynakları boş bulur, komut kutusu da etkin olmaz; panelin geri kalanı çalışır. Yolunu `AJAN_OFISI_GOREV_PY` ile verirsin. "Hesap 2", `CLAUDE_CONFIG_DIR` ile ayrı klasörde çalışan isteğe bağlı ikinci Claude hesabıdır.

**Gerçek işle denenmedi.** Kapatmak için `py -3.14 sunucu.py --komut-kapali`.

- Kutu yalnız hesap 2'deki gorev.py işlerinde etkin, iş çalışırken de. Onaydan sonra mesaj **kuyruğa eklenir**, iş bitince `gorev.py --devam <ad> --tur <tur>` ile gider ve hesap 2 limitini harcar. Sunucu kapalıyken gönderilmez, kuyruk diskte kalır.
- Panelde kayıtlar görünür: bekliyor, gönderildi (+ sonuç), hata (+ sebep), iptal. Bekleyen mesaj **İptal** edilebilir. İşin panel satırında ve şema kartında **📨 N bekleyen mesaj** yazar.
- Dosyalar `kuyruk/` altında (`komutlar.json`, `<id>.log`); yeri `AJAN_OFISI_KUYRUK`, gorev.py yolu `AJAN_OFISI_GOREV_PY` ile değişir. Devam işinin raporu `kuyruk/<id>.log`dadır.
- Riskler: ölen gorev.py kilit bırakırsa gönderim kilit süresi (varsayılan 90 dk) dolana dek bekler. Bazı bitmiş işlerde tür bulunamaz, mesaj hata olarak kalır.
- Güvenlik: yalnız 127.0.0.1; Host ve Origin denetimi; `GET /api/belirtec` belirteci `X-Ofis-Belirtec` başlığında; mesaj en çok 2000 karakter; `shell=False`; komutlar `komutlar.log`a yazılır. Çalışma klasörü ve iş adı istemciden alınmaz.

## Model etiketi

3D'de araç rozetinin altında, şemada kartın üstünde (tek satır; sığmayan ad üç noktayla kısalır) ve EKİP satırlarında, panelde **Model** satırında; tam ad üzerine gelince görünür. Model okunamazsa etiket yoktur (DeepSeek işi, başlığı okunamayan Codex/Gemini işi). Müdürde öndeki oturumun modeli, farklı model varsa **+n**. Dinlenme köşesi sıkışıksa 3D etiketi gizlenebilir.

## Kartlar ve kadraj

- Kartta araç adı yazar; sol şeridin rengi de aracı gösterir.
- Açılışta ve **Sığdır**'da bütün oda görünür. Bu yüzden kartlar küçülecekse (kalabalık ofis, küçük ekran) kadraj masalara göre daraltılır.

## Testler ve kanıt

    py -3.14 -m pytest -q -p no:cacheprovider testler
    node --test testler/*.mjs
    py -3.14 kanit.py            # kendi geçici sunucusunu açar (8790-8799), bitince kapatır

`kanit.py`, `kanit/` klasörüne (git dışı) kare alır (`ofis-canli`, `ofis-panel`, sentetik veriyle `ofis-karma`, `ofis-lejant-yakin`, `ofis-mudur`; `sema-canli`, sentetik `sema-karma`, `sekmeler`, `model-etiketi`, `komut-kuyruk`; sentetik `ofis-danisman`, `bekleme-odasi`, `takvim`; ayrıca `serit-dar`) ve çakışma, taşma, sayfa hatası, dış istek bulursa ya da 3D müdür ekranındaki **2** seçilmiyorsa 0 dışında bir kodla çıkar. Playwright ve Pillow gerekir. `gercek-ofis.png` ve `gercek-takvim.png` gerçek veriyle ayrıca alındı (2026-12-08); `kanit.py` bunları üretmez.

## CPU ölçümü (2026-12-08, 24 mantıksal çekirdek, 46 ajan)

| Ölçüm | Değer |
|---|---|
| Toplama turu (10 tur ortalaması) | 0,481 sn (0,425-0,552) |
| Etkin, 3 sn aralık | tek çekirdeğin %11,7'si (makinenin %0,49'u) |
| Boşta, 15 sn aralık | tek çekirdeğin %3,1'i (makinenin %0,13'ü) |

# Veri toplayıcı

Bu bilgisayardaki ajanların anlık durumunu JSON olarak verir. Yalnız okur: ağ ve model çağrısı yok, ajana mesaj göndermez, süreç öldürmez. Windows, Python 3.14, yalnız stdlib (psutil gerekmedi).

## Tek başına kullanım

    py -3.14 toplayici.py                           # JSON ekrana
    py -3.14 toplayici.py --cikti durum.json        # dosyaya
    py -3.14 toplayici.py --izle --cikti durum.json # 3 sn'de bir yeniler, Ctrl+C
    py -3.14 -m pytest -q -p no:cacheprovider testler

Bir tur yaklaşık 0,6-1,3 sn sürüyor.

## Çıktı

`zaman`, `ozet` (durum sayıları), `hatalar` (okunamayan kaynak), `ajanlar`. Kayıt alanları: `ad, arac, hesap, durum, su_an, proje, basladi, son_etkinlik, sure_dk, oturum_id`. Dot kaydında `arac=codex`, `alt_tur=dot` ve `bilgisayar_kullaniyor` bulunur. Ek alanlar: `bosta_dk` (ne kadardır boşta), `ust_oturum` (alt ajanın üst oturumu), `gorev` (gorev.py iş adı), `etkilesimli`.

`etkilesimli`: komut satırında `-p`/`--print` ya da entrypoint `sdk*` ise `false`; `kind=interactive` ve entrypoint `claude-desktop` ya da `cli` ise `true`; diğer ve kapalı oturumda `null`. Alt ajan `false`.

`sure_dk` o anki işin değil oturumun süresidir. Çalışan ya da bekleyende başlangıçtan şimdiye, boşta ya da kapalıda başlangıçtan son etkinliğe sayılır. Sabahtan beri açık oturumda büyük çıkar.

## Kaynaklar (`~` = kullanıcı klasörü, `%USERPROFILE%`)

| Ne | Nereden |
|---|---|
| Süreçler | Windows süreç listesi (ctypes). Ortam değişkeni ve süreç belleği okunmaz |
| Claude açık oturum, hesap, durum | `~/.claude/sessions/<pid>.json` (ana), `~/.claude-hesap2/sessions/` (isteğe bağlı ikinci hesap; klasör adı `AJAN_OFISI_HESAP2_KLASOR` ile değişir, yoksa atlanır). Yandaki `.key` dosyaları açılmaz |
| Claude "şu an" | `<hesap>/projects/<proje>/<oturum>.jsonl`, yalnız dosya sonu |
| Alt ajanlar | `.../<oturum>/subagents/agent-*.jsonl` ve `.meta.json` |
| Codex | `~/.codex/sessions/Y/A/G/rollout-*.jsonl`, `thread-writer-locks/` (tutulan kilit = canlı), `session_index.jsonl` |
| Antigravity / agy | `~/.gemini/antigravity` ve `antigravity-cli`: `presence/*.lock`, `conversation_summaries.db` (başlık, klasör, ajan adı), `brain/<id>/.system_generated/logs/transcript.jsonl` |
| gorev.py işleri | `~/.claude/gorevler/.calisiyor-<işçi>-<pid>` ve gösterdiği `<ad>-<zaman>.log` başı |

Metinler önce maskelenir, sonra 80 karaktere kesilir. Araç sonucu, dosya içeriği, alt ajan raporu ve ham komut satırı çıktıya girmez. Maskeleme desen tabanlıdır, kesin güvence değildir: çıktıda asistan metninin ilk 80 karakteri bulunur, dosyayı dışarı verme.

## Durum kuralları (sırayla)

1. Süreci ya da tutulan kilidi yok: `kapali`.
2. Claude kaydı `waiting` (izin sorusu vb.): `bekliyor`. Kaydı `idle`: `bosta` (60 sn dolmamış olsa da). Çalışan alt ajanı varsa `bekliyor`.
3. Sonucu gelmemiş araç çağrısı var ve 60 sn+ sessiz: `bekliyor`.
4. Son yazım 60 sn'den yeni: `calisiyor`.
5. 10 dk'dan eski: `bosta`.
6. Arada (60 sn - 10 dk, araç beklemiyor): tur bittiyse `bosta`, bitmediyse (model düşünüyor) `calisiyor`. Claude kaydı `busy` ise `calisiyor`.

Listeye alma: kapalı oturum son 30 dk içindeyse, araç başına en çok 5 tane. Biten ya da kesilen alt ajan 15 dk `kapali` görünür.

## Bilinen eksikler

- Komut gönderme gerçek işle denenmedi (bkz. Komut gönderme).
- 19 ve üstü masada bazı kartlar kısalıyor; küçük ekranda daha az masada da olur. Kısa kartta araç adı ve ana/H2 rozeti görünmez.
- DeepSeek canlıda görülmedi.
- Şema çok kalabalıkta **Sığdır** ile küçülür; okumak için yakınlaştır.
- Hesap 2'de elle açılmış etkileşimli oturum canlıda görülmedi (yalnız sentetik veriyle denendi).
- 30 masa gerçek GPU'da ölçülmedi.
- Masaüstü kısayoluna çift tıklama elle denenmedi.
- Kalabalıkta bir masa kartı, masanın önündeki araç yazısını örtebiliyor. Sağ panelde uzun liste kaydırılır; altta kaydırma işareti yok.
- Bekleme odasında yer darsa etiket tek satıra ya da yalnız saate iner.

Dot:

- Görev başlığı, adım ve konuşma yerelde yok; model genelde boş. Yalnız bulutta düşünen Dot "boşta" görünebilir.
- Yerel komut ve bilgisayar kullanımı Dot'a yazılır; aynı uygulamadaki başka iş süreçten ayırt edilemiyor.
- Kaynak anahtarlar belgelenmemiş; uygulama güncellenirse kayıt "Codex uygulaması"na döner.

Takvim:

- `gorev.py`'nin giriş kapısında beklettiği iş ve sunucu cron'ları görünmez. Python içinde `time.sleep` ile bekleyen betik de görünmez.
- Claude görevlerinde sonuç saklanmaz; sonraki saat cron'dan hesaplanır, uygulama birkaç dakika geç başlatabilir.
- Görevin hangi masaüstü hesabına ait olduğu belirlenmiyor (`gorev.py` çağıranlar hesap 2).
- Sonuçlar 60 sn önbelleklidir; ilk istek 3-4 sn sürer.
- Vakti geçmiş etiketi gerçek veride denenmedi (o anki iki kayıt 12 saatten eskiydi, gizlendi); sentetik veri ve testle denendi.

Toplayıcıya ait olanlar:

- **Bekliyor ayrımı:** uzun süren komut (render gibi) de `bekliyor` görünür. İzin sorusunu yalnız Claude kaydı açıkça söylüyor; Codex ve Antigravity'de ayırt edilemiyor.
- **Hesap:** ayrım ayar klasörüne göre yapılır. Masaüstü uygulaması oturumları, hangi girişle olursa olsun `ana` görünür. Uygulama aynı dökümü iki hesaba da yazabiliyor; böyle kapalı oturumda hesap `-` olur.
- **Antigravity:** başlık, klasör, ajan adı ve son araç ya da metin okunuyor. Canlılık `presence` kilidinden geliyor (koşuda yalnız 1 konuşmada kilit vardı). Uygulama içi alt ajanın canlılığı tahmindir (döküm 10 dk içinde yazılmışsa). Veritabanındaki `status` alanı hep IDLE göründüğü için kullanılmadı.
- **Gemini masaüstü uygulaması:** yalnız açık/kapalı. Ne yaptığı okunamıyor.
- **DeepSeek:** yalnız gorev.py kilidi (iş adı, klasör, başlangıç). Ara adım yok. gorev.py dışından çağrılırsa görünmez.
- **Canlıda denenmeyenler** (koşu anında yoktu, yalnız sahte testte): DeepSeek işi, `agy -p` / gorev.py Gemini işi ve konuşma eşlemesi. Gemini CLI ve Codex masaüstü konuşması testte de ayrıca denenmedi.
- **Codex:** süreç ile döküm başlama zamanından eşlenir; aynı anda açılan iki işte pid yer değiştirebilir (kayıt sayısı değişmez).
- Claude'un arka plan komutları ayrı kayıt değildir.
- Kaynak dosya biçimleri belgelenmiş arayüz değil; güncellemede bozulabilir.

## Gerçek koşu karşılaştırması (2026-12-08 18:27)

Bağımsız yol: PowerShell `Get-CimInstance Win32_Process` ve dosya mtime. Çıktı: `pilot_cikti.json`.

| Tür | Gerçekte | Toplayıcı |
|---|---|---|
| Claude masaüstü (ana) süreci | 21 | 21 (20 boşta, 1 izin bekliyor) |
| Claude hesap 2 (`claude -p`) süreci | 4 | 4 çalışıyor |
| gorev.py taşıyıcı işi | 4 | 4 iş adı eşleşti |
| Son 90 sn'de yazan alt ajan | 6 | 4 çalışıyor; 1'i rapor teslim etmiş, 1'i kesilmiş (`kapali`, döküm sonundan doğrulandı) |
| `codex exec` süreci | 4 | 4 çalışıyor |
| Codex uygulaması (app-server) | 1 | 1 boşta |
| Antigravity uygulaması | 1 | 1 açık konuşma, boşta |
| `agy.exe` | 0 | 0 |
| Gemini masaüstü | 1 | 1 boşta |

## Açık sorular (gorev.py dışındaki oturumlara mesaj; karar verilmedi)

Aşağıdakiler yalnız görülen olasılıklardır, hiçbiri denenmedi:

- Claude: süreç kaydında `messagingSocketPath` alanı var (her oturumda değil). Ayrıca `claude -p --resume <oturum>` ve `gorev.py --devam <ad>`. Açık oturuma dışarıdan yazmanın desteklenen yolu hangisi?
- Codex: `codex exec resume <id>` ya da app-server protokolü.
- Antigravity / agy: `agy -p` ile yeni iş açılıyor. Açık uygulama konuşmasına mesaj eklenebiliyor mu bilinmiyor (yerel `language_server` süreci var).
- `hesap` için gerçek giriş hesabı da gösterilsin mi (döküm başındaki `session-owner` kaydından çıkarılabilir)?

## Uzak panel kipi (isteğe bağlı, bu depoda yok)

Arayüz, bir uzak panelde `/ajanlar` yolu altında da çalışabilecek biçimde yazıldı (`web/kip.js`, `panelKipi(location.pathname)`). Verileri uzak panele gönderen ayna modülü (`panel_ayna.py`) bu açık sürümde yoktur; `sunucu.py` onu bulamazsa sessizce atlar ve her şey yalnız yerelde kalır.

- Dar ekran (≤600 px) ve düşük FPS'de piksel oranı 1, gölge kapalı; dar ekranda varsayılan sekme Şema.
- `index.html`de satır içi script yok (CSP `script-src 'self'` ile uyumlu); `three` göreli yoldan yüklenir.

## İş ilerleme çubuğu ve tahmini bitiş

Modelsiz, 0 token. `tahmin.py` (saf) geçmiş `~/.claude/gorevler/maliyet.log` + `mudur-sinif.log` kayıtlarından aynı tür/müdür/brif boyutu (küçük <2000, orta <5000, büyük karakter) medyanını alır; kademe: tür+müdür+boyut, tür+müdür, tür (her kademede en az 3 kayıt); yoksa `--dakika` üst sınırının %50'si.

- Yalnız çalışan gorev.py işlerinde çubuk: yüzde = geçen/beklenen, tavan %95 (bitmeden %100 yok). Beklenen aşılınca "tahmin aşıldı, üst sınır N dk". Güven "orta" yalnız geçmiş örneği ≥3 ve alt ajan ya da 2 dk içinde etkinlik varsa, yoksa "düşük".
- Etkileşimli Claude, Codex, Dot, Antigravity ve diğer çalışanlarda çubuk yok, yalnız "süre: N dk".
- Zamanlanmış iş: bekleme odası etiketi ve panelde "başlamasına N dk".
- Yeni alan `ilerleme` (toplayıcı → `/api/durum`). Arayüz: `web/ilerleme.js`; 3D kartta çubuk + "~8 dk kaldı", Şema kartında aynı, sağ panelde başladı / beklenen bitiş / üst sınır / güven.
- Kanıt: `py -3.14 kanit_ilerleme.py` → `kanit/ilerleme.png`.

### Gerçek ajanlarda canlı çubuk (2026-12-10)

Yüzde yalnız gerçek adımdan gelir; süreden yüzde uydurulmaz.
- `adim.py` döküm/günlükten görev listesini okur: `TodoWrite`, `TaskCreate/Update` ve Claude masaüstünün `mcp__ccd_turn__update_plan` (items tam liste, `advance`, `done`/`start` 1 tabanlı) + `wrap_up` (yalnız `recap` varsa hepsi bitti; `ask` soru). gorev.py işleri için eşleşen oturum dökümü yoksa gorev.py günlüğü (`~/.claude/gorevler/*.log`, aynı stream-json) okunur.
- Gösterim üç kademe: görev listesi → `3/7` çubuğu (`tip:'adim'`); liste yok ama aşama biliniyorsa → `aşama 3/5 · test` (yüzde = aşama sırası/5, `tip:'asama'`); hiçbiri yok ve ajan çalışıyorsa → yüzdesiz akan ince şerit (`tip:'sure'`, oran iddia etmez). Bekliyor/boşta ajanda şerit yok. Ortak kod `web/ilerleme.js`.
- Kanıt: `py -3.14 kanit_ilerleme.py` → `kanit/cubuk-turleri.png`.
