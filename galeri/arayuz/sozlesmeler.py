# -*- coding: utf-8 -*-
"""Sözleşme arşivi sayfası."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..sabitler import R
from ..yardimci import dosya_ac, para, tr_lower
from .araclar import sayfa_basligi
from .bilesenler import AramaKutusu, BosDurum, buton, golge, soru, bildirim


class SozlesmelerSayfasi(QWidget):
    def __init__(self, ana):
        super().__init__()
        self.ana = ana
        self.setObjectName("Sayfa")
        self.liste = []
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 28, 32, 20)
        v.setSpacing(18)
        self.baslik = sayfa_basligi("Sözleşmeler", "")
        v.addWidget(self.baslik)

        k = QFrame()
        k.setObjectName("Kart")
        golge(k, 20, 3, 10)
        kv = QVBoxLayout(k)
        kv.setContentsMargins(16, 14, 16, 10)
        ust = QHBoxLayout()
        self.ara = AramaKutusu("Sözleşme no, plaka, araç veya alıcı ara…")
        self.ara.textChanged.connect(self.listele)
        ust.addWidget(self.ara, 1)
        self.b_ac = buton("Aç / Yazdır", "yazdir")
        self.b_ac.clicked.connect(self.ac)
        self.b_pdf = buton("PDF'i Aç", "pdf")
        self.b_pdf.clicked.connect(self.pdf)
        self.b_sil = buton("Arşivden Sil", "sil", "tehlike")
        self.b_sil.clicked.connect(self.sil)
        for b in (self.b_ac, self.b_pdf, self.b_sil):
            ust.addWidget(b)
        kv.addLayout(ust)
        self.yigin = QStackedWidget()
        self.t = QTableWidget(0, 7)
        self.t.setHorizontalHeaderLabels(["Sözleşme No", "Tarih", "Plaka", "Araç", "Alıcı", "Bedel", "PDF"])
        self.t.verticalHeader().hide()
        self.t.verticalHeader().setDefaultSectionSize(46)
        self.t.setShowGrid(False)
        self.t.setAlternatingRowColors(True)
        self.t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        hh = self.t.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.t.cellDoubleClicked.connect(lambda *_: self.ac())
        self.yigin.addWidget(self.t)
        self.yigin.addWidget(BosDurum("sozlesme", "Henüz sözleşme yok",
                                      "Bir aracın detayında veya sağ tık menüsünde “Satış Sözleşmesi” ile oluşturabilirsiniz."))
        kv.addWidget(self.yigin)
        v.addWidget(k, 1)

    def yenile(self, _araclar=None):
        self.liste = self.ana.db.sozlesmeler()
        self.listele()

    def listele(self):
        q = tr_lower(self.ara.text()).split()
        rows = [s for s in self.liste if all(p in tr_lower(" ".join(str(s.get(k) or "") for k in
                                                                    ("no", "plaka", "arac", "alici"))) for p in q)]
        self.goster = rows
        self.baslik.alt.setText(f"{len(rows)} sözleşme  •  Toplam bedel: {para(sum(s.get('bedel') or 0 for s in rows), '0 ₺')}")
        self.yigin.setCurrentIndex(0 if rows else 1)
        self.t.setRowCount(len(rows))
        for r, s in enumerate(rows):
            pdf_var = bool(s.get("pdf") and Path(s["pdf"]).exists())
            for c, val in enumerate([s["no"], s["tarih"], s["plaka"], s["arac"], s["alici"], para(s.get("bedel")),
                                     "✓ Var" if pdf_var else "—"]):
                it = QTableWidgetItem(val or "")
                if c == 0:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                    it.setForeground(Qt.GlobalColor.darkBlue)
                if c == 5:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.t.setItem(r, c, it)

    def _secili(self):
        r = self.t.currentRow()
        return self.goster[r] if 0 <= r < len(self.goster) else None

    def ac(self):
        s = self._secili()
        if not s:
            return
        if not s.get("arac_id") or not self.ana.db.arac(s["arac_id"]):
            return bildirim(self, "Bu sözleşmenin aracı silinmiş; yalnızca PDF açılabilir.", "uyari")
        self.ana.sozlesme(s["arac_id"], kayit=s)

    def pdf(self):
        s = self._secili()
        if s and s.get("pdf") and Path(s["pdf"]).exists():
            dosya_ac(s["pdf"])
        elif s:
            bildirim(self, "Bu sözleşme için PDF kaydedilmemiş. “Aç / Yazdır” ile oluşturabilirsiniz.", "uyari")

    def sil(self):
        s = self._secili()
        if s and soru(self, "Sözleşmeyi sil", f"{s['no']} numaralı sözleşme kaydı arşivden silinecek. "
                                              "(Kaydedilmiş PDF dosyası silinmez.)", "Sil", tehlikeli=True):
            self.ana.db.sozlesme_sil(s["id"])
            self.yenile()
