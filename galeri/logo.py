# -*- coding: utf-8 -*-
"""Galeri logosu: seçme, kaldırma ve programın her yerinde aynı logonun kullanılması.

Ayar 'logo_durum':
    ""      → hiç değiştirilmemiş: programla gelen varsayılan logo kullanılır
    "ozel"  → kullanıcının seçtiği logo (GaleriVeri/logo.png)
    "yok"   → logo kaldırılmış
"""

from pathlib import Path

from PIL import Image, ImageOps

from .sabitler import LOGO_YOLU, kaynak

VARSAYILAN_LOGO = kaynak("varsayilan_logo.png")
MAKS_KENAR = 1000


def logo_yolu(db) -> Path | None:
    durum = db.ayar("logo_durum") or ""
    if durum == "yok":
        return None
    if durum == "ozel" and LOGO_YOLU.exists():
        return LOGO_YOLU
    return VARSAYILAN_LOGO if VARSAYILAN_LOGO.exists() else None


def _bos_kenarlari_kirp(im: Image.Image) -> Image.Image:
    """Şeffaf veya beyaz kenar boşluklarını kırpar."""
    im = im.convert("RGBA")
    alfa = im.getchannel("A")
    kutu = alfa.point(lambda x: 255 if x > 30 else 0).getbbox()
    seffaf = bool(kutu) and alfa.getextrema()[0] < 200
    if seffaf:
        im = im.crop(kutu)
        dolgu = (0, 0, 0, 0)
    else:
        # Şeffaflık yoksa (JPG vb.) beyaz zemini kırp, kenara beyaz pay bırak
        im = Image.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 255)), im)
        gri = ImageOps.invert(im.convert("L")).point(lambda x: 255 if x > 25 else 0)
        kutu = gri.getbbox()
        if kutu:
            im = im.crop(kutu)
        dolgu = (255, 255, 255, 255)
    p = max(6, int(max(im.size) * 0.03))
    zemin = Image.new("RGBA", (im.width + 2 * p, im.height + 2 * p), dolgu)
    zemin.paste(im, (p, p), im)
    return zemin


def logo_kaydet(db, kaynak_dosya: str):
    """Seçilen resmi kırpıp küçültür ve GaleriVeri/logo.png olarak saklar."""
    with Image.open(kaynak_dosya) as im:
        im = ImageOps.exif_transpose(im)
        im = _bos_kenarlari_kirp(im)
        im.thumbnail((MAKS_KENAR, MAKS_KENAR), Image.LANCZOS)
        LOGO_YOLU.parent.mkdir(parents=True, exist_ok=True)
        gecici = LOGO_YOLU.with_suffix(".tmp.png")
        im.save(gecici, "PNG", optimize=True)
        gecici.replace(LOGO_YOLU)
    db.ayar_yaz("logo_durum", "ozel")


def logo_kaldir(db):
    db.ayar_yaz("logo_durum", "yok")


def logo_zeminli(db) -> bool:
    """Logo beyaz zeminli mi (şeffaf değil mi)? Koyu menüde beyaz kart içinde gösterilir."""
    yol = logo_yolu(db)
    if not yol:
        return False
    try:
        with Image.open(yol) as im:
            if im.mode != "RGBA":
                return True
            return im.getchannel("A").getextrema()[0] > 200
    except OSError:
        return True


def logo_boyut(db):
    yol = logo_yolu(db)
    if not yol:
        return None
    try:
        with Image.open(yol) as im:
            return im.size
    except OSError:
        return None
