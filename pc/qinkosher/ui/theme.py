"""Couleurs, police et feuille de style.

Identité : le bleu tekhelet (celui des tsitsit) sur un fond pierre froide.
Le doré est réservé au sceau de cacherout de la barre latérale.
"""

from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase

from .. import i18n

TEKHELET = "#23408E"
TEKHELET_DARK = "#1A3170"
TEKHELET_SOFT = "#E8EDF8"
STONE = "#F3F5F9"
SURFACE = "#FFFFFF"
LINE = "#E2E6EF"
INK = "#16203A"
MUTED = "#6B7490"
FAINT = "#A3AABD"
GOLD = "#D4AF37"
GREEN = "#1F8A5B"
GREEN_SOFT = "#E3F3EB"
RED = "#B42318"
RED_SOFT = "#FCE9E7"
AMBER = "#B7791F"
AMBER_SOFT = "#FBF1DF"

AVATAR_COLORS = ["#3B5BA9", "#2E7D6B", "#7A4E9A", "#B0603A", "#4F6B2E", "#2F6F9F", "#9B4B5A", "#5B5FC7"]

FAMILY = "Rubik"


def load_fonts() -> str:
    global FAMILY
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
    families = set()
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder)):
            if name.endswith(".ttf"):
                fid = QFontDatabase.addApplicationFont(os.path.join(folder, name))
                families.update(QFontDatabase.applicationFontFamilies(fid))
    FAMILY = "Rubik" if "Rubik" in families else "Segoe UI"
    return FAMILY


def font(size: float, weight: int = 400) -> QFont:
    f = QFont(FAMILY)
    f.setPixelSize(int(size))
    f.setWeight(QFont.Weight(weight))
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def color(hex_: str, alpha: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(alpha)
    return c


def apply_language(code: str) -> None:
    """Change la langue de toute l'appli (l'hébreu passe l'interface de droite à gauche)."""
    from PySide6.QtWidgets import QApplication
    i18n.set_lang(code)
    app = QApplication.instance()
    if app is not None:
        app.setLayoutDirection(Qt.RightToLeft if i18n.is_rtl() else Qt.LeftToRight)
        app.setStyleSheet(stylesheet())


def stylesheet() -> str:
    side = "right" if i18n.is_rtl() else "left"
    return f"""
* {{ font-family: "{FAMILY}"; }}
QWidget {{ color: {INK}; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 6px 8px; border-radius: 6px; }}

#Sidebar {{ background: {TEKHELET}; }}
#Brand {{ color: white; font-size: 19px; font-weight: 600; }}
#BrandSub {{ color: rgba(255,255,255,0.62); font-size: 12px; }}
#SideCaption {{ color: rgba(255,255,255,0.78); font-size: 12px; }}
#SideFoot {{ color: rgba(255,255,255,0.45); font-size: 11px; }}
#NavButton {{
    text-align: {side}; padding: 10px 14px; border: none; border-radius: 9px;
    color: rgba(255,255,255,0.74); font-size: 14px; background: transparent;
}}
#NavButton:hover:!checked {{ background: rgba(255,255,255,0.08); color: white; }}
#NavButton:checked {{ background: rgba(255,255,255,0.16); color: white; font-weight: 500; }}
#NavButton:focus {{ outline: none; }}
#NavButton:focus:!checked {{ border: 1px solid rgba(255,255,255,0.30); }}

#Content {{ background: {STONE}; }}
#PageTitle {{ font-size: 26px; font-weight: 600; color: {INK}; }}
#PageSub {{ font-size: 14px; color: {MUTED}; }}
#SectionTitle {{ font-size: 16px; font-weight: 600; }}
#Body {{ font-size: 13px; color: {MUTED}; }}
#Muted {{ color: {MUTED}; }}

#Panel {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 14px; }}
#ListCard {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 14px; }}
#ListCard[dropping="true"] {{ border: 2px dashed {TEKHELET}; background: {TEKHELET_SOFT}; }}
#Banner {{ background: {AMBER_SOFT}; border: 1px solid #EBD3A6; border-radius: 10px; }}
#Banner QLabel {{ color: #6B4A10; }}

QLineEdit {{
    background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px;
    padding: 9px 12px; font-size: 14px; selection-background-color: {TEKHELET};
}}
QLineEdit:focus {{ border: 1px solid {TEKHELET}; }}
QLineEdit#Search {{ padding-left: 6px; }}
QLineEdit#Pin {{ font-size: 22px; letter-spacing: 6px; padding: 10px 14px; }}

QPushButton {{
    background: {SURFACE}; color: {INK}; border: 1px solid {LINE}; border-radius: 10px;
    padding: 9px 16px; font-size: 13px; font-weight: 500;
}}
QLabel {{ background: transparent; }}
QPushButton:hover {{ border-color: #C8CFDE; background: #FAFBFD; }}
QPushButton:pressed {{ background: #F0F2F7; }}
QPushButton:focus {{ outline: none; border: 1px solid {TEKHELET}; }}
QPushButton:disabled {{ color: {FAINT}; background: #F6F7FA; }}
QPushButton#Primary {{ background: {TEKHELET}; color: white; border: 1px solid {TEKHELET}; }}
QPushButton#Primary:hover {{ background: {TEKHELET_DARK}; border-color: {TEKHELET_DARK}; }}
QPushButton#Primary:focus {{ border: 2px solid #9FB3E6; }}
QPushButton#Primary:disabled {{ background: #AEB9D6; border-color: #AEB9D6; color: white; }}
QPushButton#Quiet {{ background: transparent; border: none; color: {TEKHELET}; padding: 6px 8px; }}
QPushButton#Quiet:hover {{ background: {TEKHELET_SOFT}; }}
QPushButton#IconButton {{ background: transparent; border: 1px solid transparent; padding: 6px; border-radius: 8px; }}
QPushButton#IconButton:hover {{ background: #E9EDF5; }}

#LangButton {{
    background: transparent; border: none; border-radius: 7px; padding: 5px 9px;
    color: rgba(255,255,255,0.55); font-size: 12px; font-weight: 500;
}}
#LangButton:hover {{ color: white; background: rgba(255,255,255,0.08); }}
#LangButton:checked {{ color: white; background: rgba(255,255,255,0.16); }}
#Segment {{ background: #E8ECF4; border-radius: 10px; }}
#Segment QPushButton {{
    background: transparent; border: none; border-radius: 8px; padding: 7px 14px;
    color: {MUTED}; font-weight: 500;
}}
#Segment QPushButton:checked {{ background: {SURFACE}; color: {INK}; }}
#Segment QPushButton:hover:!checked {{ color: {INK}; }}

QProgressBar {{ background: #E3E8F2; border: none; border-radius: 3px; height: 6px; }}
QProgressBar::chunk {{ background: {TEKHELET}; border-radius: 3px; }}
#BusyLine {{ background: transparent; border: none; }}
#BusyLine::chunk {{ background: {TEKHELET}; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: #CDD3E0; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #B3BBCD; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QDialog {{ background: {SURFACE}; }}
#DialogTitle {{ font-size: 18px; font-weight: 600; }}
#Error {{ color: {RED}; font-size: 12px; }}
"""
