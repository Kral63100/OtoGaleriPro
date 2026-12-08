# -*- coding: utf-8 -*-
"""Gösterge paneli: özet kartlar, aylık kâr grafiği, uyarılar, son hareketler."""

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from ..sabitler import R
from ..yardimci import AYLAR, arac_basligi, gun_sayisi, maliyet, para, tarih, uzun_tarih
from .araclar import sayfa_basligi
from .bilesenler import BarGrafik, Kart, StatKart, buton, etiket, kapak_pixmap, kapak_yolu
from .tema import ikon_pixmap


class _MiniSatir(QFrame):
    tiklandi = Signal(int)

    def __init__(self, aid, foto, baslik, alt, sag, sag_renk=None, ikon_ad=None, ikon_renk=None):
        super().__init__()
        self.aid = aid
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(f"_MiniSatir{{border-radius:10px;}} _MiniSatir:hover{{background:{R['gri_acik']};}}"
                           "QLabel{background:transparent;}")
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 7, 10, 7)
        h.setSpacing(12)
        f = QLabel()
        if ikon_ad:
            f.setFixedSize(38, 38)
            f.setAlignment(Qt.AlignmentFlag.AlignCenter)
            c = QColor(ikon_renk)
            f.setStyleSheet(f"background: rgba({c.red()},{c.green()},{c.blue()},0.12); border-radius: 10px;")
            f.setPixmap(ikon_pixmap(ikon_ad, ikon_renk, 18))
        else:
            f.setPixmap(kapak_pixmap(foto, 64, 44, 8))
        h.addWidget(f)
        v = QVBoxLayout()
        v.setSpacing(0)
        b = etiket(baslik, "Deger")
        v.addWidget(b)
        v.addWidget(etiket(alt, "KucukSoluk"))
        h.addLayout(v, 1)
        s = QLabel(sag)
        s.setStyleSheet(f"font-weight: 700; color: {sag_renk or R['yazi']};")
        h.addWidget(s)

    def mouseReleaseEvent(self, e):
        if self.aid:
            self.tiklandi.emit(self.aid)


