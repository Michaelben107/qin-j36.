"""Langues de l'interface : français (texte source), anglais, hébreu (de droite à gauche).

Utilisation : tr("Texte en français {n}", n=3). La traduction est cherchée dans
translations.py ; si elle manque, le texte français s'affiche (jamais d'erreur).
"""

from __future__ import annotations

import os

from .translations import TEXTS

LANGS = {"fr": "Français", "en": "English", "he": "עברית"}
_current = "fr"


def set_lang(lang: str) -> None:
    global _current
    _current = lang if lang in LANGS else "fr"


def lang() -> str:
    return _current


def is_rtl() -> bool:
    return _current == "he"


def tr(text: str, **kw) -> str:
    if _current != "fr":
        text = TEXTS.get(text, {}).get(_current, text)
    return text.format(**kw) if kw else text


def _settings():
    from PySide6.QtCore import QSettings
    path = os.environ.get("QINKOSHER_SETTINGS")
    if path:
        return QSettings(path, QSettings.IniFormat)
    return QSettings("QinJ36", "QinKosher")


def saved_lang() -> str:
    """Langue enregistrée, sinon celle de Windows (hébreu / anglais), sinon français."""
    env = os.environ.get("QINKOSHER_LANG")
    if env in LANGS:
        return env
    val = _settings().value("lang", "")
    if val in LANGS:
        return val
    from PySide6.QtCore import QLocale
    sys_lang = QLocale.system().name().lower()
    if sys_lang.startswith(("he", "iw")):
        return "he"
    if sys_lang.startswith("en"):
        return "en"
    return "fr"


def save_lang(lang: str) -> None:
    s = _settings()
    s.setValue("lang", lang)
    s.sync()
