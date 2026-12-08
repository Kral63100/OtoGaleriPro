# -*- coding: utf-8 -*-
"""Uygulama genelindeki sabitler: klasörler, renkler, araç alan tanımları, listeler."""

import os
import sys
from pathlib import Path

APP_NAME = "Oto Galeri Pro"
APP_VERSION = "2.3.1"


# ── Klasörler ─────────────────────────────────────────────────────────
def exe_klasoru() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def yazilabilir(p: Path) -> bool:
    try:
        p.mkdir(parents=True, exist_ok=True)
        t = p / ".yazma_testi"
        t.write_text("x")
        t.unlink()
        return True
    except OSError:
        return False


def _veri_klasoru() -> Path:
    # Kurulum sihirbazıyla (Program Files) kurulduysa veriler kullanıcı klasöründe tutulur;
    # taşınabilir (portable) kullanımda exe'nin yanındaki GaleriVeri klasörü kullanılır.
    kurulu = (exe_klasoru() / "kurulu.txt").exists()
    p = exe_klasoru() / "GaleriVeri"
    if not kurulu and yazilabilir(p):
        return p
    p = Path(os.environ.get("APPDATA") or Path.home()) / "OtoGaleriPro" / "GaleriVeri"
    p.mkdir(parents=True, exist_ok=True)
    return p


def kaynak(ad: str) -> Path:
    """Exe içine paketlenmiş dosyalar (ikon vb.)."""
    return Path(getattr(sys, "_MEIPASS", exe_klasoru())) / "assets" / ad


VERI = _veri_klasoru()
DB_YOLU = VERI / "galeri.db"
FOTO = VERI / "fotograflar"
CIKTI = VERI / "ciktilar"
SOZLESME_KLASORU = VERI / "sozlesmeler"
LOGO_YOLU = VERI / "logo.png"
for _d in (FOTO, CIKTI, SOZLESME_KLASORU):
    _d.mkdir(parents=True, exist_ok=True)

# Yedekler bilgisayarın içinde C:\OtoGaleriYedek klasörüne alınır (Ayarlar'dan değiştirilebilir)
YEDEK_VARSAYILAN = Path("C:/OtoGaleriYedek") if sys.platform.startswith("win") else VERI / "yedekler"
OTO_YEDEK_SAKLA = 30
# Google Drive kopyaları: Drive klasöründe bu alt klasöre yazılır, son N tanesi tutulur
BULUT_ALT_KLASOR = "OtoGaleriYedek"
BULUT_SAKLA = 10

# ── Renk paleti ───────────────────────────────────────────────────────
R = dict(
    bg="#f1f5f9", kart="#ffffff", kenar="#e2e8f0", kenar2="#cbd5e1",
    yazi="#0f172a", yazi2="#334155", soluk="#64748b", soluk2="#94a3b8",
    yan="#0b1220", yan2="#111a2e", yan_hover="#1a2540",
    mavi="#2563eb", mavi2="#1d4ed8", mavi_acik="#eff6ff",
    yesil="#16a34a", yesil_acik="#f0fdf4", turuncu="#ea580c", turuncu_acik="#fff7ed",
    kirmizi="#dc2626", kirmizi_acik="#fef2f2", mor="#7c3aed", mor_acik="#f5f3ff",
    camgobegi="#0891b2", gri_acik="#f8fafc",
)

DURUMLAR = ["Tezgahta", "Kaporalı", "Serviste / Hazırlıkta", "Satıldı"]
DURUM_RENK = {  # (yazı, zemin)
    "Tezgahta": ("#15803d", "#dcfce7"),
    "Kaporalı": ("#c2410c", "#ffedd5"),
    "Serviste / Hazırlıkta": ("#6d28d9", "#ede9fe"),
    "Satıldı": ("#475569", "#e2e8f0"),
}

# ── Listeler ──────────────────────────────────────────────────────────
MARKALAR = ["Alfa Romeo", "Audi", "BMW", "BYD", "Chery", "Chevrolet", "Citroën", "Cupra",
            "Dacia", "DS", "Fiat", "Ford", "Honda", "Hyundai", "Isuzu", "Jaguar", "Jeep",
            "Kia", "Land Rover", "Lexus", "Mazda", "Mercedes-Benz", "MG", "Mini",
            "Mitsubishi", "Nissan", "Opel", "Peugeot", "Porsche", "Renault", "Seat",
            "Skoda", "Subaru", "Suzuki", "Tesla", "Togg", "Toyota", "Volkswagen", "Volvo"]
