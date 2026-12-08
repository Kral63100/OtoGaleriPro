# -*- coding: utf-8 -*-
"""Araca özel belge düzenleyicisi: solda form, sağda canlı önizleme.

Ortak altyapı (BelgeEditoru) üzerinde üç belge türü çalışır:
    • SozlesmePenceresi  — Satış sözleşmesi (galeri → alıcı)
    • KaporaPenceresi    — Kapora / ön satış belgesi
    • AlisPenceresi      — Alış sözleşmesi (araç sahibi → galeri)
"""

from datetime import date, timedelta

from PySide6.QtCore import Qt, QTimer
from PySide6.QtPrintSupport import QPrintPreviewDialog
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QScrollArea, QSpinBox, QTextBrowser, QVBoxLayout, QWidget)

from .. import belgeler
from ..sabitler import BELGE_TURLERI, FMAP, ODEME, R, SOZLESME_KLASORU, VARSAYILAN_MADDELER
from ..yardimci import arac_basligi, bugun_tr, dosya_ac, para_yaziyla, tarih, tarih_coz
from .arac_formu import alan_olustur, alan_yaz, form_izgarasi
from .bilesenler import Kart, TarihAlani, bildirim, buton, etiket, golge, hata


def yazdir_onizle(parent, html, baslik="Baskı Önizleme"):
    pr = belgeler.yazici()
    d = QPrintPreviewDialog(pr, parent)
    d.setWindowTitle(baslik)
    d.resize(1050, 860)
    d.paintRequested.connect(lambda p: belgeler.belge(html).print_(p))
    d.exec()


def _iso(t):
    try:
        return tarih_coz(t)
    except ValueError:
        return None


