# -*- coding: utf-8 -*-
"""Belge üretimi: Satış / Kapora / Alış sözleşmeleri ve Müşteri Bilgi Kartı (HTML → yazdır / PDF)."""

import html
import json
from datetime import date

from PySide6.QtCore import QMarginsF, QSizeF
from PySide6.QtGui import QFont, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter

from .sabitler import (APP_NAME, DONANIM, EKS_RENK, FMAP, FOTO, PARCALAR, VARSAYILAN_ALIS_MADDELERI,
                       VARSAYILAN_KAPORA_MADDELERI, VARSAYILAN_SOZLESME_MADDELERI)
from .yardimci import arac_basligi, para, para_yaziyla, sayi, tarih

e = lambda v: html.escape(str(v if v not in (None, "") else "—"))

KOYU = "#0f2a5f"
CIZGI = "#c7d0dc"


def _baslik(no, metin):
    return (f'<p style="margin-top:12px; margin-bottom:4px; font-size:10.5pt; font-weight:bold; color:{KOYU};">'
            f'{no}. {metin}</p>')


def _tablo(satirlar, sutun=4, etiket_genislik=None):
    """satirlar: [(etiket, değer), ...] → sutun/2 çift yan yana."""
    cift = sutun // 2
    h = f'<table width="100%" cellspacing="0" cellpadding="5" style="border-collapse:collapse;">'
    for i in range(0, len(satirlar), cift):
        h += "<tr>"
        for et, deg in satirlar[i:i + cift]:
            h += (f'<td width="{etiket_genislik or (18 if cift == 2 else 30)}%" bgcolor="#f1f5f9" '
                  f'style="border:1px solid {CIZGI}; color:#475569; font-size:8.5pt;">{html.escape(et)}</td>'
                  f'<td style="border:1px solid {CIZGI}; font-weight:600;">{deg}</td>')
        h += "</tr>"
    return h + "</table>"


def _logo_olcu(g: dict, yuk: int = 62, maks_gen: int = 190):
    uri, (w, h) = g["_logo"]
    gen = int(yuk * w / max(h, 1))
    if gen > maks_gen:
        gen, yuk = maks_gen, int(maks_gen * h / max(w, 1))
    return uri, gen, yuk


def logo_img_gen(g: dict) -> int:
    return _logo_olcu(g)[1] if g.get("_logo") else 0


def logo_img(g: dict) -> str:
    """Belge başlığı için logo <img> etiketi (logo yoksa boş)."""
    if not g.get("_logo"):
        return ""
    uri, gen, yuk = _logo_olcu(g)
    return f'<img src="{uri}" width="{gen}" height="{yuk}">'


def galeri_unvani(g: dict) -> str:
    return g.get("galeri_unvan") or g.get("galeri_adi") or "GALERİ"


def _ust_bilgi(g: dict, no_etiket: str, s: dict, baslik: str, alt: str) -> str:
    unvan = galeri_unvani(g)
    alt_bilgi = " • ".join(x for x in [g.get("galeri_adres"), g.get("galeri_tel"), g.get("galeri_eposta")] if x)
    resmi = " • ".join(x for x in [
        f"V.D.: {g['galeri_vd']}" if g.get("galeri_vd") else "",
        f"V.No: {g['galeri_vno']}" if g.get("galeri_vno") else "",
        f"MERSİS: {g['galeri_mersis']}" if g.get("galeri_mersis") else "",
        f"Yetki Belgesi: {g['galeri_yetki_no']}" if g.get("galeri_yetki_no") else ""] if x)
    logo = (f'<td width="{logo_img_gen(g) + 14}" valign="middle">{logo_img(g)}</td>') if g.get("_logo") else ""
    return f"""<html><body style="font-size:9pt; color:#0f172a;">
<table width="100%" cellspacing="0" cellpadding="0"><tr>{logo}
<td valign="middle"><span style="font-size:15pt; font-weight:bold; color:{KOYU};">{html.escape(g.get('galeri_adi') or unvan)}</span><br>
<span style="font-size:8pt; color:#475569;">{html.escape(unvan if g.get('galeri_unvan') else '')}</span><br>
<span style="font-size:8pt; color:#475569;">{html.escape(alt_bilgi)}</span><br>
<span style="font-size:8pt; color:#475569;">{html.escape(resmi)}</span></td>
<td width="150" align="right" valign="middle" style="font-size:9pt; white-space:nowrap;">
<span style="color:#475569;">{html.escape(no_etiket)}</span><br><span style="font-size:13pt; font-weight:bold; color:{KOYU};">{e(s.get('no'))}</span><br>
<span style="color:#475569;">Tarih:</span> <b>{e(s.get('tarih'))}</b></td></tr></table>
<hr style="height:2px; background-color:{KOYU}; border:none;">
<p align="center" style="font-size:14pt; font-weight:bold; margin-top:8px; margin-bottom:2px; color:{KOYU};">{html.escape(baslik)}</p>
<p align="center" style="font-size:8pt; color:#64748b; margin-top:0;">{html.escape(alt)}</p>
"""