RENKLER = ["Beyaz", "Siyah", "Gri", "Gümüş Gri", "Füme", "Lacivert", "Mavi", "Kırmızı",
           "Bordo", "Bej", "Kahverengi", "Yeşil", "Turuncu", "Sarı", "Mor", "Şampanya"]
KASA = ["Sedan", "Hatchback 5 Kapı", "Hatchback 3 Kapı", "Station Wagon", "SUV",
        "Crossover", "Coupe", "Cabrio", "MPV", "Minivan", "Panelvan", "Pick-up"]
ODEME = ["Nakit", "Havale / EFT", "Kredi", "Takas", "Karma (Takas + Nakit)", "Senet"]
YAKIT = ["Benzin", "Dizel", "LPG & Benzin", "Hibrit", "Plug-in Hibrit", "Elektrik"]
VITES = ["Manuel", "Otomatik", "Yarı Otomatik"]

# ── Araç alanları ─────────────────────────────────────────────────────
GENEL, TEKNIK, BELGE, EKS, ALIS, SATIS, NOT = (
    "Genel", "Teknik", "Belgeler", "Ekspertiz", "Alış", "Satış", "Not")

# (anahtar, etiket, tür, grup, seçenekler)
# tür: text | int | year | money | date | combo (yazılabilir) | combo_ro | multiline
FIELDS = [
    ("plaka", "Plaka", "text", GENEL, None),
    ("marka", "Marka", "combo", GENEL, MARKALAR),
    ("model", "Model", "text", GENEL, None),
    ("paket", "Seri / Paket / Versiyon", "text", GENEL, None),
    ("model_yili", "Model Yılı", "year", GENEL, None),
    ("kasa_tipi", "Kasa Tipi", "combo", GENEL, KASA),
    ("renk", "Renk", "combo", GENEL, RENKLER),
    ("km", "Kilometre", "int", GENEL, None),
    ("durum", "Durum", "combo_ro", GENEL, DURUMLAR),
    ("istenen_fiyat", "Satış Fiyatı (İstenen)", "money", GENEL, None),
    ("pazarlik_alt", "Pazarlık Alt Sınırı", "money", GENEL, None),
    ("konum", "Konum / Park Yeri", "text", GENEL, None),

    ("yakit", "Yakıt Tipi", "combo_ro", TEKNIK, YAKIT),
    ("vites", "Vites", "combo_ro", TEKNIK, VITES),
    ("motor_hacmi", "Motor Hacmi (cc)", "text", TEKNIK, None),
    ("motor_gucu", "Motor Gücü (hp)", "text", TEKNIK, None),
    ("tork", "Tork (Nm)", "text", TEKNIK, None),
    ("cekis", "Çekiş", "combo_ro", TEKNIK, ["Önden Çekiş", "Arkadan İtiş", "4x4 / AWD"]),
    ("yakit_tuketimi", "Ort. Tüketim (lt/100 km)", "text", TEKNIK, None),
    ("sasi_no", "Şasi No (VIN)", "text", TEKNIK, None),
    ("motor_no", "Motor No", "text", TEKNIK, None),
    ("lastik", "Lastik Durumu", "combo", TEKNIK, ["Yeni", "İyi", "Orta", "Değişmeli"]),
    ("lastik_tipi", "Lastik Tipi / Ebat", "text", TEKNIK, None),
    ("anahtar", "Anahtar Sayısı", "combo_ro", TEKNIK, ["1", "2", "3"]),

    ("agir_hasar", "Ağır Hasar Kayıtlı", "combo_ro", BELGE, ["Hayır", "Evet"]),
    ("tramer", "Tramer (Hasar) Tutarı", "money", BELGE, None),
    ("servis_bakimli", "Yetkili Servis Bakımlı", "combo_ro", BELGE, ["Bilinmiyor", "Evet", "Hayır"]),
    ("son_bakim_km", "Son Bakım KM", "int", BELGE, None),
    ("garanti", "Garanti", "combo_ro", BELGE, ["Yok", "Var"]),
    ("garanti_bitis", "Garanti Bitiş", "date", BELGE, None),
    ("muayene_bitis", "Muayene Bitiş", "date", BELGE, None),
    ("sigorta_bitis", "Trafik Sigortası Bitiş", "date", BELGE, None),
    ("kasko_bitis", "Kasko Bitiş", "date", BELGE, None),
    ("ruhsat_sahibi", "Ruhsat Sahibi", "text", BELGE, None),
    ("kimden_tip", "Kimden", "combo_ro", BELGE, ["Sahibinden", "Galeriden", "Yetkili Bayiden", "Konsinye"]),
    ("plaka_uyruk", "Plaka / Uyruk", "combo_ro", BELGE, ["Türkiye (TR) Plakalı", "Yabancı Plakalı", "Mavi Plaka"]),
    ("takas", "Takasa Uygun", "combo_ro", BELGE, ["Evet", "Hayır"]),
    ("kredi", "Krediye Uygun", "combo_ro", BELGE, ["Evet", "Hayır"]),
    ("rehin", "Rehin / Haciz", "combo_ro", BELGE, ["Yok", "Var"]),

    ("eks_tarih", "Ekspertiz Tarihi", "date", EKS, None),
    ("eks_firma", "Ekspertiz Firması", "text", EKS, None),
    ("eks_not", "Ekspertiz Notu", "text", EKS, None),

    ("alis_tarihi", "Alış Tarihi", "date", ALIS, None),
    ("alis_fiyati", "Alış Fiyatı", "money", ALIS, None),
    ("noter_masrafi", "Noter / Devir Masrafı", "money", ALIS, None),
    ("alis_odeme", "Alış Ödeme Şekli", "combo", ALIS, ODEME),
    ("satici_ad", "Kimden Alındı (Ad / Firma)", "text", ALIS, None),
    ("satici_tel", "Satıcı Telefon", "text", ALIS, None),
    ("satici_tc", "Satıcı TC / Vergi No", "text", ALIS, None),
    ("satici_adres", "Satıcı Adres", "text", ALIS, None),

    ("satis_tarihi", "Satış Tarihi", "date", SATIS, None),
    ("satis_fiyati", "Satış Fiyatı (Gerçekleşen)", "money", SATIS, None),
    ("odeme_sekli", "Ödeme Şekli", "combo", SATIS, ODEME),
    ("kapora", "Alınan Kapora", "money", SATIS, None),
    ("takas_arac", "Takasa Alınan Araç", "text", SATIS, None),
    ("takas_bedeli", "Takas Bedeli", "money", SATIS, None),
    ("kalan_odeme", "Kalan Ödeme", "money", SATIS, None),
    ("vade_tarihi", "Kalan Ödeme Vadesi", "date", SATIS, None),
    ("teslim_tarihi", "Teslim Tarihi", "date", SATIS, None),
    ("alici_ad", "Alıcı Ad Soyad / Unvan", "text", SATIS, None),
    ("alici_tc", "Alıcı TC / Vergi No", "text", SATIS, None),
    ("alici_tel", "Alıcı Telefon", "text", SATIS, None),
    ("alici_adres", "Alıcı Adres", "text", SATIS, None),

    ("aciklama", "İlan Açıklaması (müşteriye görünür)", "multiline", NOT, None),
    ("ic_not", "İç Notlar (yalnızca galeri)", "multiline", NOT, None),
]
FMAP = {f[0]: f for f in FIELDS}
ZORUNLU = ("plaka", "marka", "model")
VARSAYILAN = {"durum": "Tezgahta", "agir_hasar": "Hayır", "servis_bakimli": "Bilinmiyor",
              "garanti": "Yok", "plaka_uyruk": "Türkiye (TR) Plakalı", "takas": "Evet",
              "kredi": "Evet", "rehin": "Yok", "anahtar": "2", "kimden_tip": "Sahibinden"}