class PanelSayfasi(QWidget):
    def __init__(self, ana):
        super().__init__()
        self.ana = ana
        self.setObjectName("Sayfa")
        dis = QVBoxLayout(self)
        dis.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        ic = QWidget()
        sc.setWidget(ic)
        dis.addWidget(sc)
        v = QVBoxLayout(ic)
        v.setContentsMargins(32, 28, 32, 28)
        v.setSpacing(20)

        yeni = buton("Yeni Araç", "arti", "birincil")
        yeni.setMinimumHeight(40)
        yeni.clicked.connect(ana.yeni_arac)
        self.baslik = sayfa_basligi("Gösterge Paneli", uzun_tarih(), yeni)
        v.addWidget(self.baslik)

        g = QGridLayout()
        g.setSpacing(18)
        self.k_stok = StatKart("araba", "Tezgahtaki Araç", R["mavi"])
        self.k_deger = StatKart("cuzdan", "Stok Maliyeti", R["camgobegi"])
        self.k_satis = StatKart("satildi", "Bu Ay Satılan", R["yesil"])
        self.k_kar = StatKart("yukari", "Bu Ay Kâr", R["mor"])
        self.k_gun = StatKart("saat", "Ort. Stokta Bekleme", R["turuncu"])
        for i, k in enumerate((self.k_stok, self.k_deger, self.k_satis, self.k_kar, self.k_gun)):
            g.addWidget(k, 0, i)
            g.setColumnStretch(i, 1)
        v.addLayout(g)

        orta = QHBoxLayout()
        orta.setSpacing(18)
        gk = Kart()
        bh = QHBoxLayout()
        bh.addWidget(etiket("Aylık Kâr", "KartBaslik"))
        bh.addStretch()
        self.l_toplam = etiket("", "KucukSoluk")
        bh.addWidget(self.l_toplam)
        gk.lay.addLayout(bh)
        gk.lay.addWidget(etiket("Son 6 ayda satılan araçlardan elde edilen kâr", "KucukSoluk"))
        self.grafik = BarGrafik()
        gk.lay.addWidget(self.grafik, 1)
        orta.addWidget(gk, 3)
        self.uyari_kart = Kart()
        self.uyari_kart.setMinimumWidth(380)
        uh = QHBoxLayout()
        uh.addWidget(etiket("Dikkat Gerektirenler", "KartBaslik"))
        uh.addStretch()
        self.l_uyari_sayi = QLabel()
        uh.addWidget(self.l_uyari_sayi)
        self.uyari_kart.lay.addLayout(uh)
        self.uyari_liste = QVBoxLayout()
        self.uyari_liste.setSpacing(2)
        self.uyari_kart.lay.addLayout(self.uyari_liste)
        self.uyari_kart.lay.addStretch()
        orta.addWidget(self.uyari_kart, 2)
        v.addLayout(orta)

        alt = QHBoxLayout()
        alt.setSpacing(18)
        self.son_eklenen = Kart()
        self.son_eklenen.lay.addWidget(etiket("Son Eklenen Araçlar", "KartBaslik"))
        self.l_eklenen = QVBoxLayout()
        self.l_eklenen.setSpacing(2)
        self.son_eklenen.lay.addLayout(self.l_eklenen)
        self.son_eklenen.lay.addStretch()
        self.son_satis = Kart()
        self.son_satis.lay.addWidget(etiket("Son Satışlar", "KartBaslik"))
        self.l_satis = QVBoxLayout()
        self.l_satis.setSpacing(2)
        self.son_satis.lay.addLayout(self.l_satis)
        self.son_satis.lay.addStretch()
        alt.addWidget(self.son_eklenen, 1)
        alt.addWidget(self.son_satis, 1)
        v.addLayout(alt)
        v.addStretch()

    @staticmethod
    def _temizle(lay):
        while lay.count():
            w = lay.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _satir(self, lay, *args, **kw):
        s = _MiniSatir(*args, **kw)
        s.tiklandi.connect(self.ana.detay)
        lay.addWidget(s)

    def yenile(self, araclar):
        bugun = date.today()
        self.baslik.alt.setText(f"{uzun_tarih()}  •  Hoş geldiniz, {self.ana.db.ayar('galeri_adi') or ''}")
        stok = [a for a in araclar if a["durum"] != "Satıldı"]
        sat = [a for a in araclar if a["durum"] == "Satıldı"]
        ay = bugun.strftime("%Y-%m")
        bu_ay = [a for a in sat if (a.get("satis_tarihi") or "").startswith(ay)]
        k = lambda l: sum((a.get("satis_fiyati") or 0) - maliyet(a) for a in l)
        tez = sum(1 for a in stok if a["durum"] == "Tezgahta")
        kap = sum(1 for a in stok if a["durum"] == "Kaporalı")
        ser = sum(1 for a in stok if a["durum"] == "Serviste / Hazırlıkta")
        self.k_stok.ayarla(tez, f"{kap} kaporalı  •  {ser} serviste")
        self.k_deger.ayarla(para(sum(maliyet(a) for a in stok), "0 ₺"),
                            f"Satış değeri: {para(sum(a.get('istenen_fiyat') or 0 for a in stok), '0 ₺')}")
        self.k_satis.ayarla(len(bu_ay), f"Ciro: {para(sum(a.get('satis_fiyati') or 0 for a in bu_ay), '0 ₺')}")
        kk = k(bu_ay)
        self.k_kar.ayarla(para(kk, "0 ₺"), f"Toplam kâr: {para(k(sat), '0 ₺')}",
                          R["yesil"] if kk > 0 else (R["kirmizi"] if kk < 0 else None))
        gunler = [(gun_sayisi(a), a) for a in stok if gun_sayisi(a) is not None]
        if gunler:
            ort = sum(g for g, _ in gunler) / len(gunler)
            en = max(gunler, key=lambda x: x[0])
            self.k_gun.ayarla(f"{ort:.0f} gün", f"En uzun: {en[0]} gün ({en[1]['plaka']})")
        else:
            self.k_gun.ayarla("—", "")

        # grafik: son 6 ay
        veri = []
        for i in range(5, -1, -1):
            yil, ayno = bugun.year, bugun.month - i
            while ayno <= 0:
                ayno += 12
                yil -= 1
            anahtar = f"{yil}-{ayno:02d}"
            l = [a for a in sat if (a.get("satis_tarihi") or "").startswith(anahtar)]
            veri.append((AYLAR[ayno - 1][:3], k(l), len(l)))
        self.grafik.ayarla(veri)
        self.l_toplam.setText(f"6 ay toplamı: {para(sum(v for _, v, _ in veri), '0 ₺')}")

        # uyarılar
        self._temizle(self.uyari_liste)
        uyarilar = []
        for a in stok:
            for key, ad in (("muayene_bitis", "Muayene"), ("sigorta_bitis", "Trafik sigortası"), ("kasko_bitis", "Kasko")):
                if a.get(key):
                    try:
                        kalan = (date.fromisoformat(a[key]) - bugun).days
                    except ValueError:
                        continue
                    if kalan <= 30:
                        metin = f"{ad} {'süresi geçti' if kalan < 0 else f'{kalan} gün içinde bitiyor'}"
                        uyarilar.append((0 if kalan < 0 else 1, a, metin, tarih(a[key]), R["kirmizi"] if kalan < 0 else R["turuncu"], "uyari"))
            g = gun_sayisi(a)
            if g is not None and g >= 60:
                uyarilar.append((2, a, f"{g} gündür stokta bekliyor", "", R["mor"], "saat"))
            if not a.get("foto_sayisi"):
                uyarilar.append((3, a, "Fotoğraf eklenmemiş", "", R["soluk"], "resim"))
            if not a.get("istenen_fiyat"):
                uyarilar.append((3, a, "Satış fiyatı girilmemiş", "", R["soluk"], "etiket"))
        uyarilar.sort(key=lambda x: x[0])
        for _, a, metin, sag, renk, ik in uyarilar[:7]:
            self._satir(self.uyari_liste, a["id"], None, f"{a['plaka']} — {arac_basligi(a, False)}", metin, sag, renk,
                        ikon_ad=ik, ikon_renk=renk)
        if not uyarilar:
            self.uyari_liste.addWidget(etiket("✓  Her şey yolunda. Bekleyen uyarı yok.", "Soluk"))
        n = len(uyarilar)
        self.l_uyari_sayi.setText(str(n) if n else "")
        self.l_uyari_sayi.setStyleSheet(f"background:{R['kirmizi_acik']}; color:{R['kirmizi']}; border-radius:9px;"
                                        "padding:2px 9px; font-weight:700;" if n else "")

        self._temizle(self.l_eklenen)
        for a in sorted(stok, key=lambda x: x["id"], reverse=True)[:5]:
            self._satir(self.l_eklenen, a["id"], kapak_yolu(a.get("kapak")), arac_basligi(a),
                        f"{a['plaka']}  •  {tarih((a.get('olusturma') or '')[:10])}", para(a.get("istenen_fiyat")), R["mavi"])
        if not stok:
            self.l_eklenen.addWidget(etiket("Henüz araç eklenmedi.", "Soluk"))
        self._temizle(self.l_satis)
        for a in sorted(sat, key=lambda x: x.get("satis_tarihi") or "", reverse=True)[:5]:
            kr = (a.get("satis_fiyati") or 0) - maliyet(a)
            self._satir(self.l_satis, a["id"], kapak_yolu(a.get("kapak")), arac_basligi(a),
                        f"{a.get('alici_ad') or 'Alıcı yok'}  •  {tarih(a.get('satis_tarihi'))}",
                        ("+" if kr >= 0 else "") + para(kr), R["yesil"] if kr >= 0 else R["kirmizi"])
        if not sat:
            self.l_satis.addWidget(etiket("Henüz satış yapılmadı.", "Soluk"))
