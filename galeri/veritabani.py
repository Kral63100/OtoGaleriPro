# -*- coding: utf-8 -*-
"""SQLite veri katmanı: araçlar, fotoğraflar, masraflar, sözleşmeler, ayarlar."""

import json
import shutil
import sqlite3
import uuid
from datetime import date, datetime
from pathlib import Path

from PIL import Image, ImageOps

from .sabitler import BELGE_TURLERI, FIELDS, FOTO
from .yardimci import kucuk_resim_yolu, tr_lower


class Veritabani:
    def __init__(self, yol: Path):
        self.yol = yol
        self.con = sqlite3.connect(str(yol))
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys=ON")
        self.kirli = False  # son yedekten sonra veri değişti mi?
        self._sema()

    # ── şema / göç ────────────────────────────────────────────────────
    def _sema(self):
        c = self.con
        c.execute("CREATE TABLE IF NOT EXISTS ayarlar (anahtar TEXT PRIMARY KEY, deger TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS araclar (id INTEGER PRIMARY KEY AUTOINCREMENT)")
        mevcut = {r[1] for r in c.execute("PRAGMA table_info(araclar)")}
        tip = {"int": "INTEGER", "year": "INTEGER", "money": "REAL"}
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
        c.execute("""CREATE TABLE IF NOT EXISTS sozlesmeler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            arac_id INTEGER REFERENCES araclar(id) ON DELETE SET NULL,
            no TEXT UNIQUE, tarih TEXT, plaka TEXT, arac TEXT, alici TEXT, bedel REAL,
            veri TEXT, pdf TEXT, olusturma TEXT)""")
        if "tur" not in {r[1] for r in c.execute("PRAGMA table_info(sozlesmeler)")}:
            c.execute("ALTER TABLE sozlesmeler ADD COLUMN tur TEXT NOT NULL DEFAULT 'satis'")
        yeni_rehber = not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='musteriler'").fetchone()
        c.execute("""CREATE TABLE IF NOT EXISTS musteriler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ad TEXT NOT NULL, tc TEXT, tel TEXT, eposta TEXT, adres TEXT, notlar TEXT,
            alici INTEGER NOT NULL DEFAULT 0, satici INTEGER NOT NULL DEFAULT 0,
            olusturma TEXT, guncelleme TEXT)""")
        c.execute("CREATE INDEX IF NOT EXISTS ix_foto ON fotograflar(arac_id, sira)")
        c.execute("CREATE INDEX IF NOT EXISTS ix_masraf ON masraflar(arac_id)")
        c.commit()
        if yeni_rehber:  # ilk açılışta mevcut alıcı / satıcıları rehbere aktar
            for a in self.araclar():
                self._rehbere_isle(a)
            c.commit()

    def close(self):
        self.con.close()

    def _commit(self):
        self.con.commit()
        self.kirli = True

    # ── ayarlar ───────────────────────────────────────────────────────
    def ayar(self, k, varsayilan=None):
        r = self.con.execute("SELECT deger FROM ayarlar WHERE anahtar=?", (k,)).fetchone()
        return r[0] if r and r[0] is not None else varsayilan

    def ayar_yaz(self, k, v):
        self.con.execute("INSERT OR REPLACE INTO ayarlar VALUES (?,?)", (k, None if v is None else str(v)))
        self.con.commit()

    def galeri_bilgileri(self) -> dict:
        from .logo import logo_boyut, logo_yolu
        g = {r[0]: r[1] for r in self.con.execute("SELECT anahtar, deger FROM ayarlar WHERE anahtar LIKE 'galeri_%'")}
        yol, boyut = logo_yolu(self), logo_boyut(self)
        if yol and boyut:
            g["_logo"] = (yol.as_uri(), boyut)
        return g

    # ── araçlar ───────────────────────────────────────────────────────
    _SORGU = """SELECT a.*,
        (SELECT COALESCE(SUM(tutar),0) FROM masraflar m WHERE m.arac_id=a.id) AS masraf_toplam,
        (SELECT dosya FROM fotograflar f WHERE f.arac_id=a.id ORDER BY sira LIMIT 1) AS kapak,
        (SELECT COUNT(*) FROM fotograflar f WHERE f.arac_id=a.id) AS foto_sayisi,
        (SELECT COUNT(*) FROM sozlesmeler s WHERE s.arac_id=a.id) AS sozlesme_sayisi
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
        self._rehbere_isle(veri)
        self._commit()
        return cur.lastrowid

    def guncelle(self, aid, veri: dict):
        veri = dict(veri)
        veri.setdefault("guncelleme", datetime.now().isoformat(timespec="seconds"))
        keys = list(veri)
        self.con.execute(f"UPDATE araclar SET {','.join(k + '=?' for k in keys)} WHERE id=?",
                         [veri[k] for k in keys] + [aid])
        self._rehbere_isle(veri)
        self._commit()

    def sil(self, aid):
        self.con.execute("DELETE FROM araclar WHERE id=?", (aid,))
        self._commit()
        shutil.rmtree(FOTO / str(aid), ignore_errors=True)

    def plaka_stokta_mi(self, plaka, haric_id=None) -> bool:
        r = self.con.execute("SELECT 1 FROM araclar WHERE plaka=? AND durum!='Satıldı' AND id!=?",
                             (plaka, haric_id or -1)).fetchone()
        return bool(r)

    # ── fotoğraflar ───────────────────────────────────────────────────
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
            im.thumbnail((2200, 2200), Image.LANCZOS)
            im.save(d / f"{ad}.jpg", "JPEG", quality=88, optimize=True)
            im.thumbnail((640, 480), Image.LANCZOS)
            im.save(d / f"{ad}_k.jpg", "JPEG", quality=84)
        return f"{aid}/{ad}.jpg"

    def fotolari_kaydet(self, aid, ogeler):
        """ogeler: sıralı liste; her öğe ya mevcut 'dosya' (göreli yol) ya da yeni 'kaynak' (dosya yolu)."""
        eski = set(self.fotolar(aid))
        yeni, hatalar = [], []
        for o in ogeler:
            if o.get("dosya"):
                yeni.append(o["dosya"])
            else:
                try:
                    yeni.append(self.foto_ice_aktar(aid, o["kaynak"]))
                except Exception as e:
                    hatalar.append(f"{Path(o['kaynak']).name}: {e}")
        self.con.execute("DELETE FROM fotograflar WHERE arac_id=?", (aid,))
        self.con.executemany("INSERT INTO fotograflar (arac_id,dosya,sira) VALUES (?,?,?)",
                             [(aid, d, i) for i, d in enumerate(yeni)])
        self._commit()
        for d in eski - set(yeni):
            for p in (FOTO / d, kucuk_resim_yolu(d)):
                try:
                    p.unlink()
                except OSError:
                    pass
        return hatalar

    # ── masraflar ─────────────────────────────────────────────────────
    def masraflar(self, aid):
        return [dict(r) for r in self.con.execute(
            "SELECT tarih,aciklama,tutar FROM masraflar WHERE arac_id=? ORDER BY tarih,id", (aid,))]

    def masraflari_kaydet(self, aid, liste):
        self.con.execute("DELETE FROM masraflar WHERE arac_id=?", (aid,))
        self.con.executemany("INSERT INTO masraflar (arac_id,tarih,aciklama,tutar) VALUES (?,?,?,?)",
                             [(aid, m["tarih"], m["aciklama"], m["tutar"]) for m in liste])
        self._commit()

    # ── sözleşmeler ───────────────────────────────────────────────────
    def sonraki_sozlesme_no(self, tur="satis") -> str:
        onek = BELGE_TURLERI[tur][1]
        yil = date.today().year
        r = self.con.execute("SELECT no FROM sozlesmeler WHERE no LIKE ? ORDER BY no DESC LIMIT 1",
                             (f"{onek}{yil}-%",)).fetchone()
        n = int(r[0].rsplit("-", 1)[1]) + 1 if r else 1
        return f"{onek}{yil}-{n:04d}"

    def sozlesme_kaydet(self, kayit: dict) -> int:
        """kayit: arac_id, no, tarih, plaka, arac, alici, bedel, veri(dict), pdf"""
        k = dict(kayit)
        k["veri"] = json.dumps(k.get("veri") or {}, ensure_ascii=False)
        var = self.con.execute("SELECT id FROM sozlesmeler WHERE no=?", (k["no"],)).fetchone()
        if var:
            keys = [x for x in k if x != "no"]
            self.con.execute(f"UPDATE sozlesmeler SET {','.join(x + '=?' for x in keys)} WHERE no=?",
                             [k[x] for x in keys] + [k["no"]])
            sid = var[0]
        else:
            k["olusturma"] = datetime.now().isoformat(timespec="seconds")
            keys = list(k)
            sid = self.con.execute(
                f"INSERT INTO sozlesmeler ({','.join(keys)}) VALUES ({','.join('?' * len(keys))})",
                [k[x] for x in keys]).lastrowid
        self._commit()
        return sid

    def sozlesmeler(self, aid=None, tur=None):
        kosul, arg = [], []
        if aid:
            kosul.append("arac_id=?")
            arg.append(aid)
        if tur:
            kosul.append("tur=?")
            arg.append(tur)
        q = "SELECT * FROM sozlesmeler" + (" WHERE " + " AND ".join(kosul) if kosul else "") + \
            " ORDER BY olusturma DESC, id DESC"
        rows = [dict(r) for r in self.con.execute(q, arg)]
        for r in rows:
            r["veri"] = json.loads(r["veri"] or "{}")
        return rows

    def sozlesme_sil(self, sid):
        self.con.execute("DELETE FROM sozlesmeler WHERE id=?", (sid,))
        self._commit()

    # ── müşteri rehberi ───────────────────────────────────────────────
    @staticmethod
    def _rakam(t):
        return "".join(ch for ch in str(t or "") if ch.isdigit())

    def musteriler(self):
        return [dict(r) for r in self.con.execute("SELECT * FROM musteriler ORDER BY ad COLLATE NOCASE")]

    def musteri(self, mid):
        r = self.con.execute("SELECT * FROM musteriler WHERE id=?", (mid,)).fetchone()
        return dict(r) if r else None

    def musteri_bul(self, ad=None, tc=None, tel=None):
        """TC → telefon → ad sırasıyla eşleşen müşteriyi döndürür."""
        tc, tel = self._rakam(tc), self._rakam(tel)[-10:]
        tum = self.musteriler()
        if tc:
            for m in tum:
                if self._rakam(m["tc"]) == tc:
                    return m
        if len(tel) >= 7:
            for m in tum:
                if self._rakam(m["tel"])[-10:] == tel:
                    return m
        if ad and not tc:
            for m in tum:
                if tr_lower(m["ad"]).strip() == tr_lower(ad).strip() and not m["tc"]:
                    return m
        return None

    def musteri_kaydet(self, veri: dict, mid=None) -> int:
        alanlar = ("ad", "tc", "tel", "eposta", "adres", "notlar", "alici", "satici")
        v = {k: veri.get(k) for k in alanlar if k in veri}
        v["guncelleme"] = datetime.now().isoformat(timespec="seconds")
        if mid:
            self.con.execute(f"UPDATE musteriler SET {','.join(k + '=?' for k in v)} WHERE id=?", [*v.values(), mid])
        else:
            v["olusturma"] = v["guncelleme"]
            mid = self.con.execute(f"INSERT INTO musteriler ({','.join(v)}) VALUES ({','.join('?' * len(v))})",
                                   list(v.values())).lastrowid
        self._commit()
        return mid

    def musteri_sil(self, mid):
        self.con.execute("DELETE FROM musteriler WHERE id=?", (mid,))
        self._commit()

    def musteri_isle(self, ad, tc=None, tel=None, adres=None, rol="alici"):
        """Sözleşme / satış / alış kaydında geçen kişiyi rehbere ekler veya boş bilgilerini tamamlar."""
        if not (ad or "").strip():
            return None
        m = self.musteri_bul(ad, tc, tel)
        yeni = {"ad": ad.strip(), "tc": tc, "tel": tel, "adres": adres}
        if m:
            guncel = {k: v for k, v in yeni.items() if v and not m.get(k)}
            if not m.get(rol):
                guncel[rol] = 1
            if guncel:
                self.con.execute(f"UPDATE musteriler SET {','.join(k + '=?' for k in guncel)}, guncelleme=? WHERE id=?",
                                 [*guncel.values(), datetime.now().isoformat(timespec="seconds"), m["id"]])
            return m["id"]
        zaman = datetime.now().isoformat(timespec="seconds")
        return self.con.execute(
            "INSERT INTO musteriler (ad,tc,tel,adres,alici,satici,olusturma,guncelleme) VALUES (?,?,?,?,?,?,?,?)",
            (yeni["ad"], tc, tel, adres, int(rol == "alici"), int(rol == "satici"), zaman, zaman)).lastrowid

    def _rehbere_isle(self, veri: dict):
        if veri.get("alici_ad"):
            self.musteri_isle(veri["alici_ad"], veri.get("alici_tc"), veri.get("alici_tel"), veri.get("alici_adres"), "alici")
        if veri.get("satici_ad"):
            self.musteri_isle(veri["satici_ad"], veri.get("satici_tc"), veri.get("satici_tel"), veri.get("satici_adres"), "satici")

    def musteri_araclari(self, m: dict):
        """Müşterinin aldığı (alici) ve galeriye sattığı (satici) araçlar."""
        def eslesir(ad, tc, tel):
            if m.get("tc") and self._rakam(tc) == self._rakam(m["tc"]):
                return True
            t = self._rakam(m.get("tel"))[-10:]
            if len(t) >= 7 and self._rakam(tel)[-10:] == t:
                return True
            return bool(ad) and not m.get("tc") and tr_lower(ad).strip() == tr_lower(m["ad"]).strip()
        aldigi, sattigi = [], []
        for a in self.araclar():
            if eslesir(a.get("alici_ad"), a.get("alici_tc"), a.get("alici_tel")):
                aldigi.append(a)
            if eslesir(a.get("satici_ad"), a.get("satici_tc"), a.get("satici_tel")):
                sattigi.append(a)
        return aldigi, sattigi

    # ── raporlar ──────────────────────────────────────────────────────
    def tum_masraflar(self):
        return [dict(r) for r in self.con.execute(
            "SELECT m.tarih, m.aciklama, m.tutar, a.id AS arac_id, a.plaka, a.marka, a.model, a.model_yili, a.paket "
            "FROM masraflar m JOIN araclar a ON a.id=m.arac_id ORDER BY m.tarih, m.id")]