class BelgeEditoru(QDialog):
    TUR = "satis"
    ARACA_METIN = "Bilgileri araç kaydına da işle"
    KISI_ONEK = "alici_"           # rehberden seçilen kişi bu alanlara dolar
    BEDEL_ALANI = "satis_fiyati"   # "yazıyla" gösterilecek tutar

    def __init__(self, ana, aid, parent=None, kayit=None):
        super().__init__(parent or ana)
        self.ana, self.db, self.aid = ana, ana.db, aid
        self.a = self.db.arac(aid)
        self.kayit = kayit
        self.ad = BELGE_TURLERI[self.TUR][0]
        a = self.a
        self.setWindowTitle(f"{self.ad} — {a['plaka']} {arac_basligi(a)}")
        self.resize(1400, 900)
        self.setMinimumSize(1150, 700)

        s = dict(kayit["veri"]) if kayit else self._ilk_degerler()
        self.no = s["no"]
        self.w, self.tip = {}, {}

        ana_lay = QHBoxLayout(self)
        ana_lay.setContentsMargins(0, 0, 0, 0)
        ana_lay.setSpacing(0)

        # ── sol: form ──
        sol = QWidget()
        sol.setObjectName("SozSol")
        sol.setFixedWidth(480)
        sol.setStyleSheet(f"#SozSol{{background: {R['bg']};}}")
        sv = QVBoxLayout(sol)
        sv.setContentsMargins(22, 20, 14, 16)
        sv.setSpacing(12)
        t = etiket(self.ad)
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
        self._iv = QVBoxLayout(ic)
        self._iv.setContentsMargins(0, 0, 8, 0)
        self._iv.setSpacing(14)

        self.w["no"] = QLineEdit(s["no"])
        self.w["no"].setReadOnly(True)
        self.alan("tarih", "date", s.get("tarih"))
        self.bolum("Belge", [("no", "Belge No", "text"), ("tarih", "Tarih", "date")])
        self.form_kur(s)
        self._diger_bolumu(s)
        self._iv.addStretch()
        sc.setWidget(ic)
        sv.addWidget(sc, 1)
        self.c_araca = QCheckBox(self.ARACA_METIN)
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
        for w in self.w.values():
            for sinyal in ("textChanged", "degisti", "currentTextChanged", "valueChanged"):
                if hasattr(w, sinyal):
                    getattr(w, sinyal).connect(lambda *_: self._zaman.start())
                    break
        self.c_eks.toggled.connect(lambda *_: self._zaman.start())
        self._onizle()

    # ── alt sınıfların dolduracağı kısımlar ──
    def varsayilanlar(self, a) -> dict:
        return {}

    def form_kur(self, s):
        raise NotImplementedError

    def zorunlu(self):
        return []

    def ozet(self, s):
        """(karşı taraf adı, bedel)"""
        return s.get("alici_ad"), s.get(self.BEDEL_ALANI)

    def araca_isle(self, s) -> dict:
        return {}

    def html_uret(self, g, a, s, sablon):
        return belgeler.BELGE_HTML[self.TUR](g, a, s, sablon)

    # ── form yardımcıları ──
    def _ilk_degerler(self):
        s = {"no": self.db.sonraki_sozlesme_no(self.TUR), "tarih": bugun_tr(),
             "mahkeme": self.db.ayar("sozlesme_mahkeme", ""), "nusha": int(self.db.ayar("sozlesme_nusha", "2") or 2),
             "ozel_sartlar": self.db.ayar("sozlesme_ozel", "") if self.TUR == "satis" else "", "eks_dahil": True}
        s.update(self.varsayilanlar(self.a))
        return s

    def alan(self, k, kind, deger=None, secenekler=None):
        """Forma bir alan ekler (bolum() ile gösterilir)."""
        if kind == "date":
            w = TarihAlani()
            w.setText(tarih(deger) if deger and "-" in str(deger) else (deger or ""))
        else:
            w = alan_olustur(kind, secenekler)
            alan_yaz(w, kind, deger)
        self.w[k], self.tip[k] = w, kind
        return w

    def bolum(self, baslik, alanlar, sutun=2, rehber=False):
        k = Kart(bosluk=16, golgeli=False)
        ust = QHBoxLayout()
        ust.addWidget(etiket(baslik, "KartBaslik"))
        ust.addStretch()
        if rehber:
            b = buton("Rehberden Seç", "kullanici")
            b.setToolTip("Müşteri rehberinden kişi seçip bilgilerini doldur")
            b.clicked.connect(self._rehberden_sec)
            ust.addWidget(b)
        k.lay.addLayout(ust)
        k.lay.addWidget(form_izgarasi(alanlar, self.w, sutun))
        self._iv.addWidget(k)
        return k

    def _rehberden_sec(self):
        from .musteriler import MusteriSecici
        m = MusteriSecici.sec(self, self.db)
        if not m:
            return
        p = self.KISI_ONEK
        for alan, k in (("ad", p + "ad"), ("tc", p + "tc"), ("tel", p + "tel"), ("adres", p + "adres")):
            if k in self.w:
                alan_yaz(self.w[k], "text", m.get(alan))

    def _diger_bolumu(self, s):
        self.w["mahkeme"] = QLineEdit(s.get("mahkeme") or "")
        self.w["mahkeme"].setPlaceholderText("Örn. İstanbul Anadolu")
        self.w["nusha"] = QSpinBox()
        self.w["nusha"].setRange(1, 5)
        self.w["nusha"].setValue(int(s.get("nusha") or 2))
        self.w["ozel_sartlar"] = QPlainTextEdit(s.get("ozel_sartlar") or "")
        self.w["ozel_sartlar"].setPlaceholderText("Her satır ayrı madde olarak eklenir (isteğe bağlı)")
        self.w["ozel_sartlar"].setFixedHeight(100)
        k = self.bolum("Diğer", [("mahkeme", "Yetkili Mahkeme", "text"), ("nusha", "Nüsha Sayısı", "int")])
        k.lay.addWidget(etiket("Özel Şartlar (her satır ayrı madde)", "KucukSoluk"))
        k.lay.addWidget(self.w["ozel_sartlar"])
        self.c_eks = QCheckBox("Boya / değişen (ekspertiz) bilgisini ekle")
        self.c_eks.setChecked(bool(s.get("eks_dahil", True)))
        k.lay.addWidget(self.c_eks)

    def degerler(self) -> dict:
        s = {"no": self.no, "eks_dahil": self.c_eks.isChecked(), "nusha": self.w["nusha"].value(),
             "mahkeme": self.w["mahkeme"].text().strip(), "ozel_sartlar": self.w["ozel_sartlar"].toPlainText()}
        for k, kind in self.tip.items():
            w = self.w[k]
            if kind == "date":
                s[k] = w.text().strip()
            elif kind in ("money", "int", "year"):
                try:
                    s[k] = w.deger()
                except ValueError:
                    s[k] = None
            elif isinstance(w, QComboBox):
                s[k] = w.currentText().strip() or None
            else:
                s[k] = w.text().strip() or None
        return s

    def sablon(self):
        return self.db.ayar(BELGE_TURLERI[self.TUR][2]) or VARSAYILAN_MADDELER[self.TUR]

    def html(self):
        return self.html_uret(self.db.galeri_bilgileri(), self.a, self.degerler(), self.sablon())

    def _onizle(self):
        s = self.degerler()
        if getattr(self, "l_yazi", None) is not None:
            v = s.get(self.BEDEL_ALANI)
            self.l_yazi.setText(f"Yazıyla: {para_yaziyla(v)}" if v else "")
        bar = self.onizleme.verticalScrollBar().value()
        self.onizleme.setDocument(belgeler.belge(self.html()))
        self.onizleme.verticalScrollBar().setValue(bar)

    def _dogrula(self):
        s = self.degerler()
        eksik = [ad for k, ad in self.zorunlu() if not s.get(k)]
        if eksik:
            hata(self, "Eksik bilgi", f"{self.ad} için şu bilgiler gerekli: " + ", ".join(eksik))
            return None
        for k, kind in self.tip.items():
            if kind == "date":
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
        karsi, bedel = self.ozet(s)
        self.db.sozlesme_kaydet({"arac_id": self.aid, "tur": self.TUR, "no": self.no, "tarih": s["tarih"],
                                 "plaka": self.a["plaka"], "arac": arac_basligi(self.a), "alici": karsi, "bedel": bedel,
                                 "veri": s, "pdf": str(pdf_yolu) if pdf_yolu else eski_pdf})
        self.kayit = {"veri": s, "pdf": str(pdf_yolu) if pdf_yolu else eski_pdf}
        if self.c_araca.isChecked():
            guncel = self.araca_isle(s)
            if guncel:
                self.db.guncelle(self.aid, guncel)
                self.a = self.db.arac(self.aid)
        self.db.ayar_yaz("sozlesme_mahkeme", s["mahkeme"])
        self.ana.veri_degisti()
        if bildir:
            bildirim(self, f"{self.ad} {self.no} kaydedildi.")
        return True

    def yazdir(self):
        if self._kaydet():
            yazdir_onizle(self, self.html(), f"{self.ad} {self.no} — Baskı Önizleme")

    def pdf(self):
        if not self._dogrula():
            return
        on = {"satis": "Sozlesme", "kapora": "Kapora", "alis": "AlisSozlesmesi"}[self.TUR]
        ad = f"{on}_{self.no}_{''.join(c for c in self.a['plaka'] if c.isalnum())}.pdf"
        yol, _ = QFileDialog.getSaveFileName(self, "PDF olarak kaydet", str(SOZLESME_KLASORU / ad), "PDF (*.pdf)")
        if not yol:
            return
        try:
            belgeler.pdf_kaydet(self.html(), yol)
        except Exception as ex:
            return hata(self, "PDF oluşturulamadı", str(ex))
        self._kaydet(pdf_yolu=yol)
        bildirim(self, "PDF kaydedildi ve açılıyor…")
        dosya_ac(yol)


