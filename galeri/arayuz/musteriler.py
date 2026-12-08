# -*- coding: utf-8 -*-
"""Müşteri rehberi: alıcılar ve galeriye araç satanlar.

Satış, kapora, alış ve araç kayıtlarındaki kişiler rehbere otomatik eklenir;
elle de kişi eklenip düzenlenebilir. Belgelerde "Rehberden Seç" ile bilgiler tek tıkla dolar.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLineEdit, QPlainTextEdit, QSplitter, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..sabitler import R
from ..yardimci import arac_basligi, para, tarih, tr_lower
from .araclar import sayfa_basligi
from .bilesenler import AramaKutusu, BosDurum, Kart, Rozet, bildirim, buton, etiket, golge, hata, soru


def _ara_metni(m):
    return tr_lower(" ".join(str(m.get(k) or "") for k in ("ad", "tc", "tel", "eposta", "adres", "notlar")))


def _tablo(basliklar, esnek=0):
    t = QTableWidget(0, len(basliklar))
    t.setHorizontalHeaderLabels(basliklar)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(44)
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    hh = t.horizontalHeader()
    hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    hh.setSectionResizeMode(esnek, QHeaderView.ResizeMode.Stretch)
    hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    return t


def _rol(m):
    r = []
    if m.get("alici"):
        r.append("Alıcı")
    if m.get("satici"):
        r.append("Satıcı")
    return " / ".join(r) or "—"


# ════════════════════════════════════════════════════════════════════
class MusteriFormu(QDialog):
    def __init__(self, parent, db, mid=None):
        super().__init__(parent)
        self.db, self.mid = db, mid
        m = db.musteri(mid) if mid else {}
        self.setWindowTitle("Müşteriyi Düzenle" if mid else "Yeni Müşteri")
        self.setMinimumWidth(620)
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 22, 26, 20)
        v.setSpacing(14)
        t = etiket(self.windowTitle())
        t.setStyleSheet("font-size: 16pt; font-weight: 800;")
        v.addWidget(t)
        g = QGridLayout()
        g.setHorizontalSpacing(18)
        g.setVerticalSpacing(10)
        self.w = {}
        for i, (k, et) in enumerate((("ad", "Ad Soyad / Unvan  *"), ("tc", "TC Kimlik / Vergi No"), ("tel", "Telefon"),
                                     ("eposta", "E-posta"))):
            e = QLineEdit(m.get(k) or "")
            self.w[k] = e
            kutu = QVBoxLayout()
            kutu.setSpacing(5)
            l = etiket(et, "KucukSoluk")
            l.setStyleSheet(f"font-weight:600; color:{R['yazi2']};")
            kutu.addWidget(l)
            kutu.addWidget(e)
            g.addLayout(kutu, i // 2, i % 2)
        v.addLayout(g)
        for k, et, yuk in (("adres", "Adres", 64), ("notlar", "Notlar (aradığı araç, bütçe, hatırlatma…)", 90)):
            e = QPlainTextEdit(m.get(k) or "")
            e.setFixedHeight(yuk)
            self.w[k] = e
            l = etiket(et, "KucukSoluk")
            l.setStyleSheet(f"font-weight:600; color:{R['yazi2']};")
            v.addWidget(l)
            v.addWidget(e)
        h = QHBoxLayout()
        self.c_alici = QCheckBox("Alıcı (galeriden araç aldı / almak istiyor)")
        self.c_alici.setChecked(bool(m.get("alici")))
        self.c_satici = QCheckBox("Satıcı (galeriye araç sattı)")
        self.c_satici.setChecked(bool(m.get("satici")))
        h.addWidget(self.c_alici)
        h.addWidget(self.c_satici)
        h.addStretch()
        v.addLayout(h)
        bar = QHBoxLayout()
        bar.addStretch()
        iptal = buton("Vazgeç")
        iptal.clicked.connect(self.reject)
        kaydet = buton("Kaydet", "kaydet", "birincil")
        kaydet.setMinimumWidth(130)
        kaydet.clicked.connect(self.kaydet)
        bar.addWidget(iptal)
        bar.addWidget(kaydet)
        v.addLayout(bar)

    def kaydet(self):
        veri = {k: (w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text()).strip() or None
                for k, w in self.w.items()}
        if not veri["ad"]:
            return hata(self, "Eksik bilgi", "Müşterinin adını girin.")
        veri["alici"] = int(self.c_alici.isChecked())
        veri["satici"] = int(self.c_satici.isChecked())
        self.mid = self.db.musteri_kaydet(veri, self.mid)
        self.accept()


# ════════════════════════════════════════════════════════════════════
class MusteriSecici(QDialog):
    """Belgelerdeki "Rehberden Seç" penceresi."""

    def __init__(self, parent, db):
        super().__init__(parent)
        self.db = db
        self.secilen = None
        self.setWindowTitle("Rehberden Müşteri Seç")
        self.resize(820, 560)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(12)
        h = QHBoxLayout()
        self.ara = AramaKutusu("Ad, telefon veya TC ile ara…")
        self.ara.textChanged.connect(self.listele)
        h.addWidget(self.ara, 1)
        yeni = buton("Yeni Müşteri", "arti")
        yeni.clicked.connect(self._yeni)
        h.addWidget(yeni)
        v.addLayout(h)
        self.t = _tablo(["Ad Soyad / Unvan", "Telefon", "TC / Vergi No", "Tür"])
        self.t.cellDoubleClicked.connect(lambda *_: self._sec())
        v.addWidget(self.t, 1)
        bar = QHBoxLayout()
        bar.addWidget(etiket("Çift tıklayarak da seçebilirsiniz.", "KucukSoluk"))
        bar.addStretch()
        iptal = buton("Vazgeç")
        iptal.clicked.connect(self.reject)
        sec = buton("Seç", "satildi", "birincil")
        sec.setMinimumWidth(120)
        sec.clicked.connect(self._sec)
        bar.addWidget(iptal)
        bar.addWidget(sec)
        v.addLayout(bar)
        self.tum = self.db.musteriler()
        self.listele()
        self.ara.setFocus()

    def listele(self):
        q = tr_lower(self.ara.text()).split()
        self.goster = sorted([m for m in self.tum if all(p in _ara_metni(m) for p in q)], key=lambda m: tr_lower(m["ad"]))
        self.t.setRowCount(len(self.goster))
        for r, m in enumerate(self.goster):
            for c, val in enumerate((m["ad"], m.get("tel"), m.get("tc"), _rol(m))):
                self.t.setItem(r, c, QTableWidgetItem(val or ""))
        if self.goster:
            self.t.selectRow(0)

    def _yeni(self):
        f = MusteriFormu(self, self.db)
        if f.exec() == QDialog.DialogCode.Accepted:
            self.secilen = self.db.musteri(f.mid)
            self.accept()

    def _sec(self):
        r = self.t.currentRow()
        if 0 <= r < len(self.goster):
            self.secilen = self.goster[r]
            self.accept()

    @classmethod
    def sec(cls, parent, db):
        d = cls(parent, db)
        return d.secilen if d.exec() == QDialog.DialogCode.Accepted else None


# ════════════════════════════════════════════════════════════════════
class MusterilerSayfasi(QWidget):
    def __init__(self, ana):
        super().__init__()
        self.ana = ana
        self.setObjectName("Sayfa")
        self.tum, self.goster = [], []
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 28, 32, 20)
        v.setSpacing(18)
        yeni = buton("Yeni Müşteri", "arti", "birincil")
        yeni.setMinimumHeight(40)
        yeni.clicked.connect(self.yeni)
        self.baslik = sayfa_basligi("Müşteri Rehberi", "", yeni)
        v.addWidget(self.baslik)

        bol = QSplitter(Qt.Orientation.Horizontal)
        bol.setChildrenCollapsible(False)
        bol.setHandleWidth(18)
        # sol: liste
        k = QFrame()
        k.setObjectName("Kart")
        golge(k, 20, 3, 10)
        kv = QVBoxLayout(k)
        kv.setContentsMargins(16, 14, 16, 10)
        ust = QHBoxLayout()
        self.ara = AramaKutusu("Ad, telefon, TC, adres veya not ara…  (Ctrl+F)")
        self.ara.textChanged.connect(self.listele)
        ust.addWidget(self.ara, 1)
        self.filtre = QComboBox()
        self.filtre.addItems(["Tümü", "Alıcılar", "Satıcılar"])
        self.filtre.setMinimumWidth(130)
        self.filtre.currentIndexChanged.connect(self.listele)
        ust.addWidget(self.filtre)
        kv.addLayout(ust)
        self.yigin = QStackedWidget()
        self.t = _tablo(["Ad Soyad / Unvan", "Telefon", "TC / Vergi No", "Tür"])
        self.t.itemSelectionChanged.connect(self._detay)
        self.t.cellDoubleClicked.connect(lambda *_: self.duzenle())
        self.yigin.addWidget(self.t)
        self.yigin.addWidget(BosDurum("kullanici", "Rehber boş",
                                      "Satış, kapora veya alış yaptığınızda kişiler buraya otomatik eklenir. "
                                      "“Yeni Müşteri” ile elle de ekleyebilirsiniz."))
        kv.addWidget(self.yigin)
        bol.addWidget(k)
        # sağ: detay
        self.detay = Kart(bosluk=20)
        self.detay.setMinimumWidth(420)
        bol.addWidget(self.detay)
        bol.setSizes([700, 460])
        v.addWidget(bol, 1)

    def yenile(self, _araclar=None):
        self.tum = self.ana.db.musteriler()
        self.listele()

    def listele(self):
        q = tr_lower(self.ara.text()).split()
        f = self.filtre.currentIndex()
        secili = self._secili()
        rows = [m for m in self.tum if all(p in _ara_metni(m) for p in q)
                and (f == 0 or (f == 1 and m.get("alici")) or (f == 2 and m.get("satici")))]
        self.goster = sorted(rows, key=lambda m: tr_lower(m["ad"]))
        alici = sum(1 for m in self.tum if m.get("alici"))
        satici = sum(1 for m in self.tum if m.get("satici"))
        self.baslik.alt.setText(f"{len(self.tum)} kişi  •  {alici} alıcı  •  {satici} satıcı")
        self.yigin.setCurrentIndex(0 if self.goster else 1)
        self.t.blockSignals(True)
        self.t.setRowCount(len(self.goster))
        hedef = 0
        for r, m in enumerate(self.goster):
            for c, val in enumerate((m["ad"], m.get("tel"), m.get("tc"), _rol(m))):
                it = QTableWidgetItem(val or "")
                if c == 0:
                    fn = it.font()
                    fn.setBold(True)
                    it.setFont(fn)
                self.t.setItem(r, c, it)
            if secili and m["id"] == secili["id"]:
                hedef = r
        self.t.blockSignals(False)
        if self.goster:
            self.t.selectRow(hedef)
        self._detay()

    def _secili(self):
        r = self.t.currentRow()
        return self.goster[r] if 0 <= r < len(self.goster) else None

    def _temizle(self):
        lay = self.detay.lay
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif it.layout():
                self._katman_sil(it.layout())

    def _katman_sil(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().setParent(None)
                it.widget().deleteLater()
            elif it.layout():
                self._katman_sil(it.layout())

    def _detay(self):
        self._temizle()
        m = self._secili()
        lay = self.detay.lay
        if not m:
            lay.addWidget(etiket("Soldan bir müşteri seçin.", "Soluk"))
            lay.addStretch()
            return
        ust = QHBoxLayout()
        ad = etiket(m["ad"], kelime_kaydir=True)
        ad.setStyleSheet("font-size: 16pt; font-weight: 800;")
        ust.addWidget(ad, 1)
        if m.get("alici"):
            ust.addWidget(Rozet("Alıcı", R["mavi"], R["mavi_acik"]))
        if m.get("satici"):
            ust.addWidget(Rozet("Satıcı", R["mor"], R["mor_acik"]))
        lay.addLayout(ust)
        for et, deg in (("Telefon", m.get("tel")), ("TC / Vergi No", m.get("tc")), ("E-posta", m.get("eposta")),
                        ("Adres", m.get("adres"))):
            h = QHBoxLayout()
            l = etiket(et, "KucukSoluk")
            l.setFixedWidth(110)
            h.addWidget(l)
            d = etiket(deg or "—", "Deger", True)
            d.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            h.addWidget(d, 1)
            lay.addLayout(h)
        if m.get("notlar"):
            n = etiket(m["notlar"], kelime_kaydir=True)
            n.setStyleSheet(f"background:{R['turuncu_acik']}; border-radius:10px; padding:10px; color:#7c2d12;")
            lay.addWidget(n)

        aldigi, sattigi = self.ana.db.musteri_araclari(m)
        for baslik, liste, alan in (("Galeriden aldığı araçlar", aldigi, "satis"), ("Galeriye sattığı araçlar", sattigi, "alis")):
            lay.addSpacing(6)
            lay.addWidget(etiket(f"{baslik}  ({len(liste)})", "KartBaslik"))
            if not liste:
                lay.addWidget(etiket("—", "KucukSoluk"))
            for a in liste:
                b = buton(f"  {a['plaka']}  •  {arac_basligi(a)}")
                b.setStyleSheet("text-align:left; padding:8px 12px;")
                tutar = a.get("satis_fiyati") if alan == "satis" else a.get("alis_fiyati")
                gun = a.get("satis_tarihi") if alan == "satis" else a.get("alis_tarihi")
                b.setToolTip(f"{tarih(gun, '—')}  •  {para(tutar)}  •  Durum: {a['durum']}\nDetayı açmak için tıklayın")
                b.clicked.connect(lambda _=None, aid=a["id"]: self.ana.detay(aid))
                lay.addWidget(b)
        lay.addStretch()
        bar = QHBoxLayout()
        d = buton("Düzenle", "duzenle", "birincil")
        d.clicked.connect(self.duzenle)
        s = buton("Sil", "sil", "tehlike")
        s.clicked.connect(self.sil)
        bar.addWidget(d)
        bar.addStretch()
        bar.addWidget(s)
        lay.addLayout(bar)

    def yeni(self):
        f = MusteriFormu(self, self.ana.db)
        if f.exec() == QDialog.DialogCode.Accepted:
            self.yenile()
            for r, m in enumerate(self.goster):
                if m["id"] == f.mid:
                    self.t.selectRow(r)
            bildirim(self, "Müşteri eklendi.")

    def duzenle(self):
        m = self._secili()
        if m and MusteriFormu(self, self.ana.db, m["id"]).exec() == QDialog.DialogCode.Accepted:
            self.yenile()
            bildirim(self, "Müşteri bilgileri kaydedildi.")

    def sil(self):
        m = self._secili()
        if m and soru(self, "Müşteriyi sil", f"<b>{m['ad']}</b> rehberden silinecek.<br><br>"
                                            "Araç kayıtları ve sözleşmeler etkilenmez.", "Sil", tehlikeli=True):
            self.ana.db.musteri_sil(m["id"])
            self.yenile()