def _galeri_satirlari(g):
    return [("Unvan", galeri_unvani(g)), ("Yetkili", g.get("galeri_yetkili")),
            ("Vergi D. / No", " / ".join(x for x in [g.get("galeri_vd"), g.get("galeri_vno")] if x)),
            ("Telefon", g.get("galeri_tel")), ("Adres", g.get("galeri_adres"))]


def _kisi_satirlari(ad, tc, tel, adres, iban=None):
    r = [("Ad Soyad / Unvan", ad), ("TC Kimlik / Vergi No", tc), ("Telefon", tel), ("Adres", adres)]
    if iban is not None:
        r.append(("IBAN", iban))
    return r


def _taraflar(sol_baslik, sol, sag_baslik, sag):
    def hucre(liste):
        return "<br>".join(f'<span style="color:#64748b; font-size:8pt;">{html.escape(k)}:</span> <b>{e(v)}</b>'
                           for k, v in liste if k)
    return (f'<table width="100%" cellspacing="0" cellpadding="5" style="border-collapse:collapse;">'
            f'<tr><td width="50%" bgcolor="{KOYU}" style="color:white; font-weight:bold; border:1px solid {KOYU};">{sol_baslik}</td>'
            f'<td width="50%" bgcolor="{KOYU}" style="color:white; font-weight:bold; border:1px solid {KOYU};">{sag_baslik}</td></tr>'
            f'<tr><td valign="top" style="border:1px solid {CIZGI};">{hucre(sol)}</td>'
            f'<td valign="top" style="border:1px solid {CIZGI};">{hucre(sag)}</td></tr></table>')


def _arac_tablosu(a, km):
    return _tablo([
        ("Plaka", f"<b>{e(a.get('plaka'))}</b>"), ("Marka", e(a.get("marka"))),
        ("Model / Paket", e(" ".join(x for x in [a.get("model"), a.get("paket")] if x))),
        ("Model Yılı", e(a.get("model_yili"))),
        ("Şasi No", e(a.get("sasi_no"))), ("Motor No", e(a.get("motor_no"))),
        ("Renk", e(a.get("renk"))), ("Kasa Tipi", e(a.get("kasa_tipi"))),
        ("Yakıt", e(a.get("yakit"))), ("Vites", e(a.get("vites"))),
        ("Motor Hacmi / Gücü", e(" / ".join(x for x in [
            f"{a['motor_hacmi']} cc" if a.get("motor_hacmi") else "",
            f"{a['motor_gucu']} hp" if a.get("motor_gucu") else ""] if x))),
        ("Kilometre (Teslimde)", e(sayi(km) + " km" if km else None)),
        ("Ruhsat Sahibi", e(a.get("ruhsat_sahibi"))), ("Anahtar Sayısı", e(a.get("anahtar"))),
    ])


