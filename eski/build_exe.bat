@echo off
chcp 65001 >nul
title Oto Galeri - EXE Derleme
echo ==================================================
echo   OTO GALERI YONETIM SISTEMI - EXE OLUSTURUCU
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
echo [1/3] Gerekli paketler yukleniyor...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 ( echo [HATA] Paketler yuklenemedi. & pause & exit /b 1 )

echo.
echo [2/3] EXE derleniyor (1-3 dakika surebilir)...
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name OtoGaleri ^
  --icon galeri.ico ^
  --add-data "galeri.ico;." ^
  --add-data "galeri.png;." ^
  galeri.py
if errorlevel 1 ( echo [HATA] Derleme basarisiz. & pause & exit /b 1 )

echo.
echo [3/3] TAMAMLANDI!
echo Program: %cd%\dist\OtoGaleri.exe
echo.
echo OtoGaleri.exe dosyasini istediginiz klasore (ornek: C:\OtoGaleri) kopyalayin.
echo Veriler exe'nin yanindaki "GaleriVeri" klasorunde, yedekler C:\OtoGaleriYedek icinde tutulur.
explorer dist
pause
