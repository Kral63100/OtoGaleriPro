# -*- coding: utf-8 -*-
"""Araç detay penceresi: fotoğraf galerisi, özet, tüm bilgiler, finans ve sözleşmeler."""

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QShortcut, QKeySequence
from PySide6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QScrollArea, QTabWidget,
                               QVBoxLayout, QWidget)

from ..sabitler import BELGE, BELGE_TURLERI, DONANIM, EKS_DURUM, EKS_RENK, FIELDS, FMAP, PARCALAR, R, TEKNIK
from ..yardimci import arac_basligi, dosya_ac, gun_sayisi, maliyet, para, sayi, tarih
from .bilesenler import (EkspertizSema, FotoGaleri, Kart, Rozet, buton, durum_rozeti, etiket, plaka_rozeti,
                         renk_aciklamasi, soru, bildirim)
from .tema import ikon, ikon_pixmap


def alan_goster(a: dict, key: str) -> str:
    v = a.get(key)
    if v in (None, ""):
        return "—"
    kind = FMAP[key][2]
    if kind == "money":
        return para(v)
    if kind == "int":
        return sayi(v) + (" km" if key in ("km", "son_bakim_km") else "")
    if kind == "date":
        return tarih(v, "—")
    return str(v)


def bilgi_izgarasi(ciftler, sutun=3):
    w = QWidget()
    g = QGridLayout(w)
    g.setContentsMargins(4, 8, 4, 8)
    g.setHorizontalSpacing(28)
    g.setVerticalSpacing(14)
    for i, (et, deg) in enumerate(ciftler):
        v = QVBoxLayout()
        v.setSpacing(2)
        v.addWidget(etiket(et, "KucukSoluk"))
        d = etiket(deg if deg not in (None, "") else "—", "Deger", True)
        d.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(d)
        g.addLayout(v, i // sutun, i % sutun)
    for c in range(sutun):
        g.setColumnStretch(c, 1)
    return w


def _kaydirma(w):
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setWidget(w)
    return sc


class AracDetay(QDialog):
    def __init__(self, ana, aid):
        super().__init__(ana)
        self.ana, self.db, self.aid = ana, ana.db, aid
        self.setWindowTitle("Araç Detayı")
        self.resize(1360, 880)
        self.setMinimumSize(1100, 700)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(24, 20, 24, 20)
        self.icerik = None
        QShortcut(QKeySequence("Left"), self, lambda: self.galeri.git(-1))
        QShortcut(QKeySequence("Right"), self, lambda: self.galeri.git(1))
        self.yukle()

    def yukle(self):
        a = self.db.arac(self.aid)
        if not a:
            self.reject()
            return
        self.a = a
        self.setWindowTitle(f"{a['plaka']} — {arac_basligi(a)}")
        if self.icerik:
            self.icerik.deleteLater()
        self.icerik = QWidget()
        v = QVBoxLayout(self.icerik)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(18)
        self.lay.addWidget(self.icerik)

        ust = QHBoxLayout()
        ust.setSpacing(18)
        gk = Kart(bosluk=12)
        self.galeri = FotoGaleri(self.db.fotolar(self.aid))
        gk.lay.addWidget(self.galeri)
        ust.addWidget(gk, 3)
        ust.addWidget(self._ozet_karti(a))
        v.addLayout(ust, 5)

        tk = Kart(bosluk=14)
        sekme = QTabWidget()
        sekme.addTab(_kaydirma(bilgi_izgarasi([(FMAP[f[0]][1], alan_goster(a, f[0])) for f in FIELDS if f[3] == TEKNIK], 4)), "Teknik Özellikler")
        sekme.addTab(_kaydirma(bilgi_izgarasi([(FMAP[f[0]][1], alan_goster(a, f[0])) for f in FIELDS if f[3] == BELGE], 4)), "Belgeler && Durum")
        sekme.addTab(self._ekspertiz(a), "Ekspertiz")
        sekme.addTab(self._donanim(a), "Donanım")
        sekme.addTab(self._finans(a), "Alış • Satış • Kâr")
        sekme.addTab(self._sozlesmeler(), f"Sözleşmeler ({a.get('sozlesme_sayisi') or 0})")
        sekme.addTab(self._aciklama(a), "Açıklama && Notlar")
        tk.lay.addWidget(sekme)
        v.addWidget(tk, 4)

    # ── sağ özet kartı ──
    def _ozet_karti(self, a):
        k = Kart(bosluk=22)
        k.setFixedWidth(450)
        r = QHBoxLayout()
        r.addWidget(durum_rozeti(a["durum"]))
        g = gun_sayisi(a)
        if g is not None:
            r.addWidget(Rozet(f"{g} gün {'stokta' if a['durum'] != 'Satıldı' else 'sonra satıldı'}", R["soluk"], R["bg"], False))
        r.addStretch()
        r.addWidget(plaka_rozeti(a["plaka"]))
        k.lay.addLayout(r)
        k.lay.addSpacing(4)
        t = etiket(f"{a.get('marka') or ''} {a.get('model') or ''}", kelime_kaydir=True)
        t.setStyleSheet("font-size: 18pt; font-weight: 800;")
        k.lay.addWidget(t)
        if a.get("paket"):
            k.lay.addWidget(etiket(a["paket"], "Soluk"))
        satildi = a["durum"] == "Satıldı"
        f = etiket(para(a.get("satis_fiyati") if satildi else a.get("istenen_fiyat"), "Fiyat girilmedi"), "BuyukFiyat")
        if satildi:
            f.setStyleSheet(f"color: {R['soluk']};")
        k.lay.addWidget(f)
        if a.get("pazarlik_alt") and not satildi:
            k.lay.addWidget(etiket(f"Pazarlık alt sınırı: {para(a['pazarlik_alt'])}", "KucukSoluk"))

        izg = QGridLayout()
        izg.setSpacing(8)
        oz = [("takvim", "Model Yılı", a.get("model_yili")), ("hiz", "Kilometre", f"{sayi(a.get('km'))} km" if a.get("km") is not None else None),
              ("yakit", "Yakıt", a.get("yakit")), ("vites", "Vites", a.get("vites")),
              ("kasa", "Kasa", a.get("kasa_tipi")), ("renk", "Renk", a.get("renk")),
              ("motor", "Motor", " / ".join(x for x in [f"{a['motor_hacmi']} cc" if a.get("motor_hacmi") else "",
                                                       f"{a['motor_gucu']} hp" if a.get("motor_gucu") else ""] if x)),
              ("araba", "Çekiş", a.get("cekis"))]
        for i, (ik, et, deg) in enumerate(oz):
            fr = QFrame()
            fr.setStyleSheet(f"QFrame{{background:{R['gri_acik']}; border-radius:10px;}} QLabel{{background:transparent;}}")
            h = QHBoxLayout(fr)
            h.setContentsMargins(10, 8, 10, 8)
            il = QLabel()
            il.setPixmap(ikon_pixmap(ik, R["mavi"], 18))
            h.addWidget(il)
            vv = QVBoxLayout()
            vv.setSpacing(0)
            vv.addWidget(etiket(et, "KucukSoluk"))
            vv.addWidget(etiket(str(deg) if deg else "—", "Deger"))
            h.addLayout(vv, 1)
            izg.addWidget(fr, i // 2, i % 2)
        k.lay.addSpacing(6)
        k.lay.addLayout(izg)

        mal = maliyet(a)
        fiyat = a.get("satis_fiyati") if satildi else a.get("istenen_fiyat")
        fin = QFrame()
        fin.setStyleSheet(f"QFrame{{border:1px solid {R['kenar']}; border-radius:10px;}} QLabel{{border:none;}}")
        fh = QHBoxLayout(fin)
        fh.setContentsMargins(14, 10, 14, 10)
        for et, deg, renk in (("Toplam maliyet", para(mal, "—") if mal else "—", R["yazi"]),
                              ("Kâr" if satildi else "Beklenen kâr", para(fiyat - mal) if fiyat else "—",
                               (R["yesil"] if (fiyat or 0) - mal >= 0 else R["kirmizi"]) if fiyat else R["yazi"])):
            vv = QVBoxLayout()
            vv.setSpacing(0)
            vv.addWidget(etiket(et, "KucukSoluk"))
            l = QLabel(deg)
            l.setStyleSheet(f"font-size: 12pt; font-weight: 800; color: {renk};")
            vv.addWidget(l)
            fh.addLayout(vv, 1)
        k.lay.addSpacing(4)
        k.lay.addWidget(fin)
        k.lay.addStretch()

        b1 = buton("Düzenle", "duzenle", "birincil")
        b1.clicked.connect(self.duzenle)
        if satildi:
            b2 = buton("Satışı Geri Al", "geri_yukle")
            b2.clicked.connect(self.satis_geri)
        else:
            b2 = buton("Satış Yap", "etiket", "basari")
            b2.clicked.connect(self.satis)
        b3 = buton("Belgeler", "sozlesme")
        b3.setToolTip("Satış sözleşmesi, kapora belgesi, alış sözleşmesi, bilgi kartı")
        m = QMenu(b3)
        m.addAction(ikon("sozlesme"), "Satış Sözleşmesi", self.sozlesme)
        ak = m.addAction(ikon("cuzdan"), "Kapora Belgesi", lambda: self._belge("kapora"))
        ak.setEnabled(not satildi)
        m.addAction(ikon("takas"), "Alış Sözleşmesi (araç sahibinden)", lambda: self._belge("alis"))
        m.addSeparator()
        m.addAction(ikon("yazdir"), "Müşteri Bilgi Kartı", lambda: self.ana.bilgi_karti(self.aid, self))
        b3.setMenu(m)
        b4 = buton("İlan Metni", "etiket")
        b4.setToolTip("sahibinden.com / arabam.com / WhatsApp için hazır ilan metni")
        b4.clicked.connect(lambda: self.ana.ilan(self.aid, self))
        b5 = buton("Sil", "sil", "tehlike")
        b5.clicked.connect(self.sil)
        gg = QGridLayout()
        gg.setSpacing(8)
        gg.addWidget(b1, 0, 0)
        gg.addWidget(b2, 0, 1)
        gg.addWidget(b3, 1, 0)
        gg.addWidget(b4, 1, 1)
        gg.addWidget(b5, 2, 0, 1, 2)
        for b in (b1, b2, b3, b4, b5):
            b.setMinimumHeight(38)
        k.lay.addLayout(gg)
        return k

    # ── sekmeler ──
    def _ekspertiz(self, a):
        w = QWidget()
        h = QHBoxLayout(w)
        eks = json.loads(a.get("ekspertiz") or "{}")
        s = EkspertizSema(eks)
        s.setFixedSize(190, 290)
        h.addWidget(s)
        h.addSpacing(16)
        v = QVBoxLayout()
        g = QGridLayout()
        g.setVerticalSpacing(5)
        g.setHorizontalSpacing(18)
        for i, (k, et) in enumerate(PARCALAR.items()):
            d = eks.get(k, "Bilinmiyor")
            kutu = QLabel()
            kutu.setFixedSize(12, 12)
            kutu.setStyleSheet(f"background:{EKS_RENK[d]}; border-radius:3px;")
            r = QHBoxLayout()
            r.addWidget(kutu)
            r.addWidget(etiket(et))
            r.addStretch()
            r.addWidget(etiket(d, "Deger"))
            g.addLayout(r, i % 7, i // 7)
        v.addLayout(g)
        ozet = {d: sum(1 for k in PARCALAR if eks.get(k, "Bilinmiyor") == d) for d in EKS_DURUM}
        metin = ", ".join(f"{n} {d.lower()}" for d, n in ozet.items() if n and d != "Bilinmiyor")
        v.addSpacing(8)
        v.addWidget(etiket(f"Özet: {metin or 'ekspertiz bilgisi girilmemiş'}", "Deger"))
        v.addWidget(bilgi_izgarasi([(FMAP[k][1], alan_goster(a, k)) for k in ("eks_tarih", "eks_firma", "eks_not")] +
                                   [("Ağır Hasar", alan_goster(a, "agir_hasar")), ("Tramer", alan_goster(a, "tramer"))], 5))
        v.addStretch()
        h.addLayout(v, 1)
        return _kaydirma(w)

    def _donanim(self, a):
        w = QWidget()
        v = QVBoxLayout(w)
        don = set(json.loads(a.get("donanim") or "[]"))
        if not don:
            v.addWidget(etiket("Donanım bilgisi girilmemiş.", "Soluk"))
        for grup, liste in DONANIM.items():
            var = [d for d in liste if d in don]
            if not var:
                continue
            v.addWidget(etiket(f"{grup}  ({len(var)})", "KartBaslik"))
            g = QGridLayout()
            g.setVerticalSpacing(4)
            for i, d in enumerate(var):
                r = QHBoxLayout()
                il = QLabel()
                il.setPixmap(ikon_pixmap("satildi", R["yesil"], 14))
                r.addWidget(il)
                r.addWidget(etiket(d))
                r.addStretch()
                g.addLayout(r, i // 4, i % 4)
            v.addLayout(g)
            v.addSpacing(8)
        v.addStretch()
        return _kaydirma(w)

    def _finans(self, a):
        w = QWidget()
        v = QVBoxLayout(w)
        mal = maliyet(a)
        ciftler = [("Alış Tarihi", tarih(a.get("alis_tarihi"), "—")), ("Alış Fiyatı", para(a.get("alis_fiyati"))),
                   ("Noter / Devir", para(a.get("noter_masrafi"))), ("Diğer Masraflar", para(a.get("masraf_toplam"))),
                   ("TOPLAM MALİYET", para(mal) if mal else "—"), ("İstenen Fiyat", para(a.get("istenen_fiyat"))),
                   ("Kimden Alındı", a.get("satici_ad")), ("Satıcı Telefon", a.get("satici_tel"))]
        if a["durum"] == "Satıldı":
            kk = (a.get("satis_fiyati") or 0) - mal
            ciftler += [("Satış Tarihi", tarih(a.get("satis_tarihi"), "—")), ("Satış Fiyatı", para(a.get("satis_fiyati"))),
                        ("GERÇEKLEŞEN KÂR", para(kk)), ("Kâr Oranı", f"%{kk / mal * 100:.1f}" if mal else "—"),
                        ("Alıcı", a.get("alici_ad")), ("Alıcı Telefon", a.get("alici_tel")),
                        ("Ödeme Şekli", a.get("odeme_sekli")), ("Takas", a.get("takas_arac"))]
        v.addWidget(bilgi_izgarasi(ciftler, 4))
        ms = self.db.masraflar(self.aid)
        if ms:
            v.addWidget(etiket("Masraf Dökümü", "KartBaslik"))
            for m in ms:
                r = QHBoxLayout()
                r.addWidget(etiket(tarih(m["tarih"]), "KucukSoluk"))
                r.addSpacing(12)
                r.addWidget(etiket(m["aciklama"]))
                r.addStretch()
                r.addWidget(etiket(para(m["tutar"]), "Deger"))
                v.addLayout(r)
        v.addStretch()
        return _kaydirma(w)

    def _sozlesmeler(self):
        w = QWidget()
        v = QVBoxLayout(w)
        liste = self.db.sozlesmeler(self.aid)
        h = QHBoxLayout()
        if not liste:
            v.addWidget(etiket("Bu araç için henüz belge düzenlenmedi.", "Soluk"))
        for tur, et, ik in (("satis", "Satış Sözleşmesi", "sozlesme"), ("kapora", "Kapora Belgesi", "cuzdan"),
                            ("alis", "Alış Sözleşmesi", "takas")):
            b = buton(f"Yeni {et}", ik)
            b.clicked.connect(lambda _=None, t=tur: self._belge(t))
            b.setEnabled(not (tur == "kapora" and self.a["durum"] == "Satıldı"))
            h.addWidget(b)
        h.addStretch()
        v.addLayout(h)
        for s in liste:
            fr = QFrame()
            fr.setStyleSheet(f"QFrame{{border:1px solid {R['kenar']}; border-radius:10px;}} QLabel{{border:none;}}")
            h = QHBoxLayout(fr)
            h.setContentsMargins(14, 10, 14, 10)
            il = QLabel()
            il.setPixmap(ikon_pixmap("sozlesme", R["mavi"], 22))
            h.addWidget(il)
            vv = QVBoxLayout()
            vv.setSpacing(0)
            ad = BELGE_TURLERI.get(s.get("tur") or "satis", ("Belge",))[0]
            vv.addWidget(etiket(f"{ad}  •  No {s['no']}", "Deger"))
            vv.addWidget(etiket(f"{s['tarih']}  •  {s.get('alici') or '—'}  •  {para(s.get('bedel'))}", "KucukSoluk"))
            h.addLayout(vv, 1)
            ac = buton("Aç / Yazdır", "yazdir")
            ac.clicked.connect(lambda _=None, ss=s: self._sozlesme_ac(ss))
            h.addWidget(ac)
            if s.get("pdf") and Path(s["pdf"]).exists():
                pdf = buton("PDF", "pdf")
                pdf.clicked.connect(lambda _=None, p=s["pdf"]: dosya_ac(p))
                h.addWidget(pdf)
            v.addWidget(fr)
        v.addStretch()
        return _kaydirma(w)

    def _aciklama(self, a):
        w = QWidget()
        v = QVBoxLayout(w)
        for k in ("aciklama", "ic_not"):
            v.addWidget(etiket(FMAP[k][1], "KartBaslik"))
            l = etiket(a.get(k) or "—", kelime_kaydir=True)
            l.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            v.addWidget(l)
            v.addSpacing(10)
        v.addWidget(etiket(f"Kayıt: {(a.get('olusturma') or '—').replace('T', ' ')}   •   "
                           f"Son güncelleme: {(a.get('guncelleme') or '—').replace('T', ' ')}", "KucukSoluk"))
        v.addStretch()
        return _kaydirma(w)

    # ── işlemler ──
    def duzenle(self):
        if self.ana.duzenle(self.aid, self):
            self.yukle()

    def satis(self):
        if self.ana.satis(self.aid, self):
            self.yukle()

    def sozlesme(self):
        self.ana.sozlesme(self.aid, self)
        self.yukle()

    def _sozlesme_ac(self, s):
        self.ana.belge_ac(s, self)
        self.yukle()

    def _belge(self, tur):
        if tur == "kapora":
            self.ana.kapora(self.aid, self)
        else:
            self.ana.belge(tur, self.aid, self)
        self.yukle()

    def satis_geri(self):
        if soru(self, "Satışı geri al", "Araç tekrar “Tezgahta” durumuna alınacak; satış ve alıcı bilgileri silinecek. "
                                        "Düzenlenmiş sözleşmeler arşivde kalır.", "Geri Al"):
            self.db.guncelle(self.aid, {k: None for k in (
                "satis_fiyati", "satis_tarihi", "alici_ad", "alici_tel", "alici_tc", "alici_adres", "odeme_sekli",
                "takas_arac", "takas_bedeli", "kalan_odeme", "vade_tarihi", "teslim_tarihi")} | {"durum": "Tezgahta"})
            self.ana.veri_degisti()
            self.yukle()

    def sil(self):
        if self.ana.sil(self.aid, self):
            self.accept()
