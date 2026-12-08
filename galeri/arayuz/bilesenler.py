# -*- coding: utf-8 -*-
"""Yeniden kullanılabilir arayüz bileşenleri."""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import (QDate, QEasingCurve, QPoint, QPropertyAnimation, QRect, QRectF, QSize, Qt,
                            QTimer, Signal)
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QIcon, QImage, QImageReader, QPainter, QPainterPath,
                           QPen, QPixmap)
from PySide6.QtWidgets import (QAbstractItemView, QCalendarWidget, QDialog, QFrame, QGraphicsDropShadowEffect,
                               QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

from ..sabitler import DURUM_RENK, EKS_DURUM, EKS_RENK, FOTO, PARCALAR, R
from ..yardimci import para, para_coz, para_ham, sayi, sayi_coz, tarih_coz, kucuk_resim_yolu
from .tema import ikon, ikon_pixmap


# ── Temel yardımcılar ─────────────────────────────────────────────────
def golge(w, blur=28, y=6, alfa=22):
    ef = QGraphicsDropShadowEffect(w)
    ef.setBlurRadius(blur)
    ef.setOffset(0, y)
    ef.setColor(QColor(15, 23, 42, alfa))
    w.setGraphicsEffect(ef)
    return w


def buton(metin="", ikon_ad=None, tur=None, ikon_renk=None, ipucu=None, kisayol=None):
    b = QPushButton(metin)
    if tur:
        b.setProperty("tur", tur)
    if ikon_ad:
        renk = ikon_renk or ("#ffffff" if tur in ("birincil", "basari") else
                             R["kirmizi"] if tur == "tehlike" else R["yazi2"])
        b.setIcon(ikon(ikon_ad, renk, 16))
        b.setIconSize(QSize(16, 16))
    if ipucu:
        b.setToolTip(ipucu)
    if kisayol:
        b.setShortcut(kisayol)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def etiket(metin="", ad=None, kelime_kaydir=False):
    l = QLabel(metin)
    if ad:
        l.setObjectName(ad)
    if kelime_kaydir:
        l.setWordWrap(True)
    return l


class Kart(QFrame):
    def __init__(self, parent=None, golgeli=True, bosluk=18, ad="Kart"):
        super().__init__(parent)
        self.setObjectName(ad)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(bosluk, bosluk, bosluk, bosluk)
        self.lay.setSpacing(10)
        if golgeli:
            golge(self, 24, 4, 14)


class Rozet(QLabel):
    def __init__(self, metin, yazi="#334155", zemin="#e2e8f0", kalin=True, parent=None):
        super().__init__(metin, parent)
        self.setStyleSheet(f"background:{zemin}; color:{yazi}; border-radius:9px; padding:3px 9px;"
                           f"font-size:8.5pt; font-weight:{700 if kalin else 500};")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Maximum)


def durum_rozeti(durum):
    y, z = DURUM_RENK.get(durum, ("#334155", "#e2e8f0"))
    return Rozet(f"● {durum or '-'}", y, z)


def plaka_rozeti(plaka):
    l = QLabel(plaka or "")
    l.setObjectName("PlakaRozet")
    l.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Maximum)
    return l


class StatKart(Kart):
    def __init__(self, ikon_ad, baslik, renk, parent=None):
        super().__init__(parent, bosluk=16)
        ust = QHBoxLayout()
        ust.setSpacing(12)
        kutu = QLabel()
        kutu.setFixedSize(42, 42)
        kutu.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c = QColor(renk)
        kutu.setStyleSheet(f"background: rgba({c.red()},{c.green()},{c.blue()},0.12); border-radius: 12px;")
        kutu.setPixmap(ikon_pixmap(ikon_ad, renk, 22))
        ust.addWidget(kutu)
        sutun = QVBoxLayout()
        sutun.setSpacing(0)
        self.l_baslik = etiket(baslik, "KucukSoluk")
        self.l_deger = QLabel("—")
        self.l_deger.setStyleSheet("font-size: 17pt; font-weight: 800;")
        sutun.addWidget(self.l_baslik)
        sutun.addWidget(self.l_deger)
        ust.addLayout(sutun, 1)
        self.lay.addLayout(ust)
        self.l_alt = etiket("", "KucukSoluk")
        self.lay.addWidget(self.l_alt)

    def ayarla(self, deger, alt="", renk=None):
        self.l_deger.setText(str(deger))
        self.l_deger.setStyleSheet(f"font-size: 17pt; font-weight: 800; color: {renk or R['yazi']};")
        self.l_alt.setText(alt)
        self.l_alt.setVisible(bool(alt))


