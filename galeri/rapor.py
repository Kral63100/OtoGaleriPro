# -*- coding: utf-8 -*-
"""Dönemsel rapor hesapları ve Excel (.xlsx) çıktısı (muhasebeci için)."""

from datetime import date, datetime, timedelta

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .sabitler import APP_NAME
from .yardimci import AYLAR, arac_basligi, gun_sayisi, maliyet

DONEMLER = ["Bu Ay", "Geçen Ay", "Son 3 Ay", "Bu Yıl", "Geçen Yıl", "Tüm Zamanlar", "Özel Aralık"]


def donem_araligi(i: int, bugun: date = None):
    """(başlangıç, bitiş) ISO tarihleri; 'Tüm Zamanlar' için (None, None)."""
    b = bugun or date.today()
    ay_basi = b.replace(day=1)
    if i == 0:
        return ay_basi, b
    if i == 1:
        son = ay_basi - timedelta(days=1)
        return son.replace(day=1), son
    if i == 2:
        y, m = b.year, b.month - 2
        if m <= 0:
            y, m = y - 1, m + 12
        return date(y, m, 1), b
    if i == 3:
        return date(b.year, 1, 1), b
    if i == 4:
        return date(b.year - 1, 1, 1), date(b.year - 1, 12, 31)
    return None, None


def _icinde(iso, bas, bit):
    if not iso:
        return False
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return False
    return (bas is None or d >= bas) and (bit is None or d <= bit)


def hesapla(araclar, masraflar, bas, bit) -> dict:
    satilan = [a for a in araclar if a["durum"] == "Satıldı" and _icinde(a.get("satis_tarihi"), bas, bit)]
    alinan = [a for a in araclar if _icinde(a.get("alis_tarihi") or (a.get("olusturma") or "")[:10], bas, bit)]
    stok = [a for a in araclar if a["durum"] != "Satıldı"]
    mas = [m for m in masraflar if _icinde(m.get("tarih"), bas, bit)]
    ciro = sum(a.get("satis_fiyati") or 0 for a in satilan)
    mal = sum(maliyet(a) for a in satilan)
    gunler = [gun_sayisi(a) for a in satilan if gun_sayisi(a) is not None]
    aylik = {}
    for a in satilan:
        k = a["satis_tarihi"][:7]
        x = aylik.setdefault(k, [0, 0.0, 0.0])
        x[0] += 1
        x[1] += a.get("satis_fiyati") or 0
        x[2] += (a.get("satis_fiyati") or 0) - maliyet(a)
    return {
        "satilan": sorted(satilan, key=lambda a: a.get("satis_tarihi") or ""),
        "alinan": sorted(alinan, key=lambda a: a.get("alis_tarihi") or ""),
        "stok": stok, "masraflar": mas,
        "adet": len(satilan), "ciro": ciro, "maliyet": mal, "kar": ciro - mal,
        "ort_kar": (ciro - mal) / len(satilan) if satilan else 0,
        "ort_gun": sum(gunler) / len(gunler) if gunler else None,
        "alis_adet": len(alinan), "alis_toplam": sum(a.get("alis_fiyati") or 0 for a in alinan),
        "masraf_toplam": sum(m.get("tutar") or 0 for m in mas),
        "stok_adet": len(stok), "stok_maliyet": sum(maliyet(a) for a in stok),
        "stok_deger": sum(a.get("istenen_fiyat") or 0 for a in stok),
        "aylik": sorted(aylik.items()),
    }


# ── Excel ─────────────────────────────────────────────────────────────
KOYU = "0F2A5F"
PARA = '#,##0 "₺";[Red]-#,##0 "₺"'
TARIH = "DD.MM.YYYY"
_ince = Side(style="thin", color="D0D7E2")
KENAR = Border(left=_ince, right=_ince, top=_ince, bottom=_ince)


def _d(iso):
    try:
        return datetime.strptime(str(iso)[:10], "%Y-%m-%d") if iso else None
    except ValueError:
        return None


