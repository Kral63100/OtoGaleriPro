# -*- coding: utf-8 -*-
"""Raporlar sayfası: dönem seçimi, özet kartlar, satış dökümü ve Excel raporu."""

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QHeaderView, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from ..rapor import DONEMLER, donem_araligi, excel_raporu, hesapla
from ..sabitler import CIKTI, R
from ..yardimci import arac_basligi, dosya_ac, gun_sayisi, maliyet, para, tarih
from .araclar import sayfa_basligi
from .bilesenler import BosDurum, StatKart, TarihAlani, bildirim, buton, etiket, golge, hata


class RaporlarSayfasi(QWidget):
    def __init__(self, ana):
        super().__init__()
        self.ana = ana
        self.setObjectName("Sayfa")
        self.sonuc = None
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 28, 32, 20)
        v.setSpacing(18)
        self.b_excel = buton("Excel Raporu Oluştur", "disa_aktar", "birincil")
        self.b_excel.setMinimumHeight(40)
        self.b_excel.setToolTip("Özet, satışlar, alışlar, masraflar ve güncel stok sayfalarından oluşan .xlsx dosyası")
        self.b_excel.clicked.connect(self.excel)
        self.baslik = sayfa_basligi("Raporlar", "Muhasebeciniz için dönemsel satış, kâr ve masraf raporu", self.b_excel)
        v.addWidget(self.baslik)

        fc = QFrame()
        fc.setObjectName("Kart")
        golge(fc, 20, 3, 10)
        fh = QHBoxLayout(fc)
        fh.setContentsMargins(16, 12, 16, 12)
        fh.setSpacing(12)
        fh.addWidget(etiket("Dönem", "Deger"))
        self.donem = QComboBox()
        self.donem.addItems(DONEMLER)
        self.donem.setMinimumWidth(170)
        self.donem.currentIndexChanged.connect(self._donem)
        fh.addWidget(self.donem)
        self.t_bas, self.t_bit = TarihAlani(), TarihAlani()
        for w in (self.t_bas, self.t_bit):
            w.setFixedWidth(150)
            w.degisti.connect(self.hesapla)
        self.l_ara = etiket("–", "Soluk")
        fh.addWidget(self.t_bas)
        fh.addWidget(self.l_ara)
        fh.addWidget(self.t_bit)
        fh.addStretch()
        self.l_donem = etiket("", "Soluk")
        fh.addWidget(self.l_donem)
        v.addWidget(fc)

        g = QGridLayout()
        g.setSpacing(18)
        self.k_adet = StatKart("satildi", "Satılan Araç", R["yesil"])
        self.k_ciro = StatKart("cuzdan", "Ciro", R["mavi"])
        self.k_kar = StatKart("yukari", "Brüt Kâr", R["mor"])
        self.k_alis = StatKart("araba", "Alınan Araç", R["camgobegi"])
        self.k_masraf = StatKart("etiket", "Dönem Masrafları", R["turuncu"])
        for i, k in enumerate((self.k_adet, self.k_ciro, self.k_kar, self.k_alis, self.k_masraf)):
            g.addWidget(k, 0, i)
            g.setColumnStretch(i, 1)
        v.addLayout(g)

        k = QFrame()
        k.setObjectName("Kart")
        golge(k, 20, 3, 10)
        kv = QVBoxLayout(k)
        kv.setContentsMargins(16, 14, 16, 10)
        kv.addWidget(etiket("Dönemde Satılan Araçlar", "KartBaslik"))
        self.yigin = QStackedWidget()
        self.t = QTableWidget(0, 8)
        self.t.setHorizontalHeaderLabels(["Satış Tarihi", "Plaka", "Araç", "Alıcı", "Maliyet", "Satış", "Kâr", "Gün"])
        self.t.verticalHeader().hide()
        self.t.verticalHeader().setDefaultSectionSize(42)
        self.t.setShowGrid(False)
        self.t.setAlternatingRowColors(True)
        self.t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        hh = self.t.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.t.cellDoubleClicked.connect(self._ac)
        self.yigin.addWidget(self.t)
        self.yigin.addWidget(BosDurum("satildi", "Bu dönemde satış yok", "Farklı bir dönem seçebilirsiniz."))
        kv.addWidget(self.yigin)
        v.addWidget(k, 1)
        self._donem()

    def _donem(self):
        i = self.donem.currentIndex()
        ozel = DONEMLER[i] == "Özel Aralık"
        for w in (self.t_bas, self.l_ara, self.t_bit):
            w.setVisible(ozel)
        if ozel and not self.t_bas.text():
            b = date.today()
            self.t_bas.setText(b.replace(day=1).strftime("%d.%m.%Y"))
            self.t_bit.setText(b.strftime("%d.%m.%Y"))
        self.hesapla()

    def aralik(self):
        if DONEMLER[self.donem.currentIndex()] == "Özel Aralık":
            try:
                b, s = self.t_bas.iso(), self.t_bit.iso()
            except ValueError:
                return None
            return (date.fromisoformat(b) if b else None, date.fromisoformat(s) if s else None)
        return donem_araligi(self.donem.currentIndex())

    def yenile(self, _araclar=None):
        self.hesapla()

    def hesapla(self):
        ar = self.aralik()
        if ar is None:
            return
        bas, bit = ar
        r = self.sonuc = hesapla(self.ana.db.araclar(), self.ana.db.tum_masraflar(), bas, bit)
        self.l_donem.setText(f"{bas:%d.%m.%Y} – {bit:%d.%m.%Y}" if bas and bit else "Tüm kayıtlar")
        self.k_adet.ayarla(r["adet"], f"Ort. {round(r['ort_gun'])} gün stokta kaldı" if r["ort_gun"] is not None else "")
        self.k_ciro.ayarla(para(r["ciro"], "0 ₺"), f"Maliyet: {para(r['maliyet'], '0 ₺')}")
        self.k_kar.ayarla(para(r["kar"], "0 ₺"), f"Araç başı ort.: {para(r['ort_kar'], '0 ₺')}",
                          R["yesil"] if r["kar"] > 0 else R["kirmizi"] if r["kar"] < 0 else None)
        self.k_alis.ayarla(r["alis_adet"], f"Toplam: {para(r['alis_toplam'], '0 ₺')}")
        self.k_masraf.ayarla(para(r["masraf_toplam"], "0 ₺"), f"{len(r['masraflar'])} kalem")
        rows = list(reversed(r["satilan"]))
        self._satirlar = rows
        self.yigin.setCurrentIndex(0 if rows else 1)
        self.t.setRowCount(len(rows))
        for i, a in enumerate(rows):
            kr = (a.get("satis_fiyati") or 0) - maliyet(a)
            for c, val in enumerate((tarih(a.get("satis_tarihi")), a["plaka"], arac_basligi(a), a.get("alici_ad") or "—",
                                     para(maliyet(a)), para(a.get("satis_fiyati")), para(kr), str(gun_sayisi(a) or "—"))):
                it = QTableWidgetItem(val)
                if c >= 4:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if c == 6:
                    it.setForeground(Qt.GlobalColor.darkGreen if kr >= 0 else Qt.GlobalColor.red)
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                self.t.setItem(i, c, it)

    def _ac(self, r, _c):
        if 0 <= r < len(self._satirlar):
            self.ana.detay(self._satirlar[r]["id"])

    def excel(self):
        ar = self.aralik()
        if ar is None:
            return hata(self, "Hatalı tarih", "Tarihleri GG.AA.YYYY biçiminde girin.")
        bas, bit = ar
        ek = f"{bas:%Y%m%d}-{bit:%Y%m%d}" if bas and bit else "TumZamanlar"
        yol, _ = QFileDialog.getSaveFileName(self, "Excel raporunu kaydet", str(CIKTI / f"Galeri_Rapor_{ek}.xlsx"),
                                             "Excel Dosyası (*.xlsx)")
        if not yol:
            return
        if not yol.lower().endswith(".xlsx"):
            yol += ".xlsx"
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            r = hesapla(self.ana.db.araclar(), self.ana.db.tum_masraflar(), bas, bit)
            excel_raporu(yol, r, bas, bit, self.ana.db.ayar("galeri_adi", ""))
        except PermissionError:
            QApplication.restoreOverrideCursor()
            return hata(self, "Kaydedilemedi", "Dosya başka bir programda (Excel) açık olabilir. Kapatıp tekrar deneyin.")
        except Exception as ex:
            QApplication.restoreOverrideCursor()
            return hata(self, "Rapor oluşturulamadı", str(ex))
        QApplication.restoreOverrideCursor()
        bildirim(self, "Excel raporu oluşturuldu ve açılıyor…")
        dosya_ac(yol)
