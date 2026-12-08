# -*- coding: utf-8 -*-
"""Biçimlendirme, ayrıştırma, şifreleme ve yardımcı fonksiyonlar (arayüzden bağımsız)."""

import hashlib
import hmac
import os
import secrets
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

from .sabitler import FOTO


# ── Metin ─────────────────────────────────────────────────────────────
def tr_lower(s) -> str:
    return str(s or "").replace("I", "ı").replace("İ", "i").lower()


def tr_upper(s) -> str:
    return str(s or "").replace("i", "İ").replace("ı", "I").upper()


# ── Para / sayı ───────────────────────────────────────────────────────
def para_coz(s):
    s = str(s or "").strip().replace("₺", "").replace("TL", "").replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(".", "")
    return float(s)


def para(v, bos="—") -> str:
    if v is None or v == "":
        return bos
    t = f"{abs(v):,.0f}".replace(",", ".")
    return ("-" if v < 0 else "") + t + " ₺"


def para_ham(v) -> str:
    return "" if v is None else f"{v:,.0f}".replace(",", ".")


def sayi_coz(s):
    s = str(s or "").strip().replace(".", "").replace(" ", "").replace(",", "")
    return int(s) if s else None


def sayi(v, bos="—") -> str:
    return bos if v is None or v == "" else f"{int(v):,}".replace(",", ".")


# ── Tarih ─────────────────────────────────────────────────────────────
def tarih_coz(s):
    s = str(s or "").strip()
    if not s:
        return None
    for fmt in ("%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(s)


def tarih(iso, bos="") -> str:
    if not iso:
        return bos
    try:
        return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return str(iso)


def bugun_tr() -> str:
    return date.today().strftime("%d.%m.%Y")


AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


def uzun_tarih(d: date = None) -> str:
    d = d or date.today()
    return f"{d.day} {AYLAR[d.month - 1]} {d.year}, {GUNLER[d.weekday()]}"


# ── Araç hesapları ────────────────────────────────────────────────────
def maliyet(a: dict) -> float:
    return (a.get("alis_fiyati") or 0) + (a.get("noter_masrafi") or 0) + (a.get("masraf_toplam") or 0)


def kar(a: dict):
    """Satıldıysa gerçekleşen, değilse beklenen kâr; fiyat yoksa None."""
    f = a.get("satis_fiyati") if a.get("durum") == "Satıldı" else a.get("istenen_fiyat")
    return (f - maliyet(a)) if f else None


def gun_sayisi(a: dict):
    bas = a.get("alis_tarihi") or (a.get("olusturma") or "")[:10]
    if not bas:
        return None
    try:
        b = date.fromisoformat(bas)
        s = (date.fromisoformat(a["satis_tarihi"])
             if a.get("durum") == "Satıldı" and a.get("satis_tarihi") else date.today())
        return max((s - b).days, 0)
    except ValueError:
        return None


def arac_basligi(a: dict, yil=True) -> str:
    p = [str(a.get("model_yili") or "") if yil else "", a.get("marka") or "", a.get("model") or "",
         a.get("paket") or ""]
    return " ".join(x for x in p if x).strip()


def kucuk_resim_yolu(rel: str) -> Path:
    p = FOTO / rel
    return p.with_name(p.stem + "_k.jpg")


# ── Şifreleme (PBKDF2-SHA256, 240.000 tur, rastgele tuz) ──────────────
def sifre_hash(pw: str) -> str:
    tuz = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), tuz, 240_000)
    return tuz.hex() + "$" + h.hex()


def sifre_dogru(pw: str, kayit: str) -> bool:
    try:
        tuz_hex, h_hex = kayit.split("$")
        h = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(tuz_hex), 240_000)
        return hmac.compare_digest(h.hex(), h_hex)
    except Exception:
        return False


def kurtarma_kodu_uret() -> str:
    alfabe = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "-".join("".join(secrets.choice(alfabe) for _ in range(4)) for _ in range(4))


def kod_normalize(k: str) -> str:
    return k.replace("-", "").replace(" ", "").upper()


# ── Sayıyı yazıya çevirme (sözleşme için) ─────────────────────────────
_BIR = ["", "Bir", "İki", "Üç", "Dört", "Beş", "Altı", "Yedi", "Sekiz", "Dokuz"]
_ON = ["", "On", "Yirmi", "Otuz", "Kırk", "Elli", "Altmış", "Yetmiş", "Seksen", "Doksan"]
_BUYUK = ["", "Bin", "Milyon", "Milyar", "Trilyon"]


def _uclu(n: int) -> str:
    y, o, b = n // 100, (n // 10) % 10, n % 10
    p = []
    if y:
        p.append("Yüz" if y == 1 else f"{_BIR[y]} Yüz")
    if o:
        p.append(_ON[o])
    if b:
        p.append(_BIR[b])
    return " ".join(p)


def yaziya(n: int) -> str:
    n = int(n)
    if n == 0:
        return "Sıfır"
    gruplar, i = [], 0
    while n:
        g = n % 1000
        if g:
            s = "" if (i == 1 and g == 1) else _uclu(g)
            gruplar.append((s + " " + _BUYUK[i]).strip())
        n //= 1000
        i += 1
    return " ".join(reversed(gruplar))


def para_yaziyla(v) -> str:
    if not v:
        return ""
    tl = int(v)
    kr = int(round((v - tl) * 100))
    s = yaziya(tl) + " Türk Lirası"
    if kr:
        s += " " + yaziya(kr) + " Kuruş"
    return s


# ── Sistem ────────────────────────────────────────────────────────────
def dosya_ac(yol):
    if sys.platform.startswith("win"):
        os.startfile(str(yol))  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(yol)])
    else:
        subprocess.Popen(["xdg-open", str(yol)])
