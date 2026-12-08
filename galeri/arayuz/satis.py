# -*- coding: utf-8 -*-
"""Satış yap penceresi, araca özel satış sözleşmesi editörü ve belge önizleme."""

from datetime import date

from PySide6.QtCore import Qt, QTimer
from PySide6.QtPrintSupport import QPrintPreviewDialog
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QScrollArea, QSpinBox, QTextBrowser, QVBoxLayout, QWidget)

from .. import belgeler
from ..sabitler import FMAP, R, SOZLESME_KLASORU, VARSAYILAN_SOZLESME_MADDELERI
from ..yardimci import arac_basligi, bugun_tr, dosya_ac, maliyet, para, para_yaziyla, sayi, tarih
from .arac_formu import alan_olustur, alan_oku, alan_yaz, form_izgarasi
from .bilesenler import (Kart, ParaAlani, SayiAlani, TarihAlani, bildirim, buton, durum_rozeti, etiket, golge,
                         hata, kapak_pixmap, kapak_yolu, plaka_rozeti)
from .tema import ikon_pixmap

ALICI = ["alici_ad", "alici_tc", "alici_tel", "alici_adres"]
ODEME_ALANLARI = ["satis_fiyati", "satis_tarihi", "odeme_sekli", "kapora", "takas_arac", "takas_bedeli",
                  "kalan_odeme", "vade_tarihi", "teslim_tarihi"]