def _sayfa(wb, ad, basliklar, satirlar, para_sutun=(), tarih_sutun=(), toplam_sutun=(), ilk=False):
    ws = wb.active if ilk else wb.create_sheet(ad)
    ws.title = ad
    ws.append(basliklar)
    for c in range(1, len(basliklar) + 1):
        h = ws.cell(row=1, column=c)
        h.font = Font(bold=True, color="FFFFFF")
        h.fill = PatternFill("solid", fgColor=KOYU)
        h.alignment = Alignment(vertical="center", wrap_text=True)
        h.border = KENAR
    ws.row_dimensions[1].height = 30
    for s in satirlar:
        ws.append(list(s))
    son = ws.max_row
    for r in range(2, son + 1):
        for c in range(1, len(basliklar) + 1):
            x = ws.cell(row=r, column=c)
            x.border = KENAR
            if c in para_sutun:
                x.number_format = PARA
            elif c in tarih_sutun:
                x.number_format = TARIH
            if r % 2 == 0:
                x.fill = PatternFill("solid", fgColor="F5F7FB")
    if satirlar and toplam_sutun:
        ws.append([])
        t = son + 2
        ws.cell(row=t, column=1, value="TOPLAM").font = Font(bold=True)
        for c in toplam_sutun:
            h = ws.cell(row=t, column=c, value=f"=SUM({get_column_letter(c)}2:{get_column_letter(c)}{son})")
            h.font = Font(bold=True)
            h.number_format = PARA
            h.border = Border(top=Side(style="medium", color=KOYU))
    ws.freeze_panes = "A2"
    if satirlar:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(basliklar))}{son}"
    for c, b in enumerate(basliklar, 1):
        uz = max([len(str(b))] + [len(f"{v:,.0f} ₺") if isinstance(v, (int, float)) else
                                  10 if isinstance(v, datetime) else len(str(v or "")) for v in
                                  (ws.cell(row=r, column=c).value for r in range(2, son + 1))])
        ws.column_dimensions[get_column_letter(c)].width = min(max(uz + 3, 10), 48)
    return ws


