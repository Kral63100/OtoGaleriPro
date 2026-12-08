# -*- coding: utf-8 -*-
"""Araç ekleme / düzenleme formu."""

import json
from datetime import date, datetime

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QGridLayout, QMessageBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from ..sabitler import (ALIS, BELGE, DONANIM, EKS, EKS_DURUM, FIELDS, FMAP, GENEL, NOT, PARCALAR, R, SATIS,
                        TEKNIK, VARSAYILAN, ZORUNLU)
from ..yardimci import arac_basligi, bugun_tr, para, tarih, tarih_coz
from .bilesenler import (EkspertizSema, FotoListesi, Kart, ParaAlani, SayiAlani, TarihAlani, bildirim, buton,
                         etiket, hata, renk_aciklamasi, soru)
from .tema import ikon

BOLUMLER = [("Genel Bilgiler", "araba"), ("Teknik Özellikler", "motor"), ("Belgeler & Durum", "sozlesme"),
            ("Ekspertiz", "renk"), ("Donanım", "ayarlar"), ("Fotoğraflar", "resim"),
            ("Alış & Masraflar", "cuzdan"), ("Satış Bilgileri", "etiket"), ("Açıklama & Notlar", "duzenle")]

MASRAF_ONERI = ["Boya", "Kaporta", "Mekanik tamir", "Periyodik bakım", "Lastik", "Detaylı temizlik / pasta-cila",
                "Ekspertiz ücreti", "Muayene", "Sigorta / Kasko", "İlan ücreti", "Komisyon", "Yedek parça", "Diğer"]


def alan_olustur(kind, secenekler=None):
    if kind in ("combo", "combo_ro"):
        w = QComboBox()
        w.addItems([""] + list(secenekler or []) if kind == "combo" else list(secenekler or []))
        w.setEditable(kind == "combo")
        if kind == "combo":
            w.lineEdit().setPlaceholderText("Seçin veya yazın")
        return w
    if kind == "money":
        return ParaAlani()
    if kind == "int":
        return SayiAlani()
    if kind == "year":
        w = SayiAlani(binlik=False)
        w.setMaxLength(4)
        w.setPlaceholderText(str(date.today().year))
        return w
    if kind == "date":
        return TarihAlani()
    if kind == "multiline":
        w = QPlainTextEdit()
        w.setMinimumHeight(150)
        return w
    return QLineEdit()


def alan_oku(w, kind):
    if kind == "money":
        return w.deger()
    if kind in ("int", "year"):
        return w.deger()
    if kind == "date":
        return w.iso()
    if kind in ("combo", "combo_ro"):
        return w.currentText().strip() or None
    if kind == "multiline":
        return w.toPlainText().strip() or None
    return w.text().strip() or None


def alan_yaz(w, kind, v):
    if kind in ("money", "int", "year"):
        w.ayarla(v)
    elif kind == "date":
        w.setText(tarih(v) if v and "-" in str(v) else (v or ""))
    elif kind in ("combo", "combo_ro"):
        if v and w.findText(str(v)) < 0:
            w.addItem(str(v))
        w.setCurrentText(str(v) if v is not None else "")
    elif kind == "multiline":
        w.setPlainText(v or "")
    else:
        w.setText("" if v is None else str(v))
        w.setCursorPosition(0)