class BosDurum(QWidget):
    def __init__(self, ikon_ad, baslik, aciklama="", parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        i = QLabel()
        i.setPixmap(ikon_pixmap(ikon_ad, R["soluk2"], 56, 1.5))
        i.setAlignment(Qt.AlignmentFlag.AlignCenter)
        b = etiket(baslik)
        b.setStyleSheet("font-size: 13pt; font-weight: 700;")
        b.setAlignment(Qt.AlignmentFlag.AlignCenter)
        a = etiket(aciklama, "Soluk", True)
        a.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (i, b, a):
            v.addWidget(w)


class AramaKutusu(QLineEdit):
    def __init__(self, yer_tutucu="Ara…", parent=None):
        super().__init__(parent)
        self.setObjectName("AramaKutusu")
        self.setPlaceholderText(yer_tutucu)
        self.setClearButtonEnabled(True)
        self._ik = QLabel(self)
        self._ik.setPixmap(ikon_pixmap("ara", R["soluk2"], 16))
        self._ik.move(12, 0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._ik.setGeometry(12, 0, 18, self.height())


# ── Bildirim (Toast) ──────────────────────────────────────────────────
class Toast(QFrame):
    def __init__(self, parent, metin, tur="basari"):
        super().__init__(parent)
        renk = {"basari": R["yesil"], "hata": R["kirmizi"], "bilgi": R["mavi"], "uyari": R["turuncu"]}[tur]
        ik = {"basari": "satildi", "hata": "uyari", "bilgi": "kaydet", "uyari": "uyari"}[tur]
        self.setStyleSheet(f"QFrame{{background:{R['yazi']}; border-radius:12px; border-left: 4px solid {renk};}}"
                           f"QLabel{{color:white; background:transparent;}}")
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 12, 18, 12)
        i = QLabel()
        i.setPixmap(ikon_pixmap(ik, renk, 18))
        h.addWidget(i)
        l = QLabel(metin)
        l.setWordWrap(True)
        l.setMaximumWidth(420)
        h.addWidget(l)
        golge(self, 30, 8, 60)
        self.adjustSize()
        pw = parent.width()
        self.move(pw - self.width() - 28, parent.height() - self.height() - 28)
        self.show()
        self.raise_()
        QTimer.singleShot(3200, self._kapan)

    def _kapan(self):
        ef = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(ef)
        an = QPropertyAnimation(ef, b"opacity", self)
        an.setDuration(350)
        an.setStartValue(1.0)
        an.setEndValue(0.0)
        an.finished.connect(self.deleteLater)
        an.start()


def bildirim(widget, metin, tur="basari"):
    Toast(widget.window(), metin, tur)


def soru(parent, baslik, metin, evet="Evet", hayir="Vazgeç", tehlikeli=False) -> bool:
    m = QMessageBox(parent)
    m.setWindowTitle(baslik)
    m.setText(f"<b style='font-size:11pt'>{baslik}</b>")
    m.setInformativeText(metin)
    m.setIcon(QMessageBox.Icon.Warning if tehlikeli else QMessageBox.Icon.Question)
    e = m.addButton(evet, QMessageBox.ButtonRole.AcceptRole)
    e.setProperty("tur", "tehlike" if tehlikeli else "birincil")
    m.addButton(hayir, QMessageBox.ButtonRole.RejectRole)
    m.setDefaultButton(e if not tehlikeli else None)
    m.exec()
    return m.clickedButton() is e


def hata(parent, baslik, metin):
    QMessageBox.critical(parent, baslik, metin)


def bilgi(parent, baslik, metin):
    QMessageBox.information(parent, baslik, metin)


# ── Görseller ─────────────────────────────────────────────────────────
@lru_cache(maxsize=600)
def _kaynak_resim(yol: str, maks: int) -> QImage:
    r = QImageReader(yol)
    r.setAutoTransform(True)
    s = r.size()
    if s.isValid() and max(s.width(), s.height()) > maks:
        r.setScaledSize(s.scaled(maks, maks, Qt.AspectRatioMode.KeepAspectRatio))
    return r.read()


def kapak_pixmap(yol, w, h, yaricap=0, sadece_ust=False, dpr=2.0) -> QPixmap:
    """Resmi w×h alana 'cover' biçiminde kırpar, köşeleri yuvarlatır."""
    pm = QPixmap(int(w * dpr), int(h * dpr))
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.scale(dpr, dpr)
    yol_ = QPainterPath()
    if sadece_ust:
        yol_.moveTo(0, h)
        yol_.lineTo(0, yaricap)
        yol_.quadTo(0, 0, yaricap, 0)
        yol_.lineTo(w - yaricap, 0)
        yol_.quadTo(w, 0, w, yaricap)
        yol_.lineTo(w, h)
        yol_.closeSubpath()
    else:
        yol_.addRoundedRect(QRectF(0, 0, w, h), yaricap, yaricap)
    p.setClipPath(yol_)
    img = _kaynak_resim(str(yol), int(max(w, h) * dpr * 1.2)) if yol and Path(yol).exists() else QImage()
    if img.isNull():
        p.fillRect(QRectF(0, 0, w, h), QColor("#e2e8f0"))
        ik = ikon_pixmap("araba", "#94a3b8", 46, 1.4)
        p.drawPixmap(int(w / 2 - 23), int(h / 2 - 23), ik)
    else:
        oran = max(w / img.width(), h / img.height())
        iw, ih = img.width() * oran, img.height() * oran
        p.drawImage(QRectF((w - iw) / 2, (h - ih) / 2, iw, ih), img)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def kapak_yolu(rel, kucuk=True):
    if not rel:
        return None
    k = kucuk_resim_yolu(rel)
    return k if (kucuk and k.exists()) else FOTO / rel


# ── Özel giriş alanları ───────────────────────────────────────────────
class ParaAlani(QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setPlaceholderText("0 ₺")
        self.editingFinished.connect(self._bicimle)

    def _bicimle(self):
        try:
            v = para_coz(self.text())
            self.setText(para_ham(v) if v is not None else "")
            self.setProperty("hata", "0")
        except ValueError:
            self.setProperty("hata", "1")
        self.style().polish(self)

    def deger(self):
        return para_coz(self.text())

    def ayarla(self, v):
        if isinstance(v, str):
            v = para_coz(v)
        self.setText(para_ham(v) if v is not None else "")


class SayiAlani(QLineEdit):
    def __init__(self, parent=None, binlik=True):
        super().__init__(parent)
        self.binlik = binlik
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.editingFinished.connect(self._bicimle)

    def _bicimle(self):
        try:
            v = sayi_coz(self.text())
            self.setText((sayi(v, "") if self.binlik else str(v)) if v is not None else "")
        except ValueError:
            pass

    def deger(self):
        return sayi_coz(self.text())

    def ayarla(self, v):
        if isinstance(v, str):
            v = sayi_coz(v)
        self.setText("" if v in (None, "") else (sayi(v, "") if self.binlik else str(v)))


class TarihAlani(QWidget):
    """Boş bırakılabilen tarih alanı + takvim düğmesi."""
    degisti = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        self.e = QLineEdit()
        self.e.setPlaceholderText("GG.AA.YYYY")
        self.e.setInputMask("")
        self.e.editingFinished.connect(self._kontrol)
        h.addWidget(self.e, 1)
        b = QToolButton()
        b.setIcon(ikon("takvim", R["soluk"], 18))
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip("Takvimden seç")
        b.clicked.connect(self._takvim)
        h.addWidget(b)

    def _kontrol(self):
        try:
            iso = tarih_coz(self.e.text())
            if iso:
                self.e.setText(QDate.fromString(iso, "yyyy-MM-dd").toString("dd.MM.yyyy"))
            self.e.setProperty("hata", "0")
        except ValueError:
            self.e.setProperty("hata", "1")
        self.e.style().polish(self.e)
        self.degisti.emit()

    def _takvim(self):
        d = QDialog(self, Qt.WindowType.Popup)
        v = QVBoxLayout(d)
        v.setContentsMargins(4, 4, 4, 4)
        c = QCalendarWidget()
        c.setGridVisible(False)
        c.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        c.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        try:
            iso = tarih_coz(self.e.text())
            if iso:
                c.setSelectedDate(QDate.fromString(iso, "yyyy-MM-dd"))
        except ValueError:
            pass
        c.clicked.connect(lambda dt: (self.e.setText(dt.toString("dd.MM.yyyy")), d.accept(), self._kontrol()))
        v.addWidget(c)
        d.move(self.mapToGlobal(QPoint(0, self.height() + 2)))
        d.exec()

    def text(self):
        return self.e.text()

    def setText(self, t):
        self.e.setText(t or "")

    def iso(self):
        return tarih_coz(self.e.text())


# ── Ekspertiz şeması ──────────────────────────────────────────────────
class EkspertizSema(QWidget):
    """Üstten görünüş araç şeması. Düzenlenebilirse parçaya tıklayınca durum döner."""
    degisti = Signal(str)

    # (x, y, w, h) 300x460 tuval üzerinde
    YERLESIM = {
        "on_tampon": (78, 10, 144, 30), "kaput": (78, 46, 144, 92), "tavan": (78, 182, 144, 128),
        "bagaj": (78, 352, 144, 62), "arka_tampon": (78, 420, 144, 30),
        "sol_on_camurluk": (14, 46, 58, 92), "sol_on_kapi": (14, 144, 58, 98),
        "sol_arka_kapi": (14, 248, 58, 98), "sol_arka_camurluk": (14, 352, 58, 62),
        "sag_on_camurluk": (228, 46, 58, 92), "sag_on_kapi": (228, 144, 58, 98),
        "sag_arka_kapi": (228, 248, 58, 98), "sag_arka_camurluk": (228, 352, 58, 62),
    }

    def __init__(self, durumlar: dict, duzenlenebilir=False, parent=None):
        super().__init__(parent)
        self.durumlar = durumlar
        self.duzenlenebilir = duzenlenebilir
        self._ustte = None
        self.setMinimumSize(300, 460)
        self.setMouseTracking(True)

    def sizeHint(self):
        return QSize(300, 460)

    def _olcek(self):
        s = min(self.width() / 300, self.height() / 460)
        return s, (self.width() - 300 * s) / 2, (self.height() - 460 * s) / 2

    def _parca(self, pos):
        s, ox, oy = self._olcek()
        x, y = (pos.x() - ox) / s, (pos.y() - oy) / s
        for k, (a, b, w, h) in self.YERLESIM.items():
            if a <= x <= a + w and b <= y <= b + h:
                return k
        return None

    def mouseMoveEvent(self, e):
        k = self._parca(e.position())
        if k != self._ustte:
            self._ustte = k
            self.setCursor(Qt.CursorShape.PointingHandCursor if (k and self.duzenlenebilir) else Qt.CursorShape.ArrowCursor)
            self.setToolTip(f"{PARCALAR[k]}: {self.durumlar.get(k, 'Bilinmiyor')}" if k else "")
            self.update()

    def leaveEvent(self, e):
        self._ustte = None
        self.update()

    def mousePressEvent(self, e):
        if not self.duzenlenebilir:
            return
        k = self._parca(e.position())
        if k:
            d = self.durumlar.get(k, "Bilinmiyor")
            self.durumlar[k] = EKS_DURUM[(EKS_DURUM.index(d) + 1) % len(EKS_DURUM)]
            self.update()
            self.degisti.emit(k)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s, ox, oy = self._olcek()
        p.translate(ox, oy)
        p.scale(s, s)
        # gövde silüeti
        p.setPen(QPen(QColor("#cbd5e1"), 2))
        p.setBrush(QColor("#f8fafc"))
        p.drawRoundedRect(QRectF(8, 4, 284, 452), 60, 60)
        # camlar
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#bfdbfe"))
        p.drawRoundedRect(QRectF(84, 144, 132, 32), 8, 8)
        p.drawRoundedRect(QRectF(84, 316, 132, 30), 8, 8)
        f = QFont(self.font())
        f.setPointSizeF(7)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#1e40af"))
        p.drawText(QRectF(84, 144, 132, 32), Qt.AlignmentFlag.AlignCenter, "ÖN CAM")
        p.drawText(QRectF(84, 316, 132, 30), Qt.AlignmentFlag.AlignCenter, "ARKA CAM")
        # tekerlekler
        p.setBrush(QColor("#334155"))
        for x, y in ((2, 70), (284, 70), (2, 360), (284, 360)):
            p.drawRoundedRect(QRectF(x, y, 14, 46), 5, 5)
        # parçalar
        f.setPointSizeF(7.5)
        p.setFont(f)
        for k, (x, y, w, h) in self.YERLESIM.items():
            d = self.durumlar.get(k, "Bilinmiyor")
            c = QColor(EKS_RENK[d])
            if k == self._ustte:
                c = c.darker(112)
            p.setPen(QPen(QColor(255, 255, 255), 2.5))
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x, y, w, h), 9, 9)
            p.setPen(QColor("#0f172a") if d != "Değişen" else QColor("white"))
            ad = PARCALAR[k].replace("Sol ", "").replace("Sağ ", "").replace("Çamurluk", "Çam.").replace(" Kapağı", "")
            if w < 70:
                p.save()
                p.translate(x + w / 2, y + h / 2)
                p.rotate(-90 if k.startswith("sol") else 90)
                p.drawText(QRectF(-h / 2, -w / 2, h, w), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, ad)
                p.restore()
            else:
                p.drawText(QRectF(x, y, w, h), Qt.AlignmentFlag.AlignCenter, ad)
        p.end()


