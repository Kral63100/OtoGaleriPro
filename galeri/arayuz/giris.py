# -*- coding: utf-8 -*-
"""Giriş, ilk kurulum, kilit ekranı ve kurtarma kodu pencereleri."""

import time

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget)

from ..sabitler import APP_NAME, APP_VERSION, R, kaynak
from ..yardimci import kod_normalize, kurtarma_kodu_uret, sifre_dogru, sifre_hash
from ..logo import logo_zeminli
from .bilesenler import logo_pixmap
from .bilesenler import buton, etiket, golge, hata, bilgi
from .tema import ikon, ikon_pixmap

MAKS_DENEME = 5


class _MarkaPaneli(QWidget):
    """Sol taraftaki koyu, degrade marka alanı."""

    def __init__(self, db, parent=None):
        super().__init__(parent)
        galeri_adi = db.ayar("galeri_adi")
        self.setFixedWidth(380)
        v = QVBoxLayout(self)
        v.setContentsMargins(40, 44, 40, 36)
        logo = QLabel()
        pm = logo_pixmap(db, 300, 140, self.devicePixelRatioF())
        if pm is not None:
            logo.setPixmap(pm)
            logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if logo_zeminli(db):
                logo.setStyleSheet("background: white; border-radius: 12px; padding: 10px;")
            else:
                logo.setStyleSheet("background: transparent;")
        else:
            logo.setPixmap(QPixmap(str(kaynak("galeri.png"))).scaled(
                64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        v.addWidget(logo)
        v.addSpacing(18)
        b = QLabel(galeri_adi or APP_NAME)
        b.setWordWrap(True)
        b.setStyleSheet("color: white; font-size: 21pt; font-weight: 800; background: transparent;")
        v.addWidget(b)
        a = QLabel("Stok • Satış • Sözleşme • Yedekleme")
        a.setStyleSheet("color: #93c5fd; font-size: 10pt; background: transparent;")
        v.addWidget(a)
        v.addSpacing(26)
        for ik, metin in (("kalkan", "Şifreli ve tamamen çevrimdışı"), ("sozlesme", "Araca özel satış sözleşmesi"),
                          ("kaydet", "Otomatik yedekleme"), ("yukari", "Anlık kâr ve stok takibi")):
            h = QHBoxLayout()
            i = QLabel()
            i.setPixmap(ikon_pixmap(ik, "#60a5fa", 18))
            i.setStyleSheet("background: transparent;")
            l = QLabel(metin)
            l.setStyleSheet("color: #cbd5e1; background: transparent;")
            h.addWidget(i)
            h.addWidget(l, 1)
            v.addLayout(h)
            v.addSpacing(4)
        v.addStretch()
        s = QLabel(f"{APP_NAME} v{APP_VERSION}")
        s.setStyleSheet("color: #475569; font-size: 8pt; background: transparent;")
        v.addWidget(s)

    def paintEvent(self, e):
        p = QPainter(self)
        g = QLinearGradient(QPointF(0, 0), QPointF(self.width(), self.height()))
        g.setColorAt(0, QColor("#0b1220"))
        g.setColorAt(0.6, QColor("#132042"))
        g.setColorAt(1, QColor("#1d3a8a"))
        p.fillRect(self.rect(), g)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(59, 130, 246, 28))
        p.drawEllipse(QPointF(self.width() * 0.95, self.height() * 0.92), 170, 170)
        p.setBrush(QColor(59, 130, 246, 18))
        p.drawEllipse(QPointF(self.width() * 0.1, self.height() * 0.05), 120, 120)


class GirisPenceresi(QDialog):
    def __init__(self, db, kilit_modu=False, parent=None):
        super().__init__(parent)
        self.db = db
        self.kurulum = not db.ayar("sifre")
        self.setWindowTitle(APP_NAME + (" — Kilitli" if kilit_modu else ""))
        self.setWindowIcon(QIcon(str(kaynak("galeri.ico"))))
        self.setFixedSize(900, 580)
        self.setStyleSheet("QDialog{background: white;}")
        ana = QHBoxLayout(self)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(0)
        ana.addWidget(_MarkaPaneli(db))

        sag = QWidget()
        v = QVBoxLayout(sag)
        v.setContentsMargins(64, 54, 64, 40)
        v.setSpacing(6)
        if self.kurulum:
            baslik, alt = "Hoş geldiniz 👋", "Programı kullanmaya başlamak için galeri adınızı ve yönetici şifrenizi belirleyin."
        elif kilit_modu:
            baslik, alt = "Oturum kilitlendi", "Güvenliğiniz için program kilitlendi. Devam etmek için şifrenizi girin."
        else:
            baslik, alt = "Tekrar hoş geldiniz", "Devam etmek için yönetici şifrenizi girin."
        t = QLabel(baslik)
        t.setStyleSheet("font-size: 20pt; font-weight: 800;")
        v.addWidget(t)
        a = etiket(alt, "Soluk", True)
        v.addWidget(a)
        v.addSpacing(22)

        self.e_galeri = self._alan(v, "Galeri adı", "Örn. Yıldız Otomotiv") if self.kurulum else None
        self.e_sifre = self._alan(v, "Şifre", "••••••", gizli=True)
        self.e_sifre2 = self._alan(v, "Şifre (tekrar)", "••••••", gizli=True) if self.kurulum else None
        if self.kurulum:
            v.addWidget(etiket("En az 6 karakter. Şifre, geri çözülemeyecek biçimde şifrelenerek saklanır.", "KucukSoluk", True))

        self.mesaj = QLabel("")
        self.mesaj.setStyleSheet(f"color: {R['kirmizi']}; font-weight: 600;")
        self.mesaj.setWordWrap(True)
        v.addWidget(self.mesaj)
        v.addSpacing(6)
        self.btn = buton("Kurulumu Tamamla" if self.kurulum else "Giriş Yap", "sag" if not self.kurulum else "satildi", "birincil")
        self.btn.setMinimumHeight(44)
        self.btn.setStyleSheet("font-size: 11pt;")
        self.btn.clicked.connect(self.dene)
        self.btn.setDefault(True)
        v.addWidget(self.btn)
        if not self.kurulum:
            l = QLabel(f'<a href="#" style="color:{R["mavi"]}; text-decoration:none;">Şifremi unuttum</a>')
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l.linkActivated.connect(lambda _: self.sifre_sifirla())
            v.addSpacing(8)
            v.addWidget(l)
        v.addStretch()
        ana.addWidget(sag, 1)

        self._sayac = QTimer(self, interval=1000)
        self._sayac.timeout.connect(self._kilit_kontrol)
        self._kilit_kontrol()
        (self.e_galeri or self.e_sifre).setFocus()

    def _alan(self, v, et, ph, gizli=False):
        v.addWidget(etiket(et, "Deger"))
        e = QLineEdit()
        e.setPlaceholderText(ph)
        e.setMinimumHeight(42)
        if gizli:
            e.setEchoMode(QLineEdit.EchoMode.Password)
            g = e.addAction(ikon("goz", R["soluk2"], 18), QLineEdit.ActionPosition.TrailingPosition)
            g.setToolTip("Şifreyi göster / gizle")
            g.triggered.connect(lambda: e.setEchoMode(
                QLineEdit.EchoMode.Normal if e.echoMode() == QLineEdit.EchoMode.Password else QLineEdit.EchoMode.Password))
        v.addWidget(e)
        v.addSpacing(8)
        return e

    def _kilit_kontrol(self):
        kalan = float(self.db.ayar("kilit_bitis", 0) or 0) - time.time()
        if kalan > 0:
            self.btn.setEnabled(False)
            self.mesaj.setText(f"Çok fazla hatalı deneme yapıldı. Lütfen {int(kalan) + 1} saniye bekleyin.")
            self._sayac.start()
        else:
            self._sayac.stop()
            self.btn.setEnabled(True)
            if "bekleyin" in self.mesaj.text():
                self.mesaj.setText("")

    def _hatali(self):
        n = int(self.db.ayar("hatali", 0) or 0) + 1
        self.db.ayar_yaz("hatali", n)
        if n >= MAKS_DENEME:
            self.db.ayar_yaz("kilit_bitis", time.time() + 30 * 2 ** min(n - MAKS_DENEME, 6))
            self._kilit_kontrol()
        else:
            self.mesaj.setText(f"Hatalı şifre. {MAKS_DENEME - n} deneme hakkınız kaldı.")

    def dene(self):
        if not self.btn.isEnabled():
            return
        if self.kurulum:
            p1, p2 = self.e_sifre.text(), self.e_sifre2.text()
            if not self.e_galeri.text().strip():
                return self.mesaj.setText("Galeri adını girin.")
            if len(p1) < 6:
                return self.mesaj.setText("Şifre en az 6 karakter olmalı.")
            if p1 != p2:
                return self.mesaj.setText("Şifreler eşleşmiyor.")
            self.db.ayar_yaz("galeri_adi", self.e_galeri.text().strip())
            self.db.ayar_yaz("sifre", sifre_hash(p1))
            kod = kurtarma_kodu_uret()
            self.db.ayar_yaz("kurtarma", sifre_hash(kod_normalize(kod)))
            KurtarmaKoduPenceresi(kod, self).exec()
            self.accept()
            return
        if sifre_dogru(self.e_sifre.text(), self.db.ayar("sifre")):
            self.db.ayar_yaz("hatali", 0)
            self.accept()
        else:
            self.e_sifre.clear()
            self._hatali()

    def sifre_sifirla(self):
        d = QDialog(self)
        d.setWindowTitle("Şifre Sıfırla")
        d.setFixedWidth(440)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        t = QLabel("Kurtarma kodu ile şifre sıfırla")
        t.setStyleSheet("font-size: 13pt; font-weight: 800;")
        v.addWidget(t)
        v.addWidget(etiket("Kurulumda size verilen XXXX-XXXX-XXXX-XXXX biçimindeki kodu girin.", "Soluk", True))
        v.addSpacing(8)
        alanlar = []
        for et, gizli in (("Kurtarma kodu", False), ("Yeni şifre", True), ("Yeni şifre (tekrar)", True)):
            v.addWidget(etiket(et, "Deger"))
            e = QLineEdit()
            e.setMinimumHeight(38)
            if gizli:
                e.setEchoMode(QLineEdit.EchoMode.Password)
            v.addWidget(e)
            alanlar.append(e)
        b = buton("Şifreyi Sıfırla", "anahtar", "birincil")
        v.addSpacing(10)
        v.addWidget(b)

        def uygula():
            if float(self.db.ayar("kilit_bitis", 0) or 0) > time.time():
                return hata(d, "Bekleyin", "Çok fazla hatalı deneme yapıldı.")
            kayit = self.db.ayar("kurtarma")
            if not kayit or not sifre_dogru(kod_normalize(alanlar[0].text()), kayit):
                self._hatali()
                return hata(d, "Hatalı kod", "Kurtarma kodu doğrulanamadı.")
            if len(alanlar[1].text()) < 6 or alanlar[1].text() != alanlar[2].text():
                return hata(d, "Hata", "Şifre en az 6 karakter olmalı ve tekrarı eşleşmeli.")
            self.db.ayar_yaz("sifre", sifre_hash(alanlar[1].text()))
            yeni = kurtarma_kodu_uret()
            self.db.ayar_yaz("kurtarma", sifre_hash(kod_normalize(yeni)))
            self.db.ayar_yaz("hatali", 0)
            d.accept()
            bilgi(self, "Şifre değiştirildi", "Şifreniz değiştirildi. Eski kurtarma kodu artık geçersiz; yeni kodunuz gösterilecek.")
            KurtarmaKoduPenceresi(yeni, self).exec()

        b.clicked.connect(uygula)
        d.exec()


class KurtarmaKoduPenceresi(QDialog):
    def __init__(self, kod, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Kurtarma Kodu")
        self.setFixedWidth(500)
        v = QVBoxLayout(self)
        v.setContentsMargins(30, 28, 30, 24)
        i = QLabel()
        i.setPixmap(ikon_pixmap("anahtar", R["turuncu"], 40))
        i.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(i)
        t = QLabel("Kurtarma kodunuz")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet("font-size: 15pt; font-weight: 800;")
        v.addWidget(t)
        a = etiket("Şifrenizi unutursanız bu kod ile sıfırlayabilirsiniz. Kod bir daha GÖSTERİLMEYECEK — "
                   "kağıda yazıp güvenli bir yerde saklayın.", "Soluk", True)
        a.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(a)
        k = QLabel(kod)
        k.setAlignment(Qt.AlignmentFlag.AlignCenter)
        k.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        k.setStyleSheet(f"font-family: Consolas, 'DejaVu Sans Mono', monospace; font-size: 20pt; font-weight: 800;"
                        f"color: {R['mavi2']}; background: {R['mavi_acik']}; border: 2px dashed #93c5fd;"
                        "border-radius: 12px; padding: 16px; margin: 14px 0;")
        v.addWidget(k)
        h = QHBoxLayout()
        kopya = buton("Panoya Kopyala", "sozlesme")
        kopya.clicked.connect(lambda: (QGuiApplication.clipboard().setText(kod), kopya.setText("Kopyalandı ✓")))
        tamam = buton("Kaydettim, devam et", "satildi", "birincil")
        tamam.clicked.connect(self.accept)
        h.addWidget(kopya)
        h.addWidget(tamam, 1)
        v.addLayout(h)
