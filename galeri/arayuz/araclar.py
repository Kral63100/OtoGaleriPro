# -*- coding: utf-8 -*-
"""Araç listesi sayfası: kart (galeri) ve tablo görünümü, arama, filtreler, sıralama."""

from PySide6.QtCore import QSize, Qt, Signal, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QIcon
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QMenu, QScrollArea, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..sabitler import DURUM_RENK, DURUMLAR, R, VITES, YAKIT
from ..yardimci import arac_basligi, gun_sayisi, kar, maliyet, para, sayi, tarih, tr_lower
from .bilesenler import (AramaKutusu, BosDurum, buton, durum_rozeti, etiket, golge, kapak_pixmap, kapak_yolu,
                         plaka_rozeti, Rozet)
from .tema import ikon, ikon_pixmap


def sayfa_basligi(baslik, alt, *sag):
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    v = QVBoxLayout()
    v.setSpacing(2)
    t = etiket(baslik, "SayfaBaslik")
    a = etiket(alt, "SayfaAlt")
    v.addWidget(t)
    v.addWidget(a)
    h.addLayout(v, 1)
    for x in sag:
        h.addWidget(x)
    w.alt = a
    return w


def arac_menusu(ana, a, parent):
    m = QMenu(parent)
    aid = a["id"]
    m.addAction(ikon("goz"), "Detayları Göster", lambda: ana.detay(aid))
    m.addAction(ikon("duzenle"), "Düzenle", lambda: ana.duzenle(aid))
    if a["durum"] != "Satıldı":
        m.addAction(ikon("etiket"), "Satış Yap", lambda: ana.satis(aid))
    m.addSeparator()
    m.addAction(ikon("sozlesme"), "Satış Sözleşmesi", lambda: ana.sozlesme(aid))
    if a["durum"] != "Satıldı":
        m.addAction(ikon("cuzdan"), "Kapora Belgesi", lambda: ana.kapora(aid))
    m.addAction(ikon("takas"), "Alış Sözleşmesi", lambda: ana.alis_sozlesmesi(aid))
    m.addAction(ikon("yazdir"), "Müşteri Bilgi Kartı", lambda: ana.bilgi_karti(aid))
    m.addAction(ikon("etiket"), "İlan Metni", lambda: ana.ilan(aid))
    m.addSeparator()
    m.addAction(ikon("sil", R["kirmizi"]), "Sil", lambda: ana.sil(aid))
    return m


