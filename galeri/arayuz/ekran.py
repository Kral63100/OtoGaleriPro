# -*- coding: utf-8 -*-
"""Pencereleri ekrana sığdırır.

Dizüstü bilgisayarlarda (ör. 1366x768 veya %125-%150 ölçekli ekranlarda) büyük pencerelerin
alt kısmı (Kaydet düğmeleri) görev çubuğunun altında kalmasın diye, her pencere ilk açılışta
kullanılabilir ekran alanına sığacak şekilde küçültülür ve ortalanır.
"""

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QMainWindow

BASLIK_PAYI = 40   # pencere başlık çubuğu + kenarlık
KENAR_PAYI = 16


def ekrana_sigdir(w):
    ekran = w.screen() or QGuiApplication.primaryScreen()
    if ekran is None:
        return
    g = ekran.availableGeometry()
    en_w, en_h = g.width() - KENAR_PAYI, g.height() - BASLIK_PAYI
    mn = w.minimumSize()
    if mn.width() > en_w or mn.height() > en_h:
        w.setMinimumSize(min(mn.width(), en_w), min(mn.height(), en_h))
    if w.width() > en_w or w.height() > en_h:
        w.resize(min(w.width(), en_w), min(w.height(), en_h))
        w.move(g.x() + (g.width() - w.width()) // 2,
               g.y() + max(0, (g.height() - w.height() - BASLIK_PAYI) // 2))


class EkranaSigdir(QObject):
    def eventFilter(self, o, e):
        if (e.type() == QEvent.Type.Show and isinstance(o, (QDialog, QMainWindow)) and o.isWindow()
                and not o.property("_ekrana_sigdi")):
            o.setProperty("_ekrana_sigdi", True)
            ekrana_sigdir(o)
        return False
