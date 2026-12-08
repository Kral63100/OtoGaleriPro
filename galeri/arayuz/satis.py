# -*- coding: utf-8 -*-
"""Satış yap penceresi ve belge önizleme. (Sözleşme düzenleyicileri: belge_editoru.py)"""

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QScrollArea,
                               QTextBrowser, QVBoxLayout, QWidget)

from .. import belgeler
from ..sabitler import FMAP, R
from ..yardimci import arac_basligi, bugun_tr, dosya_ac, maliyet, para, sayi
from .arac_formu import alan_olustur, alan_oku, alan_yaz, form_izgarasi
from .bilesenler import (Kart, buton, durum_rozeti, etiket, golge, hata, kapak_pixmap, kapak_yolu,
                         plaka_rozeti)
from .belge_editoru import SozlesmePenceresi, yazdir_onizle  # noqa: F401 (dışa aktarım)
from .tema import ikon_pixmap

ALICI = ["alici_ad", "alici_tc", "alici_tel", "alici_adres"]
ODEME_ALANLARI = ["satis_fiyati", "satis_tarihi", "odeme_sekli", "kapora", "takas_arac", "takas_bedeli",
                  "kalan_odeme", "vade_tarihi", "teslim_tarihi"]


def _arac_ozet_karti(a, genislik=330):
    k = Kart(bosluk=0)
    k.setFixedWidth(genislik)
    f = QLabel()
    f.setPixmap(kapak_pixmap(kapak_yolu(a.get("kapak")), genislik - 2, 210, 13, sadece_ust=True))
    k.lay.addWidget(f)
    ic = QVBoxLayout()
    ic.setContentsMargins(20, 14, 20, 20)
    ic.setSpacing(6)
    r = QHBoxLayout()
    r.addWidget(durum_rozeti(a["durum"]))
    r.addStretch()
    r.addWidget(plaka_rozeti(a["plaka"]))
    ic.addLayout(r)
    t = etiket(arac_basligi(a), kelime_kaydir=True)
    t.setStyleSheet("font-size: 13pt; font-weight: 800;")
    ic.addWidget(t)
    ic.addWidget(etiket(" • ".join(x for x in [f"{sayi(a.get('km'))} km" if a.get("km") is not None else "",
                                               a.get("yakit"), a.get("vites"), a.get("renk")] if x), "Soluk"))
    ic.addSpacing(8)
    for et, deg in (("İstenen fiyat", para(a.get("istenen_fiyat"))), ("Toplam maliyet", para(maliyet(a) or None)),
                    ("Şasi No", a.get("sasi_no") or "—")):
        h = QHBoxLayout()
        h.addWidget(etiket(et, "Soluk"))
        h.addStretch()
        h.addWidget(etiket(deg, "Deger"))
        ic.addLayout(h)
    ic.addStretch()
    k.lay.addLayout(ic)
    return k