# ════════════════════════════════════════════════════════════════════
ALICI = ["alici_ad", "alici_tc", "alici_tel", "alici_adres"]
SATICI = ["satici_ad", "satici_tc", "satici_tel", "satici_adres"]


class SozlesmePenceresi(BelgeEditoru):
    TUR = "satis"
    ARACA_METIN = "Alıcı ve ödeme bilgilerini araç kaydına da işle"

    def varsayilanlar(self, a):
        return {"alici_ad": a.get("alici_ad"), "alici_tc": a.get("alici_tc"), "alici_tel": a.get("alici_tel"),
                "alici_adres": a.get("alici_adres"), "satis_fiyati": a.get("satis_fiyati") or a.get("istenen_fiyat"),
                "odeme_sekli": a.get("odeme_sekli") or "Nakit", "kapora": a.get("kapora"),
                "takas_arac": a.get("takas_arac"), "takas_bedeli": a.get("takas_bedeli"),
                "kalan_odeme": a.get("kalan_odeme"), "vade_tarihi": tarih(a.get("vade_tarihi")),
                "teslim_tarihi": tarih(a.get("teslim_tarihi")) or bugun_tr(), "teslim_km": a.get("km")}

    def form_kur(self, s):
        for k in ALICI:
            self.alan(k, "text", s.get(k))
        self.bolum("Alıcı", [FMAP[k] for k in ALICI], rehber=True)
        for k in ("satis_fiyati", "odeme_sekli", "kapora", "takas_arac", "takas_bedeli", "kalan_odeme", "vade_tarihi"):
            self.alan(k, FMAP[k][2], s.get(k), FMAP[k][4])
        self.w["satis_fiyati"].setStyleSheet("font-weight: 700; font-size: 11pt;")
        k = self.bolum("Bedel ve Ödeme", [("satis_fiyati", "Satış Bedeli", "money"), FMAP["odeme_sekli"], FMAP["kapora"],
                                          FMAP["kalan_odeme"], FMAP["takas_arac"], FMAP["takas_bedeli"], FMAP["vade_tarihi"]])
        self.l_yazi = etiket("", "KucukSoluk", True)
        k.lay.addWidget(self.l_yazi)
        self.alan("teslim_tarihi", "date", s.get("teslim_tarihi"))
        self.alan("teslim_km", "int", s.get("teslim_km"))
        self.bolum("Teslim", [("teslim_tarihi", "Teslim Tarihi", "date"), ("teslim_km", "Teslim Kilometresi", "int")])

    def zorunlu(self):
        return [("alici_ad", "alıcı adı"), ("alici_tc", "alıcı TC / vergi no"), ("satis_fiyati", "satış bedeli")]

    def araca_isle(self, s):
        g = {k: s[k] for k in ALICI + ["odeme_sekli", "takas_arac", "satis_fiyati", "kapora", "takas_bedeli", "kalan_odeme"]}
        for k in ("teslim_tarihi", "vade_tarihi"):
            g[k] = _iso(s.get(k))
        return g


