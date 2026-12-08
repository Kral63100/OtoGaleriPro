# -*- coding: utf-8 -*-
"""
OTO GALERİ YÖNETİM SİSTEMİ
Offline çalışan, şifre korumalı masaüstü araç stok / alım-satım programı.

Gereksinimler : Python 3.9+ , Pillow
Exe derleme   : build_exe.bat  (PyInstaller)
Veriler       : Programın yanındaki "GaleriVeri" klasörü (taşınabilir)
"""

import csv
import hashlib
import hmac
import html
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
import webbrowser
import zipfile
from datetime import date, datetime
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from PIL import Image, ImageOps, ImageTk

APP_NAME = "Oto Galeri Yönetim Sistemi"
APP_VERSION = "1.0"

# ════════════════════════════════════════════════════════════════════
#  KLASÖRLER
# ════════════════════════════════════════════════════════════════════


def _exe_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _yazilabilir(p: Path) -> bool:
    try:
        p.mkdir(parents=True, exist_ok=True)
        t = p / ".yazma_testi"
        t.write_text("x")
        t.unlink()
        return True
    except OSError:
        return False


def _veri_klasoru() -> Path:
    p = _exe_dir() / "GaleriVeri"
    if _yazilabilir(p):
        return p
    # Program Files gibi yazılamayan bir yere kurulduysa kullanıcı klasörüne geç
    p = Path(os.environ.get("APPDATA") or Path.home()) / "OtoGaleri" / "GaleriVeri"
    p.mkdir(parents=True, exist_ok=True)
    return p


def kaynak(ad: str) -> Path:
    """PyInstaller ile paketlenmiş dosyalar (ikon vb.)."""
    return Path(getattr(sys, "_MEIPASS", _exe_dir())) / ad


VERI = _veri_klasoru()
DB_YOLU = VERI / "galeri.db"
FOTO = VERI / "fotograflar"
CIKTI = VERI / "ciktilar"
# Yedekler bilgisayarın içinde C:\OtoGaleriYedek klasörüne alınır (Ayarlar'dan değiştirilebilir).
YEDEK_VARSAYILAN = Path("C:/OtoGaleriYedek") if sys.platform.startswith("win") else VERI / "yedekler"
OTO_YEDEK_SAKLA = 30  # en son kaç otomatik yedek tutulsun
for _d in (FOTO, CIKTI):
    _d.mkdir(parents=True, exist_ok=True)

# ════════════════════════════════════════════════════════════════════
#  SABİTLER / ALAN TANIMLARI
# ════════════════════════════════════════════════════════════════════

C = dict(
    bg="#eef2f7", panel="#ffffff", header="#1e293b", header2="#334155",
    accent="#2563eb", accent_dark="#1d4ed8", text="#0f172a", muted="#64748b",
    border="#dbe2ea", green="#16a34a", red="#dc2626", orange="#ea580c",
)
FONT = "Segoe UI"

DURUMLAR = ["Tezgahta", "Kaporalı", "Serviste / Hazırlıkta", "Satıldı"]
DURUM_RENK = {"Tezgahta": "#16a34a", "Kaporalı": "#ea580c",
              "Serviste / Hazırlıkta": "#7c3aed", "Satıldı": "#64748b"}
DURUM_ZEMIN = {"Tezgahta": "#ffffff", "Kaporalı": "#fff4e8",
               "Serviste / Hazırlıkta": "#f4f0ff", "Satıldı": "#eef1f5"}

MARKALAR = ["Alfa Romeo", "Audi", "BMW", "BYD", "Chery", "Chevrolet", "Citroën", "Cupra",
            "Dacia", "DS", "Fiat", "Ford", "Honda", "Hyundai", "Isuzu", "Jaguar", "Jeep",
            "Kia", "Land Rover", "Lexus", "Mazda", "Mercedes-Benz", "MG", "Mini",
            "Mitsubishi", "Nissan", "Opel", "Peugeot", "Porsche", "Renault", "Seat",
            "Skoda", "Subaru", "Suzuki", "Tesla", "Togg", "Toyota", "Volkswagen", "Volvo"]
RENKLER = ["Beyaz", "Siyah", "Gri", "Gümüş Gri", "Füme", "Lacivert", "Mavi", "Kırmızı",
           "Bordo", "Bej", "Kahverengi", "Yeşil", "Turuncu", "Sarı", "Mor", "Şampanya"]
KASA = ["Sedan", "Hatchback 5 Kapı", "Hatchback 3 Kapı", "Station Wagon", "SUV",
        "Crossover", "Coupe", "Cabrio", "MPV", "Minivan", "Panelvan", "Pick-up"]
ODEME = ["Nakit", "Havale / EFT", "Kredi", "Takas", "Karma (Takas + Nakit)", "Senet"]

GENEL, TEKNIK, BELGE, EKS, ALIS, SATIS, NOT = (
    "Genel", "Teknik", "Belgeler", "Ekspertiz", "Alış", "Satış", "Not")

# (anahtar, etiket, tür, grup, seçenekler)
# tür: text | int | money | date | combo (yazılabilir) | combo_ro (sadece seçim) | multiline
FIELDS = [
    ("plaka", "Plaka *", "text", GENEL, None),
    ("marka", "Marka *", "combo", GENEL, MARKALAR),
    ("model", "Model *", "text", GENEL, None),
    ("paket", "Seri / Paket / Versiyon", "text", GENEL, None),
    ("model_yili", "Model Yılı", "int", GENEL, None),
    ("kasa_tipi", "Kasa Tipi", "combo", GENEL, KASA),
    ("renk", "Renk", "combo", GENEL, RENKLER),
    ("km", "Kilometre", "int", GENEL, None),
    ("durum", "Durum", "combo_ro", GENEL, DURUMLAR),
    ("istenen_fiyat", "Satış Fiyatı (İstenen) ₺", "money", GENEL, None),
    ("pazarlik_alt", "Pazarlık Alt Sınırı ₺", "money", GENEL, None),
    ("konum", "Konum / Park Yeri", "text", GENEL, None),

    ("yakit", "Yakıt Tipi", "combo_ro", TEKNIK, ["Benzin", "Dizel", "LPG & Benzin", "Hibrit", "Plug-in Hibrit", "Elektrik"]),
    ("vites", "Vites", "combo_ro", TEKNIK, ["Manuel", "Otomatik", "Yarı Otomatik"]),
    ("motor_hacmi", "Motor Hacmi (cc)", "text", TEKNIK, None),
    ("motor_gucu", "Motor Gücü (hp)", "text", TEKNIK, None),
    ("tork", "Tork (Nm)", "text", TEKNIK, None),
    ("cekis", "Çekiş", "combo_ro", TEKNIK, ["Önden Çekiş", "Arkadan İtiş", "4x4 / AWD"]),
    ("yakit_tuketimi", "Ort. Yakıt Tüketimi (lt/100km)", "text", TEKNIK, None),
    ("sasi_no", "Şasi No (VIN)", "text", TEKNIK, None),
    ("motor_no", "Motor No", "text", TEKNIK, None),
    ("lastik", "Lastik Durumu", "combo", TEKNIK, ["Yeni", "İyi", "Orta", "Değişmeli"]),
    ("lastik_tipi", "Lastik Tipi / Ebat", "text", TEKNIK, None),
    ("anahtar", "Anahtar Sayısı", "combo_ro", TEKNIK, ["1", "2", "3"]),

    ("agir_hasar", "Ağır Hasar Kayıtlı", "combo_ro", BELGE, ["Hayır", "Evet"]),
    ("tramer", "Tramer (Hasar) Tutarı ₺", "money", BELGE, None),
    ("servis_bakimli", "Yetkili Servis Bakımlı", "combo_ro", BELGE, ["Bilinmiyor", "Evet", "Hayır"]),
    ("son_bakim_km", "Son Bakım KM", "int", BELGE, None),
    ("garanti", "Garanti", "combo_ro", BELGE, ["Yok", "Var"]),
    ("garanti_bitis", "Garanti Bitiş", "date", BELGE, None),
    ("muayene_bitis", "Muayene Bitiş", "date", BELGE, None),
    ("sigorta_bitis", "Trafik Sigortası Bitiş", "date", BELGE, None),
    ("kasko_bitis", "Kasko Bitiş", "date", BELGE, None),
    ("ruhsat_sahibi", "Ruhsat Sahibi", "text", BELGE, None),
    ("kimden_tip", "Kimden", "combo_ro", BELGE, ["Sahibinden", "Galeriden", "Yetkili Bayiden", "Konsinye"]),
    ("plaka_uyruk", "Plaka / Uyruk", "combo_ro", BELGE, ["Türkiye (TR) Plakalı", "Yabancı Plakalı", "Mavi Plaka"]),
    ("takas", "Takasa Uygun", "combo_ro", BELGE, ["Evet", "Hayır"]),
    ("kredi", "Krediye Uygun", "combo_ro", BELGE, ["Evet", "Hayır"]),
    ("rehin", "Rehin / Haciz", "combo_ro", BELGE, ["Yok", "Var"]),

    ("eks_tarih", "Ekspertiz Tarihi", "date", EKS, None),
    ("eks_firma", "Ekspertiz Firması", "text", EKS, None),
    ("eks_not", "Ekspertiz Notu", "text", EKS, None),

    ("alis_tarihi", "Alış Tarihi", "date", ALIS, None),
    ("alis_fiyati", "Alış Fiyatı ₺", "money", ALIS, None),
    ("noter_masrafi", "Noter / Devir Masrafı ₺", "money", ALIS, None),
    ("alis_odeme", "Alış Ödeme Şekli", "combo", ALIS, ODEME),
    ("satici_ad", "Kimden Alındı (Ad / Firma)", "text", ALIS, None),
    ("satici_tel", "Satıcı Telefon", "text", ALIS, None),
    ("satici_tc", "Satıcı TC / Vergi No", "text", ALIS, None),
    ("satici_adres", "Satıcı Adres", "text", ALIS, None),

    ("satis_tarihi", "Satış Tarihi", "date", SATIS, None),
    ("satis_fiyati", "Satış Fiyatı (Gerçekleşen) ₺", "money", SATIS, None),
    ("kapora", "Alınan Kapora ₺", "money", SATIS, None),
    ("odeme_sekli", "Ödeme Şekli", "combo", SATIS, ODEME),
    ("alici_ad", "Alıcı Ad Soyad / Firma", "text", SATIS, None),
    ("alici_tel", "Alıcı Telefon", "text", SATIS, None),
    ("alici_tc", "Alıcı TC / Vergi No", "text", SATIS, None),
    ("alici_adres", "Alıcı Adres", "text", SATIS, None),
    ("takas_arac", "Takasa Alınan Araç", "text", SATIS, None),

    ("aciklama", "İlan Açıklaması (müşteriye görünür)", "multiline", NOT, None),
    ("ic_not", "İç Notlar (sadece galeri)", "multiline", NOT, None),
]
FMAP = {f[0]: f for f in FIELDS}
VARSAYILAN = {"durum": "Tezgahta", "agir_hasar": "Hayır", "servis_bakimli": "Bilinmiyor",
              "garanti": "Yok", "plaka_uyruk": "Türkiye (TR) Plakalı", "takas": "Evet",
              "kredi": "Evet", "rehin": "Yok", "anahtar": "2", "kimden_tip": "Sahibinden"}

# Ekspertiz parçaları: anahtar -> (etiket, diyagram koordinatı, yazı açısı)
PARCALAR = {
    "on_tampon": ("Ön Tampon", (72, 8, 208, 34), 0),
    "kaput": ("Kaput", (72, 40, 208, 120), 0),
    "tavan": ("Tavan", (72, 160, 208, 280), 0),
    "bagaj": ("Bagaj Kapağı", (72, 320, 208, 380), 0),
    "arka_tampon": ("Arka Tampon", (72, 386, 208, 412), 0),
    "sol_on_camurluk": ("Sol Ön Çamurluk", (12, 40, 66, 120), 90),
    "sol_on_kapi": ("Sol Ön Kapı", (12, 126, 66, 214), 90),
    "sol_arka_kapi": ("Sol Arka Kapı", (12, 220, 66, 308), 90),
    "sol_arka_camurluk": ("Sol Arka Çamurluk", (12, 314, 66, 380), 90),
    "sag_on_camurluk": ("Sağ Ön Çamurluk", (214, 40, 268, 120), 270),
    "sag_on_kapi": ("Sağ Ön Kapı", (214, 126, 268, 214), 270),
    "sag_arka_kapi": ("Sağ Arka Kapı", (214, 220, 268, 308), 270),
    "sag_arka_camurluk": ("Sağ Arka Çamurluk", (214, 314, 268, 380), 270),
}
EKS_DURUM = ["Orijinal", "Lokal Boyalı", "Boyalı", "Değişen", "Bilinmiyor"]
EKS_RENK = {"Orijinal": "#22c55e", "Lokal Boyalı": "#facc15", "Boyalı": "#f97316",
            "Değişen": "#ef4444", "Bilinmiyor": "#cbd5e1"}

DONANIM = {
    "Güvenlik": ["ABS", "ESP", "ASR / Çekiş Kontrolü", "Sürücü Hava Yastığı", "Yolcu Hava Yastığı",
                 "Yan Hava Yastıkları", "Perde Hava Yastıkları", "Diz Hava Yastığı", "Isofix",
                 "Şerit Takip Sistemi", "Kör Nokta Uyarısı", "Adaptif Hız Sabitleyici",
                 "Otonom Acil Fren", "Yokuş Kalkış Desteği", "Lastik Basınç Sensörü",
                 "Yorgunluk Uyarı Sistemi", "Merkezi Kilit", "Alarm / Immobilizer"],
    "İç Donanım": ["Manuel Klima", "Otomatik (Dijital) Klima", "Çift Bölgeli Klima", "Deri Koltuk",
                   "Kumaş Koltuk", "Elektrikli Koltuklar", "Hafızalı Koltuk", "Isıtmalı Koltuklar",
                   "Soğutmalı Koltuklar", "Hız Sabitleyici", "Deri Direksiyon", "Isıtmalı Direksiyon",
                   "Direksiyondan Kumanda", "Elektrikli Ön Camlar", "Elektrikli Arka Camlar",
                   "Anahtarsız Giriş & Çalıştırma", "Start / Stop", "Dijital Gösterge Paneli",
                   "Head-up Display", "Ambiyans Aydınlatma", "Elektrikli Bagaj Kapağı",
                   "Yağmur Sensörü", "Far Sensörü", "Otomatik Kararan İç Ayna"],
    "Dış Donanım": ["Sunroof", "Panoramik Cam Tavan", "LED Farlar", "Xenon Farlar", "Adaptif / Matrix Far",
                    "Sis Farları", "Alaşım Jant", "Elektrikli Aynalar", "Katlanır Aynalar",
                    "Isıtmalı Aynalar", "Ön Park Sensörü", "Arka Park Sensörü", "Geri Görüş Kamerası",
                    "360° Kamera", "Otomatik Park Sistemi", "Çeki Demiri", "Tavan Rayı",
                    "Karartılmış Arka Camlar"],
    "Multimedya": ["Navigasyon", "Dokunmatik Ekran", "Apple CarPlay", "Android Auto", "Bluetooth",
                   "USB / AUX", "Kablosuz Şarj", "Premium Ses Sistemi", "Sesli Komut"],
}

# ════════════════════════════════════════════════════════════════════
#  YARDIMCI FONKSİYONLAR
# ════════════════════════════════════════════════════════════════════


def tr_lower(s) -> str:
    return str(s or "").replace("I", "ı").replace("İ", "i").lower()


