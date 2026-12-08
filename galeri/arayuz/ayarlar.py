# -*- coding: utf-8 -*-
"""Ayarlar sayfası: galeri bilgileri, sözleşme şablonu, yedekleme, güvenlik."""

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPlainTextEdit, QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem,
                               QTabWidget, QVBoxLayout, QWidget)

from ..sabitler import (BULUT_ALT_KLASOR, BULUT_SAKLA, BELGE_TURLERI, GALERI_ALANLARI, VARSAYILAN_MADDELER, OTO_YEDEK_SAKLA, R, VERI, YEDEK_VARSAYILAN,
                        yazilabilir)
from ..yedekleme import drive_klasorlerini_bul
from ..yardimci import dosya_ac, kod_normalize, kurtarma_kodu_uret, sifre_dogru, sifre_hash
from .araclar import sayfa_basligi
from ..logo import logo_kaldir, logo_kaydet
from .bilesenler import Kart, bildirim, buton, etiket, hata, logo_pixmap, soru
from .giris import KurtarmaKoduPenceresi
from .tema import ikon_pixmap


def _sekme_icerik():
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(2, 16, 12, 16)
    v.setSpacing(16)
    sc.setWidget(w)
    return sc, v


def _satir(et, w, aciklama=None):
    k = QVBoxLayout()
    k.setSpacing(5)
    l = etiket(et, "KucukSoluk")
    l.setStyleSheet(f"font-weight:600; color:{R['yazi2']};")
    k.addWidget(l)
    k.addWidget(w)
    if aciklama:
        k.addWidget(etiket(aciklama, "KucukSoluk", True))
    return k


