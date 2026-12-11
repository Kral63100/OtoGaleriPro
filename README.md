# Oto Galeri Pro v2.3.2

Oto galeriler için **internetsiz çalışan**, **şifre korumalı** bir Windows masaüstü programı. Araç stoğu, fotoğraflar, ekspertiz, masraf ve kâr takibi, araca özel satış sözleşmesi ve otomatik yedekleme içerir.

---

## 1. Kurulum sihirbazını (Setup.exe) oluşturma

1. [python.org](https://www.python.org/downloads/) adresinden **Python 3.12**'yi kurun. Kurulumda **"Add Python to PATH"** kutusunu işaretleyin.
2. Bu klasörde **`build_exe.bat`** dosyasına çift tıklayın. Inno Setup bilgisayarda yoksa script onu da otomatik kurar.
3. İşlem bittiğinde **`Kurulum\OtoGaleriPro_Kurulum_2.3.2.exe`** dosyası oluşur.
4. Bu dosyayı istediğiniz bilgisayarda çalıştırın: **İleri → İleri → Kur**. Masaüstü ve Başlat menüsü kısayolları oluşur, program "Programlar ve Özellikler" listesinden kaldırılabilir.

> **GitHub ile otomatik oluşturma:** Proje bir GitHub deposuna yüklenirse `.github/workflows/windows-kurulum.yml` dosyası kurulum dosyasını otomatik üretir (Actions → Windows Kurulum Dosyasi → Artifacts).
> 
> Programı kurmadan denemek için `calistir.bat` dosyasını kullanabilirsiniz.

## 2. İlk açılış

- İlk açılışta **yönetici şifresi** belirlenir. En az 6 karakter olmalıdır.
- Ardından bir **kurtarma kodu** gösterilir (örnek: `AB12-CD34-EF56-GH78`). Bu kodu **kâğıda yazıp saklayın**. Şifrenizi unutursanız yeni şifreyi yalnızca bu kodla belirleyebilirsiniz.
- 5 hatalı denemeden sonra giriş giderek uzayan sürelerle kilitlenir.
- Program bir süre kullanılmazsa kendini kilitler. Süre Ayarlar > Güvenlik bölümünden değiştirilir.

## 3. Bölümler

| Menü | İçerik |
|---|---|
| **Gösterge Paneli** | Stok değeri, aylık kâr grafiği, muayene/sigorta uyarıları, uzun süredir bekleyen araçlar |
| **Stoktaki Araçlar** | Kart veya tablo görünümü, arama, filtreler, sıralama, Excel'e aktarma |
| **Satılan Araçlar** | Satış geçmişi, araç başına kâr |
| **Müşteri Rehberi** | Alıcılar ve galeriye araç satanlar; her kişinin aldığı / sattığı araçlar |
| **Belge Arşivi** | Satış sözleşmeleri, kapora belgeleri ve alış sözleşmeleri |
| **Raporlar** | Dönemsel satış, kâr, alış ve masraf özeti; muhasebeci için Excel raporu |
| **Ayarlar** | Galeri bilgileri ve logo, belge şablonları, yedekleme, güvenlik |

### Araç detayındaki "Belgeler" menüsü

| Belge | Ne zaman kullanılır | Numara |
|---|---|---|
| **Satış Sözleşmesi** | Araç alıcıya satılırken | 2026-0001 |
| **Kapora Belgesi** | Alıcı kapora bıraktığında (araç otomatik "Kaporalı" olur) | K-2026-0001 |
| **Alış Sözleşmesi** | Galeri, aracı sahibinden satın alırken | A-2026-0001 |
| **Müşteri Bilgi Kartı** | Müşteriye verilen tanıtım sayfası | — |

- **İlan Metni:** Araç detayındaki "İlan Metni" butonu; sahibinden / arabam ve WhatsApp / Instagram için hazır başlık ve açıklama üretir, tek tıkla kopyalanır.
- **Müşteri rehberi:** Satış, kapora ve alış kayıtlarındaki kişiler rehbere otomatik eklenir. Belgelerde **"Rehberden Seç"** ile bilgileri tek tıkla doldurabilirsiniz.

## 4. Araca özel satış sözleşmesi

1. Araç detayında **"Satış Yap"** butonuna basın, alıcı ve ödeme bilgilerini girin.
2. "Kaydettikten sonra satış sözleşmesini hazırla" seçeneği işaretliyse sözleşme ekranı açılır.
3. Sözleşmeye **yalnızca o aracın bilgileri** otomatik olarak gelir: plaka, şasi, motor no, km, hasar ve ekspertiz durumu, bedel (rakam ve yazıyla), takas, kalan ödeme ve teslim tarihi.
4. Soldaki alanlarda yaptığınız değişiklikler sağdaki önizlemede anında görünür.
5. **PDF Olarak Kaydet** veya **Yazdır** seçeneğini kullanın. Sözleşme otomatik olarak numaralanır (örnek: `2026-0001`) ve arşive kaydedilir.

**Logo:** Ayarlar > Galeri Bilgileri > **Galeri Logosu** bölümünden logo seçebilir, kaldırabilir veya varsayılana dönebilirsiniz. Logo yan menüde, giriş ekranında, sözleşmede ve bilgi kartında görünür.

Galeri unvanı, vergi no, adres, IBAN ve yetki belgesi no gibi bilgileri **Ayarlar > Galeri Bilgileri** bölümüne bir kez girmeniz yeterlidir. Sözleşme maddeleri ve yetkili mahkeme **Ayarlar > Sözleşme Şablonu** bölümünden düzenlenir.

> ⚖️ **Önemli:** Hazır şablon genel amaçlıdır. Kullanmadan önce bir **avukata kontrol ettirmeniz** önerilir. Bu sözleşme, araç satışında yasal olarak zorunlu olan **noter satışının yerini tutmaz**. Galeri ile alıcı arasındaki ticari şartları belgelemek için kullanılır.

## 5. Yedekleme

| Tür | Nasıl çalışır |
|---|---|
| **Otomatik** | Program açıkken ayarlanan aralıkta (varsayılan 1 saat) ve programdan çıkarken alınır. Son 30 otomatik yedek saklanır. |
| **Manuel** | Sol menüdeki **"Şimdi Yedekle"** butonu veya `Ctrl+B` ile alınır. Manuel yedekler **hiç silinmez**. |
| **USB / Farklı yer** | Ayarlar > Yedekleme > "Farklı Yere Yedekle" seçeneğiyle alınır. |
| **Google Drive** | Açıksa her yedeğin bir kopyası otomatik olarak Google Drive'a gider (aşağıya bakın). |

- Varsayılan yedek klasörü **`C:\OtoGaleriYedek`** klasörüdür.
- Her yedek, veritabanını ve tüm fotoğrafları içeren tek bir `.zip` dosyasıdır.
- Geri yükleme yapmadan önce program mevcut durumun da yedeğini alır.

> 💡 PC'nin diski bozulursa C: sürücüsündeki yedekler de kaybolur. Google Drive yedeğini açın ya da haftada bir **USB belleğe** yedek alın.

### Google Drive'a otomatik yedek

Program internete bağlanmaz. Yedeği bilgisayardaki Google Drive klasörüne kopyalar; dosyayı buluta **Google Drive masaüstü uygulaması** yükler.

1. Bilgisayara ücretsiz **Google Drive** masaüstü uygulamasını kurun ve Gmail hesabınızla oturum açın. Bilgisayarda `G:` sürücüsü (`G:\Drive'ım`) oluşur.
2. Programda **Ayarlar > Yedekleme > Google Drive'a Otomatik Yedek** kartını açın.
3. **Açık** kutusunu işaretleyin, **Otomatik Bul** deyin ve **Kaydet**'e basın.

- Manuel ve otomatik her yedek, Drive'da **`OtoGaleriYedek`** klasörüne kopyalanır. Varsayılan olarak son 10 kopya tutulur (bu sayı değiştirilebilir).
- Drive uygulaması kapalıysa ya da internet yoksa program 10 dakikada bir yeniden dener. Sol menüde **☁ Google Drive'da ✓** yazısı durumu gösterir.
- **Yeni bilgisayara geçiş:** programı kurun, Google Drive uygulamasını kurun, sonra **"Drive'dan Geri Yükle…"** ile en son yedeği seçin.

## 6. Veri konumu

| Konum | İçerik |
|---|---|
| `%APPDATA%\OtoGaleriPro\GaleriVeri\galeri.db` | Tüm kayıtlar |
| `...\GaleriVeri\fotograflar\` | Araç fotoğrafları |
| `...\GaleriVeri\sozlesmeler\` | Sözleşme PDF'leri |
| `...\GaleriVeri\hata_kaydi.log` | Hata kaydı (destek için) |
| `C:\OtoGaleriYedek\` | Yedekler |

> Programı kaldırmak verilerinizi ve yedeklerinizi **silmez**. Yeniden kurduğunuzda kayıtlarınız yerinde olur.

## 7. Kısayollar

| Tuş | İşlem |
|---|---|
| `Ctrl+N` | Yeni araç |
| `Ctrl+F` | Arama |
| `Ctrl+B` | Şimdi yedekle |
| `Ctrl+L` | Programı kilitle |
| `F5` | Yenile |
| `Ctrl+1…5` | Menüler arası geçiş |

## 8. Teknik bilgi

- **Altyapı:** Python 3.12, PySide6 6.9.3 (Qt 6), SQLite, Pillow, openpyxl.
- **Desteklenen Windows:** Windows 10 (eski 1507–1607 / LTSB 2016 sürümleri dahil) ve Windows 11, 64 bit. Windows 7 ve 8.1 desteklenmez.
- **Şifre güvenliği:** Şifre PBKDF2-SHA256 (240.000 tur) ve tuz ile saklanır.
- **Veri şifrelemesi:** Yalnızca program şifrelidir. Veri dosyaları şifreli **değildir**. PC'yi Windows kullanıcı şifresiyle koruyun.
