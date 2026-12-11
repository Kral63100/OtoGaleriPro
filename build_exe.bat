@echo off
chcp 65001 >nul
title Oto Galeri Pro - Kurulum Dosyasi Olusturucu
cd /d "%~dp0"
echo ==================================================
echo   OTO GALERI PRO v2.3.2 - EXE + KURULUM SIHIRBAZI
echo ==================================================
echo.
where python >nul 2>nul
if errorlevel 1 (
  echo [HATA] Python bulunamadi.
  echo https://www.python.org/downloads/ adresinden Python 3.12 kurun.
  echo Kurulumda "Add Python to PATH" kutusunu MUTLAKA isaretleyin.
  pause
  exit /b 1
)
echo [1/4] Gerekli paketler yukleniyor...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 ( echo [HATA] Paketler yuklenemedi. & pause & exit /b 1 )

echo.
echo [2/4] Program derleniyor (2-5 dakika)...
python -m PyInstaller --noconfirm --clean --onedir --windowed ^
  --name OtoGaleriPro --icon assets\galeri.ico --add-data "assets;assets" main.py
if errorlevel 1 ( echo [HATA] Derleme basarisiz. & pause & exit /b 1 )

echo.
echo [3/4] Inno Setup araniyor...
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo Inno Setup bulunamadi, winget ile kuruluyor...
  winget install -e --id JRSoftware.InnoSetup --accept-package-agreements --accept-source-agreements
  set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  if not exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
)
if not exist "%ISCC%" (
  echo [UYARI] Inno Setup kurulamadi. https://jrsoftware.org/isdl.php adresinden kurup bu dosyayi tekrar calistirin.
  echo Kurulumsuz program yine de hazir: %cd%\dist\OtoGaleriPro\OtoGaleriPro.exe
  pause & exit /b 1
)

echo.
echo [4/4] Kurulum sihirbazi olusturuluyor...
"%ISCC%" kurulum\OtoGaleriPro.iss
if errorlevel 1 ( echo [HATA] Kurulum dosyasi olusturulamadi. & pause & exit /b 1 )

echo.
echo ==================================================
echo   TAMAMLANDI!
echo   Kurulum dosyasi: %cd%\Kurulum\OtoGaleriPro_Kurulum_2.3.2.exe
echo ==================================================
explorer Kurulum
pause