def form_izgarasi(alanlar, widgets, sutun=2):
    """[(anahtar, etiket, tür, ...)] → üstte etiket, altta alan olan ızgara."""
    w = QWidget()
    g = QGridLayout(w)
    g.setContentsMargins(0, 0, 0, 0)
    g.setHorizontalSpacing(22)
    g.setVerticalSpacing(14)
    for i, f in enumerate(alanlar):
        key, et, kind = f[0], f[1], f[2]
        kutu = QVBoxLayout()
        kutu.setSpacing(5)
        l = etiket(et + ("  *" if key in ZORUNLU else ""), "KucukSoluk")
        l.setStyleSheet(f"font-weight: 600; color: {R['yazi2']};")
        kutu.addWidget(l)
        kutu.addWidget(widgets[key])
        g.addLayout(kutu, i // sutun, i % sutun)
    for c in range(sutun):
        g.setColumnStretch(c, 1)
    return w


class AracFormu(QDialog):
    def __init__(self, ana, aid=None):
        super().__init__(ana)
        self.ana, self.db, self.aid = ana, ana.db, aid
        self.a = self.db.arac(aid) if aid else {}
        self.setWindowTitle("Araç Düzenle" if aid else "Yeni Araç Ekle")
        self.resize(1200, 820)
        self.setMinimumSize(980, 640)
        self.w = {}
        self.eks = json.loads(self.a.get("ekspertiz") or "{}") or {k: "Bilinmiyor" for k in PARCALAR}
        secili_don = set(json.loads(self.a.get("donanim") or "[]"))

        ana_lay = QVBoxLayout(self)
        ana_lay.setContentsMargins(0, 0, 0, 0)
        ana_lay.setSpacing(0)

        # başlık
        ust = QWidget()
        ust.setObjectName("FormUst")
        ust.setStyleSheet(f"#FormUst{{background: white; border-bottom: 1px solid {R['kenar']};}}")
        uh = QHBoxLayout(ust)
        uh.setContentsMargins(28, 18, 28, 18)
        uv = QVBoxLayout()
        uv.setSpacing(2)
        t = QLabel(("Aracı Düzenle" if aid else "Yeni Araç Ekle"))
        t.setStyleSheet("font-size: 16pt; font-weight: 800; border: none;")
        uv.addWidget(t)
        alt = etiket(f"{self.a.get('plaka')} — {arac_basligi(self.a)}" if aid else
                     "Zorunlu alanlar: Plaka, Marka, Model. Diğer bilgileri istediğiniz zaman tamamlayabilirsiniz.", "Soluk")
        alt.setStyleSheet("border: none;")
        uv.addWidget(alt)
        uh.addLayout(uv, 1)
        ana_lay.addWidget(ust)

        govde = QHBoxLayout()
        govde.setContentsMargins(20, 20, 24, 12)
        govde.setSpacing(20)
        self.liste = QListWidget()
        self.liste.setObjectName("BolumListesi")
        self.liste.setFixedWidth(230)
        self.liste.setIconSize(QSize(18, 18))
        for ad, ik in BOLUMLER:
            self.liste.addItem(QListWidgetItem(ikon(ik, R["soluk"], 18), ad))
        govde.addWidget(self.liste)
        self.yigin = QStackedWidget()
        govde.addWidget(self.yigin, 1)
        ana_lay.addLayout(govde, 1)
        self.liste.currentRowChanged.connect(self.yigin.setCurrentIndex)

        # alan widget'larını oluştur
        for key, et, kind, grup, sec in FIELDS:
            self.w[key] = alan_olustur(kind, sec)
            if not aid:
                if key == "alis_tarihi":
                    self.w[key].setText(bugun_tr())
                elif key in VARSAYILAN:
                    alan_yaz(self.w[key], kind, VARSAYILAN[key])
            else:
                alan_yaz(self.w[key], kind, self.a.get(key))

        self._sayfa_alanlar(GENEL, "Genel Bilgiler", "Aracın temel bilgileri ve satış fiyatı")
        self._sayfa_alanlar(TEKNIK, "Teknik Özellikler", "Motor, şanzıman ve kimlik bilgileri")
        self._sayfa_alanlar(BELGE, "Belgeler & Durum", "Hasar kaydı, garanti, muayene ve sigorta bilgileri")
        self._sayfa_ekspertiz()
        self._sayfa_donanim(secili_don)
        self._sayfa_foto()
        self._sayfa_alis()
        self._sayfa_alanlar(SATIS, "Satış Bilgileri",
                            "Satış yaparken ana ekrandaki “Satış Yap” penceresini kullanmanız önerilir.")
        self._sayfa_notlar()
        self.liste.setCurrentRow(0)

        # alt çubuk
        alt_bar = QWidget()
        alt_bar.setObjectName("FormAlt")
        alt_bar.setStyleSheet(f"#FormAlt{{background: white; border-top: 1px solid {R['kenar']};}}")
        ah = QHBoxLayout(alt_bar)
        ah.setContentsMargins(28, 14, 28, 14)
        self.l_ozet = QLabel()
        ah.addWidget(self.l_ozet, 1)
        iptal = buton("Vazgeç")
        iptal.clicked.connect(self.reject)
        kaydet = buton("Kaydet", "kaydet", "birincil", kisayol="Ctrl+S")
        kaydet.setMinimumWidth(140)
        kaydet.clicked.connect(self.kaydet)
        ah.addWidget(iptal)
        ah.addWidget(kaydet)
        ana_lay.addWidget(alt_bar)
        for k in ("alis_fiyati", "noter_masrafi", "istenen_fiyat", "satis_fiyati"):
            self.w[k].textChanged.connect(self._ozet)
        self._ozet()
        self.w["plaka"].setFocus()
        self._ilk_durum = self._durum()

    # ── sayfa yardımcıları ──
    def _sayfa(self, baslik, aciklama):
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        ic = QWidget()
        v = QVBoxLayout(ic)
        v.setContentsMargins(4, 4, 12, 12)
        v.setSpacing(16)
        b = etiket(baslik)
        b.setStyleSheet("font-size: 14pt; font-weight: 800;")
        v.addWidget(b)
        v.addWidget(etiket(aciklama, "Soluk", True))
        sc.setWidget(ic)
        self.yigin.addWidget(sc)
        return v

    def _sayfa_alanlar(self, grup, baslik, aciklama):
        v = self._sayfa(baslik, aciklama)
        k = Kart(bosluk=22)
        k.lay.addWidget(form_izgarasi([f for f in FIELDS if f[3] == grup], self.w))
        v.addWidget(k)
        v.addStretch()
        return v

    def _sayfa_ekspertiz(self):
        v = self._sayfa("Ekspertiz", "Şemada parçaya tıklayarak durumunu değiştirebilir ya da listeden seçebilirsiniz.")
        h = QHBoxLayout()
        h.setSpacing(16)
        sk = Kart(bosluk=18)
        self.sema = EkspertizSema(self.eks, True)
        self.sema.setFixedSize(300, 460)
        self.sema.degisti.connect(lambda k: self.eks_combo[k].setCurrentText(self.eks[k]))
        sk.lay.addWidget(self.sema, 0, Qt.AlignmentFlag.AlignHCenter)
        sk.lay.addWidget(renk_aciklamasi())
        h.addWidget(sk)
        lk = Kart(bosluk=20)
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(8)
        self.eks_combo = {}
        for i, (k, et) in enumerate(PARCALAR.items()):
            g.addWidget(etiket(et), i, 0)
            c = QComboBox()
            c.addItems(EKS_DURUM)
            c.setCurrentText(self.eks.get(k, "Bilinmiyor"))
            c.currentTextChanged.connect(lambda t, kk=k: (self.eks.__setitem__(kk, t), self.sema.update()))
            g.addWidget(c, i, 1)
            self.eks_combo[k] = c
        lk.lay.addLayout(g)
        bh = QHBoxLayout()
        b1 = buton("Tümü Orijinal", "satildi")
        b1.clicked.connect(lambda: self._eks_hepsi("Orijinal"))
        b2 = buton("Sıfırla", "geri_yukle")
        b2.clicked.connect(lambda: self._eks_hepsi("Bilinmiyor"))
        bh.addWidget(b1)
        bh.addWidget(b2)
        bh.addStretch()
        lk.lay.addLayout(bh)
        lk.lay.addSpacing(6)
        lk.lay.addWidget(form_izgarasi([f for f in FIELDS if f[3] == EKS], self.w, 1))
        lk.lay.addStretch()
        h.addWidget(lk, 1)
        v.addLayout(h)
        v.addStretch()

    def _eks_hepsi(self, d):
        for c in self.eks_combo.values():
            c.setCurrentText(d)

    def _sayfa_donanim(self, secili):
        v = self._sayfa("Donanım", "Araçta bulunan donanımları işaretleyin.")
        self.don = {}
        for grup, liste in DONANIM.items():
            k = Kart(bosluk=18)
            hh = QHBoxLayout()
            hh.addWidget(etiket(grup, "KartBaslik"))
            hh.addStretch()
            say = etiket("", "KucukSoluk")
            hh.addWidget(say)
            tum = buton("Tümü", tur="hayalet")
            hh.addWidget(tum)
            k.lay.addLayout(hh)
            g = QGridLayout()
            g.setVerticalSpacing(8)
            kutular = []
            for i, d in enumerate(liste):
                cb = QCheckBox(d.replace("&", "&&"))
                cb.setChecked(d in secili)
                g.addWidget(cb, i // 3, i % 3)
                self.don[d] = cb
                kutular.append(cb)

            def guncelle(_=None, kk=kutular, ss=say):
                ss.setText(f"{sum(c.isChecked() for c in kk)} / {len(kk)} seçili")

            for cb in kutular:
                cb.toggled.connect(guncelle)
            tum.clicked.connect(lambda _=None, kk=kutular: [c.setChecked(not all(x.isChecked() for x in kk)) for c in kk])
            guncelle()
            k.lay.addLayout(g)
            v.addWidget(k)
        v.addStretch()

    def _sayfa_foto(self):
        v = self._sayfa("Fotoğraflar", "Fotoğrafları bu alana sürükleyip bırakabilir, sürükleyerek sıralayabilirsiniz. "
                                       "İlk fotoğraf kapak olarak kullanılır.")
        k = Kart(bosluk=18)
        h = QHBoxLayout()
        ekle = buton("Fotoğraf Ekle", "arti", "birincil")
        ekle.clicked.connect(self._foto_ekle)
        kapak = buton("Kapak Yap", "yildiz")
        kapak.clicked.connect(self._kapak)
        kaldir = buton("Seçilenleri Kaldır", "sil", "tehlike")
        kaldir.clicked.connect(self._foto_kaldir)
        h.addWidget(ekle)
        h.addWidget(kapak)
        h.addWidget(kaldir)
        h.addStretch()
        self.l_foto = etiket("", "Soluk")
        h.addWidget(self.l_foto)
        k.lay.addLayout(h)
        self.fotolar = FotoListesi()
        self.fotolar.setMinimumHeight(460)
        self.fotolar.degisti.connect(lambda: self.l_foto.setText(f"{self.fotolar.count()} fotoğraf"))
        self.fotolar.ekle(self.db.fotolar(self.aid) if self.aid else [], mevcut=True)
        k.lay.addWidget(self.fotolar)
        v.addWidget(k, 1)

    def _foto_ekle(self):
        dosyalar, _ = QFileDialog.getOpenFileNames(self, "Fotoğraf seçin", "",
                                                   "Resimler (*.jpg *.jpeg *.png *.webp *.bmp)")
        self.fotolar.ekle(dosyalar)

    def _kapak(self):
        it = self.fotolar.currentItem()
        if it:
            self.fotolar.insertItem(0, self.fotolar.takeItem(self.fotolar.row(it)))
            self.fotolar.setCurrentRow(0)
            self.fotolar._etiketle()

    def _foto_kaldir(self):
        for it in self.fotolar.selectedItems():
            self.fotolar.takeItem(self.fotolar.row(it))
        self.fotolar._etiketle()

    def _sayfa_alis(self):
        v = self._sayfa("Alış & Masraflar", "Alış fiyatı ve araca yapılan tüm masraflar toplam maliyete eklenir.")
        k = Kart(bosluk=22)
        k.lay.addWidget(form_izgarasi([f for f in FIELDS if f[3] == ALIS], self.w))
        v.addWidget(k)
        mk = Kart(bosluk=20)
        hh = QHBoxLayout()
        hh.addWidget(etiket("Araç Masrafları", "KartBaslik"))
        hh.addStretch()
        self.l_masraf = etiket("", "Deger")
        hh.addWidget(self.l_masraf)
        mk.lay.addLayout(hh)
        gr = QHBoxLayout()
        self.m_tarih = TarihAlani()
        self.m_tarih.setText(bugun_tr())
        self.m_tarih.setFixedWidth(160)
        self.m_acik = QComboBox()
        self.m_acik.setEditable(True)
        self.m_acik.addItems([""] + MASRAF_ONERI)
        self.m_acik.lineEdit().setPlaceholderText("Açıklama (örn. boya, bakım…)")
        self.m_tutar = ParaAlani()
        self.m_tutar.setFixedWidth(150)
        ekle = buton("Ekle", "arti")
        ekle.clicked.connect(self._masraf_ekle)
        self.m_tutar.returnPressed.connect(self._masraf_ekle)
        gr.addWidget(self.m_tarih)
        gr.addWidget(self.m_acik, 1)
        gr.addWidget(self.m_tutar)
        gr.addWidget(ekle)
        mk.lay.addLayout(gr)
        self.m_tablo = QTableWidget(0, 4)
        self.m_tablo.setHorizontalHeaderLabels(["Tarih", "Açıklama", "Tutar", ""])
        self.m_tablo.verticalHeader().hide()
        self.m_tablo.setShowGrid(False)
        self.m_tablo.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.m_tablo.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.m_tablo.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.m_tablo.setColumnWidth(0, 120)
        self.m_tablo.setColumnWidth(2, 140)
        self.m_tablo.setColumnWidth(3, 50)
        self.m_tablo.setMinimumHeight(220)
        self.m_tablo.verticalHeader().setDefaultSectionSize(40)
        mk.lay.addWidget(self.m_tablo)
        v.addWidget(mk)
        v.addStretch()
        self.masraflar = self.db.masraflar(self.aid) if self.aid else []
        self._masraf_ciz()

    def _masraf_ciz(self):
        t = self.m_tablo
        t.setRowCount(len(self.masraflar))
        for i, m in enumerate(self.masraflar):
            t.setItem(i, 0, QTableWidgetItem(tarih(m["tarih"])))
            t.setItem(i, 1, QTableWidgetItem(m["aciklama"]))
            it = QTableWidgetItem(para(m["tutar"]))
            it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            t.setItem(i, 2, it)
            b = buton("", "sil", "hayalet", ikon_renk=R["kirmizi"], ipucu="Sil")
            b.clicked.connect(lambda _=None, ii=i: (self.masraflar.pop(ii), self._masraf_ciz()))
            t.setCellWidget(i, 3, b)
        self.l_masraf.setText(f"Toplam: {para(sum(m['tutar'] or 0 for m in self.masraflar), '0 ₺')}")
        self._ozet()

    def _masraf_ekle(self):
        try:
            t = self.m_tarih.iso() or date.today().isoformat()
            u = self.m_tutar.deger()
        except ValueError:
            return hata(self, "Hatalı değer", "Tarih (GG.AA.YYYY) veya tutar hatalı.")
        if not u or not self.m_acik.currentText().strip():
            return hata(self, "Eksik bilgi", "Masraf açıklaması ve tutarı girin.")
        self.masraflar.append({"tarih": t, "aciklama": self.m_acik.currentText().strip(), "tutar": u})
        self.m_acik.setCurrentText("")
        self.m_tutar.clear()
        self._masraf_ciz()
        self.m_acik.setFocus()

    def _sayfa_notlar(self):
        v = self._sayfa("Açıklama & Notlar", "İlan açıklaması müşteri bilgi kartında görünür; iç notlar yalnızca sizde kalır.")
        for key in ("aciklama", "ic_not"):
            k = Kart(bosluk=20)
            k.lay.addWidget(etiket(FMAP[key][1], "KartBaslik"))
            k.lay.addWidget(self.w[key])
            v.addWidget(k)
        v.addStretch()

    def _ozet(self):
        if not hasattr(self, "masraflar") or not hasattr(self, "l_ozet"):
            return

        def g(k):
            try:
                return self.w[k].deger() or 0
            except ValueError:
                return 0

        mal = g("alis_fiyati") + g("noter_masrafi") + sum(m["tutar"] or 0 for m in self.masraflar)
        fiyat = g("satis_fiyati") or g("istenen_fiyat")
        parcalar = [f"<span style='color:{R['soluk']}'>Toplam maliyet</span> <b>{para(mal, '0 ₺')}</b>"]
        if fiyat:
            k = fiyat - mal
            oran = f" (%{k / mal * 100:.1f})" if mal else ""
            renk = R["yesil"] if k >= 0 else R["kirmizi"]
            ad = "Kâr" if g("satis_fiyati") else "Beklenen kâr"
            parcalar.append(f"<span style='color:{R['soluk']}'>{ad}</span> <b style='color:{renk}'>{para(k)}{oran}</b>")
        self.l_ozet.setText("&nbsp;&nbsp;&nbsp;•&nbsp;&nbsp;&nbsp;".join(parcalar))

    # ── kaydedilmemiş değişiklik kontrolü ──
    def _durum(self):
        d = []
        for key, _, kind, _, _ in FIELDS:
            try:
                d.append(alan_oku(self.w[key], kind))
            except ValueError:
                d.append(("hatali", self.w[key].property("text")))
        d.append(json.dumps(self.eks, sort_keys=True))
        d.append(sorted(k for k, c in self.don.items() if c.isChecked()))
        d.append([str(x) for x in self.fotolar.ogeler()])
        d.append(json.dumps(self.masraflar, sort_keys=True, default=str))
        return repr(d)

    def reject(self):
        """Vazgeç, Esc veya sağ üstteki çarpı: kaydedilmemiş bilgi varsa sor."""
        if getattr(self, "_ilk_durum", None) is not None and self._durum() != self._ilk_durum:
            kutu = QMessageBox(self)
            kutu.setIcon(QMessageBox.Icon.Warning)
            kutu.setWindowTitle("Kaydedilmemiş bilgiler")
            kutu.setText("<b>Girdiğiniz bilgiler henüz kaydedilmedi.</b>")
            kutu.setInformativeText("Çıkmadan önce kaydetmek ister misiniz?")
            b_kaydet = kutu.addButton("Kaydet", QMessageBox.ButtonRole.AcceptRole)
            b_cik = kutu.addButton("Kaydetmeden Çık", QMessageBox.ButtonRole.DestructiveRole)
            kutu.addButton("Forma Dön", QMessageBox.ButtonRole.RejectRole)
            kutu.setDefaultButton(b_kaydet)
            kutu.exec()
            if kutu.clickedButton() is b_kaydet:
                return self.kaydet()
            if kutu.clickedButton() is not b_cik:
                return
        super().reject()

    # ── kaydet ──
    def kaydet(self):
        veri, hatalar = {}, []
        for key, et, kind, grup, _ in FIELDS:
            try:
                veri[key] = alan_oku(self.w[key], kind)
            except ValueError:
                hatalar.append((et, grup))
        if hatalar:
            self._bolume_git(hatalar[0][1])
            return hata(self, "Hatalı değer", "Şu alanları kontrol edin:\n• " + "\n• ".join(h[0] for h in hatalar))
        eksik = [FMAP[k][1] for k in ZORUNLU if not veri[k]]
        if eksik:
            self.liste.setCurrentRow(0)
            for k in ZORUNLU:
                if not veri[k]:
                    w = self.w[k]
                    (w.lineEdit() if isinstance(w, QComboBox) else w).setProperty("hata", "1")
                    w.style().polish(w)
            return hata(self, "Eksik bilgi", "Zorunlu alanlar: " + ", ".join(eksik))
        veri["plaka"] = " ".join(veri["plaka"].upper().split())
        yil = veri.get("model_yili")
        if yil and not (1950 <= yil <= date.today().year + 1):
            self.liste.setCurrentRow(0)
            return hata(self, "Hatalı değer", "Model yılı geçersiz.")
        if self.db.plaka_stokta_mi(veri["plaka"], self.aid):
            if not soru(self, "Aynı plaka", f"{veri['plaka']} plakalı bir araç zaten stokta. Yine de kaydedilsin mi?", "Kaydet"):
                return
        if veri.get("satis_fiyati") and veri.get("durum") != "Satıldı":
            if soru(self, "Durum", "Satış fiyatı girilmiş. Aracın durumu “Satıldı” yapılsın mı?", "Satıldı yap", "Hayır"):
                veri["durum"] = "Satıldı"
                veri["satis_tarihi"] = veri.get("satis_tarihi") or date.today().isoformat()
        veri["ekspertiz"] = json.dumps(self.eks, ensure_ascii=False)
        veri["donanim"] = json.dumps(sorted(k for k, c in self.don.items() if c.isChecked()), ensure_ascii=False)
        veri["guncelleme"] = datetime.now().isoformat(timespec="seconds")
        self.setCursor(Qt.CursorShape.WaitCursor)
        try:
            if self.aid:
                self.db.guncelle(self.aid, veri)
            else:
                veri["olusturma"] = veri["guncelleme"]
                self.aid = self.db.ekle(veri)
            foto_hata = self.db.fotolari_kaydet(self.aid, self.fotolar.ogeler())
            self.db.masraflari_kaydet(self.aid, self.masraflar)
        finally:
            self.unsetCursor()
        if foto_hata:
            hata(self, "Fotoğraf", "Bazı fotoğraflar eklenemedi:\n" + "\n".join(foto_hata))
        self.accept()

    def _bolume_git(self, grup):
        sira = {GENEL: 0, TEKNIK: 1, BELGE: 2, EKS: 3, ALIS: 6, SATIS: 7, NOT: 8}
        self.liste.setCurrentRow(sira.get(grup, 0))
