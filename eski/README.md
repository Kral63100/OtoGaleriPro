# Oto Galeri Yönetim Sistemi

İnternet gerektirmeyen (offline), şifre korumalı masaüstü araç stok ve alım-satım programı.

## EXE Oluşturma (Windows) — tek seferlik

1. **Python 3.12** kurun → https://www.python.org/downloads/
   Kurulumda **"Add Python to PATH"** kutusunu işaretleyin.
2. Bu klasördeki **`build_exe.bat`** dosyasına çift tıklayın.
3. Birkaç dakika sonra **`dist\OtoGaleri.exe`** oluşur.
4. `OtoGaleri.exe`'yi örneğin `C:\OtoGaleri\` klasörüne koyun, masaüstüne kısayol oluşturun.

> EXE oluştuktan sonra Python'a gerek kalmaz; exe'yi başka bilgisayara da kopyalayabilirsiniz.

## İlk Açılış

- Galeri adı ve yönetici şifresi belirlenir.
- Ekranda **Kurtarma Kodu** gösterilir. **Kağıda yazıp saklayın.** Şifreyi unutursanız tek kurtarma yolu budur.

## Özellikler

| Bölüm | İçerik |
|---|---|
| **Genel** | Plaka, marka, model, paket, yıl, kasa, renk, KM, durum, fiyat, pazarlık alt sınırı, park yeri |
| **Teknik** | Yakıt, vites, motor hacmi/gücü, tork, çekiş, tüketim, şasi no, motor no, lastik, anahtar sayısı |
| **Belgeler** | Ağır hasar, tramer, servis bakımı, garanti, muayene / sigorta / kasko bitiş, ruhsat sahibi, takas/kredi uygunluğu, rehin |
| **Ekspertiz** | 13 parçalı renkli araç şeması (orijinal / lokal boyalı / boyalı / değişen) |
| **Donanım** | 70+ donanım (güvenlik, iç, dış, multimedya) |
| **Fotoğraflar** | Sınırsız fotoğraf, kapak seçme, sıralama; büyük galeri görünümü |
| **Alış & Masraf** | Alış fiyatı, noter, satıcı bilgileri, kalem kalem masraflar → otomatik maliyet |
| **Satış** | Satış fiyatı, alıcı bilgileri, kapora, ödeme şekli, takas → otomatik kâr |

- Ana ekranda özet kartlar: tezgahtaki araç, stok maliyeti, bu ay satış / kâr, toplam kâr
- Arama, marka / yakıt / vites / durum filtreleri, sütuna tıklayarak sıralama
- Stokta bekleme günü, muayene / sigorta bitiş uyarısı
- **Müşteri Bilgi Kartı:** alış fiyatı gibi iç bilgileri içermeyen, yazdırılabilir sayfa
- **Excel'e Aktar** (CSV)
- Hareketsiz kalınca otomatik kilit (varsayılan 10 dk), 5 hatalı denemede bekleme süresi

## Yedekleme

| Tür | Nasıl | Nereye |
|---|---|---|
| **Manuel** | Üstteki **💾 ŞİMDİ YEDEKLE** butonu (tek tık) | `C:\OtoGaleriYedek\Manuel\` |
| **Otomatik** | Veri değiştiyse saatte bir + programdan çıkarken | `C:\OtoGaleriYedek\Otomatik\` (son 30 tutulur) |
| **Geri yükleme öncesi** | Geri yüklemeden önce otomatik | `C:\OtoGaleriYedek\GeriYuklemeOncesi\` |

- Yedek klasörü ve otomatik yedek aralığı **Ayarlar**'dan değiştirilebilir.
- Ekranın sağ alt köşesinde son yedeğin zamanı görünür; tıklayınca klasör açılır.
- Disk arızasına karşı ara sıra **Ayarlar → USB / Harici Diske Yedekle** ile dışarı da kopya alın.

## Dosya Yapısı

```
C:\OtoGaleri\
  OtoGaleri.exe
  GaleriVeri\
    galeri.db        ← tüm kayıtlar (SQLite)
    fotograflar\     ← araç fotoğrafları
    ciktilar\        ← bilgi kartları
C:\OtoGaleriYedek\   ← yedekler (Manuel / Otomatik)
```
