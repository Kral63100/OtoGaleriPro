# -*- coding: utf-8 -*-
"""Görsel tema: Qt stil sayfası (QSS) ve vektörel (SVG) ikon seti."""

import tempfile
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..sabitler import R

# ── İkonlar (24x24, çizgi tabanlı) ────────────────────────────────────
_IKON = {
    "panel": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "araba": '<path d="M5 17H3.8a.8.8 0 0 1-.8-.8V13l2.2-5.1A2 2 0 0 1 7 6.7h10a2 2 0 0 1 1.8 1.2L21 13v3.2a.8.8 0 0 1-.8.8H19"/><path d="M3 13h18"/><circle cx="7.5" cy="17" r="2"/><circle cx="16.5" cy="17" r="2"/><path d="M9.5 17h5"/>',
    "satildi": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16.5 9.5"/>',
    "sozlesme": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5M8 9h2"/>',
    "ayarlar": '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
    "kaydet": '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><path d="M17 21v-8H7v8M7 3v5h8"/>',
    "kilit": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "arti": '<path d="M12 5v14M5 12h14"/>',
    "ara": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "duzenle": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    "sil": '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6"/>',
    "yazdir": '<path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
    "resim": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="M21 15l-5-5L5 21"/>',
    "izgara": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    "liste": '<path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01"/>',
    "etiket": '<path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L2 12V2h10l8.6 8.6a2 2 0 0 1 0 2.8z"/><circle cx="7" cy="7" r="1.5"/>',
    "uyari": '<path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    "yukari": '<path d="M23 6l-9.5 9.5-5-5L1 18"/><path d="M17 6h6v6"/>',
    "saat": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "klasor": '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
    "geri_yukle": '<path d="M3 3v6h6"/><path d="M3.5 15a9 9 0 1 0 2.1-9.4L3 9"/>',
    "disa_aktar": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
    "sol": '<path d="M15 18l-6-6 6-6"/>',
    "sag": '<path d="M9 18l6-6-6-6"/>',
    "asagi": '<path d="M6 9l6 6 6-6"/>',
    "kapat": '<path d="M18 6L6 18M6 6l12 12"/>',
    "goz": '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
    "cikis": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    "bulut": '<path d="M17.5 19H7a5 5 0 1 1 1.1-9.9A6 6 0 0 1 19.6 11 4 4 0 0 1 17.5 19z"/><path d="M12 16v-5M9.5 13.5L12 11l2.5 2.5"/>',
    "kalkan": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "anahtar": '<circle cx="7.5" cy="15.5" r="4.5"/><path d="M10.7 12.3L21 2M16 7l3 3M18 5l2 2"/>',
    "yildiz": '<path d="M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8-6.2-3.2-6.2 3.2L7 14.2 2 9.3l6.9-1z"/>',
    "cuzdan": '<path d="M20 7H5a2 2 0 0 1 0-4h13v4"/><path d="M3 5v14a2 2 0 0 0 2 2h15V7"/><circle cx="16" cy="14" r="1.3"/>',
    "takvim": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "kullanici": '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "hiz": '<path d="M12 14l4-4"/><path d="M3.3 19a10 10 0 1 1 17.4 0"/>',
    "yakit": '<path d="M3 22V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v17M2 22h14M15 11h2a2 2 0 0 1 2 2v3a1.5 1.5 0 0 0 3 0V8.5L19 5"/><path d="M6 8h6"/>',
    "vites": '<circle cx="6" cy="5" r="2"/><circle cx="12" cy="5" r="2"/><circle cx="18" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="12" cy="19" r="2"/><path d="M6 7v10M12 7v10M18 7v5H6"/>',
    "renk": '<circle cx="12" cy="12" r="9"/><circle cx="8" cy="10" r="1.2"/><circle cx="12" cy="7.5" r="1.2"/><circle cx="16" cy="10" r="1.2"/>',
    "motor": '<path d="M7 7h8l2 3h3v7h-3l-2 2H8l-3-3H3v-6h2z"/><path d="M10 4h4M12 4v3"/>',
    "kasa": '<rect x="2" y="7" width="20" height="12" rx="2"/><path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2"/>',
    "pdf": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M12 18v-6M9 15l3 3 3-3"/>',
    "takas": '<path d="M17 1l4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><path d="M7 23l-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/>',
}


@lru_cache(maxsize=512)
def _pixmap(ad: str, renk: str, boyut: int, kalinlik: float, dolgu: bool) -> QPixmap:
    govde = _IKON.get(ad, _IKON["panel"])
    fill = renk if dolgu else "none"
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="{fill}" stroke="{renk}" '
           f'stroke-width="{kalinlik}" stroke-linecap="round" stroke-linejoin="round">{govde}</svg>')
    olcek = 3
    pm = QPixmap(boyut * olcek, boyut * olcek)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, boyut * olcek, boyut * olcek))
    p.end()
    pm.setDevicePixelRatio(olcek)
    return pm