class KaporaPenceresi(BelgeEditoru):
    TUR = "kapora"
    ARACA_METIN = "Aracı “Kaporalı” yap, alıcı ve kapora bilgisini araca işle"

    def varsayilanlar(self, a):
        return {"alici_ad": a.get("alici_ad"), "alici_tc": a.get("alici_tc"), "alici_tel": a.get("alici_tel"),
                "alici_adres": a.get("alici_adres"), "satis_fiyati": a.get("istenen_fiyat"),
                "kapora": a.get("kapora"), "kapora_odeme": "Nakit",
                "son_tarih": (date.today() + timedelta(days=7)).strftime("%d.%m.%Y"), "km": a.get("km")}

    def form_kur(self, s):
        for k in ALICI:
            self.alan(k, "text", s.get(k))
        self.bolum("Alıcı (Kaporayı Veren)", [FMAP[k] for k in ALICI], rehber=True)
        self.alan("kapora", "money", s.get("kapora"))
        self.w["kapora"].setStyleSheet("font-weight: 700; font-size: 11pt;")
        self.alan("kapora_odeme", "combo", s.get("kapora_odeme"), ODEME)
        self.alan("satis_fiyati", "money", s.get("satis_fiyati"))
        self.alan("son_tarih", "date", s.get("son_tarih"))
        self.alan("km", "int", s.get("km"))
        k = self.bolum("Kapora ve Bedel", [("kapora", "Kapora Tutarı", "money"), ("kapora_odeme", "Kapora Ödeme Şekli", "combo"),
                                           ("satis_fiyati", "Anlaşılan Satış Bedeli", "money"),
                                           ("son_tarih", "Son Geçerlilik Tarihi", "date"), ("km", "Güncel Kilometre", "int")])
        self.l_yazi = etiket("", "KucukSoluk", True)
        k.lay.addWidget(self.l_yazi)

    BEDEL_ALANI = "kapora"

    def zorunlu(self):
        return [("alici_ad", "alıcı adı"), ("alici_tel", "alıcı telefonu"), ("kapora", "kapora tutarı"),
                ("satis_fiyati", "anlaşılan satış bedeli"), ("son_tarih", "son geçerlilik tarihi")]

    def ozet(self, s):
        return s.get("alici_ad"), s.get("kapora")

    def araca_isle(self, s):
        g = {k: s[k] for k in ALICI}
        g["kapora"] = s.get("kapora")
        if self.a["durum"] != "Satıldı":
            g["durum"] = "Kaporalı"
        return g


