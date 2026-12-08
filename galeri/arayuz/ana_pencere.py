# -*- coding: utf-8 -*-
"""Ana pencere: yan menü, sayfalar, ortak işlemler (ekle, düzenle, sat, sözleşme, sil, yedek, kilit)."""

import json
import time
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from .. import belgeler
from ..sabitler import APP_NAME, APP_VERSION, BELGE_TURLERI, CIKTI, FIELDS, PARCALAR, R, kaynak
from ..yardimci import arac_basligi, dosya_ac, maliyet
from ..yedekleme import YedekYoneticisi
from .arac_detay import AracDetay, alan_goster
from .arac_formu import AracFormu
from .araclar import AraclarSayfasi
from .ayarlar import AyarlarSayfasi
from ..logo import logo_zeminli
from .bilesenler import logo_pixmap
from .bilesenler import bildirim, etiket, hata, soru
from .giris import GirisPenceresi
from .panel import PanelSayfasi
from .belge_editoru import EDITORLER
from .ilan import IlanPenceresi
from .musteriler import MusterilerSayfasi
from .raporlar import RaporlarSayfasi
from .satis import BelgeOnizleme, SatisPenceresi
from .sozlesmeler import SozlesmelerSayfasi
from .tema import ikon


class NavButon(QPushButton):
    def __init__(self, metin, ikon_ad):
        super().__init__("   " + metin)
        self.setObjectName("NavBtn")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ikon_ad = ikon_ad
        self.setIconSize(QSize(18, 18))
        self.toggled.connect(self._ikon)
        self._ikon(False)
        self.rozet = QLabel(self)
        self.rozet.setStyleSheet("background:#1e293b; color:#cbd5e1; border-radius:9px; padding:1px 8px;"
                                 "font-size:8pt; font-weight:700;")
        self.rozet.hide()

    def _ikon(self, secili):
        self.setIcon(ikon(self.ikon_ad, "#ffffff" if secili else "#94a3b8", 18))
        if hasattr(self, "rozet"):
            self.rozet.setStyleSheet(
                f"background:{'rgba(255,255,255,0.22)' if secili else '#1e293b'}; color:white; border-radius:9px;"
                "padding:1px 8px; font-size:8pt; font-weight:700;")

    def sayi(self, n):
        self.rozet.setText(str(n))
        self.rozet.adjustSize()
        self.rozet.setVisible(n > 0)
        self._konum()

    def _konum(self):
        self.rozet.move(self.width() - self.rozet.width() - 12, (self.height() - self.rozet.height()) // 2)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._konum()


class AnaPencere(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.araclar = []
        self.yedek = YedekYoneticisi(self)
        self.yedek.durum_degisti.connect(self._yedek_etiketi)
        self.kilitli = False
        self.son_hareket = time.time()
        self.setMinimumSize(1280, 760)
        self.resize(1500, 920)

        merkez = QWidget()
        self.setCentralWidget(merkez)
        h = QHBoxLayout(merkez)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._yan_menu())
        self.yigin = QStackedWidget()
        h.addWidget(self.yigin, 1)

        self.panel = PanelSayfasi(self)
        self.stok = AraclarSayfasi(self, "stok")
        self.satilan = AraclarSayfasi(self, "satilan")
        self.musteriler = MusterilerSayfasi(self)
        self.sozlesmeler = SozlesmelerSayfasi(self)
        self.raporlar = RaporlarSayfasi(self)
        self.ayarlar = AyarlarSayfasi(self)
        self.sayfalar = [self.panel, self.stok, self.satilan, self.musteriler, self.sozlesmeler, self.raporlar,
                         self.ayarlar]
        for s in self.sayfalar:
            self.yigin.addWidget(s)
        self.nav_grp.idClicked.connect(self.sayfa_ac)
        self.nav_grp.button(0).setChecked(True)

        QShortcut(QKeySequence("Ctrl+N"), self, self.yeni_arac)
        QShortcut(QKeySequence("Ctrl+F"), self, self._ara_odak)
        QShortcut(QKeySequence("F5"), self, self.veri_degisti)
        QShortcut(QKeySequence("Ctrl+L"), self, self.kilitle)
        QShortcut(QKeySequence("Ctrl+B"), self, self.simdi_yedekle)
        for i in range(len(self.sayfalar)):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, lambda i=i: self.sayfa_ac(i))

        QApplication.instance().installEventFilter(self)
        self._kilit_zaman = QTimer(self, interval=20_000)
        self._kilit_zaman.timeout.connect(self._kilit_kontrol)
        self._kilit_zaman.start()
        self._yedek_zaman = QTimer(self, interval=60_000)
        self._yedek_zaman.timeout.connect(self.yedek.zamanlayici_kontrol)
        self._yedek_zaman.start()
        QTimer.singleShot(4000, self.yedek.zamanlayici_kontrol)

        self.baslik_guncelle()
        self.veri_degisti()

    # ── yan menü ──
    def _yan_menu(self):
        y = QFrame()
        y.setObjectName("YanMenu")
        y.setFixedWidth(258)
        v = QVBoxLayout(y)
        v.setContentsMargins(14, 22, 14, 18)
        v.setSpacing(3)
        # Galeri logosu (Ayarlar > Galeri Bilgileri'nden değiştirilir / kaldırılır)
        self.logo_kart = QLabel()
        self.logo_kart.setObjectName("LogoKart")
        self.logo_kart.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_kart.setFixedHeight(104)
        v.addWidget(self.logo_kart)
        lh = QHBoxLayout()
        lh.setContentsMargins(8, 0, 0, 0)
        self.l_uyg_ikon = QLabel()
        self.l_uyg_ikon.setPixmap(QPixmap(str(kaynak("galeri.png"))).scaled(
            38, 38, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        lh.addWidget(self.l_uyg_ikon)
        lv = QVBoxLayout()
        lv.setSpacing(0)
        self.l_logo = etiket("", "Logo")
        lv.addWidget(self.l_logo)
        lv.addWidget(etiket(f"{APP_NAME} v{APP_VERSION}", "LogoAlt"))
        lh.addLayout(lv, 1)
        v.addLayout(lh)
        v.addSpacing(18)
        v.addWidget(etiket("MENÜ", "MenuBaslik"))
        self.nav_grp = QButtonGroup(self)
        self.nav = []
        menu = [("Gösterge Paneli", "panel"), ("Stoktaki Araçlar", "araba"), ("Satılan Araçlar", "satildi"),
                ("Müşteri Rehberi", "kullanici"), ("Belge Arşivi", "sozlesme"),
                None, ("Raporlar", "yukari"), ("Ayarlar && Yedekleme", "ayarlar")]
        for metin_ik in menu:
            if metin_ik is None:
                v.addWidget(etiket("YÖNETİM", "MenuBaslik"))
                continue
            b = NavButon(*metin_ik)
            self.nav_grp.addButton(b, len(self.nav))
            self.nav.append(b)
            v.addWidget(b)
        v.addStretch()

        kutu = QFrame()
        kutu.setObjectName("YedekKutu")
        kv = QVBoxLayout(kutu)
        kv.setContentsMargins(14, 12, 14, 14)
        kv.setSpacing(6)
        ust = QHBoxLayout()
        self.l_yedek_ikon = QLabel()
        ust.addWidget(self.l_yedek_ikon)
        bl = etiket("Yedekleme", "")
        bl.setStyleSheet("color: white; font-weight: 700; background: transparent;")
        ust.addWidget(bl, 1)
        kv.addLayout(ust)
        self.l_yedek = etiket("", "YedekDurum", True)
        kv.addWidget(self.l_yedek)
        yb = QPushButton("  Şimdi Yedekle")
        yb.setObjectName("YedekBtn")
        yb.setIcon(ikon("kaydet", "#ffffff", 16))
        yb.setCursor(Qt.CursorShape.PointingHandCursor)
        yb.setToolTip("Tek tıkla yedek al (Ctrl+B)")
        yb.clicked.connect(self.simdi_yedekle)
        kv.addWidget(yb)
        v.addWidget(kutu)
        v.addSpacing(8)
        kb = QPushButton("  Kilitle")
        kb.setObjectName("YanBtn")
        kb.setIcon(ikon("kilit", "#cbd5e1", 16))
        kb.setCursor(Qt.CursorShape.PointingHandCursor)
        kb.setToolTip("Programı kilitle (Ctrl+L)")
        kb.clicked.connect(self.kilitle)
        v.addWidget(kb)
        return y

    def sayfa_ac(self, i):
        self.nav_grp.button(i).setChecked(True)
        self.yigin.setCurrentIndex(i)

    def _ara_odak(self):
        s = self.yigin.currentWidget()
        if hasattr(s, "ara"):
            s.ara.setFocus()
            s.ara.selectAll()

    def baslik_guncelle(self):
        ad = self.db.ayar("galeri_adi") or APP_NAME
        self.setWindowTitle(f"{ad} — {APP_NAME}")
        self.l_logo.setText(ad if len(ad) <= 18 else ad[:17] + "…")
        self.l_logo.setToolTip(ad)
        self.logo_guncelle()

    def logo_guncelle(self):
        pm = logo_pixmap(self.db, 226, 96, self.devicePixelRatioF())
        self.logo_kart.setVisible(pm is not None)
        self.l_uyg_ikon.setVisible(pm is None)
        if pm is not None:
            self.logo_kart.setPixmap(pm)
            self.logo_kart.setProperty("zeminli", logo_zeminli(self.db))
            self.logo_kart.style().unpolish(self.logo_kart)
            self.logo_kart.style().polish(self.logo_kart)

    # ── veri ──
    def veri_degisti(self):
        self.araclar = self.db.araclar()
        for s in self.sayfalar:
            s.yenile(self.araclar)
        self.nav[1].sayi(sum(1 for a in self.araclar if a["durum"] != "Satıldı"))
        self.nav[2].sayi(sum(1 for a in self.araclar if a["durum"] == "Satıldı"))
        self.nav[3].sayi(len(self.musteriler.tum))
        self.nav[4].sayi(len(self.sozlesmeler.liste))
        self._yedek_etiketi()

    def _yedek_etiketi(self):
        z, tur, h = self.yedek.son_bilgi()
        if h:
            self.l_yedek.setText("Son otomatik yedek alınamadı!")
            renk = R["kirmizi"]
        elif z:
            dk = (time.time() - z) / 60
            ne = "az önce" if dk < 2 else (f"{dk:.0f} dk önce" if dk < 60 else
                                          f"{dk / 60:.0f} saat önce" if dk < 1440 else
                                          datetime.fromtimestamp(z).strftime("%d.%m.%Y %H:%M"))
            metin = f"Son yedek {ne} ({tur.lower()})\n{self.yedek.kok()}"
            renk = "#22c55e"
            if self.yedek.bulut_aktif():
                bz, _, bh = self.yedek.bulut_bilgi()
                if self.yedek.bulut_suruyor:
                    metin += "\n☁ Drive'a kopyalanıyor…"
                elif bh:
                    metin += "\n☁ Drive'a kopyalanamadı!"
                    renk = R["turuncu"]
                elif self.yedek.bulut_bekliyor():
                    metin += "\n☁ Drive'a gönderilmeyi bekliyor"
                else:
                    metin += "\n☁ Google Drive'da ✓"
            self.l_yedek.setText(metin)
        else:
            self.l_yedek.setText("Henüz yedek alınmadı")
            renk = R["turuncu"]
        self.l_yedek_ikon.setPixmap(ikon("kalkan", renk, 18).pixmap(18, 18))
        if hasattr(self, "ayarlar"):
            self.ayarlar.yedek_yenile()

    # ── araç işlemleri ──
    def yeni_arac(self, parent=None):
        f = AracFormu(self)
        if f.exec() == QDialog.DialogCode.Accepted:
            self.veri_degisti()
            bildirim(self, "Araç kaydedildi.")
            return True
        return False

    def detay(self, aid):
        AracDetay(self, aid).exec()
        self.veri_degisti()

    def duzenle(self, aid, parent=None):
        f = AracFormu(self, aid)
        if f.exec() == QDialog.DialogCode.Accepted:
            self.veri_degisti()
            bildirim(parent or self, "Değişiklikler kaydedildi.")
            return True
        return False

    def satis(self, aid, parent=None):
        a = self.db.arac(aid)
        if a["durum"] == "Satıldı":
            bildirim(parent or self, "Bu araç zaten satılmış.", "uyari")
            return False
        d = SatisPenceresi(self, aid, parent)
        if d.exec() != QDialog.DialogCode.Accepted:
            return False
        self.veri_degisti()
        bildirim(parent or self, f"{a['plaka']} satıldı olarak kaydedildi.")
        if d.c_sozlesme.isChecked():
            self.sozlesme(aid, parent)
        return True

    def belge(self, tur, aid, parent=None, kayit=None):
        """tur: satis | kapora | alis — araca özel belge düzenleyicisini açar."""
        if kayit is None:
            onceki = self.db.sozlesmeler(aid, tur)
            ad = BELGE_TURLERI[tur][0].lower()
            if onceki and soru(parent or self, "Mevcut belge",
                               f"Bu araç için {onceki[0]['no']} numaralı {ad} zaten var. Onu mu açmak istersiniz?",
                               "Mevcut belgeyi aç", "Yeni oluştur"):
                kayit = onceki[0]
        EDITORLER[tur](self, aid, parent, kayit).exec()
        self.veri_degisti()

    def sozlesme(self, aid, parent=None, kayit=None):
        self.belge("satis", aid, parent, kayit)

    def kapora(self, aid, parent=None):
        a = self.db.arac(aid)
        if a["durum"] == "Satıldı":
            return bildirim(parent or self, "Bu araç satılmış; kapora belgesi düzenlenemez.", "uyari")
        self.belge("kapora", aid, parent)

    def alis_sozlesmesi(self, aid, parent=None):
        self.belge("alis", aid, parent)

    def belge_ac(self, kayit, parent=None):
        self.belge(kayit.get("tur") or "satis", kayit["arac_id"], parent, kayit)

    def ilan(self, aid, parent=None):
        IlanPenceresi(self, aid, parent).exec()

    def bilgi_karti(self, aid, parent=None):
        a = self.db.arac(aid)
        html = belgeler.bilgi_karti_html(self.db.galeri_bilgileri(), a, self.db.fotolar(aid), alan_goster)
        ad = f"BilgiKarti_{''.join(c for c in a['plaka'] if c.isalnum())}.pdf"
        BelgeOnizleme(parent or self, f"Müşteri Bilgi Kartı — {a['plaka']}", html, ad).exec()

    def sil(self, aid, parent=None):
        a = self.db.arac(aid)
        if not soru(parent or self, "Aracı sil",
                    f"<b>{a['plaka']} — {arac_basligi(a)}</b><br><br>Araç; tüm fotoğrafları ve masraf kayıtlarıyla "
                    "birlikte <b>kalıcı olarak</b> silinecek.<br><br><span style='color:#64748b'>İpucu: Satılan araçları silmek "
                    "yerine “Satış Yap” ile arşivleyin; kâr raporlarında görünmeye devam eder.</span>", "Kalıcı Olarak Sil",
                    tehlikeli=True):
            return False
        self.db.sil(aid)
        self.veri_degisti()
        bildirim(self, f"{a['plaka']} silindi.")
        return True

    def disa_aktar(self):
        yol, _ = QFileDialog.getSaveFileName(self, "Excel olarak kaydet", str(CIKTI / f"Arac_Listesi_{date.today():%Y%m%d}.xlsx"),
                                             "Excel Dosyası (*.xlsx)")
        if not yol:
            return
        if not yol.lower().endswith(".xlsx"):
            yol += ".xlsx"
        from openpyxl import Workbook
        from ..rapor import _d, _sayfa
        basliklar = [x[1] for x in FIELDS] + ["Diğer Masraflar", "Toplam Maliyet", "Kâr", "Donanım", "Boyalı / Değişen",
                                              "Fotoğraf"]
        para_s = tuple(i + 1 for i, x in enumerate(FIELDS) if x[2] == "money") + (len(FIELDS) + 1, len(FIELDS) + 2, len(FIELDS) + 3)
        tarih_s = tuple(i + 1 for i, x in enumerate(FIELDS) if x[2] == "date")
        satirlar = []
        for a in self.db.araclar():
            satir = [_d(a.get(k)) if kind == "date" else a.get(k) for k, _, kind, _, _ in FIELDS]
            mal = maliyet(a)
            eks = json.loads(a.get("ekspertiz") or "{}")
            satir += [a["masraf_toplam"], mal, (a["satis_fiyati"] - mal) if a.get("satis_fiyati") else None,
                      ", ".join(json.loads(a.get("donanim") or "[]")),
                      ", ".join(f"{PARCALAR[k]}: {v}" for k, v in eks.items() if k in PARCALAR and v not in ("Orijinal", "Bilinmiyor")),
                      a["foto_sayisi"]]
            satirlar.append(satir)
        wb = Workbook()
        _sayfa(wb, "Araçlar", basliklar, satirlar, para_s, tarih_s, ilk=True)
        try:
            wb.save(yol)
        except PermissionError:
            return hata(self, "Kaydedilemedi", "Dosya Excel'de açık olabilir. Kapatıp tekrar deneyin.")
        bildirim(self, "Araç listesi Excel dosyası olarak kaydedildi.")
        dosya_ac(yol)

    # ── yedekleme ──
    def simdi_yedekle(self):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            hedef = self.yedek.simdi()
            QApplication.restoreOverrideCursor()
            bildirim(self, f"Yedek alındı ✓  {hedef}")
        except Exception as e:
            QApplication.restoreOverrideCursor()
            hata(self, "Yedek alınamadı", f"{e}\n\nAyarlar → Yedekleme bölümünden farklı bir klasör seçebilirsiniz.")

    def geri_yukle(self, yol):
        try:
            self.yedek.dogrula(yol)
        except Exception as e:
            return hata(self, "Geçersiz yedek", str(e))
        if not soru(self, "Geri yükle", f"<b>{Path(yol).name}</b><br><br>Mevcut TÜM veriler bu yedekteki verilerle "
                                        "değiştirilecek. İşlemden önce mevcut verilerin yedeği otomatik alınır.<br><br>"
                                        "Not: Şifre, yedekteki şifreyle değişebilir.", "Geri Yükle", tehlikeli=True):
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.yedek.geri_yukle(yol)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            return hata(self, "Geri yükleme başarısız", str(e))
        QApplication.restoreOverrideCursor()
        from .bilesenler import _kaynak_resim
        _kaynak_resim.cache_clear()
        self.baslik_guncelle()
        self.veri_degisti()
        bildirim(self, "Veriler yedekten geri yüklendi.")

    # ── kilit ──
    def eventFilter(self, o, e):
        if e.type() in (QEvent.Type.MouseMove, QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.Wheel):
            self.son_hareket = time.time()
        return False

    def _kilit_kontrol(self):
        try:
            dk = float(self.db.ayar("oto_kilit", "10") or 0)
        except ValueError:
            dk = 10
        if dk and not self.kilitli and time.time() - self.son_hareket > dk * 60:
            self.kilitle()

    def kilitle(self):
        if self.kilitli:
            return
        self.kilitli = True
        acik = [w for w in QApplication.topLevelWidgets() if w.isVisible() and w is not self]
        for w in acik:
            w.hide()
        self.hide()
        g = GirisPenceresi(self.db, kilit_modu=True)
        if g.exec() == QDialog.DialogCode.Accepted:
            self.kilitli = False
            self.son_hareket = time.time()
            self.show()
            for w in acik:
                w.show()
        else:
            self._cik()

    # ── kapanış ──
    def closeEvent(self, e):
        if getattr(self, "_kapaniyor", False):
            e.accept()
            return
        if not soru(self, "Çıkış", "Programdan çıkmak istiyor musunuz?", "Çıkış"):
            e.ignore()
            return
        self._cik()
        e.accept()

    def _cik(self):
        self._kapaniyor = True
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.yedek.otomatik(arka_plan=False)
        finally:
            QApplication.restoreOverrideCursor()
        try:
            self.db.close()
        except Exception:
            pass
        QApplication.quit()