def _hasar_bolumu(a, eks_dahil=True):
    eks = json.loads(a.get("ekspertiz") or "{}")
    kusurlu = [(PARCALAR[k], v) for k, v in eks.items() if k in PARCALAR and v not in ("Orijinal", "Bilinmiyor")]
    bilinmeyen = all(eks.get(k, "Bilinmiyor") == "Bilinmiyor" for k in PARCALAR)
    h = _tablo([("Ağır Hasar Kaydı", e(a.get("agir_hasar") or "Hayır")),
                ("TRAMER Kaydı", e(para(a.get("tramer"), "Yok"))),
                ("Ekspertiz Firması", e(a.get("eks_firma"))), ("Ekspertiz Tarihi", e(tarih(a.get("eks_tarih"), "—")))])
    if eks_dahil:
        if bilinmeyen:
            metin = "Boya / değişen bilgisi ekspertiz raporunda belirtildiği gibidir."
        elif not kusurlu:
            metin = "Ekspertiz kaydına göre araçta boyalı veya değişen parça bulunmamaktadır."
        else:
            metin = "Boyalı / değişen parçalar: " + ", ".join(
                f'{html.escape(p)} (<span style="color:{EKS_RENK[d]};"><b>{html.escape(d)}</b></span>)' for p, d in kusurlu)
        h += f'<p style="margin-top:4px;">{metin}</p>'
        if a.get("eks_not"):
            h += f'<p style="margin-top:2px; color:#475569;">Not: {e(a.get("eks_not"))}</p>'
    return h


def _bedel_kutusu(etiket, tutar):
    return (f'<table width="100%" cellspacing="0" cellpadding="6" style="border-collapse:collapse;">'
            f'<tr><td width="30%" bgcolor="#eef2ff" style="border:1px solid {CIZGI}; font-weight:bold;">{html.escape(etiket)}</td>'
            f'<td bgcolor="#eef2ff" style="border:1px solid {CIZGI};"><span style="font-size:12pt; font-weight:bold; color:{KOYU};">'
            f'{e(para(tutar))}</span><br><span style="font-size:8pt; color:#475569;">Yazıyla: {e(para_yaziyla(tutar))}</span></td></tr></table>')


def _maddeler(no, sablon, yerine):
    h = _baslik(no, "GENEL ŞARTLAR")
    h += '<table width="100%" cellspacing="0" cellpadding="2">'
    for i, m in enumerate([m.strip() for m in sablon.strip().splitlines() if m.strip()], 1):
        for k, v in yerine.items():
            m = m.replace(k, v)
        h += (f'<tr><td width="7%" valign="top" style="white-space:nowrap;"><b>{no}.{i}</b></td>'
              f'<td style="text-align:justify;">{html.escape(m)}</td></tr>')
    return h + "</table>"


def _ozel_sartlar(no, metin):
    if not (metin or "").strip():
        return ""
    return (_baslik(no, "ÖZEL ŞARTLAR") + '<p style="text-align:justify;">' +
            "<br>".join(html.escape(x) for x in metin.strip().splitlines()) + "</p>")


def _imzalar(s, sol_baslik, sol_ad, sol_alt, sol_imza, sag_baslik, sag_ad, sag_alt, sag_imza, belge="sözleşme"):
    return f"""<p style="margin-top:14px;">İşbu {belge} {e(s.get('tarih'))} tarihinde taraflarca okunup kabul edilerek imzalanmıştır.</p>
<table width="100%" cellspacing="0" cellpadding="8" style="margin-top:6px;"><tr>
<td width="50%" align="center" style="border:1px solid {CIZGI};"><b>{sol_baslik}</b><br>{e(sol_ad)}<br>
<span style="color:#64748b; font-size:8pt;">{html.escape(sol_alt or '')}</span><br><br><br><br>
<span style="color:#94a3b8; font-size:8pt;">{sol_imza}</span></td>
<td width="50%" align="center" style="border:1px solid {CIZGI};"><b>{sag_baslik}</b><br>{e(sag_ad)}<br>
<span style="color:#64748b; font-size:8pt;">{html.escape(sag_alt or '')}</span><br><br><br><br>
<span style="color:#94a3b8; font-size:8pt;">{sag_imza}</span></td></tr></table>"""


def _alt_not(s, ad):
    return (f'<p align="center" style="font-size:7pt; color:#94a3b8; margin-top:10px;">{html.escape(ad)} No '
            f'{e(s.get("no"))} • {APP_NAME} ile düzenlenmiştir.</p></body></html>')


def _yerine(g, s, karsi):
    return {"{mahkeme}": s.get("mahkeme") or "Satıcının bulunduğu yer", "{nusha}": str(s.get("nusha") or 2),
            "{satici}": galeri_unvani(g), "{alici}": karsi or "ALICI"}