# ── Ekspertiz ─────────────────────────────────────────────────────────
PARCALAR = {
    "on_tampon": "Ön Tampon", "kaput": "Kaput", "tavan": "Tavan", "bagaj": "Bagaj Kapağı",
    "arka_tampon": "Arka Tampon",
    "sol_on_camurluk": "Sol Ön Çamurluk", "sol_on_kapi": "Sol Ön Kapı",
    "sol_arka_kapi": "Sol Arka Kapı", "sol_arka_camurluk": "Sol Arka Çamurluk",
    "sag_on_camurluk": "Sağ Ön Çamurluk", "sag_on_kapi": "Sağ Ön Kapı",
    "sag_arka_kapi": "Sağ Arka Kapı", "sag_arka_camurluk": "Sağ Arka Çamurluk",
}
EKS_DURUM = ["Orijinal", "Lokal Boyalı", "Boyalı", "Değişen", "Bilinmiyor"]
EKS_RENK = {"Orijinal": "#22c55e", "Lokal Boyalı": "#facc15", "Boyalı": "#f97316",
            "Değişen": "#ef4444", "Bilinmiyor": "#cbd5e1"}

DONANIM = {
    "Güvenlik": ["ABS", "ESP", "ASR / Çekiş Kontrolü", "Sürücü Hava Yastığı", "Yolcu Hava Yastığı",
                 "Yan Hava Yastıkları", "Perde Hava Yastıkları", "Diz Hava Yastığı", "Isofix",
                 "Şerit Takip Sistemi", "Kör Nokta Uyarısı", "Adaptif Hız Sabitleyici",
                 "Otonom Acil Fren", "Yokuş Kalkış Desteği", "Lastik Basınç Sensörü",
                 "Yorgunluk Uyarı Sistemi", "Merkezi Kilit", "Alarm / Immobilizer"],
    "İç Donanım": ["Manuel Klima", "Otomatik (Dijital) Klima", "Çift Bölgeli Klima", "Deri Koltuk",
                   "Kumaş Koltuk", "Elektrikli Koltuklar", "Hafızalı Koltuk", "Isıtmalı Koltuklar",
                   "Soğutmalı Koltuklar", "Hız Sabitleyici", "Deri Direksiyon", "Isıtmalı Direksiyon",
                   "Direksiyondan Kumanda", "Elektrikli Ön Camlar", "Elektrikli Arka Camlar",
                   "Anahtarsız Giriş & Çalıştırma", "Start / Stop", "Dijital Gösterge Paneli",
                   "Head-up Display", "Ambiyans Aydınlatma", "Elektrikli Bagaj Kapağı",
                   "Yağmur Sensörü", "Far Sensörü", "Otomatik Kararan İç Ayna"],
    "Dış Donanım": ["Sunroof", "Panoramik Cam Tavan", "LED Farlar", "Xenon Farlar", "Adaptif / Matrix Far",
                    "Sis Farları", "Alaşım Jant", "Elektrikli Aynalar", "Katlanır Aynalar",
                    "Isıtmalı Aynalar", "Ön Park Sensörü", "Arka Park Sensörü", "Geri Görüş Kamerası",
                    "360° Kamera", "Otomatik Park Sistemi", "Çeki Demiri", "Tavan Rayı",
                    "Karartılmış Arka Camlar"],
    "Multimedya": ["Navigasyon", "Dokunmatik Ekran", "Apple CarPlay", "Android Auto", "Bluetooth",
                   "USB / AUX", "Kablosuz Şarj", "Premium Ses Sistemi", "Sesli Komut"],
}