class AracKarti(QFrame):
    tiklandi = Signal(int)
    W, FH = 292, 186

    def __init__(self, a, ana):
        super().__init__()
        self.a, self.ana = a, ana
        self.setObjectName("AracKarti")
        self.setFixedWidth(self.W)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        golge(self, 22, 4, 16)
        v = QVBoxLayout(self)
        v.setContentsMargins(1, 1, 1, 1)
        v.setSpacing(0)
        foto = QLabel()
        foto.setFixedSize(self.W - 2, self.FH)
        foto.setPixmap(kapak_pixmap(kapak_yolu(a.get("kapak")), self.W - 2, self.FH, 13, sadece_ust=True))
        v.addWidget(foto)
        r = durum_rozeti(a["durum"])
        r.setParent(foto)
        r.move(12, 12)
        if a.get("foto_sayisi"):
            fs = QLabel(f"  {a['foto_sayisi']}", foto)
            fs.setStyleSheet("background: rgba(15,23,42,0.7); color: white; border-radius: 9px; padding: 2px 8px;"
                             "font-size: 8pt; font-weight: 600;")
            fs.adjustSize()
            fs.move(self.W - fs.width() - 14, self.FH - fs.height() - 10)
        if a.get("sozlesme_sayisi"):
            sz = QLabel(foto)
            sz.setPixmap(ikon_pixmap("sozlesme", "#ffffff", 14))
            sz.setStyleSheet("background: rgba(37,99,235,0.9); border-radius: 9px; padding: 3px;")
            sz.setToolTip("Sözleşmesi düzenlendi")
            sz.adjustSize()
            sz.move(self.W - sz.width() - 14, 12)

        govde = QVBoxLayout()
        govde.setContentsMargins(16, 12, 16, 14)
        govde.setSpacing(3)
        fm = QFontMetrics(self.font())
        t = QLabel()
        t.setStyleSheet("font-size: 11.5pt; font-weight: 700;")
        t.setText(QFontMetrics(t.font()).elidedText(f"{a.get('marka') or ''} {a.get('model') or ''}",
                                                     Qt.TextElideMode.ElideRight, self.W - 40))
        govde.addWidget(t)
        p = etiket("", "Soluk")
        p.setText(fm.elidedText(a.get("paket") or " ", Qt.TextElideMode.ElideRight, self.W - 34))
        govde.addWidget(p)
        govde.addSpacing(6)
        oz = QHBoxLayout()
        oz.setSpacing(9)
        kisa = {"LPG & Benzin": "LPG", "Plug-in Hibrit": "PHEV", "Yarı Otomatik": "Yarı Oto."}
        for ik, deg in (("takvim", a.get("model_yili")), ("hiz", f"{sayi(a.get('km'))} km" if a.get("km") is not None else None),
                        ("yakit", kisa.get(a.get("yakit"), a.get("yakit"))), ("vites", kisa.get(a.get("vites"), a.get("vites")))):
            if deg:
                k = QHBoxLayout()
                k.setSpacing(3)
                i = QLabel()
                i.setPixmap(ikon_pixmap(ik, R["soluk2"], 13))
                k.addWidget(i)
                k.addWidget(etiket(str(deg), "KucukSoluk"))
                oz.addLayout(k)
        oz.addStretch()
        govde.addLayout(oz)
        cizgi = QFrame()
        cizgi.setFixedHeight(1)
        cizgi.setStyleSheet(f"background: {R['kenar']};")
        govde.addSpacing(8)
        govde.addWidget(cizgi)
        govde.addSpacing(8)
        alt = QHBoxLayout()
        satildi = a["durum"] == "Satıldı"
        fiyat = a.get("satis_fiyati") if satildi else a.get("istenen_fiyat")
        f = QLabel(para(fiyat, "Fiyat yok"))
        f.setStyleSheet(f"font-size: 14pt; font-weight: 800; color: {R['soluk'] if satildi else R['mavi']};")
        alt.addWidget(f)
        alt.addStretch()
        alt.addWidget(plaka_rozeti(a.get("plaka")))
        govde.addLayout(alt)
        g = gun_sayisi(a)
        k = kar(a)
        bilgi = []
        if satildi:
            bilgi.append(f"Satış: {tarih(a.get('satis_tarihi'), '—')}")
        elif g is not None:
            bilgi.append(f"{g} gündür stokta")
        if k is not None:
            bilgi.append(("Kâr " if satildi else "Beklenen kâr ") + para(k))
        b = etiket("  •  ".join(bilgi), "KucukSoluk")
        if k is not None and k < 0:
            b.setStyleSheet(f"color: {R['kirmizi']};")
        govde.addWidget(b)
        v.addLayout(govde)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.tiklandi.emit(self.a["id"])

    def contextMenuEvent(self, e):
        arac_menusu(self.ana, self.a, self).exec(e.globalPos())


class _SiraliOge(QTableWidgetItem):
    def __lt__(self, o):
        a, b = self.data(Qt.ItemDataRole.UserRole), o.data(Qt.ItemDataRole.UserRole)
        try:
            return a < b
        except TypeError:
            return str(a) < str(b)