# ── 1) Satış sözleşmesi ───────────────────────────────────────────────
def sozlesme_html(g: dict, a: dict, s: dict, sablon: str = None) -> str:
    """g: galeri bilgileri, a: araç kaydı, s: sözleşme formu değerleri."""
    sablon = sablon or VARSAYILAN_SOZLESME_MADDELERI
    bedel = s.get("satis_fiyati") or 0
    kapora = s.get("kapora") or 0
    takas = s.get("takas_bedeli") or 0
    kalan = s.get("kalan_odeme") or 0
    pesin = max(bedel - kapora - takas - kalan, 0)
    km = s.get("teslim_km") or a.get("km")

    h = _ust_bilgi(g, "Sözleşme No", s, "İKİNCİ EL MOTORLU KARA TAŞITI SATIŞ SÖZLEŞMESİ",
                   f"{a.get('plaka') or ''} plakalı {arac_basligi(a)}")
    h += _baslik(1, "TARAFLAR")
    h += _taraflar("SATICI", _galeri_satirlari(g), "ALICI",
                   _kisi_satirlari(s.get("alici_ad"), s.get("alici_tc"), s.get("alici_tel"), s.get("alici_adres")))
    h += _baslik(2, "SATIŞA KONU ARAÇ") + _arac_tablosu(a, km)
    h += _baslik(3, "HASAR VE EKSPERTİZ BEYANI") + _hasar_bolumu(a, s.get("eks_dahil", True))
    h += _baslik(4, "SATIŞ BEDELİ VE ÖDEME") + _bedel_kutusu("SATIŞ BEDELİ", bedel)
    h += _tablo([("Ödeme Şekli", e(s.get("odeme_sekli"))), ("Alınan Kapora", e(para(kapora or None))),
                 ("Takas Aracı", e(s.get("takas_arac"))), ("Takas Bedeli", e(para(takas or None))),
                 ("Peşin Ödenen", e(para(pesin or None))), ("Kalan Tutar", e(para(kalan or None))),
                 ("Kalan Ödeme Vadesi", e(s.get("vade_tarihi"))), ("IBAN", e(g.get("galeri_iban")))])
    h += _baslik(5, "TESLİM")
    h += (f'<p>Araç; ruhsatı, {e(a.get("anahtar") or "2")} adet anahtarı ve ekspertiz raporu ile birlikte '
          f'<b>{e(s.get("teslim_tarihi"))}</b> tarihinde, <b>{e(sayi(km))} km</b>\'de ALICI\'ya '
          f'teslim edilecektir / edilmiştir.</p>')
    h += _maddeler(6, sablon, _yerine(g, s, s.get("alici_ad")))
    h += _ozel_sartlar(7, s.get("ozel_sartlar"))
    h += _imzalar(s, "SATICI", galeri_unvani(g), g.get("galeri_yetkili"), "Kaşe / İmza",
                  "ALICI", s.get("alici_ad"), f"TC: {s.get('alici_tc') or '—'}", "İmza")
    return h + _alt_not(s, "Sözleşme")


# ── 2) Kapora (ön satış) belgesi ──────────────────────────────────────
def kapora_html(g: dict, a: dict, s: dict, sablon: str = None) -> str:
    sablon = sablon or VARSAYILAN_KAPORA_MADDELERI
    bedel = s.get("satis_fiyati") or 0
    kapora = s.get("kapora") or 0
    h = _ust_bilgi(g, "Belge No", s, "KAPORA (BAĞLANMA PARASI) VE ÖN SATIŞ BELGESİ",
                   f"{a.get('plaka') or ''} plakalı {arac_basligi(a)}")
    h += _baslik(1, "TARAFLAR")
    h += _taraflar("SATICI (GALERİ)", _galeri_satirlari(g), "ALICI",
                   _kisi_satirlari(s.get("alici_ad"), s.get("alici_tc"), s.get("alici_tel"), s.get("alici_adres")))
    h += _baslik(2, "SATIŞA KONU ARAÇ") + _arac_tablosu(a, s.get("km") or a.get("km"))
    h += _baslik(3, "HASAR BEYANI") + _hasar_bolumu(a, s.get("eks_dahil", True))
    h += _baslik(4, "KAPORA VE SATIŞ BEDELİ") + _bedel_kutusu("ALINAN KAPORA", kapora)
    h += _tablo([("Kapora Ödeme Şekli", e(s.get("kapora_odeme"))), ("Kapora Tarihi", e(s.get("tarih"))),
                 ("Anlaşılan Satış Bedeli", f"<b>{e(para(bedel or None))}</b>"),
                 ("Kalan Tutar", f"<b>{e(para(max(bedel - kapora, 0) or None))}</b>"),
                 ("Son Geçerlilik Tarihi", f"<b>{e(s.get('son_tarih'))}</b>"), ("IBAN", e(g.get("galeri_iban")))])
    if bedel:
        h += f'<p style="margin-top:4px; color:#475569;">Satış bedeli yazıyla: {e(para_yaziyla(bedel))}</p>'
    h += _maddeler(5, sablon, _yerine(g, s, s.get("alici_ad")))
    h += _ozel_sartlar(6, s.get("ozel_sartlar"))
    h += _imzalar(s, "SATICI (KAPORAYI ALAN)", galeri_unvani(g), g.get("galeri_yetkili"), "Kaşe / İmza",
                  "ALICI (KAPORAYI VEREN)", s.get("alici_ad"), f"TC: {s.get('alici_tc') or '—'}", "İmza", "belge")
    return h + _alt_not(s, "Kapora Belgesi")