class AlisPenceresi(BelgeEditoru):
    TUR = "alis"
    ARACA_METIN = "Satıcı ve alış bilgilerini araç kaydına da işle"
    KISI_ONEK = "satici_"
    BEDEL_ALANI = "alis_fiyati"

    def varsayilanlar(self, a):
        gun = tarih(a.get("alis_tarihi")) or bugun_tr()
        return {"satici_ad": a.get("satici_ad"), "satici_tc": a.get("satici_tc"), "satici_tel": a.get("satici_tel"),
                "satici_adres": a.get("satici_adres"), "satici_iban": "", "alis_fiyati": a.get("alis_fiyati"),
                "alis_odeme": a.get("alis_odeme") or "Havale / EFT", "odeme_tarihi": gun, "teslim_tarihi": gun,
                "teslim_km": a.get("km")}

    def form_kur(self, s):
        for k in SATICI + ["satici_iban"]:
            self.alan(k, "text", s.get(k))
        self.bolum("Satıcı (Araç Sahibi)", [("satici_ad", "Ad Soyad / Unvan", "text"), ("satici_tc", "TC / Vergi No", "text"),
                                            ("satici_tel", "Telefon", "text"), ("satici_iban", "IBAN (ödeme için)", "text"),
                                            ("satici_adres", "Adres", "text")], rehber=True)
        self.alan("alis_fiyati", "money", s.get("alis_fiyati"))
        self.w["alis_fiyati"].setStyleSheet("font-weight: 700; font-size: 11pt;")
        self.alan("alis_odeme", "combo", s.get("alis_odeme"), ODEME)
        self.alan("odeme_tarihi", "date", s.get("odeme_tarihi"))
        k = self.bolum("Alış Bedeli ve Ödeme", [("alis_fiyati", "Alış Bedeli", "money"), ("alis_odeme", "Ödeme Şekli", "combo"),
                                                ("odeme_tarihi", "Ödeme Tarihi", "date")])
        self.l_yazi = etiket("", "KucukSoluk", True)
        k.lay.addWidget(self.l_yazi)
        self.alan("teslim_tarihi", "date", s.get("teslim_tarihi"))
        self.alan("teslim_km", "int", s.get("teslim_km"))
        self.bolum("Teslim", [("teslim_tarihi", "Teslim Tarihi", "date"), ("teslim_km", "Teslim Kilometresi", "int")])

    def zorunlu(self):
        return [("satici_ad", "satıcı adı"), ("satici_tc", "satıcı TC / vergi no"), ("alis_fiyati", "alış bedeli")]

    def ozet(self, s):
        return s.get("satici_ad"), s.get("alis_fiyati")

    def araca_isle(self, s):
        g = {k: s[k] for k in SATICI}
        g["alis_fiyati"] = s.get("alis_fiyati")
        g["alis_odeme"] = s.get("alis_odeme")
        g["alis_tarihi"] = _iso(s.get("teslim_tarihi")) or self.a.get("alis_tarihi")
        return g


EDITORLER = {"satis": SozlesmePenceresi, "kapora": KaporaPenceresi, "alis": AlisPenceresi}
