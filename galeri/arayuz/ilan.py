# -*- coding: utf-8 -*-
"""İlan metni oluşturucu: aracın kayıtlı bilgilerinden sahibinden.com / arabam.com ve
WhatsApp / Instagram için hazır, kopyalanabilir ilan metni üretir."""

import json

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLineEdit, QPlainTextEdit, QVBoxLayout)

from ..sabitler import DONANIM, PARCALAR, R
from ..yardimci import arac_basligi, para, sayi
from .bilesenler import Kart, bildirim, buton, etiket

PLATFORMLAR = ["Sahibinden / arabam (detaylı)", "WhatsApp / Instagram (kısa)", "Sade metin (her yer)"]
BASLIK_SINIRI = 70


def ilan_basligi(a: dict) -> str:
    parca = [a.get("marka"), a.get("model"), a.get("paket")]
    ek = []
    eks = json.loads(a.get("ekspertiz") or "{}")
    kusur = [v for k, v in eks.items() if k in PARCALAR and v not in ("Orijinal", "Bilinmiyor")]
    if eks and not kusur and any(v == "Orijinal" for v in eks.values()):
        ek.append("HATASIZ")
    elif not [v for v in kusur if v == "Değişen"] and kusur:
        ek.append("DEĞİŞENSİZ")
    if a.get("servis_bakimli") == "Evet":
        ek.append("SERVİS BAKIMLI")
    if a.get("km") is not None and a["km"] < 60000:
        ek.append(f"{sayi(a['km'])} KM")
    t = " ".join(str(x) for x in [a.get("model_yili")] + parca if x)
    for e in ek:
        if len(t) + len(e) + 3 <= BASLIK_SINIRI:
            t += " - " + e
    return t.upper()[:BASLIK_SINIRI]


def _ekspertiz_ozeti(a):
    eks = json.loads(a.get("ekspertiz") or "{}")
    if not eks or all(v == "Bilinmiyor" for v in eks.values()):
        return None, []
    satirlar = []
    for durum in ("Değişen", "Boyalı", "Lokal Boyalı"):
        p = [PARCALAR[k] for k, v in eks.items() if k in PARCALAR and v == durum]
        if p:
            satirlar.append(f"{durum}: {', '.join(p)}")
    if not satirlar:
        return "Boyasız, değişensiz (tamamı orijinal)", []
    return None, satirlar