def para_coz(s):
    s = str(s or "").strip().replace("₺", "").replace("TL", "").replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(".", "")
    return float(s)


def para(v, bos="-") -> str:
    if v is None or v == "":
        return bos
    neg = v < 0
    t = f"{abs(v):,.0f}".replace(",", ".")
    return ("-" if neg else "") + t + " ₺"


def para_ham(v) -> str:
    return "" if v is None else f"{v:,.0f}".replace(",", ".")


def sayi_coz(s):
    s = str(s or "").strip().replace(".", "").replace(" ", "").replace(",", "")
    return int(s) if s else None


def sayi(v, bos="-") -> str:
    return bos if v is None or v == "" else f"{int(v):,}".replace(",", ".")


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
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return str(iso)


def bugun_tr() -> str:
    return date.today().strftime("%d.%m.%Y")


def maliyet(a: dict) -> float:
    return (a.get("alis_fiyati") or 0) + (a.get("noter_masrafi") or 0) + (a.get("masraf_toplam") or 0)


def gun_sayisi(a: dict):
    bas = a.get("alis_tarihi") or (a.get("olusturma") or "")[:10]
    if not bas:
        return None
    try:
        b = date.fromisoformat(bas)
        s = date.fromisoformat(a["satis_tarihi"]) if a.get("durum") == "Satıldı" and a.get("satis_tarihi") else date.today()
        return max((s - b).days, 0)
    except ValueError:
        return None


def arac_basligi(a: dict) -> str:
    parcalar = [str(a.get("model_yili") or ""), a.get("marka") or "", a.get("model") or "", a.get("paket") or ""]
    return " ".join(p for p in parcalar if p).strip()


def dosya_ac(yol):
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(yol))  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(yol)])
        else:
            subprocess.Popen(["xdg-open", str(yol)])
    except Exception as e:
        messagebox.showerror("Hata", f"Açılamadı:\n{e}")


def kucuk_resim_yolu(rel: str) -> Path:
    p = FOTO / rel
    return p.with_name(p.stem + "_k.jpg")


# ── Şifreleme (PBKDF2-SHA256, 240.000 tur, rastgele tuz) ──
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


# ════════════════════════════════════════════════════════════════════
#  VERİTABANI
# ════════════════════════════════════════════════════════════════════


class Veritabani:
    def __init__(self, yol: Path):
        self.con = sqlite3.connect(str(yol))
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys=ON")
        self.kirli = False  # son yedekten sonra veri değişti mi?
        self._sema()

    def _sema(self):
        c = self.con
        c.execute("CREATE TABLE IF NOT EXISTS ayarlar (anahtar TEXT PRIMARY KEY, deger TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS araclar (id INTEGER PRIMARY KEY AUTOINCREMENT)")
        mevcut = {r[1] for r in c.execute("PRAGMA table_info(araclar)")}
        tip = {"int": "INTEGER", "money": "REAL"}
        for key, _, kind, _, _ in FIELDS:
            if key not in mevcut:
                c.execute(f"ALTER TABLE araclar ADD COLUMN {key} {tip.get(kind, 'TEXT')}")
        for key in ("ekspertiz", "donanim", "olusturma", "guncelleme"):
            if key not in mevcut:
                c.execute(f"ALTER TABLE araclar ADD COLUMN {key} TEXT")
        c.execute("""CREATE TABLE IF NOT EXISTS fotograflar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            arac_id INTEGER NOT NULL REFERENCES araclar(id) ON DELETE CASCADE,
            dosya TEXT NOT NULL, sira INTEGER NOT NULL DEFAULT 0)""")
        c.execute("""CREATE TABLE IF NOT EXISTS masraflar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            arac_id INTEGER NOT NULL REFERENCES araclar(id) ON DELETE CASCADE,
            tarih TEXT, aciklama TEXT, tutar REAL)""")
        c.commit()

    def close(self):
        self.con.close()

    # ayarlar
    def ayar(self, k, vars_=None):
        r = self.con.execute("SELECT deger FROM ayarlar WHERE anahtar=?", (k,)).fetchone()
        return r[0] if r else vars_

    def ayar_yaz(self, k, v):
        self.con.execute("INSERT OR REPLACE INTO ayarlar VALUES (?,?)", (k, None if v is None else str(v)))
        self.con.commit()

    # araçlar
    _SORGU = """SELECT a.*,
        (SELECT COALESCE(SUM(tutar),0) FROM masraflar m WHERE m.arac_id=a.id) AS masraf_toplam,
        (SELECT dosya FROM fotograflar f WHERE f.arac_id=a.id ORDER BY sira LIMIT 1) AS kapak,
        (SELECT COUNT(*) FROM fotograflar f WHERE f.arac_id=a.id) AS foto_sayisi
        FROM araclar a"""

    def araclar(self):
        return [dict(r) for r in self.con.execute(self._SORGU + " ORDER BY a.id DESC")]

    def arac(self, aid):
        r = self.con.execute(self._SORGU + " WHERE a.id=?", (aid,)).fetchone()
        return dict(r) if r else None

    def ekle(self, veri: dict) -> int:
        keys = list(veri)
        cur = self.con.execute(
            f"INSERT INTO araclar ({','.join(keys)}) VALUES ({','.join('?' * len(keys))})",
            [veri[k] for k in keys])
        self.con.commit()
        self.kirli = True
        return cur.lastrowid

    def guncelle(self, aid, veri: dict):
        keys = list(veri)
        self.con.execute(f"UPDATE araclar SET {','.join(k + '=?' for k in keys)} WHERE id=?",
                         [veri[k] for k in keys] + [aid])
        self.con.commit()
        self.kirli = True

    def sil(self, aid):
        self.con.execute("DELETE FROM araclar WHERE id=?", (aid,))
        self.con.commit()
        self.kirli = True
        shutil.rmtree(FOTO / str(aid), ignore_errors=True)

    # fotoğraflar
    def fotolar(self, aid):
        return [r[0] for r in self.con.execute(
            "SELECT dosya FROM fotograflar WHERE arac_id=? ORDER BY sira", (aid,))]

    @staticmethod
    def foto_ice_aktar(aid, kaynak_yol) -> str:
        d = FOTO / str(aid)
        d.mkdir(parents=True, exist_ok=True)
        ad = uuid.uuid4().hex
        with Image.open(kaynak_yol) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((2000, 2000), Image.LANCZOS)
            im.save(d / f"{ad}.jpg", "JPEG", quality=88, optimize=True)
            im.thumbnail((240, 180), Image.LANCZOS)
            im.save(d / f"{ad}_k.jpg", "JPEG", quality=82)
        return f"{aid}/{ad}.jpg"

    def fotolari_kaydet(self, aid, ogeler):
        """ogeler: [{'dosya': rel veya None, 'kaynak': yeni dosya yolu}] sıralı."""
        eski = set(self.fotolar(aid))
        yeni_liste, hatalar = [], []
        for o in ogeler:
            if o.get("dosya"):
                yeni_liste.append(o["dosya"])
            else:
                try:
                    yeni_liste.append(self.foto_ice_aktar(aid, o["kaynak"]))
                except Exception as e:
                    hatalar.append(f"{Path(o['kaynak']).name}: {e}")
        self.con.execute("DELETE FROM fotograflar WHERE arac_id=?", (aid,))
        self.con.executemany("INSERT INTO fotograflar (arac_id,dosya,sira) VALUES (?,?,?)",
                             [(aid, d, i) for i, d in enumerate(yeni_liste)])
        self.con.commit()
        self.kirli = True
        for d in eski - set(yeni_liste):
            for p in (FOTO / d, kucuk_resim_yolu(d)):
                try:
                    p.unlink()
                except OSError:
                    pass
        return hatalar

    # masraflar
    def masraflar(self, aid):
        return [dict(r) for r in self.con.execute(
            "SELECT tarih,aciklama,tutar FROM masraflar WHERE arac_id=? ORDER BY tarih,id", (aid,))]

    def masraflari_kaydet(self, aid, liste):
        self.con.execute("DELETE FROM masraflar WHERE arac_id=?", (aid,))
        self.con.executemany("INSERT INTO masraflar (arac_id,tarih,aciklama,tutar) VALUES (?,?,?,?)",
                             [(aid, m["tarih"], m["aciklama"], m["tutar"]) for m in liste])
        self.con.commit()
        self.kirli = True


# ════════════════════════════════════════════════════════════════════
#  ORTAK ARAYÜZ BİLEŞENLERİ
# ════════════════════════════════════════════════════════════════════


def stil_kur(root):
    s = ttk.Style(root)
    s.theme_use("clam")
    root.configure(bg=C["bg"])
    s.configure(".", font=(FONT, 10), background=C["bg"], foreground=C["text"])
    s.configure("TFrame", background=C["bg"])
    s.configure("Panel.TFrame", background=C["panel"])
    s.configure("Header.TFrame", background=C["header"])
    s.configure("TLabel", background=C["bg"], foreground=C["text"])
    s.configure("Panel.TLabel", background=C["panel"])
    s.configure("Muted.TLabel", background=C["panel"], foreground=C["muted"])
    s.configure("Value.TLabel", background=C["panel"], font=(FONT, 10, "bold"))
    s.configure("Title.TLabel", background=C["panel"], font=(FONT, 15, "bold"))
    s.configure("H.TLabel", background=C["header"], foreground="white", font=(FONT, 15, "bold"))
    s.configure("HSub.TLabel", background=C["header"], foreground="#cbd5e1", font=(FONT, 10))
    s.configure("TLabelframe", background=C["panel"], bordercolor=C["border"])
    s.configure("TLabelframe.Label", background=C["panel"], foreground=C["accent"], font=(FONT, 10, "bold"))
    s.configure("TCheckbutton", background=C["panel"])
    s.configure("TButton", padding=(12, 6), background="#ffffff", bordercolor=C["border"])
    s.map("TButton", background=[("active", "#e8eef7")])
    s.configure("Accent.TButton", background=C["accent"], foreground="white", bordercolor=C["accent"],
                font=(FONT, 10, "bold"))
    s.map("Accent.TButton", background=[("active", C["accent_dark"]), ("disabled", "#93c5fd")])
    s.configure("Danger.TButton", background="#fff", foreground=C["red"], bordercolor="#fecaca")
    s.map("Danger.TButton", background=[("active", "#fee2e2")])
    s.configure("Head.TButton", background=C["header2"], foreground="white", bordercolor=C["header2"])
    s.map("Head.TButton", background=[("active", "#475569")])
    s.configure("TEntry", padding=5, fieldbackground="white", bordercolor=C["border"])
    s.configure("TCombobox", padding=4, fieldbackground="white", bordercolor=C["border"])
    s.map("TCombobox", fieldbackground=[("readonly", "white")])
    s.configure("TNotebook", background=C["panel"], bordercolor=C["border"])
    s.configure("TNotebook.Tab", padding=(12, 6), font=(FONT, 10))
    s.map("TNotebook.Tab", background=[("selected", C["panel"])], foreground=[("selected", C["accent"])])
    s.configure("Treeview", rowheight=54, font=(FONT, 10), fieldbackground="white", bordercolor=C["border"])
    s.configure("Treeview.Heading", font=(FONT, 10, "bold"), background="#f1f5f9", padding=6)
    s.map("Treeview", background=[("selected", C["accent"])], foreground=[("selected", "white")])
    s.configure("Small.Treeview", rowheight=26)
    root.option_add("*TCombobox*Listbox.font", (FONT, 10))


def ikon_ayarla(win):
    try:
        if sys.platform.startswith("win"):
            win.iconbitmap(str(kaynak("galeri.ico")))
        else:
            img = ImageTk.PhotoImage(Image.open(kaynak("galeri.png")))
            win.iconphoto(True, img)
            win._ikon = img
    except Exception:
        pass


def ortala(win, w, h):
    win.update_idletasks()
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    w, h = min(w, sw - 40), min(h, sh - 80)
    win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max((sh - h) // 2 - 20, 0)}")


class Kaydirilabilir(ttk.Frame):
    """Dikey kaydırılabilir çerçeve; içerik self.ic içine konur."""

    def __init__(self, master, bg=C["panel"]):
        super().__init__(master, style="Panel.TFrame")
        self.canvas = tk.Canvas(self, highlightthickness=0, bg=bg, bd=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.ic = ttk.Frame(self.canvas, style="Panel.TFrame")
        self._win = self.canvas.create_window((0, 0), window=self.ic, anchor="nw")
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.ic.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        for w in (self.canvas, self.ic):
            w.bind("<Enter>", self._bagla)
            w.bind("<Leave>", self._coz)

    def _bagla(self, _):
        self.canvas.bind_all("<MouseWheel>", self._tekerlek)
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-2, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(2, "units"))

    def _coz(self, _):
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.unbind_all(ev)

    def _tekerlek(self, e):
        if self.canvas.bbox("all") and self.canvas.bbox("all")[3] > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-e.delta / 120), "units")


class EkspertizCizim(tk.Canvas):
    """Üstten görünüş araç şeması; parçalar durumuna göre renklenir. Düzenlenebilirse tıklayınca değişir."""

    def __init__(self, master, durumlar: dict, duzenlenebilir=False, degisince=None):
        super().__init__(master, width=280, height=420, bg=C["panel"], highlightthickness=0)
        self.durumlar = durumlar
        self.duzenlenebilir = duzenlenebilir
        self.degisince = degisince
        self.ciz()

    def ciz(self):
        self.delete("all")
        cam = "#bfdbfe"
        self.create_rectangle(72, 126, 208, 154, fill=cam, outline="#93c5fd")
        self.create_rectangle(72, 286, 208, 314, fill=cam, outline="#93c5fd")
        self.create_text(140, 140, text="ÖN CAM", font=(FONT, 7), fill="#1e3a8a")
        self.create_text(140, 300, text="ARKA CAM", font=(FONT, 7), fill="#1e3a8a")
        for key, (etiket, (x1, y1, x2, y2), aci) in PARCALAR.items():
            d = self.durumlar.get(key, "Bilinmiyor")
            tag = f"p_{key}"
            self.create_rectangle(x1, y1, x2, y2, fill=EKS_RENK[d], outline="#334155", width=1, tags=(tag,))
            kisa = etiket.replace("Çamurluk", "Çam.").replace("Sol ", "").replace("Sağ ", "")
            self.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=kisa, angle=aci,
                             font=(FONT, 8, "bold"), fill="#0f172a", tags=(tag,))
            if self.duzenlenebilir:
                self.tag_bind(tag, "<Button-1>", lambda e, k=key: self._tikla(k))
                self.tag_bind(tag, "<Enter>", lambda e: self.configure(cursor="hand2"))
                self.tag_bind(tag, "<Leave>", lambda e: self.configure(cursor=""))

    def _tikla(self, key):
        d = self.durumlar.get(key, "Bilinmiyor")
        self.durumlar[key] = EKS_DURUM[(EKS_DURUM.index(d) + 1) % len(EKS_DURUM)]
        self.ciz()
        if self.degisince:
            self.degisince(key)


def renk_aciklamasi(master):
    f = ttk.Frame(master, style="Panel.TFrame")
    for d in EKS_DURUM:
        tk.Label(f, bg=EKS_RENK[d], width=2, relief="solid", bd=1).pack(side="left", padx=(8, 3))
        ttk.Label(f, text=d, style="Panel.TLabel", font=(FONT, 9)).pack(side="left")
    return f