def ikon(ad: str, renk: str = R["yazi2"], boyut: int = 18, kalinlik: float = 2, dolgu=False) -> QIcon:
    return QIcon(_pixmap(ad, renk, boyut, kalinlik, dolgu))


def ikon_pixmap(ad: str, renk: str = R["yazi2"], boyut: int = 18, kalinlik: float = 2, dolgu=False) -> QPixmap:
    return _pixmap(ad, renk, boyut, kalinlik, dolgu)


def _ok_dosyasi() -> str:
    p = Path(tempfile.gettempdir()) / "otogaleri_ok.svg"
    if not p.exists():
        p.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#64748b" '
                     'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>')
    return p.as_posix()


def qss() -> str:
    ok = _ok_dosyasi()
    return f"""
* {{ font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif; font-size: 10pt; color: {R['yazi']}; outline: none; }}
QMainWindow, QDialog, #Sayfa {{ background: {R['bg']}; }}
QToolTip {{ background: {R['yazi']}; color: white; border: none; padding: 6px 8px; border-radius: 6px; }}

/* Yan menü */
#YanMenu {{ background: {R['yan']}; }}
#YanMenu QLabel {{ color: #cbd5e1; background: transparent; }}
#Logo {{ font-size: 14pt; font-weight: 700; color: white; }}
#LogoKart {{ background: transparent; border-radius: 12px; padding: 4px; }}
#LogoKart[zeminli="true"] {{ background: white; padding: 8px; }}
#LogoOnizleme {{ background: #f8fafc; border: 1px dashed {R['kenar2']}; border-radius: 10px; }}
#LogoOnizlemeKoyu {{ background: {R['yan']}; border-radius: 10px; }}
#LogoAlt {{ font-size: 8pt; color: #64748b; }}
#MenuBaslik {{ font-size: 7.5pt; font-weight: 700; color: #475569; letter-spacing: 1px; padding: 14px 14px 4px 14px; }}
QPushButton#NavBtn {{ text-align: left; padding: 10px 14px; border: none; border-radius: 9px;
    color: #94a3b8; font-size: 10pt; font-weight: 500; background: transparent; }}
QPushButton#NavBtn:hover {{ background: {R['yan_hover']}; color: #e2e8f0; }}
QPushButton#NavBtn:checked {{ background: {R['mavi']}; color: white; font-weight: 600; }}
#YedekKutu {{ background: {R['yan2']}; border: 1px solid #1e293b; border-radius: 12px; }}
#YedekKutu QLabel#YedekDurum {{ font-size: 8pt; color: #94a3b8; }}
QPushButton#YanBtn {{ background: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-radius: 8px; padding: 8px; font-weight: 600; }}
QPushButton#YanBtn:hover {{ background: #273449; }}
QPushButton#YedekBtn {{ background: {R['mavi']}; color: white; border: none; border-radius: 8px; padding: 9px; font-weight: 700; }}
QPushButton#YedekBtn:hover {{ background: {R['mavi2']}; }}

/* Başlıklar */
#SayfaBaslik {{ font-size: 19pt; font-weight: 700; color: {R['yazi']}; }}
#SayfaAlt {{ color: {R['soluk']}; font-size: 9.5pt; }}
#KartBaslik {{ font-size: 11pt; font-weight: 700; }}
#Soluk {{ color: {R['soluk']}; }}
#KucukSoluk {{ color: {R['soluk']}; font-size: 8.5pt; }}
#Deger {{ font-weight: 600; }}
#BuyukFiyat {{ font-size: 22pt; font-weight: 800; color: {R['mavi']}; }}

/* Kartlar */
#Kart {{ background: {R['kart']}; border: 1px solid {R['kenar']}; border-radius: 14px; }}
#AracKarti {{ background: white; border: 1px solid {R['kenar']}; border-radius: 14px; }}
#AracKarti:hover {{ border: 1px solid #93c5fd; }}
#AracKarti QLabel {{ background: transparent; }}
#PlakaRozet {{ background: white; border: 1.5px solid {R['yazi']}; border-radius: 4px; padding: 1px 6px;
    font-family: "Consolas", "DejaVu Sans Mono", monospace; font-weight: 700; font-size: 9pt; }}

/* Butonlar */
QPushButton {{ background: white; border: 1px solid {R['kenar2']}; border-radius: 9px; padding: 8px 15px;
    font-weight: 600; color: {R['yazi2']}; }}
QPushButton:hover {{ background: {R['gri_acik']}; border-color: {R['soluk2']}; }}
QPushButton:pressed {{ background: {R['kenar']}; }}
QPushButton:disabled {{ color: {R['soluk2']}; background: {R['bg']}; border-color: {R['kenar']}; }}
QPushButton[tur="birincil"] {{ background: {R['mavi']}; border: 1px solid {R['mavi']}; color: white; }}
QPushButton[tur="birincil"]:hover {{ background: {R['mavi2']}; }}
QPushButton[tur="basari"] {{ background: {R['yesil']}; border: 1px solid {R['yesil']}; color: white; }}
QPushButton[tur="basari"]:hover {{ background: #15803d; }}
QPushButton[tur="tehlike"] {{ color: {R['kirmizi']}; border-color: #fecaca; }}
QPushButton[tur="tehlike"]:hover {{ background: {R['kirmizi_acik']}; }}
QPushButton[tur="hayalet"] {{ border: none; background: transparent; color: {R['soluk']}; }}
QPushButton[tur="hayalet"]:hover {{ background: {R['kenar']}; color: {R['yazi']}; }}
QPushButton[tur="segment"] {{ border-radius: 0; padding: 7px 10px; }}
QPushButton[tur="segment"]:checked {{ background: {R['mavi_acik']}; color: {R['mavi']}; border-color: #93c5fd; }}
QToolButton {{ border: none; border-radius: 8px; padding: 5px; background: transparent; }}
QToolButton:hover {{ background: {R['kenar']}; }}

/* Giriş alanları */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit, QDateEdit {{
    background: white; border: 1px solid {R['kenar2']}; border-radius: 8px; padding: 7px 10px;
    selection-background-color: {R['mavi']}; selection-color: white; }}
QLineEdit:hover, QComboBox:hover, QPlainTextEdit:hover, QSpinBox:hover {{ border-color: {R['soluk2']}; }}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 2px solid #3b82f6; padding: 6px 9px; }}
QLineEdit[hata="1"] {{ border: 2px solid {R['kirmizi']}; background: {R['kirmizi_acik']}; }}
QLineEdit:read-only {{ background: {R['gri_acik']}; color: {R['soluk']}; }}
QComboBox {{ padding-right: 28px; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url({ok}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: white; border: 1px solid {R['kenar2']}; border-radius: 8px; padding: 4px;
    selection-background-color: {R['mavi_acik']}; selection-color: {R['mavi']}; }}
#AramaKutusu {{ padding-left: 34px; border-radius: 10px; min-height: 22px; }}

/* Sekmeler */
QTabWidget::pane {{ border: none; background: transparent; top: -1px; }}
QTabBar::tab {{ background: transparent; border: none; border-bottom: 2px solid transparent; padding: 9px 16px;
    color: {R['soluk']}; font-weight: 600; }}
QTabBar::tab:hover {{ color: {R['yazi']}; }}
QTabBar::tab:selected {{ color: {R['mavi']}; border-bottom: 2px solid {R['mavi']}; }}

/* Form içi bölüm listesi */
QListWidget#BolumListesi {{ background: transparent; border: none; }}
QListWidget#BolumListesi::item {{ padding: 10px 12px; border-radius: 9px; color: {R['yazi2']}; margin: 1px 0; }}
QListWidget#BolumListesi::item:hover {{ background: {R['kenar']}; }}
QListWidget#BolumListesi::item:selected {{ background: {R['mavi_acik']}; color: {R['mavi']}; font-weight: 600; }}

/* Tablolar */
QTableWidget, QTableView {{ background: white; border: none; gridline-color: transparent;
    selection-background-color: {R['mavi_acik']}; selection-color: {R['yazi']}; alternate-background-color: #fafbfc; }}
QTableWidget::item {{ padding: 6px; border-bottom: 1px solid #eef2f6; }}
QHeaderView::section {{ background: {R['gri_acik']}; border: none; border-bottom: 1px solid {R['kenar']};
    padding: 9px 8px; font-weight: 700; color: {R['soluk']}; font-size: 8.5pt; }}

/* Kaydırma çubukları */
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #cbd5e1; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #94a3b8; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #cbd5e1; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QMenu {{ background: white; border: 1px solid {R['kenar']}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 8px 26px 8px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {R['mavi_acik']}; color: {R['mavi']}; }}
QMenu::separator {{ height: 1px; background: {R['kenar']}; margin: 5px 8px; }}
QCheckBox {{ spacing: 8px; }}
QMessageBox QLabel {{ font-size: 10pt; }}
QProgressBar {{ border: none; background: {R['kenar']}; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ background: {R['mavi']}; border-radius: 4px; }}
QCalendarWidget QWidget {{ alternate-background-color: white; }}
"""
