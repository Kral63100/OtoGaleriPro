# -*- coding: utf-8 -*-
"""
OTO GALERİ PRO — Offline oto galeri stok, satış ve sözleşme yönetimi.

Çalıştırma : python main.py
Exe derleme: build_exe.bat
"""

import sys
import traceback
from datetime import datetime


def _baslatma_hatasi(ex):
    """Qt yüklenemezse (ör. desteklenmeyen Windows) anlaşılır bir Türkçe mesaj göster."""
    surum = ""
    try:
        v = sys.getwindowsversion()
        surum = f"Windows {v.major}.{v.minor} (derleme {v.build})"
    except AttributeError:
        pass
    metin = ("Oto Galeri Pro bu bilgisayarda başlatılamadı.\n\n"
             f"Bu bilgisayar: {surum or 'bilinmiyor'}\n"
             "Gereken: Windows 10 veya Windows 11 (64 bit)\n\n"
             "Çözüm önerileri:\n"
             "• Windows Update ile Windows'u güncelleyin ve bilgisayarı yeniden başlatın.\n"
             "• Programı kaldırıp en son kurulum dosyasıyla yeniden kurun.\n\n"
             f"Teknik ayrıntı: {ex}")
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, metin, "Oto Galeri Pro", 0x10)
    except Exception:
        print(metin, file=sys.stderr)


def main():
    if sys.platform.startswith("win"):
        try:  # görev çubuğunda kendi ikonumuz görünsün
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OtoGaleriPro.Uygulama")
        except Exception:
            pass

    try:
        from PySide6.QtCore import QLibraryInfo, QLocale, QLockFile, QTranslator
    except ImportError as ex:
        _baslatma_hatasi(ex)
        return
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

    from galeri.sabitler import APP_NAME, DB_YOLU, VERI, kaynak
    from galeri.arayuz.tema import qss

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    f = QFont("Segoe UI")
    f.setPointSizeF(10)
    app.setFont(f)
    app.setWindowIcon(QIcon(str(kaynak("galeri.ico"))))
    QLocale.setDefault(QLocale(QLocale.Language.Turkish, QLocale.Country.Turkey))
    ceviri = QTranslator(app)
    if ceviri.load("qtbase_tr", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(ceviri)
    app.setStyleSheet(qss())
    from galeri.arayuz.ekran import EkranaSigdir
    sigdir = EkranaSigdir(app)
    app.installEventFilter(sigdir)   # büyük pencereler küçük ekranlara sığsın

    # Hata kaydı: beklenmeyen hatalar program kapanmadan kullanıcıya gösterilir
    def hata_yakala(tip, deger, iz):
        metin = "".join(traceback.format_exception(tip, deger, iz))
        try:
            with open(VERI / "hata_kaydi.log", "a", encoding="utf-8") as fh:
                fh.write(f"\n[{datetime.now():%d.%m.%Y %H:%M:%S}]\n{metin}")
        except OSError:
            pass
        QMessageBox.critical(None, "Beklenmeyen hata",
                             f"Bir hata oluştu ancak verileriniz güvende.\n\n{deger}\n\n"
                             f"Ayrıntılar: {VERI / 'hata_kaydi.log'}")

    sys.excepthook = hata_yakala

    # Tek kopya: aynı anda iki program açılıp verileri bozmasın
    kilit = QLockFile(str(VERI / ".calisiyor.lock"))
    kilit.setStaleLockTime(0)
    if not kilit.tryLock(100):
        QMessageBox.warning(None, APP_NAME, "Program zaten açık.\nGörev çubuğundaki pencereyi kullanın.")
        return 0

    from galeri.veritabani import Veritabani
    from galeri.arayuz.giris import GirisPenceresi
    from galeri.arayuz.ana_pencere import AnaPencere

    db = Veritabani(DB_YOLU)
    if GirisPenceresi(db).exec() != QDialog.DialogCode.Accepted:
        return 0
    w = AnaPencere(db)
    w.showMaximized()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