class AyarlarSayfasi(QWidget):
    def __init__(self, ana):
        super().__init__()
        self.ana = ana
        self.setObjectName("Sayfa")
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 28, 32, 20)
        v.setSpacing(10)
        v.addWidget(sayfa_basligi("Ayarlar & Yedekleme", "Galeri bilgileri, sözleşme şablonu, yedekleme ve güvenlik"))
        self.sekme = QTabWidget()
        v.addWidget(self.sekme, 1)
        self._galeri()
        self._sozlesme()
        self._yedekleme()
        self._guvenlik()

    @property
    def db(self):
        return self.ana.db

    # ── Galeri ──
    def _galeri(self):
        sc, v = _sekme_icerik()
        v.addWidget(self._logo_karti())
        k = Kart(bosluk=22)
        k.lay.addWidget(etiket("Galeri / Firma Bilgileri", "KartBaslik"))
        k.lay.addWidget(etiket("Bu bilgiler satış sözleşmesinde SATICI olarak ve müşteri bilgi kartlarında yer alır.", "Soluk"))
        from PySide6.QtWidgets import QGridLayout
        g = QGridLayout()
        g.setHorizontalSpacing(22)
        g.setVerticalSpacing(14)
        self.g_alan = {}
        for i, (key, et) in enumerate(GALERI_ALANLARI):
            e = QLineEdit()
            self.g_alan[key] = e
            g.addLayout(_satir(et, e), i // 2, i % 2)
        k.lay.addLayout(g)
        h = QHBoxLayout()
        h.addStretch()
        b = buton("Kaydet", "kaydet", "birincil")
        b.clicked.connect(self._galeri_kaydet)
        h.addWidget(b)
        k.lay.addLayout(h)
        v.addWidget(k)
        v.addStretch()
        self.sekme.addTab(sc, "Galeri Bilgileri")

    # ── Logo ──
    def _logo_karti(self):
        k = Kart(bosluk=22)
        k.lay.addWidget(etiket("Galeri Logosu", "KartBaslik"))
        k.lay.addWidget(etiket("Logo; yan menüde, giriş ekranında, satış sözleşmesinin ve müşteri bilgi kartının "
                               "başlığında görünür. En iyi sonuç için şeffaf zeminli PNG kullanın. "
                               "Kenarlardaki boşluklar otomatik kırpılır.", "Soluk", True))
        h = QHBoxLayout()
        h.setSpacing(16)
        self.logo_on_acik = QLabel()
        self.logo_on_acik.setObjectName("LogoOnizleme")
        self.logo_on_koyu = QLabel()
        self.logo_on_koyu.setObjectName("LogoOnizlemeKoyu")
        for lb, alt in ((self.logo_on_acik, "Belgelerde (beyaz zemin)"), (self.logo_on_koyu, "Menüde (koyu zemin)")):
            lb.setFixedSize(280, 128)
            lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            kv = QVBoxLayout()
            kv.setSpacing(6)
            kv.addWidget(lb)
            kv.addWidget(etiket(alt, "KucukSoluk"))
            h.addLayout(kv)
        bv = QVBoxLayout()
        bv.setSpacing(8)
        b_sec = buton("Logo Seç…", "resim", "birincil")
        b_sec.clicked.connect(self._logo_sec)
        self.b_logo_kaldir = buton("Logoyu Kaldır", "sil", "tehlike")
        self.b_logo_kaldir.clicked.connect(self._logo_kaldir)
        self.b_logo_varsayilan = buton("Varsayılan Logoya Dön", "geri_yukle")
        self.b_logo_varsayilan.clicked.connect(self._logo_varsayilan)
        for b in (b_sec, self.b_logo_kaldir, self.b_logo_varsayilan):
            bv.addWidget(b)
        bv.addStretch()
        h.addLayout(bv)
        h.addStretch()
        k.lay.addLayout(h)
        return k

    def _logo_yukle(self):
        from ..logo import VARSAYILAN_LOGO
        for lb, zemin_bos in ((self.logo_on_acik, "Logo yok"), (self.logo_on_koyu, "")):
            pm = logo_pixmap(self.db, 250, 104, self.devicePixelRatioF())
            if pm is None:
                lb.clear()
                lb.setText(zemin_bos)
            else:
                lb.setPixmap(pm)
        durum = self.db.ayar("logo_durum") or ""
        self.b_logo_kaldir.setEnabled(durum != "yok")
        self.b_logo_varsayilan.setVisible(VARSAYILAN_LOGO.exists() and durum != "")

    def _logo_degisti(self, mesaj):
        self._logo_yukle()
        self.ana.logo_guncelle()
        bildirim(self, mesaj)

    def _logo_sec(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Logo Seç", str(Path.home() / "Pictures"),
                                             "Resimler (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not yol:
            return
        try:
            logo_kaydet(self.db, yol)
        except Exception as ex:
            return hata(self, "Logo yüklenemedi", f"Seçilen dosya resim olarak açılamadı.\n\n{ex}")
        self._logo_degisti("Logo güncellendi.")

    def _logo_kaldir(self):
        if not soru(self, "Logoyu kaldır", "Logo menüden, giriş ekranından ve belgelerden kaldırılsın mı?\n"
                    "İstediğiniz zaman yeniden ekleyebilirsiniz.", evet="Kaldır", tehlikeli=True):
            return
        logo_kaldir(self.db)
        self._logo_degisti("Logo kaldırıldı.")

    def _logo_varsayilan(self):
        self.db.ayar_yaz("logo_durum", "")
        self._logo_degisti("Varsayılan logo kullanılıyor.")

    def _galeri_kaydet(self):
        if not self.g_alan["galeri_adi"].text().strip():
            return hata(self, "Eksik bilgi", "Galeri adı boş bırakılamaz.")
        for k, e in self.g_alan.items():
            self.db.ayar_yaz(k, e.text().strip())
        self.ana.baslik_guncelle()
        bildirim(self, "Galeri bilgileri kaydedildi.")

    # ── Sözleşme ──
    def _sozlesme(self):
        sc, v = _sekme_icerik()
        k = Kart(bosluk=22)
        k.lay.addWidget(etiket("Sözleşme Varsayılanları", "KartBaslik"))
        h = QHBoxLayout()
        h.setSpacing(22)
        self.s_mahkeme = QLineEdit()
        self.s_mahkeme.setPlaceholderText("Örn. İstanbul Anadolu")
        self.s_nusha = QSpinBox()
        self.s_nusha.setRange(1, 5)
        h.addLayout(_satir("Yetkili Mahkeme ve İcra Daireleri", self.s_mahkeme), 2)
        h.addLayout(_satir("Nüsha Sayısı", self.s_nusha), 1)
        k.lay.addLayout(h)
        self.s_ozel = QPlainTextEdit()
        self.s_ozel.setFixedHeight(90)
        self.s_ozel.setPlaceholderText("Her yeni sözleşmede otomatik eklenecek özel şartlar (isteğe bağlı)")
        k.lay.addLayout(_satir("Varsayılan Özel Şartlar", self.s_ozel))
        v.addWidget(k)
        k2 = Kart(bosluk=22)
        ust = QHBoxLayout()
        ust.addWidget(etiket("Genel Şartlar (Belge Maddeleri)", "KartBaslik"))
        ust.addStretch()
        ust.addWidget(etiket("Belge türü", "KucukSoluk"))
        self.s_tur = QComboBox()
        self.s_tur.addItems([v[0] for v in BELGE_TURLERI.values()])
        self.s_tur.setMinimumWidth(190)
        self._tur_sira = list(BELGE_TURLERI)
        self._aktif_tur = "satis"
        self._maddeler = {}
        self.s_tur.currentIndexChanged.connect(self._tur_degisti)
        ust.addWidget(self.s_tur)
        k2.lay.addLayout(ust)
        k2.lay.addWidget(etiket("Her satır bir madde olarak numaralandırılır. Kullanılabilir alanlar: {mahkeme}, {nusha}, "
                                "{satici}, {alici}. Metni kendi hukuk danışmanınızın önerileriyle güncellemeniz tavsiye edilir.",
                                "Soluk", True))
        self.s_madde = QPlainTextEdit()
        self.s_madde.setMinimumHeight(320)
        k2.lay.addWidget(self.s_madde)
        h = QHBoxLayout()
        vars_ = buton("Varsayılana Dön", "geri_yukle")
        vars_.clicked.connect(lambda: self.s_madde.setPlainText(VARSAYILAN_MADDELER[self._aktif_tur]))
        h.addWidget(vars_)
        h.addStretch()
        b = buton("Kaydet", "kaydet", "birincil")
        b.clicked.connect(self._sozlesme_kaydet)
        h.addWidget(b)
        k2.lay.addLayout(h)
        v.addWidget(k2)
        v.addStretch()
        self.sekme.addTab(sc, "Belge Şablonları")

    def _sozlesme_kaydet(self):
        self.db.ayar_yaz("sozlesme_mahkeme", self.s_mahkeme.text().strip())
        self.db.ayar_yaz("sozlesme_nusha", self.s_nusha.value())
        self.db.ayar_yaz("sozlesme_ozel", self.s_ozel.toPlainText().strip())
        self._maddeler[self._aktif_tur] = self.s_madde.toPlainText().strip()
        for tur, metin in self._maddeler.items():
            self.db.ayar_yaz(BELGE_TURLERI[tur][2], "" if metin == VARSAYILAN_MADDELER[tur].strip() else metin)
        bildirim(self, "Belge ayarları kaydedildi.")

    def _tur_degisti(self, i):
        self._maddeler[self._aktif_tur] = self.s_madde.toPlainText().strip()
        self._aktif_tur = self._tur_sira[i]
        self.s_madde.setPlainText(self._maddeler.get(self._aktif_tur) or VARSAYILAN_MADDELER[self._aktif_tur])

    # ── Yedekleme ──
    def _yedekleme(self):
        sc, v = _sekme_icerik()
        k = Kart(bosluk=22)
        h = QHBoxLayout()
        ik = QLabel()
        ik.setPixmap(ikon_pixmap("kaydet", R["mavi"], 34))
        ik.setFixedSize(60, 60)
        ik.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ik.setStyleSheet(f"background:{R['mavi_acik']}; border-radius:16px;")
        h.addWidget(ik)
        vv = QVBoxLayout()
        vv.setSpacing(2)
        self.y_durum = etiket("", "KartBaslik")
        self.y_klasor = etiket("", "Soluk")
        vv.addWidget(self.y_durum)
        vv.addWidget(self.y_klasor)
        h.addLayout(vv, 1)
        b1 = buton("Şimdi Yedekle", "kaydet", "birincil")
        b1.setMinimumHeight(42)
        b1.clicked.connect(self.ana.simdi_yedekle)
        b2 = buton("USB / Harici Diske", "disa_aktar")
        b2.setMinimumHeight(42)
        b2.clicked.connect(self._usb)
        b3 = buton("Klasörü Aç", "klasor")
        b3.setMinimumHeight(42)
        b3.clicked.connect(lambda: dosya_ac(self.ana.yedek.kok()))
        for b in (b3, b2, b1):
            h.addWidget(b)
        k.lay.addLayout(h)
        v.addWidget(k)
        v.addWidget(self._drive_karti())

        k2 = Kart(bosluk=22)
        k2.lay.addWidget(etiket("Yedekleme Ayarları", "KartBaslik"))
        h = QHBoxLayout()
        h.setSpacing(22)
        kl = QHBoxLayout()
        self.y_yol = QLineEdit()
        deg = buton("Değiştir…", "klasor")
        deg.clicked.connect(self._klasor_sec)
        kl.addWidget(self.y_yol, 1)
        kl.addWidget(deg)
        kw = QWidget()
        kw.setLayout(kl)
        kl.setContentsMargins(0, 0, 0, 0)
        h.addLayout(_satir("Yedek klasörü", kw, "Varsayılan: C:\\OtoGaleriYedek"), 3)
        self.y_saat = QDoubleSpinBox()
        self.y_saat.setRange(0, 24)
        self.y_saat.setDecimals(1)
        self.y_saat.setSuffix(" saat")
        h.addLayout(_satir("Otomatik yedek aralığı", self.y_saat, "0 = kapalı"), 1)
        k2.lay.addLayout(h)
        k2.lay.addWidget(etiket(f"Otomatik yedek yalnızca veri değiştiğinde ve programdan çıkarken alınır. Son {OTO_YEDEK_SAKLA} "
                                "otomatik yedek tutulur; manuel yedekler silinmez. Disk arızasına karşı ayda bir USB'ye de yedek alın.",
                                "KucukSoluk", True))
        hh = QHBoxLayout()
        hh.addStretch()
        b = buton("Kaydet", "kaydet", "birincil")
        b.clicked.connect(self._yedek_ayar_kaydet)
        hh.addWidget(b)
        k2.lay.addLayout(hh)
        v.addWidget(k2)

        k3 = Kart(bosluk=22)
        hh = QHBoxLayout()
        hh.addWidget(etiket("Mevcut Yedekler", "KartBaslik"))
        hh.addStretch()
        gy = buton("Seçili Yedeği Geri Yükle", "geri_yukle")
        gy.clicked.connect(self._secili_geri_yukle)
        dy = buton("Dosyadan Geri Yükle…", "klasor")
        dy.clicked.connect(self._dosyadan_geri_yukle)
        hh.addWidget(dy)
        hh.addWidget(gy)
        k3.lay.addLayout(hh)
        self.y_tablo = QTableWidget(0, 4)
        self.y_tablo.setHorizontalHeaderLabels(["Tarih", "Tür", "Boyut", "Dosya"])
        self.y_tablo.verticalHeader().hide()
        self.y_tablo.setShowGrid(False)
        self.y_tablo.setAlternatingRowColors(True)
        self.y_tablo.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.y_tablo.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.y_tablo.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.y_tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.y_tablo.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.y_tablo.setMinimumHeight(280)
        k3.lay.addWidget(self.y_tablo)
        v.addWidget(k3)
        v.addStretch()
        self.sekme.addTab(sc, "Yedekleme")

    # ── Google Drive ──
    def _drive_karti(self):
        k = Kart(bosluk=22)
        h = QHBoxLayout()
        ik = QLabel()
        ik.setPixmap(ikon_pixmap("bulut", R["yesil"], 30))
        ik.setFixedSize(52, 52)
        ik.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ik.setStyleSheet(f"background:{R['yesil_acik']}; border-radius:14px;")
        h.addWidget(ik)
        vv = QVBoxLayout()
        vv.setSpacing(2)
        vv.addWidget(etiket("Google Drive'a Otomatik Yedek", "KartBaslik"))
        self.d_durum = etiket("", "Soluk", True)
        vv.addWidget(self.d_durum)
        h.addLayout(vv, 1)
        self.d_aktif = QCheckBox("Açık")
        self.d_aktif.setStyleSheet("font-weight:600;")
        self.d_aktif.toggled.connect(self._drive_ac_kapa)
        h.addWidget(self.d_aktif, 0, Qt.AlignmentFlag.AlignTop)
        k.lay.addLayout(h)

        h = QHBoxLayout()
        h.setSpacing(22)
        kl = QHBoxLayout()
        kl.setContentsMargins(0, 0, 0, 0)
        self.d_yol = QLineEdit()
        self.d_yol.setPlaceholderText("Örn. G:\\Drive'ım")
        bul = buton("Otomatik Bul", "ara")
        bul.clicked.connect(self._drive_bul)
        sec = buton("Seç…", "klasor")
        sec.clicked.connect(self._drive_sec)
        kl.addWidget(self.d_yol, 1)
        kl.addWidget(bul)
        kl.addWidget(sec)
        kw = QWidget()
        kw.setLayout(kl)
        h.addLayout(_satir("Google Drive klasörü", kw,
                           f"Yedekler bu klasörün içindeki \"{BULUT_ALT_KLASOR}\" klasörüne kopyalanır."), 3)
        self.d_sakla = QSpinBox()
        self.d_sakla.setRange(1, 100)
        self.d_sakla.setSuffix(" yedek")
        h.addLayout(_satir("Drive'da tutulacak", self.d_sakla, "Eskiler silinir (kota dolmasın)"), 1)
        k.lay.addLayout(h)

        k.lay.addWidget(etiket(
            "Nasıl çalışır? Her yedeğin (manuel ve otomatik) bir kopyası bilgisayardaki Google Drive klasörüne yazılır; "
            "Google Drive uygulaması da onu internet olduğunda buluta yükler. Bunun için bilgisayarda ücretsiz "
            "\"Google Drive\" masaüstü uygulamasının kurulu ve hesabınızla oturum açılmış olması gerekir. "
            "Drive kapalıysa program 10 dakikada bir yeniden dener.", "KucukSoluk", True))
        hh = QHBoxLayout()
        b = buton("Drive Klasörünü Aç", "klasor")
        b.clicked.connect(self._drive_klasor_ac)
        hh.addWidget(b)
        b = buton("Drive'dan Geri Yükle…", "geri_yukle")
        b.clicked.connect(self._drive_geri_yukle)
        hh.addWidget(b)
        hh.addStretch()
        b = buton("Şimdi Drive'a Gönder", "bulut")
        b.clicked.connect(self._drive_simdi)
        hh.addWidget(b)
        b = buton("Kaydet", "kaydet", "birincil")
        b.clicked.connect(self._drive_kaydet)
        hh.addWidget(b)
        k.lay.addLayout(hh)
        return k

    def _drive_bul(self, sessiz=False):
        bulunan = drive_klasorlerini_bul()
        if bulunan:
            self.d_yol.setText(str(bulunan[0]))
            if not sessiz:
                bildirim(self, f"Google Drive klasörü bulundu: {bulunan[0]}")
            return True
        if not sessiz:
            hata(self, "Google Drive bulunamadı",
                 "Bu bilgisayarda Google Drive klasörü bulunamadı.\n\n"
                 "1) Google'da \"Google Drive masaüstü\" diye aratıp uygulamayı indirin ve kurun.\n"
                 "2) Gmail hesabınızla oturum açın (bilgisayarda G: sürücüsü oluşur).\n"
                 "3) Buraya dönüp tekrar \"Otomatik Bul\" deyin.\n\n"
                 "Klasör farklı bir yerdeyse \"Seç…\" ile kendiniz gösterebilirsiniz.")
        return False

    def _drive_sec(self):
        d = QFileDialog.getExistingDirectory(self, "Google Drive klasörünü seçin (örn. G:\\Drive'ım)", self.d_yol.text())
        if d:
            self.d_yol.setText(str(Path(d)))

    def _drive_ac_kapa(self, acik):
        if acik and not self.d_yol.text().strip():
            self._drive_bul(sessiz=True)

    def _drive_kaydet(self, sessiz=False):
        yol = self.d_yol.text().strip()
        aktif = self.d_aktif.isChecked()
        if aktif:
            if not yol:
                hata(self, "Klasör seçilmedi", "Önce Google Drive klasörünü seçin veya \"Otomatik Bul\" deyin.")
                return False
            if not yazilabilir(Path(yol)):
                hata(self, "Klasöre yazılamıyor", f"Bu klasöre yazılamıyor:\n{yol}\n\n"
                                                   "Google Drive uygulaması açık ve oturum açılmış mı?")
                return False
        self.db.ayar_yaz("bulut_aktif", "1" if aktif else "0")
        self.db.ayar_yaz("bulut_klasoru", yol)
        self.db.ayar_yaz("bulut_sakla", self.d_sakla.value())
        if aktif:
            self.ana.yedek.bulut_esitle()   # en son yedeği hemen gönder
        self.yedek_yenile()
        self.ana._yedek_etiketi()
        if not sessiz:
            bildirim(self, "Google Drive yedeği açıldı ✓" if aktif else "Google Drive yedeği kapatıldı.")
        return True

    def _drive_simdi(self):
        if not self.d_aktif.isChecked():
            self.d_aktif.setChecked(True)
        if not self._drive_kaydet(sessiz=True):
            return
        self.ana.simdi_yedekle()   # yeni yedek alır; bitince Drive'a kopyalanır

    def _drive_klasor_ac(self):
        yol = self.d_yol.text().strip()
        if not yol:
            return bildirim(self, "Önce Google Drive klasörünü seçin.", "uyari")
        hedef = Path(yol) / BULUT_ALT_KLASOR
        dosya_ac(hedef if hedef.is_dir() else Path(yol))

    def _drive_geri_yukle(self):
        yol = self.d_yol.text().strip()
        bas = Path(yol) / BULUT_ALT_KLASOR if yol else self.ana.yedek.kok()
        d, _ = QFileDialog.getOpenFileName(self, "Drive'daki yedeği seçin", str(bas if bas.is_dir() else Path(yol or ".")),
                                           "Galeri Yedeği (*.zip)")
        if d:
            self.ana.geri_yukle(Path(d))

    def _drive_durum(self):
        yed = self.ana.yedek
        z, dosya, h = yed.bulut_bilgi()
        if not yed.bulut_aktif():
            metin, renk = "Kapalı. Açarsanız yedekleriniz bilgisayar bozulsa / çalınsa bile Google hesabınızda durur.", R["yazi2"]
        elif yed.bulut_suruyor:
            metin, renk = "Drive klasörüne kopyalanıyor…", R["mavi"]
        elif h:
            metin, renk = f"⚠ Son kopyalama başarısız: {h.splitlines()[0]}", R["kirmizi"]
        elif yed.bulut_bekliyor():
            metin, renk = "Son yedek Drive'a gönderilmeyi bekliyor…", R["turuncu"]
        elif z:
            metin = (f"✓ Son kopya: {datetime.fromtimestamp(z):%d.%m.%Y %H:%M}  ·  {dosya}  ·  "
                     f"Drive'da {len(yed.bulut_listesi())} yedek")
            renk = R["yesil"]
        else:
            metin, renk = "Açık. İlk yedek alındığında Drive'a kopyalanacak.", R["turuncu"]
        self.d_durum.setText(metin)
        self.d_durum.setStyleSheet(f"color:{renk};")

    def _usb(self):
        yol, _ = QFileDialog.getSaveFileName(self, "Yedeği farklı bir yere kaydet (USB bellek vb.)",
                                             f"GaleriYedek_{datetime.now():%Y%m%d_%H%M}.zip", "Galeri Yedeği (*.zip)")
        if not yol:
            return
        self.setCursor(Qt.CursorShape.WaitCursor)
        try:
            self.ana.yedek.farkli_yere(Path(yol))
            bildirim(self, f"Yedek kaydedildi: {yol}")
        except Exception as e:
            hata(self, "Yedek alınamadı", str(e))
        finally:
            self.unsetCursor()

    def _klasor_sec(self):
        d = QFileDialog.getExistingDirectory(self, "Yedek klasörünü seçin", self.y_yol.text())
        if d:
            self.y_yol.setText(d)

    def _yedek_ayar_kaydet(self):
        yk = Path(self.y_yol.text().strip() or YEDEK_VARSAYILAN)
        if not yazilabilir(yk):
            return hata(self, "Klasöre yazılamıyor", f"Bu klasöre yazılamıyor:\n{yk}")
        self.db.ayar_yaz("yedek_klasoru", "" if yk == YEDEK_VARSAYILAN else str(yk))
        self.db.ayar_yaz("oto_yedek_saat", self.y_saat.value())
        self.yedek_yenile()
        bildirim(self, "Yedekleme ayarları kaydedildi.")

    def yedek_yenile(self):
        yed = self.ana.yedek
        z, tur, h = yed.son_bilgi()
        if h:
            self.y_durum.setText("⚠ Son otomatik yedek alınamadı")
            self.y_durum.setStyleSheet(f"color:{R['kirmizi']};")
        elif z:
            self.y_durum.setText(f"Son yedek: {datetime.fromtimestamp(z):%d.%m.%Y %H:%M}  ({tur})")
            self.y_durum.setStyleSheet(f"color:{R['yesil']};")
        else:
            self.y_durum.setText("Henüz yedek alınmadı")
            self.y_durum.setStyleSheet(f"color:{R['turuncu']};")
        self.y_klasor.setText(f"Yedek klasörü: {yed.kok()}")
        self.y_yol.setText(str(yed.kok()))
        self.y_saat.setValue(float(self.db.ayar("oto_yedek_saat", "1") or 0))
        self.d_aktif.blockSignals(True)
        self.d_aktif.setChecked(self.db.ayar("bulut_aktif", "0") == "1")
        self.d_aktif.blockSignals(False)
        if not self.d_yol.hasFocus():
            self.d_yol.setText(self.db.ayar("bulut_klasoru", "") or "")
        self.d_sakla.setValue(int(self.db.ayar("bulut_sakla", BULUT_SAKLA) or BULUT_SAKLA))
        self._drive_durum()
        self.yedekler = yed.liste()
        self.y_tablo.setRowCount(len(self.yedekler))
        adlar = {"Manuel": "Manuel", "Otomatik": "Otomatik", "GeriYuklemeOncesi": "Geri yükleme öncesi"}
        for r, y in enumerate(self.yedekler):
            for c, val in enumerate([datetime.fromtimestamp(y["zaman"]).strftime("%d.%m.%Y %H:%M"), adlar[y["tur"]],
                                     f"{y['boyut'] / 1024 / 1024:.1f} MB", y["yol"].name]):
                self.y_tablo.setItem(r, c, QTableWidgetItem(val))

    def _secili_geri_yukle(self):
        r = self.y_tablo.currentRow()
        if r < 0:
            return bildirim(self, "Listeden bir yedek seçin.", "uyari")
        self.ana.geri_yukle(self.yedekler[r]["yol"])

    def _dosyadan_geri_yukle(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Yedek dosyasını seçin", str(self.ana.yedek.kok()), "Galeri Yedeği (*.zip)")
        if yol:
            self.ana.geri_yukle(Path(yol))

    # ── Güvenlik ──
    def _guvenlik(self):
        sc, v = _sekme_icerik()
        k = Kart(bosluk=22)
        k.lay.addWidget(etiket("Otomatik Kilit", "KartBaslik"))
        h = QHBoxLayout()
        self.g_kilit = QSpinBox()
        self.g_kilit.setRange(0, 240)
        self.g_kilit.setSuffix(" dakika")
        self.g_kilit.setFixedWidth(160)
        h.addLayout(_satir("Hareketsiz kalınca kilitle", self.g_kilit, "0 = kapalı"))
        h.addStretch()
        b = buton("Kaydet", "kaydet", "birincil")
        b.clicked.connect(lambda: (self.db.ayar_yaz("oto_kilit", self.g_kilit.value()), bildirim(self, "Kaydedildi.")))
        h.addWidget(b, 0, Qt.AlignmentFlag.AlignBottom)
        k.lay.addLayout(h)
        v.addWidget(k)

        k2 = Kart(bosluk=22)
        k2.lay.addWidget(etiket("Şifre Değiştir", "KartBaslik"))
        h = QHBoxLayout()
        h.setSpacing(18)
        self.p0, self.p1, self.p2 = QLineEdit(), QLineEdit(), QLineEdit()
        for et, e in (("Mevcut şifre", self.p0), ("Yeni şifre", self.p1), ("Yeni şifre (tekrar)", self.p2)):
            e.setEchoMode(QLineEdit.EchoMode.Password)
            h.addLayout(_satir(et, e))
        k2.lay.addLayout(h)
        hh = QHBoxLayout()
        kod = buton("Yeni Kurtarma Kodu Oluştur", "anahtar")
        kod.clicked.connect(self._yeni_kod)
        hh.addWidget(kod)
        hh.addStretch()
        b = buton("Şifreyi Değiştir", "kilit", "birincil")
        b.clicked.connect(self._sifre)
        hh.addWidget(b)
        k2.lay.addLayout(hh)
        k2.lay.addWidget(etiket("Kurtarma kodu oluşturmak için de “Mevcut şifre” alanını doldurun.", "KucukSoluk"))
        v.addWidget(k2)

        k3 = Kart(bosluk=22)
        k3.lay.addWidget(etiket("Veri Konumu", "KartBaslik"))
        k3.lay.addWidget(etiket(f"Tüm kayıtlar ve fotoğraflar: {VERI}", "Soluk", True))
        b = buton("Veri Klasörünü Aç", "klasor")
        b.clicked.connect(lambda: dosya_ac(VERI))
        hh = QHBoxLayout()
        hh.addWidget(b)
        hh.addStretch()
        k3.lay.addLayout(hh)
        v.addWidget(k3)
        v.addStretch()
        self.sekme.addTab(sc, "Güvenlik")

    def _sifre(self):
        if not sifre_dogru(self.p0.text(), self.db.ayar("sifre")):
            return hata(self, "Hatalı şifre", "Mevcut şifre hatalı.")
        if len(self.p1.text()) < 6 or self.p1.text() != self.p2.text():
            return hata(self, "Hata", "Yeni şifre en az 6 karakter olmalı ve tekrarı eşleşmeli.")
        self.db.ayar_yaz("sifre", sifre_hash(self.p1.text()))
        for e in (self.p0, self.p1, self.p2):
            e.clear()
        bildirim(self, "Şifre değiştirildi.")

    def _yeni_kod(self):
        if not sifre_dogru(self.p0.text(), self.db.ayar("sifre")):
            return hata(self, "Şifre gerekli", "Önce “Mevcut şifre” alanına şifrenizi girin.")
        kod = kurtarma_kodu_uret()
        self.db.ayar_yaz("kurtarma", sifre_hash(kod_normalize(kod)))
        KurtarmaKoduPenceresi(kod, self).exec()

    def yenile(self, _araclar=None):
        self._logo_yukle()
        for k, e in self.g_alan.items():
            e.setText(self.db.ayar(k, "") or "")
        self.s_mahkeme.setText(self.db.ayar("sozlesme_mahkeme", "") or "")
        self.s_nusha.setValue(int(self.db.ayar("sozlesme_nusha", "2") or 2))
        self.s_ozel.setPlainText(self.db.ayar("sozlesme_ozel", "") or "")
        self._maddeler = {t: (self.db.ayar(v[2]) or VARSAYILAN_MADDELER[t]).strip() for t, v in BELGE_TURLERI.items()}
        self.s_madde.setPlainText(self._maddeler[self._aktif_tur])
        self.g_kilit.setValue(int(float(self.db.ayar("oto_kilit", "10") or 0)))
        self.yedek_yenile()