def yazdir_onizle(parent, html, baslik="Baskı Önizleme"):
    pr = belgeler.yazici()
    d = QPrintPreviewDialog(pr, parent)
    d.setWindowTitle(baslik)
    d.resize(1050, 860)
    d.paintRequested.connect(lambda p: belgeler.belge(html).print_(p))
    d.exec()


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
        k1.lay.addWidget(self._kart_baslik("kullanici", "Alıcı Bilgileri"))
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
class SozlesmePenceresi(QDialog):
    """Seçilen araç için satış sözleşmesi: araç ve galeri bilgileri otomatik dolar, canlı önizlenir."""

    def __init__(self, ana, aid, parent=None, kayit=None):
        super().__init__(parent or ana)
        self.ana, self.db, self.aid = ana, ana.db, aid
        self.a = self.db.arac(aid)
        self.kayit = kayit
        a = self.a
        self.setWindowTitle(f"Satış Sözleşmesi — {a['plaka']} {arac_basligi(a)}")
        self.resize(1400, 900)
        self.setMinimumSize(1150, 700)

        s = dict(kayit["veri"]) if kayit else {
            "no": self.db.sonraki_sozlesme_no(), "tarih": bugun_tr(),
            "alici_ad": a.get("alici_ad"), "alici_tc": a.get("alici_tc"), "alici_tel": a.get("alici_tel"),
            "alici_adres": a.get("alici_adres"), "satis_fiyati": a.get("satis_fiyati") or a.get("istenen_fiyat"),
            "odeme_sekli": a.get("odeme_sekli") or "Nakit", "kapora": a.get("kapora"), "takas_arac": a.get("takas_arac"),
            "takas_bedeli": a.get("takas_bedeli"), "kalan_odeme": a.get("kalan_odeme"),
            "vade_tarihi": tarih(a.get("vade_tarihi")), "teslim_tarihi": tarih(a.get("teslim_tarihi")) or bugun_tr(),
            "teslim_km": a.get("km"), "mahkeme": self.db.ayar("sozlesme_mahkeme", ""),
            "nusha": int(self.db.ayar("sozlesme_nusha", "2") or 2),
            "ozel_sartlar": self.db.ayar("sozlesme_ozel", ""), "eks_dahil": True}
        self.no = s["no"]

        ana_lay = QHBoxLayout(self)
        ana_lay.setContentsMargins(0, 0, 0, 0)
        ana_lay.setSpacing(0)

        # ── sol: form ──
        sol = QWidget()
        sol.setObjectName("SozSol")
        sol.setFixedWidth(470)
        sol.setStyleSheet(f"#SozSol{{background: {R['bg']};}}")
        sv = QVBoxLayout(sol)
        sv.setContentsMargins(22, 20, 14, 16)
        sv.setSpacing(12)
        t = etiket("Satış Sözleşmesi")
        t.setStyleSheet("font-size: 16pt; font-weight: 800;")
        sv.addWidget(t)
        sv.addWidget(etiket(f"{a['plaka']} — {arac_basligi(a)}", "Soluk"))
        eksik = [ad for k, ad in (("galeri_unvan", "ticari unvan"), ("galeri_adres", "adres"), ("galeri_vno", "vergi no"))
                 if not self.db.ayar(k)]
        if eksik:
            u = QLabel(f"⚠  Galeri bilgileri eksik ({', '.join(eksik)}). Ayarlar → Galeri Bilgileri bölümünden tamamlayın.")
            u.setWordWrap(True)
            u.setStyleSheet(f"background:{R['turuncu_acik']}; color:#9a3412; border:1px solid #fed7aa; border-radius:10px; padding:10px;")
            sv.addWidget(u)

        sc = QScrollArea()
        sc.setWidgetResizable(True)
        ic = QWidget()
        iv = QVBoxLayout(ic)
        iv.setContentsMargins(0, 0, 8, 0)
        iv.setSpacing(14)
        self.w = {}

        def bolum(baslik, alanlar, sutun=2):
            k = Kart(bosluk=16, golgeli=False)
            k.lay.addWidget(etiket(baslik, "KartBaslik"))
            k.lay.addWidget(form_izgarasi(alanlar, self.w, sutun))
            iv.addWidget(k)

        self.w["no"] = QLineEdit(s["no"])
        self.w["no"].setReadOnly(True)
        self.w["tarih"] = TarihAlani()
        self.w["tarih"].setText(s.get("tarih"))
        bolum("Sözleşme", [("no", "Sözleşme No", "text"), ("tarih", "Sözleşme Tarihi", "date")])
        for k in ALICI:
            self.w[k] = alan_olustur(FMAP[k][2])
            alan_yaz(self.w[k], FMAP[k][2], s.get(k))
        bolum("Alıcı", [FMAP[k] for k in ALICI])
        for k in ("satis_fiyati", "odeme_sekli", "kapora", "takas_arac", "takas_bedeli", "kalan_odeme", "vade_tarihi"):
            self.w[k] = alan_olustur(FMAP[k][2], FMAP[k][4])
            alan_yaz(self.w[k], FMAP[k][2], s.get(k))
        self.w["satis_fiyati"].setStyleSheet("font-weight: 700; font-size: 11pt;")
        bolum("Bedel ve Ödeme", [("satis_fiyati", "Satış Bedeli", "money"), FMAP["odeme_sekli"], FMAP["kapora"],
                                 FMAP["kalan_odeme"], FMAP["takas_arac"], FMAP["takas_bedeli"], FMAP["vade_tarihi"]])
        self.l_yazi = etiket("", "KucukSoluk", True)
        iv.itemAt(iv.count() - 1).widget().lay.addWidget(self.l_yazi)
        self.w["teslim_tarihi"] = TarihAlani()
        self.w["teslim_tarihi"].setText(s.get("teslim_tarihi"))
        self.w["teslim_km"] = SayiAlani()
        self.w["teslim_km"].ayarla(s.get("teslim_km"))
        bolum("Teslim", [("teslim_tarihi", "Teslim Tarihi", "date"), ("teslim_km", "Teslim Kilometresi", "int")])
        self.w["mahkeme"] = QLineEdit(s.get("mahkeme") or "")
        self.w["mahkeme"].setPlaceholderText("Örn. İstanbul Anadolu")
        self.w["nusha"] = QSpinBox()
        self.w["nusha"].setRange(1, 5)
        self.w["nusha"].setValue(int(s.get("nusha") or 2))
        self.w["ozel_sartlar"] = QPlainTextEdit(s.get("ozel_sartlar") or "")
        self.w["ozel_sartlar"].setPlaceholderText("Örn. Satıcı 3 ay / 5.000 km motor-şanzıman garantisi verir.")
        self.w["ozel_sartlar"].setFixedHeight(110)
        bolum("Diğer", [("mahkeme", "Yetkili Mahkeme", "text"), ("nusha", "Nüsha Sayısı", "int")])
        k = iv.itemAt(iv.count() - 1).widget()
        k.lay.addWidget(etiket("Özel Şartlar (her satır ayrı madde)", "KucukSoluk"))
        k.lay.addWidget(self.w["ozel_sartlar"])
        self.c_eks = QCheckBox("Boya / değişen (ekspertiz) bilgisini ekle")
        self.c_eks.setChecked(bool(s.get("eks_dahil", True)))
        k.lay.addWidget(self.c_eks)
        iv.addStretch()
        sc.setWidget(ic)
        sv.addWidget(sc, 1)
        self.c_araca = QCheckBox("Alıcı ve ödeme bilgilerini araç kaydına da işle")
        self.c_araca.setChecked(True)
        sv.addWidget(self.c_araca)
        ana_lay.addWidget(sol)

        # ── sağ: önizleme ──
        sag = QWidget()
        sag.setObjectName("SozSag")
        sag.setStyleSheet("#SozSag{background: #e5e9f0;}")
        rv = QVBoxLayout(sag)
        rv.setContentsMargins(26, 18, 26, 16)
        rv.setSpacing(12)
        ust = QHBoxLayout()
        ust.addWidget(etiket("Canlı Önizleme", "KartBaslik"))
        ust.addWidget(etiket("— değişiklikler anında yansır", "KucukSoluk"))
        ust.addStretch()
        rv.addLayout(ust)
        self.onizleme = QTextBrowser()
        self.onizleme.setOpenLinks(False)
        self.onizleme.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.onizleme.setStyleSheet("QTextBrowser{background:white; border:none; border-radius:4px; padding:34px 40px;}")
        golge(self.onizleme, 30, 6, 40)
        cerceve = QHBoxLayout()
        cerceve.addStretch()
        self.onizleme.setFixedWidth(820)
        cerceve.addWidget(self.onizleme)
        cerceve.addStretch()
        rv.addLayout(cerceve, 1)
        bar = QHBoxLayout()
        bar.addStretch()
        iptal = buton("Kapat")
        iptal.clicked.connect(self.reject)
        kaydet = buton("Kaydet", "kaydet")
        kaydet.clicked.connect(lambda: self._kaydet(bildir=True))
        pdf = buton("PDF Olarak Kaydet", "pdf")
        pdf.clicked.connect(self.pdf)
        yaz = buton("Yazdır", "yazdir", "birincil")
        yaz.setMinimumWidth(130)
        yaz.clicked.connect(self.yazdir)
        for b in (iptal, kaydet, pdf, yaz):
            b.setMinimumHeight(40)
            bar.addWidget(b)
        rv.addLayout(bar)
        ana_lay.addWidget(sag, 1)

        self._zaman = QTimer(self, singleShot=True, interval=250)
        self._zaman.timeout.connect(self._onizle)
        for k, w in self.w.items():
            for sinyal in ("textChanged", "degisti", "currentTextChanged", "valueChanged"):
                if hasattr(w, sinyal):
                    getattr(w, sinyal).connect(lambda *_: self._zaman.start())
                    break
        self.c_eks.toggled.connect(lambda *_: self._zaman.start())
        self._onizle()

    def degerler(self) -> dict:
        s = {"no": self.no, "eks_dahil": self.c_eks.isChecked(), "nusha": self.w["nusha"].value(),
             "mahkeme": self.w["mahkeme"].text().strip(), "ozel_sartlar": self.w["ozel_sartlar"].toPlainText()}
        for k in ("tarih", "teslim_tarihi", "vade_tarihi"):
            s[k] = self.w[k].text().strip()
        for k in ALICI + ["odeme_sekli", "takas_arac"]:
            s[k] = alan_oku(self.w[k], FMAP[k][2])
        for k in ("satis_fiyati", "kapora", "takas_bedeli", "kalan_odeme"):
            try:
                s[k] = self.w[k].deger()
            except ValueError:
                s[k] = None
        try:
            s["teslim_km"] = self.w["teslim_km"].deger()
        except ValueError:
            s["teslim_km"] = None
        return s

    def html(self):
        sablon = self.db.ayar("sozlesme_maddeleri") or VARSAYILAN_SOZLESME_MADDELERI
        return belgeler.sozlesme_html(self.db.galeri_bilgileri(), self.a, self.degerler(), sablon)

    def _onizle(self):
        s = self.degerler()
        self.l_yazi.setText(f"Yazıyla: {para_yaziyla(s['satis_fiyati'])}" if s["satis_fiyati"] else "")
        bar = self.onizleme.verticalScrollBar().value()
        self.onizleme.setDocument(belgeler.belge(self.html()))
        self.onizleme.verticalScrollBar().setValue(bar)

    def _dogrula(self):
        s = self.degerler()
        eksik = [ad for k, ad in (("alici_ad", "alıcı adı"), ("alici_tc", "alıcı TC / vergi no"), ("satis_fiyati", "satış bedeli")) if not s.get(k)]
        if eksik:
            hata(self, "Eksik bilgi", "Sözleşme için şu bilgiler gerekli: " + ", ".join(eksik))
            return None
        for k in ("tarih", "teslim_tarihi", "vade_tarihi"):
            try:
                self.w[k].iso()
            except ValueError:
                hata(self, "Hatalı tarih", "Tarihleri GG.AA.YYYY biçiminde girin.")
                return None
        return s

    def _kaydet(self, pdf_yolu=None, bildir=False):
        s = self._dogrula()
        if not s:
            return False
        eski_pdf = (self.kayit or {}).get("pdf")
        self.db.sozlesme_kaydet({"arac_id": self.aid, "no": self.no, "tarih": s["tarih"], "plaka": self.a["plaka"],
                                 "arac": arac_basligi(self.a), "alici": s["alici_ad"], "bedel": s["satis_fiyati"],
                                 "veri": s, "pdf": str(pdf_yolu) if pdf_yolu else eski_pdf})
        self.kayit = {"veri": s, "pdf": str(pdf_yolu) if pdf_yolu else eski_pdf}
        if self.c_araca.isChecked():
            guncel = {k: s[k] for k in ALICI + ["odeme_sekli", "takas_arac", "satis_fiyati", "kapora", "takas_bedeli", "kalan_odeme"]}
            for k in ("teslim_tarihi", "vade_tarihi"):
                guncel[k] = self.w[k].iso()
            self.db.guncelle(self.aid, guncel)
        self.db.ayar_yaz("sozlesme_mahkeme", s["mahkeme"])
        self.ana.veri_degisti()
        if bildir:
            bildirim(self, f"Sözleşme {self.no} kaydedildi.")
        return True

    def yazdir(self):
        if self._kaydet():
            yazdir_onizle(self, self.html(), f"Sözleşme {self.no} — Baskı Önizleme")

    def pdf(self):
        if not self._dogrula():
            return
        ad = f"Sozlesme_{self.no}_{''.join(c for c in self.a['plaka'] if c.isalnum())}.pdf"
        yol, _ = QFileDialog.getSaveFileName(self, "PDF olarak kaydet", str(SOZLESME_KLASORU / ad), "PDF (*.pdf)")
        if not yol:
            return
        try:
            belgeler.pdf_kaydet(self.html(), yol)
        except Exception as e:
            return hata(self, "PDF oluşturulamadı", str(e))
        self._kaydet(pdf_yolu=yol)
        bildirim(self, "PDF kaydedildi ve açılıyor…")
        dosya_ac(yol)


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
