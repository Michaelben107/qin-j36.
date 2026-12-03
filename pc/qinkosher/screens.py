"""Captures d'écran de chaque écran (pour vérifier le design sans téléphone)."""

from __future__ import annotations

import os

from PySide6.QtCore import QEventLoop, QTimer

from .app import demo_adb


def _wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def capture_all(app, folder: str) -> list[str]:
    from . import i18n
    from .ui import theme as T
    out = []
    for code in ("fr", "he", "en"):
        T.apply_language(code)
        out += _capture(app, os.path.join(folder, code) if code != "fr" else folder, only_main=code != "fr")
    T.apply_language("fr")
    return out


def _capture(app, folder: str, only_main: bool = False) -> list[str]:
    from .ui.main_window import MainWindow
    from .ui.widgets import PinDialog
    os.makedirs(folder, exist_ok=True)
    out = []

    def shot(widget, name):
        path = os.path.join(folder, name + ".png")
        widget.grab().save(path)
        out.append(path)

    scenarios = [
        ("open", "apps", "1-applications"),
        ("maintenance", "apps", "2-maintenance"),
        ("none", "apps", "3-debranche"),
        ("fresh", "install", "4-installation"),
        ("open", "security", "5-securite"),
        ("open", "profiles", "6-profils"),
        ("none", "apps", "8-protege"),
    ]
    if only_main:
        scenarios = [s for s in scenarios if s[2] in ("1-applications", "4-installation", "5-securite", "8-protege")]
    for phase, page, name in scenarios:
        if phase == "fresh":
            from .adb import Adb
            from .demo import FakePhone
            adb = Adb(path="adb", runner=FakePhone())
        else:
            adb, _ = demo_adb(phase)
        w = MainWindow(adb, None, poll_ms=60)
        w.resize(1160, 760)
        w.show()
        _wait(900)
        w.go(page)
        if name == "8-protege":
            w.known_locked = True
            w.update_all()
            _wait(700)
        if name == "1-applications":
            from .i18n import tr
            w.toast(tr("{name} est visible sur le téléphone.", name="WhatsApp"), "ok", 60000)
        _wait(350)
        shot(w, name)
        if name == "1-applications":
            w.filter.buttons["hidden"].click()
            _wait(200)
            shot(w, "1b-cachees")
            d = PinDialog(w, "Choisir le code PIN")
            d.first.setText("1234")
            d.second.setText("12")
            d.show()
            _wait(200)
            shot(d, "7-pin")
            d.close()
        w.close()
        w.deleteLater()
        _wait(50)
    return out