def excel_raporu(yol, r: dict, bas, bit, galeri_adi=""):
    wb = Workbook()
    donem = (f"{bas:%d.%m.%Y} – {bit:%d.%m.%Y}" if bas else "Tüm zamanlar")

    # Özet
    ws = wb.active
    ws.title = "Özet"
    ws["A1"] = f"{galeri_adi or APP_NAME} — Dönem Raporu"
    ws["A1"].font = Font(bold=True, size=15, color=KOYU)
    ws["A2"] = f"Dönem: {donem}    •    Oluşturma: {datetime.now():%d.%m.%Y %H:%M}"
    ws["A2"].font = Font(color="64748B")
    satir = 4
    for grup, kalemler in (
            ("SATIŞLAR", [("Satılan araç", r["adet"], None), ("Ciro (satış toplamı)", r["ciro"], PARA),
                          ("Satılanların maliyeti", r["maliyet"], PARA), ("Brüt kâr", r["kar"], PARA),
                          ("Araç başına ort. kâr", r["ort_kar"], PARA),
                          ("Ort. stokta kalma (gün)", round(r["ort_gun"]) if r["ort_gun"] is not None else "—", None)]),
            ("ALIŞLAR VE MASRAFLAR", [("Alınan araç", r["alis_adet"], None), ("Alış toplamı", r["alis_toplam"], PARA),
                                      ("Dönem masrafları", r["masraf_toplam"], PARA)]),
            ("GÜNCEL STOK", [("Stoktaki araç", r["stok_adet"], None), ("Stok maliyeti", r["stok_maliyet"], PARA),
                             ("Stok satış değeri (istenen)", r["stok_deger"], PARA)])):
        ws.cell(row=satir, column=1, value=grup).font = Font(bold=True, color="FFFFFF")
        for c in (1, 2):
            ws.cell(row=satir, column=c).fill = PatternFill("solid", fgColor=KOYU)
        satir += 1
        for et, deg, fmt in kalemler:
            ws.cell(row=satir, column=1, value=et).border = KENAR
            h = ws.cell(row=satir, column=2, value=deg)
            h.border = KENAR
            h.font = Font(bold=True)
            if fmt:
                h.number_format = fmt
            satir += 1
        satir += 1
    if r["aylik"]:
        ws.cell(row=satir, column=1, value="AYLIK DÖKÜM").font = Font(bold=True, color="FFFFFF")
        for c, b in enumerate(("Ay", "Satış Adedi", "Ciro", "Kâr"), 1):
            x = ws.cell(row=satir + 1, column=c, value=b)
            x.font = Font(bold=True)
            x.fill = PatternFill("solid", fgColor="E2E8F0")
            x.border = KENAR
        for c in (1, 2):
            ws.cell(row=satir, column=c).fill = PatternFill("solid", fgColor=KOYU)
        satir += 2
        for ay, (n, ciro, kar) in r["aylik"]:
            y, m = ay.split("-")
            for c, v in enumerate((f"{AYLAR[int(m) - 1]} {y}", n, ciro, kar), 1):
                x = ws.cell(row=satir, column=c, value=v)
                x.border = KENAR
                if c >= 3:
                    x.number_format = PARA
            satir += 1
    ws.column_dimensions["A"].width = 34
    for c in "BCD":
        ws.column_dimensions[c].width = 20

    _sayfa(wb, "Satışlar",
           ["Satış Tarihi", "Plaka", "Araç", "Alış Tarihi", "Alış Fiyatı", "Noter / Devir", "Diğer Masraf",
            "Toplam Maliyet", "Satış Fiyatı", "Kâr", "Kâr %", "Stokta Gün", "Alıcı", "Alıcı TC / VKN", "Ödeme Şekli"],
           [(_d(a.get("satis_tarihi")), a["plaka"], arac_basligi(a), _d(a.get("alis_tarihi")), a.get("alis_fiyati") or 0,
             a.get("noter_masrafi") or 0, a.get("masraf_toplam") or 0, maliyet(a), a.get("satis_fiyati") or 0,
             (a.get("satis_fiyati") or 0) - maliyet(a),
             round(((a.get("satis_fiyati") or 0) - maliyet(a)) / maliyet(a) * 100, 1) if maliyet(a) else None,
             gun_sayisi(a), a.get("alici_ad"), a.get("alici_tc"), a.get("odeme_sekli")) for a in r["satilan"]],
           para_sutun=(5, 6, 7, 8, 9, 10), tarih_sutun=(1, 4), toplam_sutun=(5, 6, 7, 8, 9, 10))
    _sayfa(wb, "Alışlar",
           ["Alış Tarihi", "Plaka", "Araç", "Şasi No", "Alış Fiyatı", "Noter / Devir", "Ödeme Şekli", "Kimden Alındı",
            "Satıcı TC / VKN", "Durum"],
           [(_d(a.get("alis_tarihi")), a["plaka"], arac_basligi(a), a.get("sasi_no"), a.get("alis_fiyati") or 0,
             a.get("noter_masrafi") or 0, a.get("alis_odeme"), a.get("satici_ad"), a.get("satici_tc"), a["durum"])
            for a in r["alinan"]],
           para_sutun=(5, 6), tarih_sutun=(1,), toplam_sutun=(5, 6))
    _sayfa(wb, "Masraflar", ["Tarih", "Plaka", "Araç", "Açıklama", "Tutar"],
           [(_d(m.get("tarih")), m["plaka"], arac_basligi(m), m.get("aciklama"), m.get("tutar") or 0) for m in r["masraflar"]],
           para_sutun=(5,), tarih_sutun=(1,), toplam_sutun=(5,))
    _sayfa(wb, "Güncel Stok",
           ["Plaka", "Araç", "Durum", "Kilometre", "Alış Tarihi", "Stokta Gün", "Toplam Maliyet", "İstenen Fiyat",
            "Beklenen Kâr"],
           [(a["plaka"], arac_basligi(a), a["durum"], a.get("km"), _d(a.get("alis_tarihi")), gun_sayisi(a), maliyet(a),
             a.get("istenen_fiyat") or 0, (a.get("istenen_fiyat") - maliyet(a)) if a.get("istenen_fiyat") else None)
            for a in sorted(r["stok"], key=lambda a: a["plaka"] or "")],
           para_sutun=(7, 8, 9), tarih_sutun=(5,), toplam_sutun=(7, 8, 9))
    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = ws.title != "Özet"
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToHeight = 0
    wb.save(yol)