def bilgi_tablosu(master, ciftler, sutun=2):
    """[(etiket, değer)] çiftlerini iki sütunlu bilgi tablosu olarak çizer."""
    f = ttk.Frame(master, style="Panel.TFrame")
    for i, (et, deger) in enumerate(ciftler):
        r, c = divmod(i, sutun)
        ttk.Label(f, text=et, style="Muted.TLabel").grid(row=r * 2, column=c, sticky="w", padx=14, pady=(8, 0))
        ttk.Label(f, text=deger if deger not in (None, "") else "-", style="Value.TLabel",
                  wraplength=300).grid(row=r * 2 + 1, column=c, sticky="w", padx=14)
    for c in range(sutun):
        f.columnconfigure(c, weight=1, uniform="b")
    return f


def alan_goster(a: dict, key: str) -> str:
    v = a.get(key)
    kind = FMAP[key][2]
    if kind == "money":
        return para(v)
    if key == "model_yili":
        return str(v) if v not in (None, "") else "-"
    if kind == "int":
        return sayi(v) + (" km" if key in ("km", "son_bakim_km") and v not in (None, "") else "")
    if kind == "date":
        return tarih(v, "-")
    return v if v not in (None, "") else "-"


# ════════════════════════════════════════════════════════════════════
#  GİRİŞ / KURULUM / KİLİT EKRANLARI
# ════════════════════════════════════════════════════════════════════


class GirisEkrani(tk.Toplevel):
    def __init__(self, uyg, basarili, kilit_modu=False):
        super().__init__(uyg.root)
        self.uyg, self.db, self.basarili = uyg, uyg.db, basarili
        self.title(APP_NAME + (" — Kilitli" if kilit_modu else " — Giriş"))
        self.configure(bg=C["header"])
        self.resizable(False, False)
        ikon_ayarla(self)
        self.protocol("WM_DELETE_WINDOW", self.uyg.cikis_kesin)
        self.ilk_kurulum = not self.db.ayar("sifre")

        kart = tk.Frame(self, bg=C["panel"], padx=36, pady=28)
        kart.pack(padx=30, pady=30)
        try:
            self._logo = ImageTk.PhotoImage(Image.open(kaynak("galeri.png")).resize((72, 72)))
            tk.Label(kart, image=self._logo, bg=C["panel"]).pack()
        except Exception:
            pass
        galeri = self.db.ayar("galeri_adi") or APP_NAME
        tk.Label(kart, text=galeri, bg=C["panel"], fg=C["text"], font=(FONT, 16, "bold")).pack(pady=(6, 0))
        alt = "İlk kurulum — yönetici şifresi belirleyin" if self.ilk_kurulum else (
            "Program kilitlendi. Devam etmek için şifrenizi girin" if kilit_modu else "Devam etmek için şifrenizi girin")
        tk.Label(kart, text=alt, bg=C["panel"], fg=C["muted"], font=(FONT, 10)).pack(pady=(2, 18))

        self.v_galeri, self.v_sifre, self.v_sifre2 = tk.StringVar(), tk.StringVar(), tk.StringVar()
        if self.ilk_kurulum:
            self._alan(kart, "Galeri / Firma Adı", self.v_galeri)
        self.e_sifre = self._alan(kart, "Şifre", self.v_sifre, gizli=True)
        if self.ilk_kurulum:
            self._alan(kart, "Şifre (Tekrar)", self.v_sifre2, gizli=True)
            tk.Label(kart, text="En az 6 karakter. Şifre geri alınamaz şekilde şifrelenerek saklanır.",
                     bg=C["panel"], fg=C["muted"], font=(FONT, 8)).pack(anchor="w")

        self.mesaj = tk.Label(kart, text="", bg=C["panel"], fg=C["red"], font=(FONT, 9))
        self.mesaj.pack(pady=(8, 4))
        self.btn = ttk.Button(kart, text="Kurulumu Tamamla" if self.ilk_kurulum else "Giriş Yap",
                              style="Accent.TButton", command=self.dene)
        self.btn.pack(fill="x", ipady=3)
        if not self.ilk_kurulum:
            l = tk.Label(kart, text="Şifremi unuttum (kurtarma kodu ile sıfırla)", bg=C["panel"],
                         fg=C["accent"], cursor="hand2", font=(FONT, 9, "underline"))
            l.pack(pady=(12, 0))
            l.bind("<Button-1>", lambda e: self.sifre_sifirla())
        self.bind("<Return>", lambda e: self.dene())
        ortala(self, 460, 560 if self.ilk_kurulum else 470)
        self.after(150, lambda: (self.lift(), self.focus_force(),
                                 (self.e_galeri if self.ilk_kurulum else self.e_sifre).focus_set()))
        self._kilit_kontrol()

    def _alan(self, kart, etiket, var, gizli=False):
        tk.Label(kart, text=etiket, bg=C["panel"], fg=C["text"], font=(FONT, 10, "bold")).pack(anchor="w")
        e = ttk.Entry(kart, textvariable=var, show="●" if gizli else "", width=36, font=(FONT, 11))
        e.pack(fill="x", pady=(2, 10))
        if etiket.startswith("Galeri"):
            self.e_galeri = e
        return e

    def _kilit_kontrol(self):
        kalan = float(self.db.ayar("kilit_bitis", 0) or 0) - time.time()
        if kalan > 0:
            self.btn.state(["disabled"])
            self.mesaj.config(text=f"Çok fazla hatalı deneme. {int(kalan) + 1} sn bekleyin.")
            self.after(1000, self._kilit_kontrol)
        else:
            self.btn.state(["!disabled"])
            if "bekleyin" in self.mesaj.cget("text"):
                self.mesaj.config(text="")

    def dene(self):
        if self.btn.instate(["disabled"]):
            return
        if self.ilk_kurulum:
            p1, p2 = self.v_sifre.get(), self.v_sifre2.get()
            if not self.v_galeri.get().strip():
                return self.mesaj.config(text="Galeri adını girin.")
            if len(p1) < 6:
                return self.mesaj.config(text="Şifre en az 6 karakter olmalı.")
            if p1 != p2:
                return self.mesaj.config(text="Şifreler eşleşmiyor.")
            self.db.ayar_yaz("galeri_adi", self.v_galeri.get().strip())
            self.db.ayar_yaz("sifre", sifre_hash(p1))
            kod = kurtarma_kodu_uret()
            self.db.ayar_yaz("kurtarma", sifre_hash(kod_normalize(kod)))
            KurtarmaKoduGoster(self, kod)
            self._tamam()
            return
        if sifre_dogru(self.v_sifre.get(), self.db.ayar("sifre")):
            self.db.ayar_yaz("hatali", 0)
            self._tamam()
        else:
            n = int(self.db.ayar("hatali", 0) or 0) + 1
            self.db.ayar_yaz("hatali", n)
            self.v_sifre.set("")
            if n >= 5:
                sure = 30 * 2 ** min(n - 5, 6)
                self.db.ayar_yaz("kilit_bitis", time.time() + sure)
                self._kilit_kontrol()
            else:
                self.mesaj.config(text=f"Hatalı şifre! ({5 - n} deneme hakkınız kaldı)")

    def _tamam(self):
        self.destroy()
        self.basarili()

    def sifre_sifirla(self):
        d = tk.Toplevel(self)
        d.title("Şifre Sıfırla")
        d.configure(bg=C["panel"])
        d.transient(self)
        d.grab_set()
        f = ttk.Frame(d, style="Panel.TFrame", padding=20)
        f.pack(fill="both", expand=True)
        vk, v1, v2 = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for i, (et, v, g) in enumerate([("Kurtarma Kodu (XXXX-XXXX-XXXX-XXXX)", vk, False),
                                        ("Yeni Şifre", v1, True), ("Yeni Şifre (Tekrar)", v2, True)]):
            ttk.Label(f, text=et, style="Panel.TLabel").grid(row=i * 2, column=0, sticky="w")
            ttk.Entry(f, textvariable=v, show="●" if g else "", width=40).grid(row=i * 2 + 1, column=0, pady=(0, 10))

        def uygula():
            kayit = self.db.ayar("kurtarma")
            if float(self.db.ayar("kilit_bitis", 0) or 0) > time.time():
                return messagebox.showerror("Bekleyin", "Çok fazla hatalı deneme yapıldı.", parent=d)
            if not kayit or not sifre_dogru(kod_normalize(vk.get()), kayit):
                n = int(self.db.ayar("hatali", 0) or 0) + 1
                self.db.ayar_yaz("hatali", n)
                if n >= 5:
                    self.db.ayar_yaz("kilit_bitis", time.time() + 30 * 2 ** min(n - 5, 6))
                return messagebox.showerror("Hata", "Kurtarma kodu hatalı.", parent=d)
            if len(v1.get()) < 6 or v1.get() != v2.get():
                return messagebox.showerror("Hata", "Şifre en az 6 karakter olmalı ve tekrarı eşleşmeli.", parent=d)
            self.db.ayar_yaz("sifre", sifre_hash(v1.get()))
            yeni = kurtarma_kodu_uret()
            self.db.ayar_yaz("kurtarma", sifre_hash(kod_normalize(yeni)))
            self.db.ayar_yaz("hatali", 0)
            d.destroy()
            messagebox.showinfo("Tamam", "Şifreniz değiştirildi.\nEski kurtarma kodu artık geçersiz; yeni kodunuz gösterilecek.", parent=self)
            KurtarmaKoduGoster(self, yeni)

        ttk.Button(f, text="Şifreyi Sıfırla", style="Accent.TButton", command=uygula).grid(row=6, column=0, sticky="ew")
        ortala(d, 400, 290)


class KurtarmaKoduGoster(tk.Toplevel):
    def __init__(self, master, kod):
        super().__init__(master)
        self.title("Kurtarma Kodu — MUTLAKA SAKLAYIN")
        self.configure(bg=C["panel"])
        self.transient(master)
        self.grab_set()
        f = ttk.Frame(self, style="Panel.TFrame", padding=24)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Şifre Kurtarma Kodunuz", style="Title.TLabel").pack()
        ttk.Label(f, style="Muted.TLabel", justify="center", wraplength=420,
                  text="Şifrenizi unutursanız bu kod ile sıfırlayabilirsiniz. Kod bir daha gösterilmeyecek. "
                       "Kağıda yazıp güvenli bir yerde saklayın.").pack(pady=8)
        e = tk.Entry(f, font=("Consolas", 18, "bold"), justify="center", relief="flat", bg="#f1f5f9",
                     fg=C["accent_dark"], readonlybackground="#f1f5f9")
        e.insert(0, kod)
        e.config(state="readonly")
        e.pack(fill="x", ipady=10, pady=8)

        def kopyala():
            self.clipboard_clear()
            self.clipboard_append(kod)
            b.config(text="Kopyalandı ✓")

        b = ttk.Button(f, text="Panoya Kopyala", command=kopyala)
        b.pack(pady=4)
        ttk.Button(f, text="Kaydettim, Devam Et", style="Accent.TButton", command=self.destroy).pack(fill="x", pady=(10, 0))
        ortala(self, 480, 330)
        self.wait_window()


# ════════════════════════════════════════════════════════════════════
#  ARAÇ EKLE / DÜZENLE FORMU
# ════════════════════════════════════════════════════════════════════


