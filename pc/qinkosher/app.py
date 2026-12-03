"""Point d'entrée : QinKosher.exe [--demo] [--selftest FICHIER] [--screenshots DOSSIER]"""

from __future__ import annotations

import argparse
import os
import sys
import traceback

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from .adb import Adb, base_dir


def find_gardien_apk() -> str | None:
    for folder in (base_dir(), os.path.dirname(base_dir())):
        p = os.path.join(folder, "gardien.apk")
        if os.path.isfile(p):
            return p
    return None


def make_app(argv=None) -> QApplication:
    from .ui import theme as T
    app = QApplication.instance() or QApplication(argv or sys.argv[:1])
    app.setStyle("Fusion")
    app.setApplicationName("Qin J36 – Gardien")
    T.load_fonts()
    app.setFont(T.font(13))
    from . import i18n
    T.apply_language(i18n.saved_lang())
    return app


def demo_adb(phase: str = "open"):
    """Faux téléphone pour essayer l'interface sans rien brancher."""
    from .demo import FakePhone, FakeApp
    phone = FakePhone(latency=0.12)
    if phase == "none":
        phone.state = "none"
    if phase in ("open", "maintenance", "locked"):
        phone.apps.update({
            "com.whatsapp": FakeApp("WhatsApp", system=False),
            "com.waze": FakeApp("Waze", system=False),
            "com.google.android.gm": FakeApp("Gmail", system=False),
            "com.android.fmradio": FakeApp("Radio FM"),
            "com.android.soundrecorder": FakeApp("Dictaphone"),
            "com.android.calendar": FakeApp("Agenda"),
            "com.android.documentsui": FakeApp("Fichiers"),
            "com.duoqin.voiceassistant": FakeApp("Assistant vocal"),
            "com.duoqin.video": FakeApp("Vidéos"),
        })
        phone.gardien_installed = True
        phone.owner = True
        phone.pin = "1234"
        from .demo import DEFAULT_ALLOWED
        from .gardien import PKG
        phone.allow = {p for p in DEFAULT_ALLOWED if p in phone.apps} | {PKG}
        phone.apply()
    if phase == "maintenance":
        phone.locked = True
        phone.enter_pin("1234")
        phone.maint_until -= 77
    return Adb(path="adb", runner=phone), phone


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="QinKosher")
    ap.add_argument("--demo", nargs="?", const="open", help="téléphone simulé (open/none/maintenance)")
    ap.add_argument("--selftest", metavar="FICHIER", help="vérifie que l'appli démarre, écrit le résultat")
    ap.add_argument("--screenshots", metavar="DOSSIER", help="enregistre des captures de chaque écran")
    args, _ = ap.parse_known_args(argv)

    if args.selftest or args.screenshots:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    try:
        app = make_app()
        from .ui.main_window import MainWindow
        if args.selftest:
            return _selftest(app, args.selftest)
        if args.screenshots:
            from .screens import capture_all
            capture_all(app, args.screenshots)
            return 0
        if args.demo:
            adb, _phone = demo_adb(args.demo)
        else:
            adb = Adb()
        w = MainWindow(adb, find_gardien_apk())
        w.show()
        app._qin_window = w
        return app.exec()
    except Exception:  # noqa: BLE001
        _crash_report(traceback.format_exc())
        raise


def _selftest(app, out: str) -> int:
    from PySide6.QtCore import QEventLoop, QTimer
    from .ui import theme as T
    from .ui.main_window import MainWindow
    lines = []
    try:
        adb, _ = demo_adb("open")
        w = MainWindow(adb, None, poll_ms=100)
        w.show()
        loop = QEventLoop()
        QTimer.singleShot(2500, loop.quit)
        loop.exec()
        lines.append(f"police={T.FAMILY}")
        lines.append(f"applis={len(w.rows)}")
        lines.append(f"sceau={w.seal.state()}")
        lines.append(f"adb={find_gardien_apk() or '-'}")
        ok = T.FAMILY == "Rubik" and len(w.rows) > 5 and w.seal.state() == "open"
        lines.append("RESULTAT=" + ("OK" if ok else "ECHEC"))
        w.close()
    except Exception:  # noqa: BLE001
        lines.append(traceback.format_exc())
        lines.append("RESULTAT=ECHEC")
        ok = False
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok else 1


def _crash_report(text: str) -> None:
    try:
        path = os.path.join(base_dir(), "QinKosher-erreur.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass
