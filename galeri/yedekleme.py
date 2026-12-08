# -*- coding: utf-8 -*-
"""Yedekleme: manuel (tek tık), otomatik (arka planda) ve geri yükleme."""

import os
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .sabitler import APP_NAME, APP_VERSION, DB_YOLU, FOTO, LOGO_YOLU, OTO_YEDEK_SAKLA, VERI, YEDEK_VARSAYILAN, yazilabilir
from .veritabani import Veritabani


class YedekYoneticisi(QObject):
    durum_degisti = Signal()          # etiketleri güncellemek için
    otomatik_bitti = Signal(bool, str)  # başarılı mı, dosya yolu / hata

    def __init__(self, uyg):
        super().__init__()
        self.uyg = uyg
        self.suruyor = False
        self.otomatik_bitti.connect(self._oto_sonuc)

    @property
    def db(self) -> Veritabani:
        return self.uyg.db

    # ── klasör ────────────────────────────────────────────────────────
    def kok(self) -> Path:
        ozel = self.db.ayar("yedek_klasoru")
        for p in ([Path(ozel)] if ozel else []) + [YEDEK_VARSAYILAN, VERI / "yedekler"]:
            if yazilabilir(p):
                return p
        return VERI / "yedekler"

    def liste(self):
        k = self.kok()
        out = []
        for alt in ("Manuel", "Otomatik", "GeriYuklemeOncesi"):
            for p in (k / alt).glob("*.zip"):
                st = p.stat()
                out.append({"yol": p, "tur": alt, "zaman": st.st_mtime, "boyut": st.st_size})
        return sorted(out, key=lambda x: x["zaman"], reverse=True)

    def son_bilgi(self):
        z = float(self.db.ayar("son_yedek_zaman", 0) or 0)
        return z, self.db.ayar("son_yedek_tur", ""), self.db.ayar("son_yedek_hata", "")

    # ── çekirdek ──────────────────────────────────────────────────────
    def _db_kopyasi(self) -> Path:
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
                z.writestr("yedek_bilgisi.txt",
                           f"{APP_NAME} v{APP_VERSION}\nTarih: {datetime.now():%d.%m.%Y %H:%M:%S}\n")
                if LOGO_YOLU.exists():
                    z.write(LOGO_YOLU, "logo.png")
                for p in FOTO.rglob("*"):
                    if p.is_file():
                        z.write(p, "fotograflar/" + p.relative_to(FOTO).as_posix(),
                                compress_type=zipfile.ZIP_STORED)
            with zipfile.ZipFile(gecici) as z:
                if z.testzip() is not None:
                    raise IOError("Yedek dosyası doğrulanamadı.")
            os.replace(gecici, hedef)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            if gecici.exists():
                gecici.unlink()

    def _kaydet(self, tur, hedef: Path):
        self.db.ayar_yaz("son_yedek_zaman", time.time())
        self.db.ayar_yaz("son_yedek_tur", tur)
        self.db.ayar_yaz("son_yedek_hata", "")
        if tur == "Otomatik":
            for eski in sorted(hedef.parent.glob("GaleriYedek_Otomatik_*.zip"))[:-OTO_YEDEK_SAKLA]:
                try:
                    eski.unlink()
                except OSError:
                    pass
        self.durum_degisti.emit()

    def _ad(self, tur):
        return f"GaleriYedek_{tur}_{datetime.now():%Y%m%d_%H%M%S}.zip"

    # ── işlemler ──────────────────────────────────────────────────────
    def simdi(self) -> Path:
        """Manuel yedek (senkron). Hata olursa istisna fırlatır."""
        hedef = self.kok() / "Manuel" / self._ad("Manuel")
        self._zip_yaz(self._db_kopyasi(), hedef)
        self._kaydet("Manuel", hedef)
        return hedef

    def farkli_yere(self, hedef: Path):
        self._zip_yaz(self._db_kopyasi(), Path(hedef))

    def otomatik(self, arka_plan=True, zorla=False):
        if self.suruyor:
            return
        son = float(self.db.ayar("son_yedek_zaman", 0) or 0)
        if not (zorla or self.db.kirli or time.time() - son > 24 * 3600):
            return
        hedef = self.kok() / "Otomatik" / self._ad("Otomatik")
        try:
            tmp = self._db_kopyasi()
        except Exception as ex:
            self._oto_sonuc(False, str(ex))
            return
        if not arka_plan:
            try:
                self._zip_yaz(tmp, hedef)
                self._kaydet("Otomatik", hedef)
            except Exception:
                pass
            return
        self.suruyor = True

        def is_():
            try:
                self._zip_yaz(tmp, hedef)
                self.otomatik_bitti.emit(True, str(hedef))
            except Exception as ex:
                self.otomatik_bitti.emit(False, str(ex)[:150])

        threading.Thread(target=is_, daemon=True).start()

    def _oto_sonuc(self, ok, deger):
        self.suruyor = False
        if ok:
            self._kaydet("Otomatik", Path(deger))
        else:
            self.db.kirli = True
            self.db.ayar_yaz("son_yedek_hata", deger)
            self.durum_degisti.emit()

    def zamanlayici_kontrol(self):
        try:
            saat = float(self.db.ayar("oto_yedek_saat", "1") or 0)
        except ValueError:
            saat = 1
        son = float(self.db.ayar("son_yedek_zaman", 0) or 0)
        if saat > 0 and time.time() - son >= saat * 3600:
            self.otomatik()

    @staticmethod
    def dogrula(yol) -> None:
        with zipfile.ZipFile(yol) as z:
            adlar = z.namelist()
            if "galeri.db" not in adlar:
                raise ValueError("Bu dosya geçerli bir galeri yedeği değil.")
            for ad in adlar:
                if ad.startswith(("/", "\\")) or ".." in Path(ad).parts or ":" in ad:
                    raise ValueError("Yedek dosyası güvenli değil.")

    def geri_yukle(self, yol):
        """Önce mevcut durumu yedekler, sonra seçilen yedeği yükler. Yeni Veritabani döndürür."""
        self.dogrula(yol)
        self._zip_yaz(self._db_kopyasi(), self.kok() / "GeriYuklemeOncesi" / self._ad("Oncesi"))
        self.db.close()
        try:
            with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(yol) as z:
                z.extractall(t)
                shutil.copy2(Path(t) / "galeri.db", DB_YOLU)
                if (Path(t) / "logo.png").exists():
                    shutil.copy2(Path(t) / "logo.png", LOGO_YOLU)
                shutil.rmtree(FOTO, ignore_errors=True)
                if (Path(t) / "fotograflar").exists():
                    shutil.copytree(Path(t) / "fotograflar", FOTO)
                else:
                    FOTO.mkdir(parents=True, exist_ok=True)
        finally:
            self.uyg.db = Veritabani(DB_YOLU)
        self.durum_degisti.emit()