def renk_aciklamasi():
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(12)
    for d in EKS_DURUM:
        k = QLabel()
        k.setFixedSize(12, 12)
        k.setStyleSheet(f"background:{EKS_RENK[d]}; border-radius:3px;")
        h.addWidget(k)
        h.addWidget(etiket(d, "KucukSoluk"))
        h.addSpacing(4)
    h.addStretch()
    return w


# ── Grafik ────────────────────────────────────────────────────────────
class BarGrafik(QWidget):
    """Aylık kâr sütunları + satış adedi."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.veri = []  # [(etiket, kar, adet)]
        self.setMinimumHeight(230)

    def ayarla(self, veri):
        self.veri = veri
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        sol, alt, ust = 8, 40, 26
        if not self.veri:
            return
        maks = max([abs(v) for _, v, _ in self.veri] + [1])
        n = len(self.veri)
        aralik = (W - sol * 2) / n
        bw = min(46, aralik * 0.5)
        taban = H - alt
        f = QFont(self.font())
        f.setPointSizeF(8)
        p.setFont(f)
        # yatay kılavuz
        p.setPen(QPen(QColor("#eef2f6"), 1))
        for i in range(4):
            y = ust + (taban - ust) * i / 3
            p.drawLine(int(sol), int(y), int(W - sol), int(y))
        for i, (et, v, adet) in enumerate(self.veri):
            cx = sol + aralik * i + aralik / 2
            h = (taban - ust) * abs(v) / maks
            renk = QColor(R["mavi"] if v >= 0 else R["kirmizi"])
            if i == n - 1:
                renk = QColor(R["yesil"] if v >= 0 else R["kirmizi"])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#f1f5f9"))
            p.drawRoundedRect(QRectF(cx - bw / 2, ust, bw, taban - ust), 7, 7)
            p.setBrush(renk)
            p.drawRoundedRect(QRectF(cx - bw / 2, taban - max(h, 3), bw, max(h, 3)), 7, 7)
            p.setPen(QColor(R["soluk"]))
            p.drawText(QRectF(cx - aralik / 2, taban + 6, aralik, 16), Qt.AlignmentFlag.AlignCenter, et)
            p.setPen(QColor(R["soluk2"]))
            p.drawText(QRectF(cx - aralik / 2, taban + 21, aralik, 16), Qt.AlignmentFlag.AlignCenter, f"{adet} satış")
            if v:
                p.setPen(QColor(R["yazi2"]))
                kisa = f"{v / 1_000_000:.2f}M" if abs(v) >= 1_000_000 else f"{v / 1000:.0f}B"
                p.drawText(QRectF(cx - aralik / 2, taban - max(h, 3) - 18, aralik, 16),
                           Qt.AlignmentFlag.AlignCenter, kisa)
        p.end()


# ── Fotoğraf listesi (sürükle-bırak) ──────────────────────────────────
class FotoListesi(QListWidget):
    """Dosya gezgininden sürükle-bırak ile ekleme ve sürükleyerek sıralama destekler."""
    degisti = Signal()
    UZANTILAR = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setIconSize(QSize(200, 140))
        self.setGridSize(QSize(220, 182))
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Snap)
        self.setSpacing(6)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setStyleSheet(f"QListWidget{{background:{R['gri_acik']}; border:2px dashed {R['kenar2']}; border-radius:14px; padding:8px;}}"
                           f"QListWidget::item{{border-radius:10px; padding:4px; color:{R['yazi2']};}}"
                           f"QListWidget::item:selected{{background:{R['mavi_acik']}; border:2px solid {R['mavi']};}}")
        self.model().rowsMoved.connect(lambda *a: self._etiketle())

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasUrls() and e.source() is not self:
            yollar = [u.toLocalFile() for u in e.mimeData().urls()]
            self.ekle([y for y in yollar if y.lower().endswith(self.UZANTILAR)])
            e.acceptProposedAction()
        else:
            super().dropEvent(e)
            self._etiketle()

    def ekle(self, yollar, mevcut=False):
        for y in yollar:
            it = QListWidgetItem()
            if mevcut:
                it.setData(Qt.ItemDataRole.UserRole, {"dosya": y, "kaynak": None})
                yol = kapak_yolu(y)
            else:
                it.setData(Qt.ItemDataRole.UserRole, {"dosya": None, "kaynak": y})
                yol = y
            it.setIcon(QIcon(kapak_pixmap(yol, 200, 140, 10)))
            self.addItem(it)
        self._etiketle()

    def _etiketle(self):
        for i in range(self.count()):
            self.item(i).setText("★  Kapak fotoğrafı" if i == 0 else f"{i + 1}. fotoğraf")
        self.degisti.emit()

    def ogeler(self):
        return [self.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.count())]


# ── Fotoğraf galerisi (görüntüleyici) ─────────────────────────────────
class FotoGaleri(QWidget):
    def __init__(self, dosyalar, parent=None):
        super().__init__(parent)
        self.dosyalar, self.i = dosyalar, 0
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        self.ana = QLabel()
        self.ana.setMinimumSize(420, 300)
        self.ana.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ana.setStyleSheet("background: #0f172a; border-radius: 14px;")
        self.ana.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.ana.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ana.mouseDoubleClickEvent = lambda e: self.buyut()
        v.addWidget(self.ana, 1)
        # üst üste gezinme düğmeleri
        self.b_sol = QToolButton(self.ana)
        self.b_sag = QToolButton(self.ana)
        for b, ad in ((self.b_sol, "sol"), (self.b_sag, "sag")):
            b.setIcon(ikon(ad, "#ffffff", 22, 2.4))
            b.setIconSize(QSize(22, 22))
            b.setFixedSize(40, 40)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet("QToolButton{background: rgba(15,23,42,0.55); border-radius: 20px;}"
                            "QToolButton:hover{background: rgba(15,23,42,0.85);}")
        self.b_sol.clicked.connect(lambda: self.git(-1))
        self.b_sag.clicked.connect(lambda: self.git(1))
        self.sayac = QLabel(self.ana)
        self.sayac.setStyleSheet("background: rgba(15,23,42,0.65); color: white; border-radius: 10px;"
                                 "padding: 3px 10px; font-size: 8.5pt; font-weight: 600;")
        # küçük resimler
        self.serit = QListWidget()
        self.serit.setViewMode(QListWidget.ViewMode.IconMode)
        self.serit.setFlow(QListWidget.Flow.LeftToRight)
        self.serit.setWrapping(False)
        self.serit.setIconSize(QSize(104, 72))
        self.serit.setFixedHeight(100)
        self.serit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.serit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.serit.setStyleSheet("QListWidget{background: transparent; border: none;}"
                                 "QListWidget::item{border-radius: 8px; padding: 2px; margin: 2px;}"
                                 f"QListWidget::item:selected{{background: {R['mavi']};}}")
        for d in dosyalar:
            it = QListWidgetItem(QIcon(kapak_pixmap(kapak_yolu(d), 104, 72, 7)), "")
            self.serit.addItem(it)
        self.serit.currentRowChanged.connect(self.goster)
        v.addWidget(self.serit)
        self.serit.setVisible(len(dosyalar) > 1)
        self._zamanlayici = QTimer(self, singleShot=True, interval=40)
        self._zamanlayici.timeout.connect(lambda: self.goster(self.i))
        if dosyalar:
            self.serit.setCurrentRow(0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        h = self.ana.height()
        self.b_sol.move(14, h // 2 - 20)
        self.b_sag.move(self.ana.width() - 54, h // 2 - 20)
        self._zamanlayici.start()

    def git(self, yon):
        if self.dosyalar:
            self.serit.setCurrentRow((self.i + yon) % len(self.dosyalar))

    def goster(self, i):
        if i < 0:
            return
        self.i = i
        if not self.dosyalar:
            self.ana.setPixmap(kapak_pixmap(None, max(self.ana.width(), 10), max(self.ana.height(), 10), 14))
            for w in (self.b_sol, self.b_sag, self.sayac):
                w.hide()
            return
        w, h = self.ana.width(), self.ana.height()
        img = _kaynak_resim(str(FOTO / self.dosyalar[i]), 2200)
        if img.isNull():
            self.ana.setText("Fotoğraf okunamadı")
        else:
            dpr = self.devicePixelRatioF()
            pm = QPixmap.fromImage(img).scaled(int(w * dpr), int(h * dpr), Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation)
            pm.setDevicePixelRatio(dpr)
            self.ana.setPixmap(pm)
        self.sayac.setText(f"{i + 1} / {len(self.dosyalar)}")
        self.sayac.adjustSize()
        self.sayac.move(self.ana.width() - self.sayac.width() - 14, 14)
        for b in (self.b_sol, self.b_sag):
            b.setVisible(len(self.dosyalar) > 1)

    def buyut(self):
        if not self.dosyalar:
            return
        d = QDialog(self.window())
        d.setWindowTitle("Fotoğraf")
        d.setStyleSheet("background: #0b1220;")
        v = QVBoxLayout(d)
        v.setContentsMargins(0, 0, 0, 0)
        g = FotoGaleri(self.dosyalar)
        g.ana.setStyleSheet("background: #0b1220;")
        g.serit.setCurrentRow(self.i)
        v.addWidget(g)
        d.resize(self.window().size())
        d.showMaximized()
        d.exec()


def logo_pixmap(db, gen, yuk, dpr=1.0):
    """Galeri logosunu kutuya sığacak şekilde (oran korunarak, yüksek çözünürlüklü) döndürür. Logo yoksa None."""
    from ..logo import logo_yolu
    yol = logo_yolu(db)
    if not yol:
        return None
    img = QImage(str(yol))
    if img.isNull():
        return None
    dpr = max(dpr, 1.0)
    img = img.scaled(int(gen * dpr), int(yuk * dpr), Qt.AspectRatioMode.KeepAspectRatio,
                     Qt.TransformationMode.SmoothTransformation)
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    return pm