def ilan_metni(a: dict, g: dict, platform: int, fiyat=True, iletisim=True, eks_ekle=True, donanim_ekle=True) -> str:
    don = set(json.loads(a.get("donanim") or "[]"))
    tamam, kusurlar = _ekspertiz_ozeti(a)
    km = f"{sayi(a['km'])} km" if a.get("km") is not None else None
    tel = g.get("galeri_tel")
    galeri = g.get("galeri_adi") or ""

    if platform == 1:  # WhatsApp / Instagram
        s = [f"🚗 *{arac_basligi(a)}*", ""]
        for ik, deg in (("📅", a.get("model_yili")), ("🛣️", km), ("⛽", a.get("yakit")), ("⚙️", a.get("vites")),
                        ("🎨", a.get("renk"))):
            if deg:
                s.append(f"{ik} {deg}")
        if eks_ekle:
            if tamam:
                s.append(f"✅ {tamam}")
            for k in kusurlar:
                s.append(f"🔸 {k}")
            if a.get("tramer"):
                s.append(f"📋 Tramer: {para(a['tramer'])}")
            elif a.get("agir_hasar") != "Evet":
                s.append("📋 Ağır hasar kaydı yok")
        if donanim_ekle and don:
            one_cikan = [d for d in ("Sunroof", "Panoramik Cam Tavan", "Deri Koltuk", "Navigasyon", "Geri Görüş Kamerası",
                                     "360° Kamera", "Adaptif Hız Sabitleyici", "LED Farlar", "Apple CarPlay",
                                     "Isıtmalı Koltuklar", "Elektrikli Bagaj Kapağı") if d in don][:5]
            if one_cikan:
                s.append("✨ " + " • ".join(one_cikan))
        if a.get("takas") == "Evet":
            s.append("🔄 Takasa uygun")
        if a.get("kredi") == "Evet":
            s.append("💳 Krediye uygun")
        if fiyat and a.get("istenen_fiyat"):
            s += ["", f"💰 *{para(a['istenen_fiyat'])}*"]
        if iletisim and (galeri or tel):
            s += ["", f"📍 {galeri}" if galeri else "", f"📞 {tel}" if tel else ""]
        return "\n".join(x for x in s if x is not None).strip()

    # Detaylı / sade
    sus = platform == 0
    s = []
    if sus:
        s += [f"{galeri.upper()} GÜVENCESİYLE" if galeri else "", ""]
    s.append(arac_basligi(a))
    s.append("")
    s.append("■ ARAÇ BİLGİLERİ" if sus else "ARAÇ BİLGİLERİ")
    for et, deg in (("Model Yılı", a.get("model_yili")), ("Kilometre", km), ("Yakıt", a.get("yakit")),
                    ("Vites", a.get("vites")), ("Kasa Tipi", a.get("kasa_tipi")), ("Renk", a.get("renk")),
                    ("Motor", " / ".join(x for x in [f"{a['motor_hacmi']} cc" if a.get("motor_hacmi") else "",
                                                     f"{a['motor_gucu']} hp" if a.get("motor_gucu") else ""] if x)),
                    ("Çekiş", a.get("cekis")), ("Ort. Tüketim", f"{a['yakit_tuketimi']} lt/100 km" if a.get("yakit_tuketimi") else None),
                    ("Lastikler", a.get("lastik")), ("Anahtar", f"{a['anahtar']} adet" if a.get("anahtar") else None),
                    ("Servis Bakımlı", a.get("servis_bakimli") if a.get("servis_bakimli") not in (None, "Bilinmiyor") else None),
                    ("Garanti", "Var" if a.get("garanti") == "Var" else None)):
        if deg:
            s.append(f"• {et}: {deg}")
    if eks_ekle:
        s += ["", "■ EKSPERTİZ / HASAR" if sus else "EKSPERTİZ / HASAR"]
        if tamam:
            s.append(f"• {tamam}")
        for k in kusurlar:
            s.append(f"• {k}")
        if not tamam and not kusurlar:
            s.append("• Ekspertiz raporu galerimizde görülebilir")
        s.append(f"• Tramer: {para(a['tramer'])}" if a.get("tramer") else "• Tramer kaydı yok")
        s.append("• Ağır hasar kaydı: " + ("VAR" if a.get("agir_hasar") == "Evet" else "Yok"))
        if a.get("eks_firma"):
            s.append(f"• Ekspertiz: {a['eks_firma']}")
    if donanim_ekle and don:
        s += ["", "■ DONANIM" if sus else "DONANIM"]
        for grup, liste in DONANIM.items():
            var = [d for d in liste if d in don]
            if var:
                s.append(f"{grup}: {', '.join(var)}")
    if a.get("aciklama"):
        s += ["", "■ AÇIKLAMA" if sus else "AÇIKLAMA", a["aciklama"].strip()]
    s.append("")
    durum = [x for x, k in (("Takasa uygundur", "takas"), ("Krediye uygundur", "kredi")) if a.get(k) == "Evet"]
    if durum:
        s.append("✔ " + "  ✔ ".join(durum) if sus else " • ".join(durum))
    if fiyat and a.get("istenen_fiyat"):
        s.append(f"Fiyat: {para(a['istenen_fiyat'])}")
    if iletisim:
        il = [x for x in (galeri, g.get("galeri_adres"), tel) if x]
        if il:
            s += ["", "İLETİŞİM: " + " • ".join(il)]
    return "\n".join(s).strip()


