# -*- coding: utf-8 -*-
"""SQLite veri katmanı: araçlar, fotoğraflar, masraflar, sözleşmeler, ayarlar."""

import json
import shutil
import sqlite3
import uuid
from datetime import date, datetime
from pathlib import Path

from PIL import Image, ImageOps

from .sabitler import FIELDS, FOTO
from .yardimci import kucuk_resim_yolu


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
        c.execute("CREATE INDEX IF NOT EXISTS ix_foto ON fotograflar(arac_id, sira)")
        c.execute("CREATE INDEX IF NOT EXISTS ix_masraf ON masraflar(arac_id)")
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
        self._commit()
        return cur.lastrowid

    def guncelle(self, aid, veri: dict):
        veri = dict(veri)
        veri.setdefault("guncelleme", datetime.now().isoformat(timespec="seconds"))
        keys = list(veri)
        self.con.execute(f"UPDATE araclar SET {','.join(k + '=?' for k in keys)} WHERE id=?",
                         [veri[k] for k in keys] + [aid])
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
    def sonraki_sozlesme_no(self) -> str:
        yil = date.today().year
        r = self.con.execute("SELECT no FROM sozlesmeler WHERE no LIKE ? ORDER BY no DESC LIMIT 1",
                             (f"{yil}-%",)).fetchone()
        n = int(r[0].split("-")[1]) + 1 if r else 1
        return f"{yil}-{n:04d}"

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

    def sozlesmeler(self, aid=None):
        q = "SELECT * FROM sozlesmeler" + (" WHERE arac_id=?" if aid else "") + " ORDER BY no DESC"
        rows = [dict(r) for r in self.con.execute(q, (aid,) if aid else ())]
        for r in rows:
            r["veri"] = json.loads(r["veri"] or "{}")
        return rows

    def sozlesme_sil(self, sid):
        self.con.execute("DELETE FROM sozlesmeler WHERE id=?", (sid,))
        self._commit()