# ── Galeri bilgileri (Ayarlar) ────────────────────────────────────────
GALERI_ALANLARI = [
    ("galeri_adi", "Galeri / Marka Adı"),
    ("galeri_unvan", "Ticari Unvan (sözleşmede)"),
    ("galeri_yetkili", "Yetkili Kişi"),
    ("galeri_tel", "Telefon"),
    ("galeri_eposta", "E-posta"),
    ("galeri_adres", "Adres"),
    ("galeri_vd", "Vergi Dairesi"),
    ("galeri_vno", "Vergi No"),
    ("galeri_mersis", "MERSİS No"),
    ("galeri_yetki_no", "2. El Yetki Belgesi No"),
    ("galeri_iban", "IBAN"),
    ("galeri_web", "Web / Sosyal Medya"),
]

VARSAYILAN_SOZLESME_MADDELERI = """İşbu sözleşmenin konusu, yukarıda bilgileri yazılı aracın SATICI tarafından ALICI'ya, bu sözleşmede belirtilen bedel ve şartlarla satışıdır.
ALICI, aracı bizzat görüp incelediğini, test sürüşü yapma imkânı tanındığını, ekspertiz raporunu ve hasar (TRAMER) kaydını incelediğini ve aracı mevcut hâliyle kabul ettiğini beyan eder.
SATICI, araç üzerinde bu sözleşmede ve ekspertiz raporunda belirtilenler dışında bildiği bir hasar, rehin, haciz veya trafikten men kaydı bulunmadığını beyan eder.
Aracın teslim tarihine kadar doğmuş vergi, trafik cezası, köprü/otoyol geçiş ihlali ve benzeri borçlar SATICI'ya; teslim tarihinden sonra doğanlar ALICI'ya aittir.
Aracın mülkiyeti, noter huzurunda yapılacak satış ve devir işlemiyle ALICI'ya geçer. Aksi yazılı olarak kararlaştırılmadıkça noter satış ve devir masrafları ALICI tarafından karşılanır.
Satış bedelinin tamamı ödenmeden noter devri yapılmaz. Kalan tutar belirtilen vade tarihinde ödenmezse SATICI sözleşmeden dönme hakkına sahiptir.
ALICI'nın haklı bir sebep olmaksızın sözleşmeden dönmesi hâlinde verilen kapora SATICI'da kalır.
Ekspertiz raporu ve bu sözleşmede yer alan kilometre beyanı sözleşmenin ayrılmaz parçasıdır.
İşbu sözleşmeden doğacak uyuşmazlıklarda {mahkeme} Mahkemeleri ve İcra Daireleri yetkilidir.
İşbu sözleşme {nusha} nüsha olarak düzenlenmiş, taraflarca okunarak imza altına alınmıştır."""