class IlanPenceresi(QDialog):
    def __init__(self, ana, aid, parent=None):
        super().__init__(parent or ana)
        self.db = ana.db
        self.a = self.db.arac(aid)
        self.g = self.db.galeri_bilgileri()
        self.setWindowTitle(f"İlan Metni — {self.a['plaka']}")
        self.resize(980, 820)
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 22, 26, 20)
        v.setSpacing(14)
        t = etiket("İlan Metni Oluştur")
        t.setStyleSheet("font-size: 17pt; font-weight: 800;")
        v.addWidget(t)
        v.addWidget(etiket("Metin aracın kayıtlı bilgilerinden hazırlanır. Dilediğiniz gibi düzenleyip kopyalayın.", "Soluk"))

        sec = Kart(bosluk=16, golgeli=False)
        h = QHBoxLayout()
        h.addWidget(etiket("Platform", "KucukSoluk"))
        self.platform = QComboBox()
        self.platform.addItems(PLATFORMLAR)
        self.platform.setMinimumWidth(260)
        h.addWidget(self.platform)
        h.addSpacing(16)
        self.c = {}
        for k, et in (("fiyat", "Fiyat"), ("iletisim", "İletişim"), ("eks", "Ekspertiz"), ("don", "Donanım")):
            c = QCheckBox(et)
            c.setChecked(True)
            c.toggled.connect(self.uret)
            self.c[k] = c
            h.addWidget(c)
        h.addStretch()
        sec.lay.addLayout(h)
        v.addWidget(sec)

        bk = Kart(bosluk=16, golgeli=False)
        bh = QHBoxLayout()
        bh.addWidget(etiket("İlan Başlığı", "KartBaslik"))
        self.l_say = etiket("", "KucukSoluk")
        bh.addStretch()
        bh.addWidget(self.l_say)
        bk.lay.addLayout(bh)
        r = QHBoxLayout()
        self.baslik = QLineEdit(ilan_basligi(self.a))
        self.baslik.setMaxLength(BASLIK_SINIRI)
        self.baslik.textChanged.connect(self._say)
        r.addWidget(self.baslik, 1)
        kb = buton("Kopyala", "disa_aktar")
        kb.clicked.connect(lambda: self._kopyala(self.baslik.text(), "Başlık"))
        r.addWidget(kb)
        bk.lay.addLayout(r)
        v.addWidget(bk)

        mk = Kart(bosluk=16, golgeli=False)
        mk.lay.addWidget(etiket("İlan Açıklaması", "KartBaslik"))
        self.metin = QPlainTextEdit()
        self.metin.setStyleSheet(f"font-size: 10.5pt; background: {R['gri_acik']};")
        mk.lay.addWidget(self.metin, 1)
        v.addWidget(mk, 1)

        bar = QHBoxLayout()
        yenile = buton("Yeniden Oluştur", "geri_yukle")
        yenile.clicked.connect(self.uret)
        bar.addWidget(yenile)
        bar.addStretch()
        kapat = buton("Kapat")
        kapat.clicked.connect(self.reject)
        kopya = buton("Açıklamayı Kopyala", "disa_aktar", "birincil")
        kopya.setMinimumWidth(190)
        kopya.clicked.connect(lambda: self._kopyala(self.metin.toPlainText(), "İlan metni"))
        for b in (kapat, kopya):
            b.setMinimumHeight(40)
            bar.addWidget(b)
        v.addLayout(bar)
        self.platform.currentIndexChanged.connect(self.uret)
        self._say()
        self.uret()

    def uret(self):
        self.metin.setPlainText(ilan_metni(self.a, self.g, self.platform.currentIndex(), self.c["fiyat"].isChecked(),
                                           self.c["iletisim"].isChecked(), self.c["eks"].isChecked(),
                                           self.c["don"].isChecked()))

    def _say(self):
        self.l_say.setText(f"{len(self.baslik.text())} / {BASLIK_SINIRI} karakter")

    def _kopyala(self, metin, ne):
        QGuiApplication.clipboard().setText(metin)
        bildirim(self, f"{ne} panoya kopyalandı. İlan sitesine yapıştırabilirsiniz (Ctrl+V).")