# ════════════════════════════════════════════════════════════════════
class SatisPenceresi(QDialog):
    def __init__(self, ana, aid, parent=None):
        super().__init__(parent or ana)
        self.ana, self.db, self.aid = ana, ana.db, aid
        a = self.a = self.db.arac(aid)
        self.setWindowTitle(f"Satış Yap — {a['plaka']}")
        self.resize(1080, 760)
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 22, 26, 20)
        v.setSpacing(16)
        t = etiket("Satış Yap")
        t.setStyleSheet("font-size: 17pt; font-weight: 800;")
        v.addWidget(t)
        v.addWidget(etiket("Alıcı ve ödeme bilgilerini girin. Kaydettiğinizde araç “Satıldı” olarak işaretlenir.", "Soluk"))
        g = QHBoxLayout()
        g.setSpacing(18)
        g.addWidget(_arac_ozet_karti(a), 0, Qt.AlignmentFlag.AlignTop)

        sc = QScrollArea()
        sc.setWidgetResizable(True)
        ic = QWidget()
        sv = QVBoxLayout(ic)
        sv.setContentsMargins(4, 4, 10, 4)
        sv.setSpacing(16)
        self.w = {k: alan_olustur(FMAP[k][2], FMAP[k][4]) for k in ALICI + ODEME_ALANLARI}
        for k in ALICI + ODEME_ALANLARI:
            alan_yaz(self.w[k], FMAP[k][2], a.get(k))
        if not a.get("satis_fiyati"):
            self.w["satis_fiyati"].ayarla(a.get("istenen_fiyat"))
        if not a.get("satis_tarihi"):
            self.w["satis_tarihi"].setText(bugun_tr())
        if not a.get("teslim_tarihi"):
            self.w["teslim_tarihi"].setText(bugun_tr())
        if not a.get("odeme_sekli"):
            self.w["odeme_sekli"].setCurrentText("Nakit")
        k1 = Kart(bosluk=20)
        bas = self._kart_baslik("kullanici", "Alıcı Bilgileri")
        rb = buton("Rehberden Seç", "kullanici")
        rb.setToolTip("Müşteri rehberinden kişi seçip bilgilerini doldur")
        rb.clicked.connect(self._rehberden_sec)
        bas.layout().addWidget(rb)
        k1.lay.addWidget(bas)
        k1.lay.addWidget(form_izgarasi([FMAP[k] for k in ALICI], self.w))
        sv.addWidget(k1)
        k2 = Kart(bosluk=20)
        k2.lay.addWidget(self._kart_baslik("cuzdan", "Bedel ve Ödeme"))
        k2.lay.addWidget(form_izgarasi([FMAP[k] for k in ODEME_ALANLARI], self.w))
        sv.addWidget(k2)
        sv.addStretch()
        sc.setWidget(ic)
        g.addWidget(sc, 1)
        v.addLayout(g, 1)

        alt = QFrame()
        alt.setObjectName("Kart")
        ah = QHBoxLayout(alt)
        ah.setContentsMargins(18, 12, 18, 12)
        self.l_ozet = QLabel()
        ah.addWidget(self.l_ozet, 1)
        self.c_sozlesme = QCheckBox("Kaydettikten sonra satış sözleşmesini hazırla")
        self.c_sozlesme.setChecked(True)
        ah.addWidget(self.c_sozlesme)
        ah.addSpacing(12)
        iptal = buton("Vazgeç")
        iptal.clicked.connect(self.reject)
        kaydet = buton("Satışı Kaydet", "satildi", "basari")
        kaydet.setMinimumWidth(160)
        kaydet.clicked.connect(self.kaydet)
        ah.addWidget(iptal)
        ah.addWidget(kaydet)
        v.addWidget(alt)
        for k in ("satis_fiyati", "kapora", "takas_bedeli", "kalan_odeme"):
            self.w[k].textChanged.connect(self._ozet)
        self._ozet()

    @staticmethod
    def _kart_baslik(ik, metin):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 4)
        i = QLabel()
        i.setPixmap(ikon_pixmap(ik, R["mavi"], 18))
        h.addWidget(i)
        h.addWidget(etiket(metin, "KartBaslik"))
        h.addStretch()
        return w

    def _rehberden_sec(self):
        from .musteriler import MusteriSecici
        m = MusteriSecici.sec(self, self.db)
        if m:
            for alan in ("ad", "tc", "tel", "adres"):
                alan_yaz(self.w["alici_" + alan], "text", m.get(alan))

    def _deger(self, k):
        try:
            return self.w[k].deger() or 0
        except ValueError:
            return 0

    def _ozet(self):
        s = self._deger("satis_fiyati")
        kr = s - maliyet(self.a)
        pesin = max(s - self._deger("kapora") - self._deger("takas_bedeli") - self._deger("kalan_odeme"), 0)
        renk = R["yesil"] if kr >= 0 else R["kirmizi"]
        self.l_ozet.setText(
            f"<span style='color:{R['soluk']}'>Peşin ödenecek</span> <b>{para(pesin, '0 ₺')}</b>"
            f"&nbsp;&nbsp;&nbsp;•&nbsp;&nbsp;&nbsp;<span style='color:{R['soluk']}'>Bu satıştan kâr</span> "
            f"<b style='color:{renk}; font-size:12pt'>{para(kr)}</b>")

    def kaydet(self):
        try:
            veri = {k: alan_oku(self.w[k], FMAP[k][2]) for k in ALICI + ODEME_ALANLARI}
        except ValueError:
            return hata(self, "Hatalı değer", "Tutar veya tarih alanlarından biri hatalı.")
        if not veri["satis_fiyati"]:
            return hata(self, "Eksik bilgi", "Satış fiyatını girin.")
        if not veri["alici_ad"]:
            return hata(self, "Eksik bilgi", "Alıcının adını girin.")
        veri["satis_tarihi"] = veri["satis_tarihi"] or date.today().isoformat()
        veri["durum"] = "Satıldı"
        self.db.guncelle(self.aid, veri)
        self.accept()


# ════════════════════════════════════════════════════════════════════
class BelgeOnizleme(QDialog):
    """Herhangi bir HTML belgesi için önizleme + yazdır + PDF."""

    def __init__(self, parent, baslik, html, pdf_adi):
        super().__init__(parent)
        self.html, self.pdf_adi = html, pdf_adi
        self.setWindowTitle(baslik)
        self.resize(1000, 900)
        self.setStyleSheet("QDialog{background:#e5e9f0;}")
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 18, 26, 16)
        t = etiket(baslik, "KartBaslik")
        v.addWidget(t)
        b = QTextBrowser()
        b.setDocument(belgeler.belge(html))
        b.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        b.setFixedWidth(820)
        b.setStyleSheet("QTextBrowser{background:white; border:none; padding:34px 40px;}")
        golge(b, 30, 6, 40)
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(b)
        h.addStretch()
        v.addLayout(h, 1)
        bar = QHBoxLayout()
        bar.addStretch()
        k = buton("Kapat")
        k.clicked.connect(self.reject)
        p = buton("PDF Olarak Kaydet", "pdf")
        p.clicked.connect(self.pdf)
        y = buton("Yazdır", "yazdir", "birincil")
        y.clicked.connect(lambda: yazdir_onizle(self, self.html, baslik))
        for x in (k, p, y):
            x.setMinimumHeight(40)
            bar.addWidget(x)
        v.addLayout(bar)

    def pdf(self):
        from ..sabitler import CIKTI
        yol, _ = QFileDialog.getSaveFileName(self, "PDF olarak kaydet", str(CIKTI / self.pdf_adi), "PDF (*.pdf)")
        if yol:
            belgeler.pdf_kaydet(self.html, yol)
            dosya_ac(yol)