# ── 3) Alış sözleşmesi (galerinin araç satın alması) ──────────────────
def alis_html(g: dict, a: dict, s: dict, sablon: str = None) -> str:
    sablon = sablon or VARSAYILAN_ALIS_MADDELERI
    bedel = s.get("alis_fiyati") or 0
    km = s.get("teslim_km") or a.get("km")
    h = _ust_bilgi(g, "Sözleşme No", s, "İKİNCİ EL MOTORLU KARA TAŞITI ALIŞ SÖZLEŞMESİ",
                   f"{a.get('plaka') or ''} plakalı {arac_basligi(a)}")
    h += _baslik(1, "TARAFLAR")
    h += _taraflar("SATICI (ARAÇ SAHİBİ)",
                   _kisi_satirlari(s.get("satici_ad"), s.get("satici_tc"), s.get("satici_tel"), s.get("satici_adres"),
                                   s.get("satici_iban") or ""),
                   "ALICI (GALERİ)", _galeri_satirlari(g))
    h += _baslik(2, "SATIN ALINAN ARAÇ") + _arac_tablosu(a, km)
    h += _baslik(3, "SATICININ HASAR VE DURUM BEYANI") + _hasar_bolumu(a, s.get("eks_dahil", True))
    h += _tablo([("Rehin / Haciz", e(s.get("rehin") or a.get("rehin") or "Yok")),
                 ("Kilometre Beyanı", e(sayi(km) + " km" if km else None))])
    h += _baslik(4, "ALIŞ BEDELİ VE ÖDEME") + _bedel_kutusu("ALIŞ BEDELİ", bedel)
    h += _tablo([("Ödeme Şekli", e(s.get("alis_odeme"))), ("Ödeme Tarihi", e(s.get("odeme_tarihi"))),
                 ("Ödenecek IBAN", e(s.get("satici_iban"))), ("Teslim Tarihi", e(s.get("teslim_tarihi")))])
    h += _baslik(5, "TESLİM VE BELGELER")
    h += (f'<p>SATICI aracı; ruhsatı, {e(a.get("anahtar") or "2")} adet anahtarı ve varsa servis / bakım kayıtları ile birlikte '
          f'<b>{e(s.get("teslim_tarihi"))}</b> tarihinde, <b>{e(sayi(km))} km</b>\'de ALICI\'ya teslim eder / etmiştir.</p>')
    h += _maddeler(6, sablon, {**_yerine(g, s, galeri_unvani(g)), "{satici}": s.get("satici_ad") or "SATICI"})
    h += _ozel_sartlar(7, s.get("ozel_sartlar"))
    h += _imzalar(s, "SATICI (ARAÇ SAHİBİ)", s.get("satici_ad"), f"TC: {s.get('satici_tc') or '—'}", "İmza",
                  "ALICI (GALERİ)", galeri_unvani(g), g.get("galeri_yetkili"), "Kaşe / İmza")
    return h + _alt_not(s, "Sözleşme")


BELGE_HTML = {"satis": sozlesme_html, "kapora": kapora_html, "alis": alis_html}