class AracFormu(tk.Toplevel):
    def __init__(self, uyg, aid=None):
        super().__init__(uyg.root)
        self.uyg, self.db, self.aid = uyg, uyg.db, aid
        self.kaydedildi = False
        self.arac = self.db.arac(aid) if aid else {}
        self.title(("Araç Düzenle — " + (self.arac.get("plaka") or "")) if aid else "Yeni Araç Ekle")
        self.configure(bg=C["bg"])
        ikon_ayarla(self)
        self.transient(uyg.root)
        self.vars, self.textler = {}, {}
        self.eks = json.loads(self.arac.get("ekspertiz") or "{}") or {k: "Bilinmiyor" for k in PARCALAR}
        secili_don = set(json.loads(self.arac.get("donanim") or "[]"))
        self.don_vars = {}

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=(12, 0))
        self.nb = nb

        for grup, baslik in [(GENEL, "Genel"), (TEKNIK, "Teknik"),
                             (BELGE, "Belgeler")]:
            sayfa = Kaydirilabilir(nb)
            nb.add(sayfa, text=baslik)
            self._alanlar(sayfa.ic, grup)

        # Ekspertiz
        s = ttk.Frame(nb, style="Panel.TFrame", padding=10)
        nb.add(s, text="Ekspertiz")
        sol = ttk.Frame(s, style="Panel.TFrame")
        sol.pack(side="left", fill="y", padx=(6, 18))
        ttk.Label(sol, text="Parçaya tıklayarak durumunu değiştirebilirsiniz", style="Muted.TLabel").pack()
        self.cizim = EkspertizCizim(sol, self.eks, True, self._eks_cizimden)
        self.cizim.pack(pady=6)
        renk_aciklamasi(sol).pack()
        sag = ttk.Frame(s, style="Panel.TFrame")
        sag.pack(side="left", fill="both", expand=True)
        self.eks_vars = {}
        grid = ttk.Frame(sag, style="Panel.TFrame")
        grid.pack(fill="x")
        for i, (k, (et, _, _)) in enumerate(PARCALAR.items()):
            ttk.Label(grid, text=et, style="Panel.TLabel").grid(row=i, column=0, sticky="w", pady=2, padx=(0, 10))
            v = tk.StringVar(value=self.eks.get(k, "Bilinmiyor"))
            cb = ttk.Combobox(grid, textvariable=v, values=EKS_DURUM, state="readonly", width=16)
            cb.grid(row=i, column=1, sticky="w", pady=2)
            cb.bind("<<ComboboxSelected>>", lambda e, kk=k: self._eks_listeden(kk))
            self.eks_vars[k] = v
        bf = ttk.Frame(sag, style="Panel.TFrame")
        bf.pack(fill="x", pady=8)
        ttk.Button(bf, text="Tümü Orijinal", command=lambda: self._eks_hepsi("Orijinal")).pack(side="left")
        ttk.Button(bf, text="Tümünü Sıfırla", command=lambda: self._eks_hepsi("Bilinmiyor")).pack(side="left", padx=6)
        ek = ttk.Frame(sag, style="Panel.TFrame")
        ek.pack(fill="x")
        self._alanlar(ek, EKS, tek_sutun=True)

        # Donanım
        sayfa = Kaydirilabilir(nb)
        nb.add(sayfa, text="Donanım")
        for grup, liste in DONANIM.items():
            lf = ttk.LabelFrame(sayfa.ic, text=grup, padding=8)
            lf.pack(fill="x", padx=10, pady=6)
            for i, d in enumerate(liste):
                v = tk.BooleanVar(value=d in secili_don)
                ttk.Checkbutton(lf, text=d, variable=v).grid(row=i // 3, column=i % 3, sticky="w", padx=6, pady=2)
                self.don_vars[d] = v
            for c in range(3):
                lf.columnconfigure(c, weight=1, uniform="d")

        # Fotoğraflar
        self._foto_sayfasi(nb)

        # Alış & Masraflar
        s = Kaydirilabilir(nb)
        nb.add(s, text="Alış & Masraf")
        self._alanlar(s.ic, ALIS)
        self._masraf_bolumu(s.ic)

        # Satış
        s = Kaydirilabilir(nb)
        nb.add(s, text="Satış")
        ttk.Label(s.ic, style="Muted.TLabel", wraplength=800,
                  text="Araç satıldığında bu bölümü doldurun ve Genel sekmesinde durumu “Satıldı” yapın "
                       "(ana ekrandaki “Satış Yap” butonu bunu otomatik yapar).").grid(
            row=0, column=0, columnspan=4, sticky="w", padx=16, pady=(12, 0))
        self._alanlar(s.ic, SATIS, bas_satir=1)

        # Notlar
        s = ttk.Frame(nb, style="Panel.TFrame", padding=12)
        nb.add(s, text="Notlar")
        for key in ("aciklama", "ic_not"):
            ttk.Label(s, text=FMAP[key][1], style="Panel.TLabel", font=(FONT, 10, "bold")).pack(anchor="w", pady=(6, 2))
            t = tk.Text(s, height=9, font=(FONT, 10), wrap="word", relief="solid", bd=1,
                        highlightthickness=0, padx=8, pady=6)
            t.pack(fill="both", expand=True)
            t.insert("1.0", self.arac.get(key) or "")
            self.textler[key] = t

        # Alt çubuk
        alt = ttk.Frame(self, padding=12)
        alt.pack(fill="x")
        self.ozet = ttk.Label(alt, text="", foreground=C["muted"])
        self.ozet.pack(side="left")
        ttk.Button(alt, text="Kaydet", style="Accent.TButton", command=self.kaydet).pack(side="right")
        ttk.Button(alt, text="İptal", command=self.destroy).pack(side="right", padx=8)
        self.bind("<Control-s>", lambda e: self.kaydet())
        self.bind("<Escape>", lambda e: self.destroy())
        for k in ("alis_fiyati", "noter_masrafi", "istenen_fiyat", "satis_fiyati"):
            self.vars[k].trace_add("write", lambda *a: self._ozet_guncelle())
        self._ozet_guncelle()
        ortala(self, 1080, 760)
        self.grab_set()
        self.after(100, lambda: self.e_ilk.focus_set())

    # ── alan üreticiler ──
    def _alanlar(self, parent, grup, tek_sutun=False, bas_satir=0):
        alanlar = [f for f in FIELDS if f[3] == grup]
        yarim = len(alanlar) if tek_sutun else (len(alanlar) + 1) // 2
        for i, (key, etiket, kind, _, sec) in enumerate(alanlar):
            col = 0 if i < yarim else 2
            row = bas_satir + (i if i < yarim else i - yarim)
            if kind == "date":
                etiket += "  (GG.AA.YYYY)"
            ttk.Label(parent, text=etiket, style="Panel.TLabel").grid(
                row=row, column=col, sticky="w", padx=(16, 8), pady=5)
            v = tk.StringVar(value=self._baslangic(key, kind))
            if kind in ("combo", "combo_ro"):
                w = ttk.Combobox(parent, textvariable=v, values=sec,
                                 state="readonly" if kind == "combo_ro" else "normal")
            else:
                w = ttk.Entry(parent, textvariable=v)
                if kind == "money":
                    w.bind("<FocusOut>", lambda e, vv=v: self._para_bicim(vv))
                    w.configure(justify="right")
                if kind == "int" and key != "model_yili":
                    w.bind("<FocusOut>", lambda e, vv=v: self._sayi_bicim(vv))
            w.grid(row=row, column=col + 1, sticky="ew", padx=(0, 18), pady=5)
            if key == "plaka":
                self.e_ilk = w
            self.vars[key] = v
        parent.columnconfigure(1, weight=1, uniform="f")
        if not tek_sutun:
            parent.columnconfigure(3, weight=1, uniform="f")

    def _baslangic(self, key, kind):
        if not self.aid:
            if key == "alis_tarihi":
                return bugun_tr()
            return VARSAYILAN.get(key, "")
        v = self.arac.get(key)
        if v is None:
            return ""
        if kind == "money":
            return para_ham(v)
        if kind == "int":
            return str(v) if key == "model_yili" else sayi(v, "")
        if kind == "date":
            return tarih(v)
        return str(v)

    @staticmethod
    def _para_bicim(v):
        try:
            p = para_coz(v.get())
            v.set(para_ham(p) if p is not None else "")
        except ValueError:
            pass

    @staticmethod
    def _sayi_bicim(v):
        try:
            n = sayi_coz(v.get())
            v.set(sayi(n, ""))
        except ValueError:
            pass

    # ── ekspertiz ──
    def _eks_cizimden(self, key):
        self.eks_vars[key].set(self.eks[key])

    def _eks_listeden(self, key):
        self.eks[key] = self.eks_vars[key].get()
        self.cizim.ciz()

    def _eks_hepsi(self, d):
        for k in PARCALAR:
            self.eks[k] = d
            self.eks_vars[k].set(d)
        self.cizim.ciz()

    # ── fotoğraflar ──
    def _foto_sayfasi(self, nb):
        s = ttk.Frame(nb, style="Panel.TFrame", padding=10)
        nb.add(s, text="Fotoğraflar")
        bar = ttk.Frame(s, style="Panel.TFrame")
        bar.pack(fill="x", pady=(0, 8))
        ttk.Button(bar, text="+ Fotoğraf Ekle", style="Accent.TButton", command=self.foto_ekle).pack(side="left")
        ttk.Button(bar, text="Kapak Yap", command=self.foto_kapak).pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="◀ Sola", command=lambda: self.foto_tasi(-1)).pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="Sağa ▶", command=lambda: self.foto_tasi(1)).pack(side="left", padx=(4, 0))
        ttk.Button(bar, text="Seçileni Kaldır", style="Danger.TButton", command=self.foto_kaldir).pack(side="left", padx=(8, 0))
        self.foto_bilgi = ttk.Label(bar, text="", style="Muted.TLabel")
        self.foto_bilgi.pack(side="right")
        self.foto_alan = Kaydirilabilir(s)
        self.foto_alan.pack(fill="both", expand=True)
        self.fotolar = [{"dosya": d, "kaynak": None} for d in (self.db.fotolar(self.aid) if self.aid else [])]
        self.foto_secili = None
        self._kucuk_cache = {}
        self.foto_ciz()

    def _kucuk(self, o):
        anahtar = o["dosya"] or o["kaynak"]
        if anahtar not in self._kucuk_cache:
            try:
                yol = kucuk_resim_yolu(o["dosya"]) if o["dosya"] else o["kaynak"]
                if o["dosya"] and not Path(yol).exists():
                    yol = FOTO / o["dosya"]
                with Image.open(yol) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((180, 135))
                    self._kucuk_cache[anahtar] = ImageTk.PhotoImage(im)
            except Exception:
                self._kucuk_cache[anahtar] = None
        return self._kucuk_cache[anahtar]

    def foto_ciz(self):
        ic = self.foto_alan.ic
        for w in ic.winfo_children():
            w.destroy()
        if not self.fotolar:
            ttk.Label(ic, text="Henüz fotoğraf eklenmedi.\n“+ Fotoğraf Ekle” ile JPG/PNG/WEBP dosyalarını seçin "
                               "(birden fazla seçebilirsiniz).", style="Muted.TLabel", justify="center").pack(pady=60)
        sutun = 5
        for i, o in enumerate(self.fotolar):
            secili = i == self.foto_secili
            kutu = tk.Frame(ic, bg=C["accent"] if secili else C["border"], padx=3, pady=3)
            kutu.grid(row=i // sutun, column=i % sutun, padx=6, pady=6)
            img = self._kucuk(o)
            lbl = tk.Label(kutu, image=img, text="" if img else "Okunamadı", bg="white", width=180 if img else 22,
                           height=135 if img else 8)
            lbl.pack()
            alt = "★ KAPAK" if i == 0 else f"{i + 1}"
            tk.Label(kutu, text=alt, bg=C["accent"] if secili else C["border"],
                     fg="white" if secili else C["text"], font=(FONT, 8, "bold")).pack(fill="x")
            for w in (kutu, lbl):
                w.bind("<Button-1>", lambda e, ii=i: self._foto_sec(ii))
        self.foto_bilgi.config(text=f"{len(self.fotolar)} fotoğraf • İlk fotoğraf kapak olarak kullanılır")

    def _foto_sec(self, i):
        self.foto_secili = i
        self.foto_ciz()

    def foto_ekle(self):
        dosyalar = filedialog.askopenfilenames(
            parent=self, title="Fotoğraf seçin",
            filetypes=[("Resimler", "*.jpg *.jpeg *.png *.webp *.bmp *.heic *.JPG *.JPEG *.PNG"), ("Tümü", "*.*")])
        for d in dosyalar:
            self.fotolar.append({"dosya": None, "kaynak": d})
        self.foto_ciz()

    def foto_kaldir(self):
        if self.foto_secili is None:
            return messagebox.showinfo("Bilgi", "Önce bir fotoğraf seçin.", parent=self)
        del self.fotolar[self.foto_secili]
        self.foto_secili = None
        self.foto_ciz()

    def foto_kapak(self):
        if self.foto_secili is None:
            return messagebox.showinfo("Bilgi", "Önce bir fotoğraf seçin.", parent=self)
        self.fotolar.insert(0, self.fotolar.pop(self.foto_secili))
        self.foto_secili = 0
        self.foto_ciz()

    def foto_tasi(self, yon):
        i = self.foto_secili
        if i is None:
            return
        j = i + yon
        if 0 <= j < len(self.fotolar):
            self.fotolar[i], self.fotolar[j] = self.fotolar[j], self.fotolar[i]
            self.foto_secili = j
            self.foto_ciz()

    # ── masraflar ──
    def _masraf_bolumu(self, parent):
        lf = ttk.LabelFrame(parent, text="Araç Masrafları (tamir, boya, bakım, temizlik, lastik, ilan vb.)", padding=10)
        lf.grid(row=100, column=0, columnspan=4, sticky="ew", padx=16, pady=14)
        giris = ttk.Frame(lf, style="Panel.TFrame")
        giris.pack(fill="x")
        self.m_tarih, self.m_acik, self.m_tutar = tk.StringVar(value=bugun_tr()), tk.StringVar(), tk.StringVar()
        ttk.Label(giris, text="Tarih", style="Panel.TLabel").pack(side="left")
        ttk.Entry(giris, textvariable=self.m_tarih, width=12).pack(side="left", padx=(4, 10))
        ttk.Label(giris, text="Açıklama", style="Panel.TLabel").pack(side="left")
        ttk.Combobox(giris, textvariable=self.m_acik, width=28, values=[
            "Boya", "Kaporta", "Mekanik tamir", "Periyodik bakım", "Lastik", "Detaylı temizlik / pasta-cila",
            "Ekspertiz ücreti", "Muayene", "Sigorta / Kasko", "İlan ücreti", "Komisyon", "Yedek parça", "Diğer"
        ]).pack(side="left", padx=(4, 10))
        ttk.Label(giris, text="Tutar ₺", style="Panel.TLabel").pack(side="left")
        ttk.Entry(giris, textvariable=self.m_tutar, width=12, justify="right").pack(side="left", padx=(4, 10))
        ttk.Button(giris, text="+ Ekle", command=self.masraf_ekle).pack(side="left")
        ttk.Button(giris, text="Seçileni Sil", style="Danger.TButton", command=self.masraf_sil).pack(side="left", padx=6)
        self.m_tree = ttk.Treeview(lf, columns=("t", "a", "u"), show="headings", height=6, style="Small.Treeview")
        for c, b, w, an in (("t", "Tarih", 110, "w"), ("a", "Açıklama", 420, "w"), ("u", "Tutar", 130, "e")):
            self.m_tree.heading(c, text=b, anchor=an)
            self.m_tree.column(c, width=w, anchor=an)
        self.m_tree.pack(fill="x", pady=(8, 0))
        self.masraflar = self.db.masraflar(self.aid) if self.aid else []
        self.masraf_ciz()

    def masraf_ciz(self):
        self.m_tree.delete(*self.m_tree.get_children())
        for i, m in enumerate(self.masraflar):
            self.m_tree.insert("", "end", iid=str(i), values=(tarih(m["tarih"]), m["aciklama"], para(m["tutar"])))
        self._ozet_guncelle()

    def masraf_ekle(self):
        try:
            t = tarih_coz(self.m_tarih.get())
            u = para_coz(self.m_tutar.get())
        except ValueError:
            return messagebox.showerror("Hata", "Tarih (GG.AA.YYYY) veya tutar hatalı.", parent=self)
        if not u or not self.m_acik.get().strip():
            return messagebox.showerror("Hata", "Açıklama ve tutar girin.", parent=self)
        self.masraflar.append({"tarih": t, "aciklama": self.m_acik.get().strip(), "tutar": u})
        self.m_acik.set("")
        self.m_tutar.set("")
        self.masraf_ciz()

    def masraf_sil(self):
        for iid in sorted(self.m_tree.selection(), key=int, reverse=True):
            del self.masraflar[int(iid)]
        self.masraf_ciz()

    def _ozet_guncelle(self):
        if not hasattr(self, "ozet") or not hasattr(self, "masraflar"):
            return

        def g(k):
            try:
                return para_coz(self.vars[k].get()) or 0
            except ValueError:
                return 0

        mal = g("alis_fiyati") + g("noter_masrafi") + sum(m["tutar"] or 0 for m in self.masraflar)
        fiyat = g("satis_fiyati") or g("istenen_fiyat")
        metin = f"Toplam Maliyet: {para(mal)}"
        if fiyat:
            metin += f"     •     {'Kâr' if g('satis_fiyati') else 'Beklenen Kâr'}: {para(fiyat - mal)}"
        self.ozet.config(text=metin)

    # ── kaydet ──
    def kaydet(self):
        veri, hatalar = {}, []
        for key, etiket, kind, _, _ in FIELDS:
            if kind == "multiline":
                veri[key] = self.textler[key].get("1.0", "end").strip() or None
                continue
            ham = self.vars[key].get().strip()
            try:
                if kind == "money":
                    veri[key] = para_coz(ham)
                elif kind == "int":
                    veri[key] = sayi_coz(ham)
                elif kind == "date":
                    veri[key] = tarih_coz(ham)
                else:
                    veri[key] = ham or None
            except ValueError:
                hatalar.append(etiket.replace(" *", ""))
        if hatalar:
            return messagebox.showerror("Hatalı Değer", "Şu alanlar hatalı:\n• " + "\n• ".join(hatalar), parent=self)
        eksik = [FMAP[k][1].replace(" *", "") for k in ("plaka", "marka", "model") if not veri[k]]
        if eksik:
            self.nb.select(0)
            return messagebox.showerror("Eksik Bilgi", "Zorunlu alanlar: " + ", ".join(eksik), parent=self)
        veri["plaka"] = " ".join(veri["plaka"].upper().split())
        yil = veri.get("model_yili")
        if yil and not (1950 <= yil <= date.today().year + 1):
            return messagebox.showerror("Hata", "Model yılı geçersiz.", parent=self)

        # aynı plaka stokta var mı?
        for a in self.db.araclar():
            if a["id"] != self.aid and a["plaka"] == veri["plaka"] and a["durum"] != "Satıldı":
                if not messagebox.askyesno("Uyarı", f"{veri['plaka']} plakalı araç zaten stokta kayıtlı.\n"
                                                     "Yine de kaydedilsin mi?", parent=self):
                    return
                break
        if veri.get("satis_fiyati") and veri.get("durum") != "Satıldı":
            if messagebox.askyesno("Durum", "Satış fiyatı girilmiş. Aracın durumu “Satıldı” yapılsın mı?", parent=self):
                veri["durum"] = "Satıldı"
                veri["satis_tarihi"] = veri.get("satis_tarihi") or date.today().isoformat()

        veri["ekspertiz"] = json.dumps(self.eks, ensure_ascii=False)
        veri["donanim"] = json.dumps(sorted(k for k, v in self.don_vars.items() if v.get()), ensure_ascii=False)
        veri["guncelleme"] = datetime.now().isoformat(timespec="seconds")
        self.config(cursor="watch")
        self.update()
        try:
            if self.aid:
                self.db.guncelle(self.aid, veri)
            else:
                veri["olusturma"] = veri["guncelleme"]
                self.aid = self.db.ekle(veri)
            foto_hata = self.db.fotolari_kaydet(self.aid, self.fotolar)
            self.db.masraflari_kaydet(self.aid, self.masraflar)
        finally:
            self.config(cursor="")
        if foto_hata:
            messagebox.showwarning("Fotoğraf", "Bazı fotoğraflar eklenemedi:\n" + "\n".join(foto_hata), parent=self)
        self.kaydedildi = True
        self.uyg.yenile(secili=self.aid)
        self.destroy()


# ════════════════════════════════════════════════════════════════════
#  SATIŞ PENCERESİ
# ════════════════════════════════════════════════════════════════════


class SatisPenceresi(tk.Toplevel):
    def __init__(self, uyg, aid):
        super().__init__(uyg.root)
        self.uyg, self.db, self.aid = uyg, uyg.db, aid
        a = self.a = self.db.arac(aid)
        self.title("Satış Yap — " + a["plaka"])
        self.configure(bg=C["panel"])
        self.transient(uyg.root)
        ikon_ayarla(self)
        f = ttk.Frame(self, style="Panel.TFrame", padding=20)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=arac_basligi(a), style="Title.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(f, text=f"{a['plaka']}   •   Maliyet: {para(maliyet(a))}   •   İstenen: {para(a.get('istenen_fiyat'))}",
                  style="Muted.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 12))
        self.v = {}
        alanlar = [("satis_fiyati", para_ham(a.get("satis_fiyati") or a.get("istenen_fiyat"))),
                   ("satis_tarihi", tarih(a.get("satis_tarihi")) or bugun_tr()),
                   ("odeme_sekli", a.get("odeme_sekli") or "Nakit"), ("kapora", para_ham(a.get("kapora"))),
                   ("alici_ad", a.get("alici_ad") or ""), ("alici_tel", a.get("alici_tel") or ""),
                   ("alici_tc", a.get("alici_tc") or ""), ("alici_adres", a.get("alici_adres") or ""),
                   ("takas_arac", a.get("takas_arac") or "")]
        for i, (k, deger) in enumerate(alanlar, start=2):
            ttk.Label(f, text=FMAP[k][1], style="Panel.TLabel").grid(row=i, column=0, sticky="w", pady=4, padx=(0, 12))
            v = tk.StringVar(value=deger)
            if FMAP[k][2] == "combo":
                w = ttk.Combobox(f, textvariable=v, values=FMAP[k][4], width=34)
            else:
                w = ttk.Entry(f, textvariable=v, width=36)
            w.grid(row=i, column=1, sticky="ew", pady=4)
            self.v[k] = v
        self.kar = ttk.Label(f, text="", style="Value.TLabel", font=(FONT, 12, "bold"))
        self.kar.grid(row=20, column=0, columnspan=2, sticky="w", pady=(12, 6))
        self.v["satis_fiyati"].trace_add("write", lambda *x: self._kar())
        self._kar()
        b = ttk.Frame(f, style="Panel.TFrame")
        b.grid(row=21, column=0, columnspan=2, sticky="e")
        ttk.Button(b, text="İptal", command=self.destroy).pack(side="right")
        ttk.Button(b, text="Satışı Kaydet", style="Accent.TButton", command=self.kaydet).pack(side="right", padx=8)
        ortala(self, 560, 560)
        self.grab_set()

    def _kar(self):
        try:
            s = para_coz(self.v["satis_fiyati"].get()) or 0
        except ValueError:
            s = 0
        k = s - maliyet(self.a)
        self.kar.config(text=f"Bu satıştan kâr: {para(k)}", foreground=C["green"] if k >= 0 else C["red"])

    def kaydet(self):
        try:
            veri = {"satis_fiyati": para_coz(self.v["satis_fiyati"].get()),
                    "satis_tarihi": tarih_coz(self.v["satis_tarihi"].get()) or date.today().isoformat(),
                    "kapora": para_coz(self.v["kapora"].get())}
        except ValueError:
            return messagebox.showerror("Hata", "Fiyat veya tarih hatalı.", parent=self)
        if not veri["satis_fiyati"]:
            return messagebox.showerror("Hata", "Satış fiyatını girin.", parent=self)
        for k in ("odeme_sekli", "alici_ad", "alici_tel", "alici_tc", "alici_adres", "takas_arac"):
            veri[k] = self.v[k].get().strip() or None
        veri["durum"] = "Satıldı"
        veri["guncelleme"] = datetime.now().isoformat(timespec="seconds")
        self.db.guncelle(self.aid, veri)
        self.uyg.yenile(secili=self.aid)
        self.destroy()


# ════════════════════════════════════════════════════════════════════
#  ARAÇ DETAY PENCERESİ
# ════════════════════════════════════════════════════════════════════


class FotoGosterici(ttk.Frame):
    def __init__(self, master, dosyalar):
        super().__init__(master, style="Panel.TFrame")
        self.dosyalar, self.i, self._img = dosyalar, 0, None
        self.ana = tk.Label(self, bg="#0f172a", fg="#94a3b8", font=(FONT, 12), cursor="hand2")
        self.ana.pack(fill="both", expand=True)
        self.ana.bind("<Configure>", lambda e: self._zamanla())
        self.ana.bind("<Double-Button-1>", lambda e: self.ac())
        bar = ttk.Frame(self, style="Panel.TFrame")
        bar.pack(fill="x", pady=6)
        ttk.Button(bar, text="◀", width=4, command=lambda: self.git(-1)).pack(side="left")
        self.sayac = ttk.Label(bar, text="", style="Muted.TLabel")
        self.sayac.pack(side="left", padx=10)
        ttk.Button(bar, text="▶", width=4, command=lambda: self.git(1)).pack(side="left")
        ttk.Label(bar, text="Büyütmek için çift tıklayın", style="Muted.TLabel").pack(side="right")
        # küçük resim şeridi
        self.serit = tk.Canvas(self, height=86, bg=C["panel"], highlightthickness=0)
        self.serit.pack(fill="x")
        sb = ttk.Scrollbar(self, orient="horizontal", command=self.serit.xview)
        self.serit.configure(xscrollcommand=sb.set)
        if len(dosyalar) > 6:
            sb.pack(fill="x")
        self._kucukler = []
        x = 0
        for j, d in enumerate(dosyalar):
            try:
                yol = kucuk_resim_yolu(d)
                with Image.open(yol if yol.exists() else FOTO / d) as im:
                    im.thumbnail((110, 80))
                    ph = ImageTk.PhotoImage(im)
            except Exception:
                continue
            self._kucukler.append(ph)
            item = self.serit.create_image(x + 2, 3, image=ph, anchor="nw", tags=(f"k{j}",))
            self.serit.tag_bind(item, "<Button-1>", lambda e, jj=j: self.goster(jj))
            x += ph.width() + 6
        self.serit.configure(scrollregion=(0, 0, x, 86))
        self._is = None

    def _zamanla(self):
        if self._is:
            self.after_cancel(self._is)
        self._is = self.after(60, lambda: self.goster(self.i))

    def git(self, yon):
        if self.dosyalar:
            self.goster((self.i + yon) % len(self.dosyalar))

    def goster(self, i):
        self.i = i
        if not self.dosyalar:
            self.ana.config(text="Bu araç için fotoğraf yok", image="")
            self.sayac.config(text="0 / 0")
            return
        w, h = max(self.ana.winfo_width(), 100), max(self.ana.winfo_height(), 100)
        try:
            with Image.open(FOTO / self.dosyalar[i]) as im:
                im = im.copy()
            im.thumbnail((w, h), Image.LANCZOS)
            self._img = ImageTk.PhotoImage(im)
            self.ana.config(image=self._img, text="")
        except Exception:
            self.ana.config(image="", text="Fotoğraf okunamadı")
        self.sayac.config(text=f"{i + 1} / {len(self.dosyalar)}")
        self.serit.delete("secim")
        bb = self.serit.bbox(f"k{i}")
        if bb:
            self.serit.create_rectangle(bb[0] - 2, bb[1] - 2, bb[2] + 1, bb[3] + 1, outline=C["accent"],
                                        width=3, tags=("secim",))

    def ac(self):
        if self.dosyalar:
            dosya_ac(FOTO / self.dosyalar[self.i])


class AracDetay(tk.Toplevel):
    def __init__(self, uyg, aid):
        super().__init__(uyg.root)
        self.uyg, self.db, self.aid = uyg, uyg.db, aid
        ikon_ayarla(self)
        self.configure(bg=C["bg"])
        self.bind("<Escape>", lambda e: self.destroy())
        self.yukle()
        ortala(self, 1320, 820)

    def yukle(self):
        for w in self.winfo_children():
            w.destroy()
        a = self.db.arac(self.aid)
        if not a:
            self.destroy()
            return
        self.a = a
        self.title(f"{a['plaka']} — {arac_basligi(a)}")
        mal = maliyet(a)

        # başlık
        h = ttk.Frame(self, style="Header.TFrame", padding=(18, 12))
        h.pack(fill="x")
        sol = ttk.Frame(h, style="Header.TFrame")
        sol.pack(side="left")
        ttk.Label(sol, text=arac_basligi(a), style="H.TLabel").pack(anchor="w")
        alt = ttk.Frame(sol, style="Header.TFrame")
        alt.pack(anchor="w", pady=(4, 0))
        tk.Label(alt, text=f" {a['plaka']} ", bg="white", fg=C["text"], font=("Consolas", 11, "bold"),
                 relief="solid", bd=1).pack(side="left")
        tk.Label(alt, text=f"  {a['durum'] or '-'}  ", bg=DURUM_RENK.get(a["durum"], "#64748b"), fg="white",
                 font=(FONT, 9, "bold")).pack(side="left", padx=8)
        g = gun_sayisi(a)
        ttk.Label(alt, style="HSub.TLabel", text=" • ".join(x for x in [
            sayi(a.get("km")) + " km" if a.get("km") is not None else "", a.get("yakit") or "",
            a.get("vites") or "", a.get("renk") or "", f"{g} gündür stokta" if g is not None and a["durum"] != "Satıldı"
            else (f"{g} günde satıldı" if g is not None else "")] if x)).pack(side="left")
        sag = ttk.Frame(h, style="Header.TFrame")
        sag.pack(side="right")
        if a["durum"] == "Satıldı":
            ttk.Label(sag, text="Satış: " + para(a.get("satis_fiyati")), style="H.TLabel").pack(anchor="e")
        else:
            ttk.Label(sag, text=para(a.get("istenen_fiyat"), "Fiyat girilmedi"), style="H.TLabel",
                      font=(FONT, 20, "bold")).pack(anchor="e")

        # butonlar
        bar = ttk.Frame(self, padding=(12, 8))
        bar.pack(fill="x", side="bottom")
        ttk.Button(bar, text="✎  Düzenle", style="Accent.TButton", command=self.duzenle).pack(side="left")
        if a["durum"] != "Satıldı":
            ttk.Button(bar, text="₺  Satış Yap", command=self.satis).pack(side="left", padx=6)
        else:
            ttk.Button(bar, text="↺  Satışı Geri Al", command=self.satis_geri).pack(side="left", padx=6)
        ttk.Button(bar, text="🖶  Müşteri Bilgi Kartı (Yazdır)", command=lambda: self.uyg.bilgi_karti(self.aid)).pack(side="left")
        ttk.Button(bar, text="Fotoğraf Klasörü", command=lambda: dosya_ac(FOTO / str(self.aid))
                   if (FOTO / str(self.aid)).exists() else None).pack(side="left", padx=6)
        ttk.Button(bar, text="Kapat", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="🗑  Sil", style="Danger.TButton", command=self.sil).pack(side="right", padx=6)

        # gövde
        pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True, padx=12, pady=(10, 0))
        sol = ttk.Frame(pw, style="Panel.TFrame", padding=8)
        self.gosterici = FotoGosterici(sol, self.db.fotolar(self.aid))
        self.gosterici.pack(fill="both", expand=True)
        pw.add(sol, weight=3)
        self.bind("<Left>", lambda e: self.gosterici.git(-1))
        self.bind("<Right>", lambda e: self.gosterici.git(1))

        nb = ttk.Notebook(pw)
        pw.add(nb, weight=2)

        def sekme(baslik, grup):
            s = Kaydirilabilir(nb)
            nb.add(s, text=baslik)
            bilgi_tablosu(s.ic, [(FMAP[f[0]][1].replace(" *", ""), alan_goster(a, f[0]))
                                 for f in FIELDS if f[3] == grup]).pack(fill="x", pady=6)
            return s

        sekme(" Genel ", GENEL)
        sekme(" Teknik ", TEKNIK)
        sekme(" Belgeler ", BELGE)

        # ekspertiz
        s = Kaydirilabilir(nb)
        nb.add(s, text=" Ekspertiz ")
        eks = json.loads(a.get("ekspertiz") or "{}")
        ust = ttk.Frame(s.ic, style="Panel.TFrame")
        ust.pack(fill="x", pady=8)
        EkspertizCizim(ust, eks).pack(side="left", padx=10)
        liste = ttk.Frame(ust, style="Panel.TFrame")
        liste.pack(side="left", fill="both", expand=True, padx=6)
        for k, (et, _, _) in PARCALAR.items():
            d = eks.get(k, "Bilinmiyor")
            r = ttk.Frame(liste, style="Panel.TFrame")
            r.pack(fill="x", pady=1)
            tk.Label(r, bg=EKS_RENK[d], width=2).pack(side="left")
            ttk.Label(r, text=f"  {et}", style="Panel.TLabel", width=20).pack(side="left")
            ttk.Label(r, text=d, style="Value.TLabel").pack(side="left")
        ozet = {d: sum(1 for k in PARCALAR if eks.get(k, "Bilinmiyor") == d) for d in EKS_DURUM}
        ttk.Label(s.ic, style="Value.TLabel", text="Özet: " + ", ".join(
            f"{n} {d.lower()}" for d, n in ozet.items() if n and d != "Bilinmiyor") or "Özet: Ekspertiz girilmemiş"
                  ).pack(anchor="w", padx=14)
        bilgi_tablosu(s.ic, [(FMAP[k][1], alan_goster(a, k)) for k in ("eks_tarih", "eks_firma", "eks_not")]
                      + [("Ağır Hasar Kaydı", alan_goster(a, "agir_hasar")), ("Tramer", alan_goster(a, "tramer"))]
                      ).pack(fill="x", pady=6)

        # donanım
        s = Kaydirilabilir(nb)
        nb.add(s, text=" Donanım ")
        don = set(json.loads(a.get("donanim") or "[]"))
        if not don:
            ttk.Label(s.ic, text="Donanım bilgisi girilmemiş.", style="Muted.TLabel").pack(pady=20)
        for grup, liste in DONANIM.items():
            var = [d for d in liste if d in don]
            if var:
                lf = ttk.LabelFrame(s.ic, text=f"{grup} ({len(var)})", padding=6)
                lf.pack(fill="x", padx=8, pady=5)
                for i, d in enumerate(var):
                    ttk.Label(lf, text="✓ " + d, style="Panel.TLabel").grid(row=i // 2, column=i % 2, sticky="w", padx=6)
                lf.columnconfigure(0, weight=1)
                lf.columnconfigure(1, weight=1)

        # finans
        s = Kaydirilabilir(nb)
        nb.add(s, text=" Alış / Satış / Kâr ")
        ms = self.db.masraflar(self.aid)
        ciftler = [("Alış Tarihi", tarih(a.get("alis_tarihi"), "-")), ("Alış Fiyatı", para(a.get("alis_fiyati"))),
                   ("Noter / Devir", para(a.get("noter_masrafi"))), ("Diğer Masraflar", para(a.get("masraf_toplam"))),
                   ("TOPLAM MALİYET", para(mal)), ("İstenen Fiyat", para(a.get("istenen_fiyat"))),
                   ("Pazarlık Alt Sınırı", para(a.get("pazarlik_alt"))),
                   ("Beklenen Kâr", para(a["istenen_fiyat"] - mal) if a.get("istenen_fiyat") else "-")]
        if a["durum"] == "Satıldı" or a.get("satis_fiyati"):
            k = (a.get("satis_fiyati") or 0) - mal
            ciftler += [("Satış Tarihi", tarih(a.get("satis_tarihi"), "-")), ("Satış Fiyatı", para(a.get("satis_fiyati"))),
                        ("GERÇEKLEŞEN KÂR", para(k)),
                        ("Kâr Oranı", f"%{k / mal * 100:.1f}" if mal else "-")]
        if a.get("kapora"):
            ciftler.append(("Alınan Kapora", para(a.get("kapora"))))
        bilgi_tablosu(s.ic, ciftler).pack(fill="x", pady=6)
        if ms:
            lf = ttk.LabelFrame(s.ic, text="Masraf Dökümü", padding=6)
            lf.pack(fill="x", padx=8, pady=8)
            for m in ms:
                r = ttk.Frame(lf, style="Panel.TFrame")
                r.pack(fill="x")
                ttk.Label(r, text=tarih(m["tarih"]), style="Muted.TLabel", width=12).pack(side="left")
                ttk.Label(r, text=m["aciklama"], style="Panel.TLabel").pack(side="left")
                ttk.Label(r, text=para(m["tutar"]), style="Value.TLabel").pack(side="right")
        lf = ttk.LabelFrame(s.ic, text="Alınan Kişi / Firma", padding=4)
        lf.pack(fill="x", padx=8, pady=4)
        bilgi_tablosu(lf, [(FMAP[k][1], alan_goster(a, k)) for k in
                           ("satici_ad", "satici_tel", "satici_tc", "alis_odeme", "satici_adres")]).pack(fill="x")
        if a["durum"] == "Satıldı":
            lf = ttk.LabelFrame(s.ic, text="Alıcı", padding=4)
            lf.pack(fill="x", padx=8, pady=4)
            bilgi_tablosu(lf, [(FMAP[k][1], alan_goster(a, k)) for k in
                               ("alici_ad", "alici_tel", "alici_tc", "odeme_sekli", "alici_adres", "takas_arac")]).pack(fill="x")

        # açıklama
        s = ttk.Frame(nb, style="Panel.TFrame", padding=10)
        nb.add(s, text=" Açıklama ")
        for k in ("aciklama", "ic_not"):
            ttk.Label(s, text=FMAP[k][1], style="Value.TLabel").pack(anchor="w", pady=(6, 2))
            t = tk.Text(s, height=10, wrap="word", font=(FONT, 10), relief="flat", bg="#f8fafc", padx=8, pady=6)
            t.insert("1.0", a.get(k) or "-")
            t.config(state="disabled")
            t.pack(fill="both", expand=True)
        ttk.Label(s, style="Muted.TLabel", text=f"Kayıt: {(a.get('olusturma') or '-').replace('T', ' ')}   •   "
                                                 f"Son güncelleme: {(a.get('guncelleme') or '-').replace('T', ' ')}").pack(anchor="w", pady=6)

    def duzenle(self):
        f = AracFormu(self.uyg, self.aid)
        self.wait_window(f)
        if self.winfo_exists():
            self.yukle()

    def satis(self):
        f = SatisPenceresi(self.uyg, self.aid)
        self.wait_window(f)
        if self.winfo_exists():
            self.yukle()

    def satis_geri(self):
        if messagebox.askyesno("Satışı Geri Al", "Araç tekrar “Tezgahta” durumuna alınsın mı?\n"
                                                 "(Alıcı ve satış bilgileri silinir.)", parent=self):
            self.db.guncelle(self.aid, {k: None for k in ("satis_fiyati", "satis_tarihi", "alici_ad", "alici_tel",
                                                            "alici_tc", "alici_adres", "odeme_sekli", "takas_arac")}
                             | {"durum": "Tezgahta"})
            self.uyg.yenile(secili=self.aid)
            self.yukle()

    def sil(self):
        if self.uyg.sil(self.aid, parent=self):
            self.destroy()


# ════════════════════════════════════════════════════════════════════
#  AYARLAR
# ════════════════════════════════════════════════════════════════════


class Ayarlar(tk.Toplevel):
    def __init__(self, uyg):
        super().__init__(uyg.root)
        self.uyg, self.db = uyg, uyg.db
        self.title("Ayarlar")
        self.configure(bg=C["panel"])
        self.transient(uyg.root)
        ikon_ayarla(self)
        b = ttk.Frame(self, style="Panel.TFrame", padding=(20, 10))
        b.pack(fill="x", side="bottom")
        ttk.Button(b, text="Kaydet", style="Accent.TButton", command=self.kaydet).pack(side="right")
        ttk.Button(b, text="İptal", command=self.destroy).pack(side="right", padx=8)
        ttk.Button(b, text="Veri Klasörünü Aç", command=lambda: dosya_ac(VERI)).pack(side="left")
        f = ttk.Frame(self, style="Panel.TFrame", padding=(20, 14, 20, 0))
        f.pack(fill="both", expand=True)
        lf = ttk.LabelFrame(f, text="Galeri Bilgileri (bilgi kartlarında görünür)", padding=10)
        lf.pack(fill="x")
        self.v = {}
        for i, (k, et) in enumerate([("galeri_adi", "Galeri Adı"), ("galeri_tel", "Telefon"),
                                     ("galeri_adres", "Adres"), ("galeri_web", "Web / Sosyal Medya")]):
            ttk.Label(lf, text=et, style="Panel.TLabel").grid(row=i, column=0, sticky="w", pady=3)
            self.v[k] = tk.StringVar(value=self.db.ayar(k, "") or "")
            ttk.Entry(lf, textvariable=self.v[k], width=46).grid(row=i, column=1, sticky="ew", pady=3, padx=8)
        lf2 = ttk.LabelFrame(f, text="Güvenlik", padding=10)
        lf2.pack(fill="x", pady=8)
        ttk.Label(lf2, text="Otomatik kilit (dakika, 0 = kapalı)", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        self.v["oto_kilit"] = tk.StringVar(value=self.db.ayar("oto_kilit", "10"))
        ttk.Spinbox(lf2, from_=0, to=240, textvariable=self.v["oto_kilit"], width=8).grid(row=0, column=1, sticky="w", padx=8)
        self.p0, self.p1, self.p2 = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for i, (et, v) in enumerate([("Mevcut Şifre", self.p0), ("Yeni Şifre", self.p1), ("Yeni Şifre (Tekrar)", self.p2)], 1):
            ttk.Label(lf2, text=et, style="Panel.TLabel").grid(row=i, column=0, sticky="w", pady=3)
            ttk.Entry(lf2, textvariable=v, show="●", width=30).grid(row=i, column=1, sticky="w", pady=3, padx=8)
        ttk.Label(lf2, text="Şifreyi değiştirmek istemiyorsanız boş bırakın.", style="Muted.TLabel").grid(
            row=4, column=0, columnspan=2, sticky="w")
        ttk.Button(lf2, text="Yeni Kurtarma Kodu Oluştur", command=self.yeni_kod).grid(row=5, column=0, sticky="w", pady=(8, 0))
        lf3 = ttk.LabelFrame(f, text="Yedekleme (bilgisayarın içinde)", padding=10)
        lf3.pack(fill="x", pady=(0, 8))
        ttk.Label(lf3, text="Yedek klasörü", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        self.v["yedek_klasoru"] = tk.StringVar(value=str(uyg.yedek_kok()))
        ttk.Entry(lf3, textvariable=self.v["yedek_klasoru"], width=34).grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Button(lf3, text="Değiştir…", command=self.klasor_sec).grid(row=0, column=2)
        ttk.Label(lf3, text="Otomatik yedek aralığı (saat, 0 = kapalı)", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=6)
        self.v["oto_yedek_saat"] = tk.StringVar(value=self.db.ayar("oto_yedek_saat", "1"))
        ttk.Spinbox(lf3, from_=0, to=24, textvariable=self.v["oto_yedek_saat"], width=8).grid(row=1, column=1, sticky="w", padx=8)
        ttk.Label(lf3, style="Muted.TLabel", wraplength=470, justify="left",
                  text="Otomatik yedek yalnızca veri değiştiğinde alınır, ayrıca programdan çıkarken de alınır. "
                       f"Son {OTO_YEDEK_SAKLA} otomatik yedek saklanır, manuel yedekler silinmez.").grid(
            row=2, column=0, columnspan=3, sticky="w")
        ttk.Button(lf3, text="USB / Harici Diske Yedekle…",
                   command=lambda: uyg.farkli_yere_yedekle(self)).grid(row=3, column=0, sticky="w", pady=(8, 0))
        lf3.columnconfigure(1, weight=1)
        ttk.Label(f, text=f"Veri klasörü: {VERI}", style="Muted.TLabel", wraplength=540).pack(anchor="w")
        ortala(self, 600, 800)
        self.grab_set()

    def klasor_sec(self):
        d = filedialog.askdirectory(parent=self, title="Yedek klasörünü seçin", initialdir=self.v["yedek_klasoru"].get())
        if d:
            self.v["yedek_klasoru"].set(d)

    def yeni_kod(self):
        if not sifre_dogru(self.p0.get(), self.db.ayar("sifre")):
            return messagebox.showerror("Hata", "Önce “Mevcut Şifre” alanına şifrenizi girin.", parent=self)
        kod = kurtarma_kodu_uret()
        self.db.ayar_yaz("kurtarma", sifre_hash(kod_normalize(kod)))
        KurtarmaKoduGoster(self, kod)

    def kaydet(self):
        if self.p1.get() or self.p2.get():
            if not sifre_dogru(self.p0.get(), self.db.ayar("sifre")):
                return messagebox.showerror("Hata", "Mevcut şifre hatalı.", parent=self)
            if len(self.p1.get()) < 6 or self.p1.get() != self.p2.get():
                return messagebox.showerror("Hata", "Yeni şifre en az 6 karakter olmalı ve tekrarı eşleşmeli.", parent=self)
            self.db.ayar_yaz("sifre", sifre_hash(self.p1.get()))
            messagebox.showinfo("Tamam", "Şifre değiştirildi.", parent=self)
        try:
            dk = max(0, int(self.v["oto_kilit"].get()))
        except ValueError:
            dk = 10
        self.db.ayar_yaz("oto_kilit", dk)
        yk = Path(self.v["yedek_klasoru"].get().strip() or YEDEK_VARSAYILAN)
        if not _yazilabilir(yk):
            return messagebox.showerror("Hata", f"Yedek klasörüne yazılamıyor:\n{yk}", parent=self)
        self.db.ayar_yaz("yedek_klasoru", "" if yk == YEDEK_VARSAYILAN else str(yk))
        try:
            self.db.ayar_yaz("oto_yedek_saat", max(0.0, float(self.v["oto_yedek_saat"].get().replace(",", "."))))
        except ValueError:
            pass
        self.uyg._yedek_etiketi()
        for k in ("galeri_adi", "galeri_tel", "galeri_adres", "galeri_web"):
            self.db.ayar_yaz(k, self.v[k].get().strip())
        self.uyg.baslik_guncelle()
        self.destroy()


# ════════════════════════════════════════════════════════════════════
#  ANA UYGULAMA
# ════════════════════════════════════════════════════════════════════


SUTUNLAR = [("plaka", "Plaka", 100, "w"), ("arac", "Marka / Model", 270, "w"), ("yil", "Yıl", 55, "center"),
            ("km", "KM", 90, "e"), ("yakit", "Yakıt", 90, "w"), ("vites", "Vites", 85, "w"),
            ("renk", "Renk", 80, "w"), ("durum", "Durum", 135, "w"), ("maliyet", "Maliyet", 115, "e"),
            ("fiyat", "Fiyat", 115, "e"), ("kar", "Kâr", 110, "e"), ("gun", "Gün", 55, "center")]


class Uygulama:
    def __init__(self):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP_NAME)
        ikon_ayarla(self.root)
        stil_kur(self.root)
        self.db = Veritabani(DB_YOLU)
        self.kucuk_cache = {}
        self.sirala, self.ters = "id", True
        self.son_hareket = time.time()
        self.kilitli = True
        self.arayuz_kuruldu = False
        GirisEkrani(self, self.giris_basarili)

    # ── başlangıç ──
    def giris_basarili(self):
        self.kilitli = False
        self.son_hareket = time.time()
        if not self.arayuz_kuruldu:
            self.arayuz()
            self.arayuz_kuruldu = True
            ortala(self.root, 1440, 860)
            self.root.deiconify()
            try:
                self.root.state("zoomed")
            except tk.TclError:
                pass
            self.yenile()
            self.root.after(30_000, self._kilit_kontrol)
            self._yedek_etiketi()
            self.root.after(3_000, self._oto_yedek_kontrol)
        else:
            self.root.deiconify()
            for w in self._gizlenenler:
                try:
                    w.deiconify()
                except tk.TclError:
                    pass

    def arayuz(self):
        r = self.root
        r.protocol("WM_DELETE_WINDOW", self.cikis)
        for ev in ("<Any-KeyPress>", "<Any-Button>", "<Motion>"):
            r.bind_all(ev, self._hareket, add="+")

        # üst başlık
        h = ttk.Frame(r, style="Header.TFrame", padding=(18, 10))
        h.pack(fill="x")
        try:
            self._hlogo = ImageTk.PhotoImage(Image.open(kaynak("galeri.png")).resize((40, 40)))
            tk.Label(h, image=self._hlogo, bg=C["header"]).pack(side="left", padx=(0, 10))
        except Exception:
            pass
        bf = ttk.Frame(h, style="Header.TFrame")
        bf.pack(side="left")
        self.l_baslik = ttk.Label(bf, text="", style="H.TLabel")
        self.l_baslik.pack(anchor="w")
        ttk.Label(bf, text=f"{APP_NAME}  v{APP_VERSION}  •  Çevrimdışı", style="HSub.TLabel").pack(anchor="w")
        ttk.Button(h, text="🔒 Kilitle", style="Head.TButton", command=self.kilitle).pack(side="right")
        ttk.Button(h, text="⚙ Ayarlar", style="Head.TButton", command=lambda: Ayarlar(self)).pack(side="right", padx=6)
        ttk.Button(h, text="Geri Yükle", style="Head.TButton", command=self.geri_yukle).pack(side="right")
        ttk.Button(h, text="📁 Yedekler", style="Head.TButton",
                   command=lambda: dosya_ac(self.yedek_kok())).pack(side="right", padx=6)
        ttk.Button(h, text="💾  ŞİMDİ YEDEKLE", style="Accent.TButton", command=self.simdi_yedekle).pack(side="right")
        ttk.Button(h, text="Excel'e Aktar", style="Head.TButton", command=self.disa_aktar).pack(side="right")
        self.baslik_guncelle()

        # istatistik kartları
        kf = ttk.Frame(r, padding=(12, 12, 12, 0))
        kf.pack(fill="x")
        self.kartlar = {}
        for i, (k, et, renk) in enumerate([("tezgah", "Tezgahtaki Araç", C["green"]), ("kapora", "Kaporalı / Serviste", C["orange"]),
                                           ("stok_mal", "Stok Maliyeti", C["accent"]), ("stok_deger", "Stok Satış Değeri", "#0891b2"),
                                           ("ay_satis", "Bu Ay Satılan", "#7c3aed"), ("ay_kar", "Bu Ay Kâr", C["green"]),
                                           ("top_kar", "Toplam Kâr", "#0f766e")]):
            c = tk.Frame(kf, bg=C["panel"], highlightbackground=C["border"], highlightthickness=1)
            c.grid(row=0, column=i, sticky="ew", padx=5)
            kf.columnconfigure(i, weight=1, uniform="k")
            tk.Frame(c, bg=renk, height=4).pack(fill="x")
            tk.Label(c, text=et, bg=C["panel"], fg=C["muted"], font=(FONT, 9)).pack(anchor="w", padx=12, pady=(8, 0))
            l = tk.Label(c, text="-", bg=C["panel"], fg=C["text"], font=(FONT, 16, "bold"))
            l.pack(anchor="w", padx=12, pady=(0, 10))
            self.kartlar[k] = l

        # araç çubuğu
        tb = ttk.Frame(r, padding=(17, 12, 17, 8))
        tb.pack(fill="x")
        ttk.Button(tb, text="＋  Yeni Araç", style="Accent.TButton", command=self.yeni).pack(side="left")
        ttk.Button(tb, text="Detay", command=self.detay).pack(side="left", padx=(8, 0))
        ttk.Button(tb, text="Düzenle", command=self.duzenle).pack(side="left", padx=(6, 0))
        ttk.Button(tb, text="Satış Yap", command=self.satis).pack(side="left", padx=(6, 0))
        ttk.Button(tb, text="Sil", style="Danger.TButton", command=lambda: self.sil()).pack(side="left", padx=(6, 0))

        self.v_ara = tk.StringVar()
        self.v_durum = tk.StringVar(value="Stoktakiler")
        self.v_yakit = tk.StringVar(value="Tümü")
        self.v_vites = tk.StringVar(value="Tümü")
        self.v_marka = tk.StringVar(value="Tümü")
        ff = ttk.Frame(tb)
        ff.pack(side="right")
        for et, v, deg, gen in [("Marka", self.v_marka, ["Tümü"], 14),
                                ("Vites", self.v_vites, ["Tümü"] + FMAP["vites"][4], 11),
                                ("Yakıt", self.v_yakit, ["Tümü"] + FMAP["yakit"][4], 13),
                                ("Durum", self.v_durum, ["Stoktakiler", "Tümü"] + DURUMLAR, 18)]:
            ttk.Label(ff, text=et).pack(side="left", padx=(10, 4))
            cb = ttk.Combobox(ff, textvariable=v, values=deg, state="readonly", width=gen)
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", lambda e: self.listele())
            if et == "Marka":
                self.cb_marka = cb
        ttk.Label(ff, text="🔍").pack(side="left", padx=(14, 4))
        self.e_ara = ttk.Entry(ff, textvariable=self.v_ara, width=30)
        self.e_ara.pack(side="left")
        self.v_ara.trace_add("write", lambda *a: self.listele())

        # tablo
        tf = ttk.Frame(r, padding=(17, 0, 17, 0))
        tf.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tf, columns=[c[0] for c in SUTUNLAR], show="tree headings", selectmode="browse")
        self.tree.column("#0", width=86, stretch=False, anchor="center")
        self.tree.heading("#0", text="Foto")
        for k, b, w, an in SUTUNLAR:
            self.tree.heading(k, text=b, anchor=an, command=lambda kk=k: self.sirala_degis(kk))
            self.tree.column(k, width=w, anchor=an, stretch=k == "arac")
        vsb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        for d, z in DURUM_ZEMIN.items():
            self.tree.tag_configure(d, background=z, foreground="#64748b" if d == "Satıldı" else C["text"])
        self.tree.bind("<Double-1>", lambda e: self.detay() if self.tree.identify_row(e.y) else None)
        self.tree.bind("<Return>", lambda e: self.detay())
        self.tree.bind("<Delete>", lambda e: self.sil())
        self.tree.bind("<Button-3>", self._sag_menu)

        self.menu = tk.Menu(r, tearoff=0, font=(FONT, 10))
        self.menu.add_command(label="Detayları Göster", command=self.detay)
        self.menu.add_command(label="Düzenle", command=self.duzenle)
        self.menu.add_command(label="Satış Yap", command=self.satis)
        self.menu.add_command(label="Müşteri Bilgi Kartı", command=lambda: self.bilgi_karti(self.secili()))
        self.menu.add_separator()
        self.menu.add_command(label="Sil", command=lambda: self.sil())

        # durum çubuğu
        alt = ttk.Frame(r)
        alt.pack(fill="x")
        self.l_yedek = ttk.Label(alt, text="", padding=(18, 6), foreground=C["muted"], cursor="hand2")
        self.l_yedek.pack(side="right")
        self.l_yedek.bind("<Button-1>", lambda e: dosya_ac(self.yedek_kok()))
        self.l_durum = ttk.Label(alt, text="", padding=(18, 6), foreground=C["muted"])
        self.l_durum.pack(side="left", fill="x")

        r.bind("<Control-n>", lambda e: self.yeni())
        r.bind("<Control-f>", lambda e: self.e_ara.focus_set())
        r.bind("<F5>", lambda e: self.yenile())

    def baslik_guncelle(self):
        ad = self.db.ayar("galeri_adi") or APP_NAME
        self.root.title(f"{ad} — {APP_NAME}")
        if hasattr(self, "l_baslik"):
            self.l_baslik.config(text=ad)

    # ── kilit ──
    def _hareket(self, _=None):
        self.son_hareket = time.time()

    def _kilit_kontrol(self):
        try:
            dk = int(self.db.ayar("oto_kilit", "10") or 0)
        except ValueError:
            dk = 10
        if dk and not self.kilitli and time.time() - self.son_hareket > dk * 60:
            self.kilitle()
        self.root.after(30_000, self._kilit_kontrol)

    def kilitle(self):
        if self.kilitli:
            return
        self.kilitli = True
        self._gizlenenler = [w for w in self.root.winfo_children()
                             if isinstance(w, tk.Toplevel) and w.winfo_viewable()]
        for w in self._gizlenenler:
            w.withdraw()
        self.root.withdraw()
        GirisEkrani(self, self.giris_basarili, kilit_modu=True)

    # ── veri / liste ──
    def yenile(self, secili=None):
        self.tum = self.db.araclar()
        markalar = sorted({a["marka"] for a in self.tum if a.get("marka")}, key=tr_lower)
        self.cb_marka.config(values=["Tümü"] + markalar)
        self.istatistik()
        self.listele(secili)

    def istatistik(self):
        stok = [a for a in self.tum if a["durum"] != "Satıldı"]
        satilan = [a for a in self.tum if a["durum"] == "Satıldı"]
        bu_ay = date.today().strftime("%Y-%m")
        ay = [a for a in satilan if (a.get("satis_tarihi") or "").startswith(bu_ay)]
        kar = lambda l: sum((a.get("satis_fiyati") or 0) - maliyet(a) for a in l)
        self.kartlar["tezgah"].config(text=str(sum(1 for a in stok if a["durum"] == "Tezgahta")))
        self.kartlar["kapora"].config(text=f"{sum(1 for a in stok if a['durum'] == 'Kaporalı')} / "
                                           f"{sum(1 for a in stok if a['durum'] == 'Serviste / Hazırlıkta')}")
        self.kartlar["stok_mal"].config(text=para(sum(maliyet(a) for a in stok), "0 ₺"))
        self.kartlar["stok_deger"].config(text=para(sum(a.get("istenen_fiyat") or 0 for a in stok), "0 ₺"))
        self.kartlar["ay_satis"].config(text=str(len(ay)))
        k = kar(ay)
        self.kartlar["ay_kar"].config(text=para(k, "0 ₺"), fg=C["green"] if k >= 0 else C["red"])
        k = kar(satilan)
        self.kartlar["top_kar"].config(text=para(k, "0 ₺"), fg="#0f766e" if k >= 0 else C["red"])

    def _kucuk(self, rel):
        if not rel:
            return ""
        if rel not in self.kucuk_cache:
            try:
                yol = kucuk_resim_yolu(rel)
                with Image.open(yol if yol.exists() else FOTO / rel) as im:
                    im = im.convert("RGB")
                    im.thumbnail((76, 50))
                    zemin = Image.new("RGB", (76, 50), "#e2e8f0")
                    zemin.paste(im, ((76 - im.width) // 2, (50 - im.height) // 2))
                    self.kucuk_cache[rel] = ImageTk.PhotoImage(zemin)
            except Exception:
                self.kucuk_cache[rel] = ""
        return self.kucuk_cache[rel]

    def _satir(self, a):
        mal = maliyet(a)
        satildi = a["durum"] == "Satıldı"
        fiyat = a.get("satis_fiyati") if satildi else a.get("istenen_fiyat")
        kar = (fiyat - mal) if fiyat else None
        g = gun_sayisi(a)
        return {
            "plaka": a.get("plaka") or "", "arac": " ".join(x for x in (a.get("marka"), a.get("model"), a.get("paket")) if x),
            "yil": a.get("model_yili") or "", "km": sayi(a.get("km"), ""), "yakit": a.get("yakit") or "",
            "vites": a.get("vites") or "", "renk": a.get("renk") or "", "durum": "● " + (a.get("durum") or ""),
            "maliyet": para(mal) if mal else "-", "fiyat": para(fiyat),
            "kar": ("" if satildi else "~") + para(kar) if kar is not None else "-",
            "gun": g if g is not None else "", "_kar": kar, "_mal": mal, "_fiyat": fiyat, "_gun": g,
        }

    def listele(self, secili=None):
        if not hasattr(self, "tum"):
            return
        q = tr_lower(self.v_ara.get()).strip()
        d, y, v, m = self.v_durum.get(), self.v_yakit.get(), self.v_vites.get(), self.v_marka.get()
        sonuc = []
        for a in self.tum:
            if d == "Stoktakiler" and a["durum"] == "Satıldı":
                continue
            if d not in ("Stoktakiler", "Tümü") and a["durum"] != d:
                continue
            if y != "Tümü" and a.get("yakit") != y:
                continue
            if v != "Tümü" and a.get("vites") != v:
                continue
            if m != "Tümü" and a.get("marka") != m:
                continue
            if q:
                metin = tr_lower(" ".join(str(a.get(k) or "") for k in (
                    "plaka", "marka", "model", "paket", "renk", "model_yili", "sasi_no", "satici_ad",
                    "alici_ad", "konum", "kasa_tipi", "alici_tel", "satici_tel")))
                if not all(p in metin for p in q.split()):
                    continue
            sonuc.append((a, self._satir(a)))

        anahtar = {"km": lambda t: t[0].get("km") or 0, "yil": lambda t: t[0].get("model_yili") or 0,
                   "maliyet": lambda t: t[1]["_mal"], "fiyat": lambda t: t[1]["_fiyat"] or 0,
                   "kar": lambda t: t[1]["_kar"] or 0, "gun": lambda t: t[1]["_gun"] or 0,
                   "id": lambda t: t[0]["id"]}.get(self.sirala, lambda t: tr_lower(t[1].get(self.sirala, "")))
        sonuc.sort(key=anahtar, reverse=self.ters)

        self.tree.delete(*self.tree.get_children())
        for a, s in sonuc:
            self.tree.insert("", "end", iid=str(a["id"]), image=self._kucuk(a.get("kapak")),
                             values=[s[k] for k, *_ in SUTUNLAR], tags=(a["durum"],))
        for k, b, *_ in SUTUNLAR:
            ok = (" ▼" if self.ters else " ▲") if k == self.sirala else ""
            self.tree.heading(k, text=b + ok)
        if secili and self.tree.exists(str(secili)):
            self.tree.selection_set(str(secili))
            self.tree.see(str(secili))

        uyarilar = []
        sinir = date.today().toordinal() + 30
        for a in self.tum:
            if a["durum"] == "Satıldı":
                continue
            for k, et in (("muayene_bitis", "muayene"), ("sigorta_bitis", "trafik sigortası")):
                if a.get(k):
                    try:
                        if date.fromisoformat(a[k]).toordinal() <= sinir:
                            uyarilar.append(f"{a['plaka']} {et} ({tarih(a[k])})")
                    except ValueError:
                        pass
        metin = f"{len(sonuc)} araç listeleniyor  •  Toplam kayıt: {len(self.tum)}"
        if uyarilar:
            metin += "     ⚠ 30 gün içinde dolan / dolmuş: " + ", ".join(uyarilar[:6]) + (" …" if len(uyarilar) > 6 else "")
        self.l_durum.config(text=metin, foreground=C["orange"] if uyarilar else C["muted"])

    def sirala_degis(self, k):
        if self.sirala == k:
            self.ters = not self.ters
        else:
            self.sirala, self.ters = k, k in ("km", "maliyet", "fiyat", "kar", "gun", "yil")
        self.listele(self.secili(sessiz=True))

    def secili(self, sessiz=False):
        s = self.tree.selection()
        if not s:
            if not sessiz:
                messagebox.showinfo("Bilgi", "Lütfen listeden bir araç seçin.", parent=self.root)
            return None
        return int(s[0])

    def _sag_menu(self, e):
        row = self.tree.identify_row(e.y)
        if row:
            self.tree.selection_set(row)
            self.menu.tk_popup(e.x_root, e.y_root)

    # ── işlemler ──
    def yeni(self):
        AracFormu(self)

    def detay(self):
        aid = self.secili()
        if aid:
            AracDetay(self, aid)

    def duzenle(self):
        aid = self.secili()
        if aid:
            AracFormu(self, aid)

    def satis(self):
        aid = self.secili()
        if not aid:
            return
        if self.db.arac(aid)["durum"] == "Satıldı":
            return messagebox.showinfo("Bilgi", "Bu araç zaten satılmış.", parent=self.root)
        SatisPenceresi(self, aid)

    def sil(self, aid=None, parent=None):
        aid = aid or self.secili()
        if not aid:
            return False
        a = self.db.arac(aid)
        if not messagebox.askyesno(
                "Aracı Sil", f"{a['plaka']} — {arac_basligi(a)}\n\nBu araç, tüm fotoğrafları ve masraf kayıtlarıyla "
                             "birlikte KALICI olarak silinecek.\n\nEmin misiniz?\n\n"
                             "(İpucu: Satılan araçları silmek yerine “Satış Yap” ile arşivlemeniz önerilir; "
                             "böylece kâr raporlarında görünmeye devam eder.)",
                icon="warning", parent=parent or self.root):
            return False
        self.db.sil(aid)
        for k in [k for k in self.kucuk_cache if k.startswith(f"{aid}/")]:
            del self.kucuk_cache[k]
        self.yenile()
        return True

    # ── dışa aktarma / bilgi kartı ──
    def disa_aktar(self):
        yol = filedialog.asksaveasfilename(
            parent=self.root, title="Excel (CSV) olarak kaydet", defaultextension=".csv",
            initialfile=f"Arac_Listesi_{date.today():%Y%m%d}.csv", filetypes=[("CSV (Excel)", "*.csv")])
        if not yol:
            return
        alanlar = [f for f in FIELDS]
        with open(yol, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["ID"] + [x[1].replace(" *", "") for x in alanlar] +
                       ["Diğer Masraflar ₺", "Toplam Maliyet ₺", "Kâr ₺", "Donanım", "Ekspertiz", "Fotoğraf Sayısı"])
            for a in self.db.araclar():
                satir = [a["id"]]
                for key, _, kind, _, _ in alanlar:
                    v = a.get(key)
                    if kind == "date":
                        v = tarih(v)
                    elif kind == "money" and v is not None:
                        v = f"{v:.2f}".replace(".", ",")
                    satir.append("" if v is None else v)
                mal = maliyet(a)
                kar = (a["satis_fiyati"] - mal) if a.get("satis_fiyati") else ""
                eks = json.loads(a.get("ekspertiz") or "{}")
                satir += [f"{a['masraf_toplam']:.2f}".replace(".", ","), f"{mal:.2f}".replace(".", ","),
                          f"{kar:.2f}".replace(".", ",") if kar != "" else "",
                          ", ".join(json.loads(a.get("donanim") or "[]")),
                          ", ".join(f"{PARCALAR[k][0]}: {v}" for k, v in eks.items() if v not in ("Orijinal", "Bilinmiyor") and k in PARCALAR),
                          a["foto_sayisi"]]
                w.writerow(satir)
        if messagebox.askyesno("Tamam", f"Liste kaydedildi:\n{yol}\n\nDosya açılsın mı?", parent=self.root):
            dosya_ac(yol)

    def bilgi_karti(self, aid):
        if not aid:
            return
        a = self.db.arac(aid)
        e = html.escape
        fotolar = self.db.fotolar(aid)
        eks = json.loads(a.get("ekspertiz") or "{}")
        don = json.loads(a.get("donanim") or "[]")
        galeri = e(self.db.ayar("galeri_adi") or "")
        iletisim = " • ".join(e(x) for x in (self.db.ayar("galeri_tel"), self.db.ayar("galeri_adres"),
                                             self.db.ayar("galeri_web")) if x)
        ozellik = ["marka", "model", "paket", "model_yili", "km", "kasa_tipi", "renk", "yakit", "vites",
                   "motor_hacmi", "motor_gucu", "cekis", "agir_hasar", "tramer", "garanti", "garanti_bitis",
                   "servis_bakimli", "muayene_bitis", "takas", "kredi", "kimden_tip", "plaka_uyruk"]
        satirlar = "".join(f"<tr><th>{e(FMAP[k][1].replace(' *', ''))}</th><td>{e(alan_goster(a, k))}</td></tr>"
                           for k in ozellik if a.get(k) not in (None, ""))
        eks_html = "".join(f"<div class='e'><span style='background:{EKS_RENK[eks.get(k, 'Bilinmiyor')]}'></span>"
                           f"{e(et)}: <b>{e(eks.get(k, 'Bilinmiyor'))}</b></div>" for k, (et, _, _) in PARCALAR.items())
        foto_html = "".join(f"<img src='{(FOTO / d).as_uri()}'>" for d in fotolar[:9])
        don_html = "".join(f"<li>{e(d)}</li>" for d in don)
        fiyat = para(a.get("istenen_fiyat"), "Fiyat için arayınız")
        sayfa = f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>{e(a['plaka'])} - Bilgi Kartı</title>
<style>
body{{font-family:'Segoe UI',Arial,sans-serif;color:#0f172a;margin:0;background:#eef2f7}}
.w{{max-width:1000px;margin:20px auto;background:#fff;padding:28px 34px;box-shadow:0 2px 12px #0002}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid #2563eb;padding-bottom:10px}}
.g{{font-size:22px;font-weight:700}} .i{{color:#64748b;font-size:13px}}
h1{{margin:18px 0 4px;font-size:26px}} .p{{font-size:30px;font-weight:800;color:#2563eb}}
.ph{{display:grid;grid-template-columns:2fr 1fr 1fr;gap:6px;margin:14px 0}} .ph img{{width:100%;height:150px;object-fit:cover;border-radius:6px}}
.ph img:first-child{{grid-row:span 2;height:306px}}
.cols{{display:grid;grid-template-columns:1.3fr 1fr;gap:26px}}
table{{width:100%;border-collapse:collapse;font-size:14px}} th{{text-align:left;color:#64748b;font-weight:500;width:45%}}
th,td{{padding:6px 8px;border-bottom:1px solid #e2e8f0}}
h3{{color:#2563eb;margin:18px 0 8px;font-size:16px}}
.e{{font-size:13px;padding:2px 0}} .e span{{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}}
ul{{columns:3;font-size:13px;padding-left:18px;margin:0}} .a{{white-space:pre-wrap;font-size:14px;line-height:1.5}}
.btn{{position:fixed;right:20px;top:20px;padding:10px 18px;background:#2563eb;color:#fff;border:0;border-radius:6px;font-size:15px;cursor:pointer}}
@media print{{body{{background:#fff}} .w{{box-shadow:none;margin:0;max-width:none}} .btn{{display:none}}}}
</style></head><body><button class="btn" onclick="window.print()">🖶 Yazdır</button><div class="w">
<div class="top"><div><div class="g">{galeri}</div><div class="i">{iletisim}</div></div><div class="i">{bugun_tr()}</div></div>
<h1>{e(arac_basligi(a))}</h1><div class="p">{e(fiyat)}</div>
<div class="ph">{foto_html}</div>
<div class="cols"><div><h3>Araç Bilgileri</h3><table>{satirlar}</table></div>
<div><h3>Ekspertiz (Boya / Değişen)</h3>{eks_html}</div></div>
{"<h3>Donanım</h3><ul>" + don_html + "</ul>" if don else ""}
{"<h3>Açıklama</h3><div class='a'>" + e(a.get('aciklama') or '') + "</div>" if a.get('aciklama') else ""}
</div></body></html>"""
        dosya = CIKTI / f"{''.join(ch for ch in a['plaka'] if ch.isalnum())}_bilgi_karti.html"
        dosya.write_text(sayfa, encoding="utf-8")
        webbrowser.open(dosya.as_uri())

    # ── yedekleme ──
    def yedek_kok(self) -> Path:
        """Yedek klasörü: Ayarlar'da seçilen klasör, yoksa C:\\OtoGaleriYedek."""
        ozel = self.db.ayar("yedek_klasoru")
        for p in ([Path(ozel)] if ozel else []) + [YEDEK_VARSAYILAN, VERI / "yedekler"]:
            if _yazilabilir(p):
                return p
        return VERI / "yedekler"

    def _db_kopyasi(self) -> Path:
        """Veritabanının tutarlı anlık kopyasını geçici klasöre alır (ana iş parçacığında)."""
        t = Path(tempfile.mkdtemp(prefix="galeri_yedek_"))
        dst = sqlite3.connect(str(t / "galeri.db"))
        self.db.con.backup(dst)
        dst.close()
        self.db.kirli = False
        return t

    @staticmethod
    def _zip_yaz(tmp: Path, hedef: Path):
        hedef.parent.mkdir(parents=True, exist_ok=True)
        gecici = hedef.with_suffix(".yaziliyor")
        try:
            with zipfile.ZipFile(gecici, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(tmp / "galeri.db", "galeri.db")
                z.writestr("yedek_bilgisi.txt", f"{APP_NAME} v{APP_VERSION}\nTarih: {datetime.now():%d.%m.%Y %H:%M:%S}\n")
                for p in FOTO.rglob("*"):
                    if p.is_file():
                        z.write(p, "fotograflar/" + p.relative_to(FOTO).as_posix(), compress_type=zipfile.ZIP_STORED)
            with zipfile.ZipFile(gecici) as z:  # bütünlük kontrolü
                if z.testzip() is not None:
                    raise IOError("Yedek dosyası doğrulanamadı.")
            os.replace(gecici, hedef)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            if gecici.exists():
                gecici.unlink()

    def _yedek_yaz(self, hedef: Path):
        self._zip_yaz(self._db_kopyasi(), hedef)

    def _yedek_kaydet(self, tur, hedef):
        self.db.ayar_yaz("son_yedek_zaman", time.time())
        self.db.ayar_yaz("son_yedek_tur", tur)
        self.db.ayar_yaz("son_yedek_dosya", str(hedef))
        self.db.ayar_yaz("son_yedek_hata", "")
        if tur == "Otomatik":
            for eski in sorted((hedef.parent).glob("GaleriYedek_Otomatik_*.zip"))[:-OTO_YEDEK_SAKLA]:
                try:
                    eski.unlink()
                except OSError:
                    pass
        self._yedek_etiketi()

    def _yedek_etiketi(self):
        if not hasattr(self, "l_yedek"):
            return
        z = float(self.db.ayar("son_yedek_zaman", 0) or 0)
        hata = self.db.ayar("son_yedek_hata")
        if hata:
            self.l_yedek.config(text=f"⚠ Son otomatik yedek alınamadı: {hata}", foreground=C["red"])
        elif z:
            self.l_yedek.config(foreground=C["green"], text=(
                f"💾 Son yedek: {datetime.fromtimestamp(z):%d.%m.%Y %H:%M} ({self.db.ayar('son_yedek_tur')})"
                f"  •  {self.yedek_kok()}"))
        else:
            self.l_yedek.config(text="⚠ Henüz yedek alınmadı", foreground=C["orange"])

    def simdi_yedekle(self):
        """Tek tıkla C:\\OtoGaleriYedek\\Manuel klasörüne yedek alır."""
        hedef = self.yedek_kok() / "Manuel" / f"GaleriYedek_Manuel_{datetime.now():%Y%m%d_%H%M%S}.zip"
        self.root.config(cursor="watch")
        self.l_yedek.config(text="💾 Yedek alınıyor…", foreground=C["accent"])
        self.root.update()
        try:
            self._yedek_yaz(hedef)
            self._yedek_kaydet("Manuel", hedef)
            boyut = hedef.stat().st_size / 1024 / 1024
            if messagebox.askyesno("Yedekleme Tamamlandı",
                                   f"Yedek başarıyla alındı ✓\n\n{hedef}\nBoyut: {boyut:.1f} MB\n\n"
                                   "Yedek klasörü açılsın mı?", parent=self.root):
                dosya_ac(hedef.parent)
        except Exception as ex:
            self._yedek_etiketi()
            messagebox.showerror("Hata", f"Yedek alınamadı:\n{ex}\n\nAyarlar'dan farklı bir yedek klasörü "
                                         "seçebilirsiniz.", parent=self.root)
        finally:
            self.root.config(cursor="")

    def farkli_yere_yedekle(self, parent=None):
        """USB bellek / harici disk için."""
        yol = filedialog.asksaveasfilename(
            parent=parent or self.root, title="Yedeği farklı bir yere kaydet (USB bellek vb.)",
            initialfile=f"GaleriYedek_{datetime.now():%Y%m%d_%H%M}.zip",
            defaultextension=".zip", filetypes=[("Galeri Yedeği", "*.zip")])
        if not yol:
            return
        try:
            self._yedek_yaz(Path(yol))
            messagebox.showinfo("Yedekleme", f"Yedek alındı:\n{yol}", parent=parent or self.root)
        except Exception as ex:
            messagebox.showerror("Hata", f"Yedek alınamadı:\n{ex}", parent=parent or self.root)

    def otomatik_yedek(self, arka_plan=True, zorla=False):
        """Veri değiştiyse (ya da 24 saattir yedek yoksa) Otomatik klasörüne yedek alır."""
        if getattr(self, "_yedek_suruyor", False):
            return
        son = float(self.db.ayar("son_yedek_zaman", 0) or 0)
        if not (zorla or self.db.kirli or time.time() - son > 24 * 3600):
            return
        hedef = self.yedek_kok() / "Otomatik" / f"GaleriYedek_Otomatik_{datetime.now():%Y%m%d_%H%M%S}.zip"
        try:
            tmp = self._db_kopyasi()
        except Exception as ex:
            self.db.ayar_yaz("son_yedek_hata", str(ex)[:120])
            self._yedek_etiketi()
            return
        if not arka_plan:
            try:
                self._zip_yaz(tmp, hedef)
                self._yedek_kaydet("Otomatik", hedef)
            except Exception:
                pass
            return
        import threading
        self._yedek_suruyor, self._yedek_sonuc = True, None

        def is_():
            try:
                self._zip_yaz(tmp, hedef)
                self._yedek_sonuc = ("ok", hedef)
            except Exception as ex:
                self._yedek_sonuc = ("hata", str(ex)[:120])

        threading.Thread(target=is_, daemon=True).start()
        self._yedek_bekle()

    def _yedek_bekle(self):
        if self._yedek_sonuc is None:
            self.root.after(300, self._yedek_bekle)
            return
        self._yedek_suruyor = False
        durum, deger = self._yedek_sonuc
        if durum == "ok":
            self._yedek_kaydet("Otomatik", deger)
        else:
            self.db.kirli = True  # bir sonraki denemede tekrar dene
            self.db.ayar_yaz("son_yedek_hata", deger)
            self._yedek_etiketi()

    def _oto_yedek_kontrol(self):
        try:
            saat = float(self.db.ayar("oto_yedek_saat", "1") or 0)
        except ValueError:
            saat = 1
        son = float(self.db.ayar("son_yedek_zaman", 0) or 0)
        if saat > 0 and time.time() - son >= saat * 3600:
            self.otomatik_yedek()
        self.root.after(60_000, self._oto_yedek_kontrol)

    def geri_yukle(self):
        yol = filedialog.askopenfilename(parent=self.root, title="Yedek dosyasını seçin", initialdir=str(self.yedek_kok()),
                                         filetypes=[("Galeri Yedeği", "*.zip")])
        if not yol:
            return
        try:
            with zipfile.ZipFile(yol) as z:
                adlar = z.namelist()
                if "galeri.db" not in adlar:
                    raise ValueError("Bu dosya geçerli bir galeri yedeği değil.")
                for ad in adlar:
                    if ad.startswith(("/", "\\")) or ".." in Path(ad).parts or ":" in ad:
                        raise ValueError("Yedek dosyası güvenli değil.")
        except Exception as ex:
            return messagebox.showerror("Hata", str(ex), parent=self.root)
        if not messagebox.askyesno("Geri Yükle", "Mevcut TÜM veriler seçilen yedekteki verilerle değiştirilecek.\n"
                                                 "(İşlemden önce mevcut verinin otomatik yedeği alınır.)\n\n"
                                                 "Devam edilsin mi?", icon="warning", parent=self.root):
            return
        for w in self.root.winfo_children():
            if isinstance(w, tk.Toplevel):
                w.destroy()
        try:
            self._yedek_yaz(self.yedek_kok() / "GeriYuklemeOncesi" / f"GaleriYedek_{datetime.now():%Y%m%d_%H%M%S}.zip")
            self.db.close()
            with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(yol) as z:
                z.extractall(t)
                shutil.copy2(Path(t) / "galeri.db", DB_YOLU)
                shutil.rmtree(FOTO, ignore_errors=True)
                if (Path(t) / "fotograflar").exists():
                    shutil.copytree(Path(t) / "fotograflar", FOTO)
                else:
                    FOTO.mkdir(parents=True, exist_ok=True)
        except Exception as ex:
            messagebox.showerror("Hata", f"Geri yükleme başarısız:\n{ex}", parent=self.root)
        finally:
            self.db = Veritabani(DB_YOLU)
            self.kucuk_cache.clear()
            self.baslik_guncelle()
            self.yenile()
            self._yedek_etiketi()
        messagebox.showinfo("Tamam", "Veriler geri yüklendi.\nNot: Şifre, yedekteki şifre ile değişmiş olabilir.",
                            parent=self.root)

    # ── çıkış ──
    def cikis(self):
        if messagebox.askyesno("Çıkış", "Programdan çıkılsın mı?", parent=self.root):
            self.root.config(cursor="watch")
            self.root.update()
            self.otomatik_yedek(arka_plan=False)
            self.cikis_kesin()

    def cikis_kesin(self):
        try:
            self.db.close()
        except Exception:
            pass
        self.root.destroy()

    def calistir(self):
        self.root.mainloop()


if __name__ == "__main__":
    Uygulama().calistir()