# ── Belge türleri ─────────────────────────────────────────────────────
# tür: (görünen ad, numara öneki, şablon ayar anahtarı)
BELGE_TURLERI = {
    "satis": ("Satış Sözleşmesi", "", "sozlesme_maddeleri"),
    "kapora": ("Kapora Belgesi", "K-", "kapora_maddeleri"),
    "alis": ("Alış Sözleşmesi", "A-", "alis_maddeleri"),
}

VARSAYILAN_KAPORA_MADDELERI = """ALICI, yukarıda bilgileri yazılı aracı satın almak amacıyla belirtilen tutarı kapora (bağlanma parası) olarak SATICI'ya ödemiştir; SATICI kaporayı teslim aldığını kabul eder.
Kapora, satış bedelinden mahsup edilir. Kalan tutar en geç belirtilen son geçerlilik tarihine kadar ödenerek satış tamamlanır.
SATICI, son geçerlilik tarihine kadar aracı başka bir kişiye satmamayı ve aracı ALICI adına ayırmayı taahhüt eder.
ALICI'nın kendi kusuruyla süresi içinde satışı tamamlamaması veya vazgeçmesi hâlinde ödenen kapora SATICI'da kalır.
SATICI'nın kendi kusuruyla satışı gerçekleştirmemesi hâlinde SATICI, aldığı kaporayı ve aynı tutarda ilave bir bedeli (toplam iki katı) ALICI'ya iade eder.
Satış, noter huzurunda yapılacak satış ve devir işlemiyle tamamlanır. Aracın satış bedeli ve diğer şartlar bu belgede belirtildiği gibidir.
İşbu belgeden doğacak uyuşmazlıklarda {mahkeme} Mahkemeleri ve İcra Daireleri yetkilidir.
İşbu belge {nusha} nüsha olarak düzenlenmiş, taraflarca okunarak imza altına alınmıştır."""

VARSAYILAN_ALIS_MADDELERI = """İşbu sözleşmenin konusu, yukarıda bilgileri yazılı aracın SATICI tarafından ALICI (galeri)'ya, belirtilen bedel ve şartlarla satışıdır.
SATICI, aracın yasal maliki olduğunu veya satış için yasal yetkiye sahip olduğunu; araç üzerinde bu sözleşmede belirtilenler dışında rehin, haciz, tedbir, yakalama veya trafikten men kaydı bulunmadığını beyan ve taahhüt eder.
SATICI, aracın hasar, boya / değişen ve kilometre bilgilerini doğru beyan ettiğini; kilometrenin oynanmadığını ve beyan edilmemiş ağır hasar, sel, yangın veya pert kaydı bulunmadığını kabul eder.
Beyanların gerçeğe aykırı çıkması hâlinde ALICI sözleşmeden dönme ve ödediği bedelin iadesi ile doğan zararlarının tazminini talep etme hakkına sahiptir.
Aracın teslim tarihine kadar doğmuş vergi, trafik cezası, köprü/otoyol geçiş ihlali ve benzeri tüm borçlar SATICI'ya; teslimden sonra doğanlar ALICI'ya aittir.
Aracın mülkiyeti noter huzurunda yapılacak satış ve devir işlemiyle ALICI'ya geçer. SATICI, devir için gerekli belgeleri eksiksiz teslim etmeyi ve noterde hazır bulunmayı taahhüt eder.
Satış bedeli, belirtilen ödeme şekliyle ve noter devri sırasında / sonrasında SATICI'ya ödenir.
İşbu sözleşmeden doğacak uyuşmazlıklarda {mahkeme} Mahkemeleri ve İcra Daireleri yetkilidir.
İşbu sözleşme {nusha} nüsha olarak düzenlenmiş, taraflarca okunarak imza altına alınmıştır."""

VARSAYILAN_MADDELER = {"satis": VARSAYILAN_SOZLESME_MADDELERI, "kapora": VARSAYILAN_KAPORA_MADDELERI,
                       "alis": VARSAYILAN_ALIS_MADDELERI}