def bilgi_karti_html(g: dict, a: dict, fotolar, alan_goster) -> str:
    """Müşteriye verilen tanıtım sayfası (alış fiyatı vb. iç bilgiler yer almaz)."""
    eks = json.loads(a.get("ekspertiz") or "{}")
    don = set(json.loads(a.get("donanim") or "[]"))
    iletisim = " • ".join(x for x in [g.get("galeri_tel"), g.get("galeri_adres"), g.get("galeri_web")] if x)
    fiyat = para(a.get("istenen_fiyat"), "Fiyat için arayınız")
    h = f"""<html><body style="font-size:9.5pt; color:#0f172a;">
<table width="100%"><tr>{('<td valign="middle" style="padding-right:12px;">' + logo_img(g) + '</td>') if g.get('_logo') else ''}<td valign="middle"><span style="font-size:15pt; font-weight:bold; color:{KOYU};">{html.escape(g.get('galeri_adi') or '')}</span><br>
<span style="font-size:8pt; color:#64748b;">{html.escape(iletisim)}</span></td>
<td align="right" valign="middle" style="color:#64748b;">{date.today():%d.%m.%Y}</td></tr></table>
<hr style="height:2px; background-color:#2563eb; border:none;">
<p style="font-size:17pt; font-weight:bold; margin-bottom:0;">{html.escape(arac_basligi(a))}</p>
<p style="font-size:20pt; font-weight:bold; color:#2563eb; margin-top:2px;">{html.escape(fiyat)}</p>"""
    if fotolar:
        h += '<table cellspacing="4" cellpadding="0"><tr>'
        ilk = (FOTO / fotolar[0]).as_uri()
        h += f'<td rowspan="2"><img src="{ilk}" width="400"></td>'
        diger = fotolar[1:5]
        for i, d in enumerate(diger):
            if i == 2:
                h += "</tr><tr>"
            h += f'<td><img src="{(FOTO / d).as_uri()}" width="195"></td>'
        h += "</tr></table>"
    keys = ["model_yili", "km", "kasa_tipi", "renk", "yakit", "vites", "motor_hacmi", "motor_gucu", "cekis",
            "agir_hasar", "tramer", "garanti", "servis_bakimli", "muayene_bitis", "takas", "kredi", "kimden_tip"]
    satir = [(FMAP[k][1], html.escape(alan_goster(a, k))) for k in keys if a.get(k) not in (None, "")]
    h += _baslik("•", "ARAÇ BİLGİLERİ").replace("•. ", "") + _tablo(satir)
    h += _baslik("•", "EKSPERTİZ").replace("•. ", "")
    h += '<table width="100%" cellspacing="0" cellpadding="3"><tr>'
    for i, (k, et) in enumerate(PARCALAR.items()):
        if i and i % 3 == 0:
            h += "</tr><tr>"
        d = eks.get(k, "Bilinmiyor")
        h += (f'<td width="33%"><span style="color:{EKS_RENK[d]}; font-size:11pt;">■</span> '
              f'{html.escape(et)}: <b>{html.escape(d)}</b></td>')
    h += "</tr></table>"
    if don:
        h += _baslik("•", "DONANIM").replace("•. ", "")
        for grup, liste in DONANIM.items():
            var = [d for d in liste if d in don]
            if var:
                h += f'<p style="margin:2px 0;"><b>{html.escape(grup)}:</b> {html.escape(", ".join(var))}</p>'
    if a.get("aciklama"):
        h += _baslik("•", "AÇIKLAMA").replace("•. ", "")
        h += "<p>" + "<br>".join(html.escape(x) for x in a["aciklama"].splitlines()) + "</p>"
    return h + "</body></html>"


# ── Yazdırma / PDF ────────────────────────────────────────────────────
def belge(html_metin: str) -> QTextDocument:
    d = QTextDocument()
    f = QFont("Segoe UI")
    f.setPointSizeF(9)
    d.setDefaultFont(f)
    d.setHtml(html_metin)
    return d


def yazici(pdf_yolu=None) -> QPrinter:
    p = QPrinter(QPrinter.PrinterMode.HighResolution)
    p.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    p.setPageMargins(QMarginsF(14, 12, 14, 12), QPageLayout.Unit.Millimeter)
    if pdf_yolu:
        p.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        p.setOutputFileName(str(pdf_yolu))
    return p


def pdf_kaydet(html_metin: str, yol):
    belge(html_metin).print_(yazici(yol))
