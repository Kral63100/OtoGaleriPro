# -*- coding: utf-8 -*-
"""Yedekleme: manuel (tek tık), otomatik (arka planda), Google Drive kopyası ve geri yükleme.

Google Drive: Program internete bağlanmaz. Her yedeğin bir kopyası bilgisayardaki
"Google Drive" klasörüne (Google Drive masaüstü uygulamasının klasörü, örn. G:\\Drive'ım)
yazılır; dosyayı internete Google Drive uygulaması kendisi yükler.
"""

import os
import string
import sys
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .sabitler import BULUT_ALT_KLASOR, BULUT_SAKLA, APP_NAME, APP_VERSION, DB_YOLU, FOTO, LOGO_YOLU, OTO_YEDEK_SAKLA, VERI, YEDEK_VARSAYILAN, yazilabilir
from .veritabani import Veritabani


DRIVE_ADLARI = ("Drive'ım", "Drive\u2019ım", "My Drive", "Mi unidad", "Meine Ablage", "Mon Drive")


def drive_klasorlerini_bul():
    """Bilgisayardaki Google Drive klasörlerini bulur (Google Drive masaüstü uygulaması)."""
    adaylar = []
    if sys.platform.startswith("win"):
        try:
            import ctypes
            maske = ctypes.windll.kernel32.GetLogicalDrives()
            harfler = [h for i, h in enumerate(string.ascii_uppercase) if maske & (1 << i)]
            # CD/DVD sürücülerini atla (boş sürücü uyarı penceresi açmasın)
            harfler = [h for h in harfler if ctypes.windll.kernel32.GetDriveTypeW(f"{h}:\\") != 5]
        except Exception:
            harfler = list("CDEFGHIJKLMNOPQRSTUVWXYZ")
        for h in harfler:
            for ad in DRIVE_ADLARI:
                adaylar.append(Path(f"{h}:/") / ad)
    ev = Path.home()
    for ad in DRIVE_ADLARI + ("Google Drive",):
        adaylar.append(ev / ad)
        adaylar.append(ev / "Google Drive" / ad)
    bulunan = []
    for p in adaylar:
        try:
            if p.is_dir() and p not in bulunan:
                bulunan.append(p)
        except OSError:
            pass
    return bulunan


class YedekYoneticisi(QObject):
    durum_degisti = Signal()          # etiketleri güncellemek için
    otomatik_bitti = Signal(bool, str)  # başarılı mı, dosya yolu / hata
    bulut_bitti = Signal(bool, str)     # Drive kopyası: başarılı mı, dosya adı / hata

    def __init__(self, uyg):
        super().__init__()
        self.uyg = uyg
        self.suruyor = False
        self.bulut_suruyor = False
        self._bulut_deneme = 0.0
        self.otomatik_bitti.connect(self._oto_sonuc)
        self.bulut_bitti.connect(self._bulut_sonuc)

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

    def _kaydet(self, tur, hedef: Path, bulut=True):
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
        if bulut:
            self.bulut_esitle()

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
                self._kaydet("Otomatik", hedef, bulut=False)
            except Exception:
                pass
            self.bulut_esitle(arka_plan=False)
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
        # Drive'a kopyalanamamış yedek varsa (ör. Drive uygulaması kapalıydı) 10 dakikada bir tekrar dene
        if self.bulut_bekliyor() and time.time() - self._bulut_deneme > 600:
            self.bulut_esitle()

    # ── Google Drive ──────────────────────────────────────────────────
    def bulut_aktif(self) -> bool:
        return self.db.ayar("bulut_aktif", "0") == "1" and bool(self.db.ayar("bulut_klasoru", ""))

    def bulut_kok(self) -> Path:
        return Path(self.db.ayar("bulut_klasoru", ""))

    def bulut_hedef(self) -> Path:
        return self.bulut_kok() / BULUT_ALT_KLASOR

    def bulut_bilgi(self):
        return (float(self.db.ayar("son_bulut_zaman", 0) or 0), self.db.ayar("son_bulut_dosya", ""),
                self.db.ayar("son_bulut_hata", ""))

    def _son_yerel(self):
        for y in self.liste():
            if y["tur"] in ("Manuel", "Otomatik"):
                return y["yol"]
        return None

    def bulut_bekliyor(self) -> bool:
        """Etkin ve en son yerel yedek henüz Drive'a kopyalanmadıysa True."""
        if not self.bulut_aktif() or self.bulut_suruyor:
            return False
        son = self._son_yerel()
        return bool(son) and self.db.ayar("son_bulut_dosya", "") != son.name

    def bulut_listesi(self):
        try:
            return sorted(self.bulut_hedef().glob("GaleriYedek_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
        except OSError:
            return []

    @staticmethod
    def _bulut_kopyala(kaynak: Path, kok: Path, sakla: int) -> str:
        if not kok.is_dir():
            raise IOError(f"Google Drive klasörü bulunamadı: {kok}\n"
                          "Google Drive uygulaması kapalı ya da oturum açılmamış olabilir.")
        hedef_kl = kok / BULUT_ALT_KLASOR
        hedef_kl.mkdir(exist_ok=True)
        hedef = hedef_kl / kaynak.name
        if not (hedef.exists() and hedef.stat().st_size == kaynak.stat().st_size):
            gecici = hedef_kl / (kaynak.name + ".kopyalaniyor")
            try:
                shutil.copyfile(kaynak, gecici)
                os.replace(gecici, hedef)
            finally:
                if gecici.exists():
                    try:
                        gecici.unlink()
                    except OSError:
                        pass
        # Drive kotası dolmasın: son N yedeği tut
        eskiler = sorted(hedef_kl.glob("GaleriYedek_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)[sakla:]
        for e in eskiler:
            try:
                e.unlink()
            except OSError:
                pass
        return kaynak.name

    def bulut_esitle(self, arka_plan=True):
        """En son yerel yedeği Google Drive klasörüne kopyalar."""
        if not self.bulut_aktif() or self.bulut_suruyor:
            return False
        kaynak = self._son_yerel()
        if not kaynak:
            return False
        kok = self.bulut_kok()
        try:
            sakla = max(1, int(self.db.ayar("bulut_sakla", BULUT_SAKLA) or BULUT_SAKLA))
        except ValueError:
            sakla = BULUT_SAKLA
        self._bulut_deneme = time.time()
        if not arka_plan:
            try:
                self._bulut_kaydet(True, self._bulut_kopyala(kaynak, kok, sakla))
            except Exception as ex:
                self._bulut_kaydet(False, str(ex)[:200])
            self.durum_degisti.emit()
            return True
        self.bulut_suruyor = True
        self.durum_degisti.emit()

        def is_():
            try:
                self.bulut_bitti.emit(True, self._bulut_kopyala(kaynak, kok, sakla))
            except Exception as ex:
                self.bulut_bitti.emit(False, str(ex)[:200])

        threading.Thread(target=is_, daemon=True).start()
        return True

    def _bulut_kaydet(self, ok, deger):
        if ok:
            self.db.ayar_yaz("son_bulut_zaman", time.time())
            self.db.ayar_yaz("son_bulut_dosya", deger)
            self.db.ayar_yaz("son_bulut_hata", "")
        else:
            self.db.ayar_yaz("son_bulut_hata", deger)

    def _bulut_sonuc(self, ok, deger):
        self.bulut_suruyor = False
        self._bulut_kaydet(ok, deger)
        self.durum_degisti.emit()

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