SIRALAMA = [("Son eklenen", lambda a: a["id"], True), ("Fiyat (düşükten yükseğe)", lambda a: _fiyat(a) or 0, False),
            ("Fiyat (yüksekten düşüğe)", lambda a: _fiyat(a) or 0, True), ("Kilometre (az)", lambda a: a.get("km") or 0, False),
            ("Model yılı (yeni)", lambda a: a.get("model_yili") or 0, True),
            ("Stokta bekleme (uzun)", lambda a: gun_sayisi(a) or 0, True), ("Kâr (yüksek)", lambda a: kar(a) or 0, True),
            ("Marka (A-Z)", lambda a: tr_lower(arac_basligi(a, False)), False)]


def _fiyat(a):
    return a.get("satis_fiyati") if a["durum"] == "Satıldı" else a.get("istenen_fiyat")


class AraclarSayfasi(QWidget):
    def __init__(self, ana, mod="stok"):
        super().__init__()
        self.ana, self.mod = ana, mod
        self.tum, self.gosterilen, self.kartlar = [], [], []
        self._sutun = 0
        self.setObjectName("Sayfa")
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 28, 32, 20)
        v.setSpacing(18)

        yeni = buton("Yeni Araç", "arti", "birincil", kisayol="Ctrl+N")
        yeni.setMinimumHeight(40)
        yeni.clicked.connect(ana.yeni_arac)
        aktar = buton("Excel'e Aktar", "disa_aktar")
        aktar.clicked.connect(ana.disa_aktar)
        if mod == "stok":
            self.baslik = sayfa_basligi("Stoktaki Araçlar", "", aktar, yeni)
        else:
            self.baslik = sayfa_basligi("Satılan Araçlar", "", aktar)
        v.addWidget(self.baslik)

        # filtre çubuğu
        fc = QFrame()
        fc.setObjectName("Kart")
        golge(fc, 20, 3, 10)
        fh = QHBoxLayout(fc)
        fh.setContentsMargins(14, 12, 14, 12)
        fh.setSpacing(10)
        self.ara = AramaKutusu("Plaka, marka, model, şasi no, müşteri ara…  (Ctrl+F)")
        self.ara.setMinimumWidth(320)
        self.ara.textChanged.connect(lambda: self._zaman.start())
        fh.addWidget(self.ara, 2)
        self.c_marka = self._combo(fh, ["Tüm markalar"])
        self.c_yakit = self._combo(fh, ["Tüm yakıtlar"] + YAKIT)
        self.c_vites = self._combo(fh, ["Tüm vitesler"] + VITES)
        if mod == "stok":
            self.c_durum = self._combo(fh, ["Tüm durumlar"] + DURUMLAR[:-1])
        self.c_sirala = self._combo(fh, [s[0] for s in SIRALAMA])
        fh.addStretch()
        self.grp = QButtonGroup(self)
        seg = QHBoxLayout()
        seg.setSpacing(0)
        for i, (ik, ip) in enumerate((("izgara", "Kart görünümü"), ("liste", "Tablo görünümü"))):
            b = buton("", ik, "segment", ipucu=ip)
            b.setCheckable(True)
            b.setFixedSize(40, 36)
            b.setStyleSheet("border-top-left-radius:9px; border-bottom-left-radius:9px;" if i == 0 else
                            "border-top-right-radius:9px; border-bottom-right-radius:9px; margin-left:-1px;")
            self.grp.addButton(b, i)
            seg.addWidget(b)
        self.grp.button(0 if ana.db.ayar("gorunum", "kart") == "kart" else 1).setChecked(True)
        self.grp.idClicked.connect(self._gorunum)
        fh.addLayout(seg)
        v.addWidget(fc)

        self.yigin = QStackedWidget()
        # kart görünümü
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.kap = QWidget()
        self.izgara = QGridLayout(self.kap)
        self.izgara.setContentsMargins(4, 4, 4, 20)
        self.izgara.setSpacing(22)
        self.izgara.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        self.scroll.setWidget(self.kap)
        self.yigin.addWidget(self.scroll)
        # tablo görünümü
        tk = QFrame()
        tk.setObjectName("Kart")
        golge(tk, 20, 3, 10)
        tl = QVBoxLayout(tk)
        tl.setContentsMargins(0, 6, 0, 6)
        self.tablo = QTableWidget()
        basliklar = ["", "Plaka", "Araç", "Yıl", "KM", "Yakıt", "Vites", "Renk", "Durum", "Maliyet", "Fiyat", "Kâr", "Gün"]
        self.tablo.setColumnCount(len(basliklar))
        self.tablo.setHorizontalHeaderLabels(basliklar)
        self.tablo.verticalHeader().hide()
        self.tablo.verticalHeader().setDefaultSectionSize(58)
        self.tablo.setIconSize(QSize(72, 48))
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tablo.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tablo.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tablo.setShowGrid(False)
        self.tablo.setAlternatingRowColors(True)
        hh = self.tablo.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tablo.setColumnWidth(0, 86)
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tablo.cellDoubleClicked.connect(lambda r, c: ana.detay(self._satir_id(r)))
        self.tablo.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tablo.customContextMenuRequested.connect(self._tablo_menu)
        tl.addWidget(self.tablo)
        self.yigin.addWidget(tk)
        self.bos = BosDurum("araba", "Araç bulunamadı",
                            "Yeni araç eklemek için sağ üstteki “Yeni Araç” butonunu kullanın."
                            if mod == "stok" else "Henüz satılmış araç yok.")
        self.yigin.addWidget(self.bos)
        v.addWidget(self.yigin, 1)
        self._zaman = QTimer(self, singleShot=True, interval=180)
        self._zaman.timeout.connect(self.listele)

    def _combo(self, lay, liste):
        c = QComboBox()
        c.addItems(liste)
        c.setMinimumWidth(150)
        c.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        c.currentIndexChanged.connect(self.listele)
        lay.addWidget(c)
        return c

    def _gorunum(self, i):
        self.ana.db.ayar_yaz("gorunum", "kart" if i == 0 else "tablo")
        self.listele()

    def yenile(self, araclar):
        self.tum = [a for a in araclar if (a["durum"] == "Satıldı") == (self.mod == "satilan")]
        secili = self.c_marka.currentText()
        markalar = sorted({a["marka"] for a in self.tum if a.get("marka")}, key=tr_lower)
        self.c_marka.blockSignals(True)
        self.c_marka.clear()
        self.c_marka.addItems(["Tüm markalar"] + markalar)
        self.c_marka.setCurrentText(secili if secili in markalar else "Tüm markalar")
        self.c_marka.blockSignals(False)
        self.listele()

    def _filtrele(self):
        q = tr_lower(self.ara.text()).split()
        m, y, vt = self.c_marka.currentIndex(), self.c_yakit.currentText(), self.c_vites.currentText()
        d = self.c_durum.currentText() if self.mod == "stok" else None
        out = []
        for a in self.tum:
            if m > 0 and a.get("marka") != self.c_marka.currentText():
                continue
            if self.c_yakit.currentIndex() > 0 and a.get("yakit") != y:
                continue
            if self.c_vites.currentIndex() > 0 and a.get("vites") != vt:
                continue
            if d and self.c_durum.currentIndex() > 0 and a["durum"] != d:
                continue
            if q:
                metin = tr_lower(" ".join(str(a.get(k) or "") for k in (
                    "plaka", "marka", "model", "paket", "renk", "model_yili", "sasi_no", "satici_ad", "alici_ad",
                    "konum", "kasa_tipi", "alici_tel", "satici_tel")))
                metin += " " + metin.replace(" ", "")
                if not all(p in metin for p in q):
                    continue
            out.append(a)
        _, anahtar, ters = SIRALAMA[self.c_sirala.currentIndex()]
        out.sort(key=anahtar, reverse=ters)
        return out

    def listele(self):
        self.gosterilen = self._filtrele()
        toplam = sum((_fiyat(a) or 0) for a in self.gosterilen)
        self.baslik.alt.setText(f"{len(self.gosterilen)} araç listeleniyor" +
                                (f"  •  Toplam {'satış' if self.mod == 'satilan' else 'değer'}: {para(toplam)}" if toplam else ""))
        if not self.gosterilen:
            self.yigin.setCurrentWidget(self.bos)
            return
        if self.grp.checkedId() == 0:
            self._kartlari_kur()
            self.yigin.setCurrentWidget(self.scroll)
        else:
            self._tabloyu_kur()
            self.yigin.setCurrentIndex(1)

    # ── kart görünümü ──
    def _kartlari_kur(self):
        for k in self.kartlar:
            self.izgara.removeWidget(k)
            k.hide()
            k.setParent(None)
            k.deleteLater()
        self.kartlar = []
        for a in self.gosterilen:
            k = AracKarti(a, self.ana)
            k.tiklandi.connect(self.ana.detay)
            self.kartlar.append(k)
        self._sutun = 0
        self._yerlestir()

    def _yerlestir(self):
        gen = self.scroll.viewport().width() - 8
        sutun = max(1, (gen + 22) // (AracKarti.W + 22))
        if sutun == self._sutun:
            return
        self._sutun = sutun
        for k in self.kartlar:
            self.izgara.removeWidget(k)
        for i, k in enumerate(self.kartlar):
            self.izgara.addWidget(k, i // sutun, i % sutun)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.kartlar:
            QTimer.singleShot(0, self._yerlestir)

    # ── tablo görünümü ──
    def _tabloyu_kur(self):
        t = self.tablo
        t.setSortingEnabled(False)
        t.setRowCount(len(self.gosterilen))
        for r, a in enumerate(self.gosterilen):
            mal, k, g = maliyet(a), kar(a), gun_sayisi(a)
            foto = _SiraliOge()
            foto.setIcon(QIcon(kapak_pixmap(kapak_yolu(a.get("kapak")), 72, 48, 6)))
            foto.setData(Qt.ItemDataRole.UserRole, a["id"])
            hucreler = [
                (foto, a["id"]),
                (a.get("plaka") or "", a.get("plaka") or ""),
                (arac_basligi(a, False), tr_lower(arac_basligi(a, False))),
                (str(a.get("model_yili") or ""), a.get("model_yili") or 0),
                (sayi(a.get("km"), ""), a.get("km") or 0),
                (a.get("yakit") or "", a.get("yakit") or ""), (a.get("vites") or "", a.get("vites") or ""),
                (a.get("renk") or "", a.get("renk") or ""), ("● " + a["durum"], a["durum"]),
                (para(mal) if mal else "—", mal), (para(_fiyat(a)), _fiyat(a) or 0),
                (para(k), k if k is not None else -1e18), (str(g) if g is not None else "", g or 0),
            ]
            for c, (deger, sira) in enumerate(hucreler):
                it = deger if isinstance(deger, QTableWidgetItem) else _SiraliOge(deger)
                it.setData(Qt.ItemDataRole.UserRole, sira)
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole + 1, a["id"])
                if c in (9, 10, 11):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if c == 8:
                    it.setForeground(QColor(DURUM_RENK.get(a["durum"], ("#333",))[0]))
                if c == 11 and k is not None:
                    it.setForeground(QColor(R["yesil"] if k >= 0 else R["kirmizi"]))
                if c in (1, 10):
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                t.setItem(r, c, it)
            t.item(r, 0).setData(Qt.ItemDataRole.UserRole + 1, a["id"])
        t.setSortingEnabled(True)

    def _satir_id(self, r):
        return self.tablo.item(r, 0).data(Qt.ItemDataRole.UserRole + 1)

    def _tablo_menu(self, pos):
        r = self.tablo.rowAt(pos.y())
        if r < 0:
            return
        aid = self._satir_id(r)
        a = next((x for x in self.tum if x["id"] == aid), None)
        if a:
            arac_menusu(self.ana, a, self).exec(self.tablo.viewport().mapToGlobal(pos))
