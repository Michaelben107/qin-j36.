"""Rapport de diagnostic : tout ce qu'il faut savoir sur un téléphone, dans un fichier texte."""

from __future__ import annotations

import datetime
from typing import Callable

from . import __version__
from .adb import Adb
from .gardien import Gardien

# (titre, commande shell, nombre max de lignes)
SECTIONS = [
    ("Modèle et version", ["getprop"], 0),
    ("Appli Téléphone par défaut", ["telecom", "get-default-dialer"], 5),
    ("Appli Téléphone système", ["telecom", "get-system-dialer"], 5),
    ("Applis système", ["pm", "list", "packages", "-s", "-f"], 400),
    ("Applis ajoutées", ["pm", "list", "packages", "-3", "-f"], 200),
    ("Applis désactivées", ["pm", "list", "packages", "-d"], 200),
    ("Navigateurs", ["cmd", "package", "query-activities", "--brief", "-a", "android.intent.action.VIEW",
                     "-c", "android.intent.category.BROWSABLE", "-d", "https://example.com/"], 40),
    ("Services Google", ["dumpsys", "package", "com.google.android.gms"], 30),
    ("Clavier et touches", ["dumpsys", "input"], 160),
    ("Capteurs", ["dumpsys", "sensorservice"], 80),
    ("Accessibilité", ["settings", "get", "secure", "enabled_accessibility_services"], 5),
    ("Propriétaire de l'appareil", ["dpm", "list-owners"], 10),
    ("Appel en cours", ["dumpsys", "telecom"], 120),
]

PROPS = ("ro.product.", "ro.build.", "ro.duoqin.", "odm.agn.", "ro.sf.lcd", "ro.boot.verifiedbootstate",
         "ro.boot.flash.locked", "ro.com.google", "ro.vendor.mtk_", "persist.sys.locale")


def collect(adb: Adb, progress: Callable[[int, str], None] = lambda p, m: None) -> str:
    out = [f"Rapport Qin J36 — {datetime.datetime.now():%d/%m/%Y %H:%M}", f"Appli PC {__version__}", ""]
    try:
        st = Gardien(adb).status()
        out += ["== Gardien ==", repr(st) if st else "non installé", ""]
    except Exception as e:  # noqa: BLE001
        out += ["== Gardien ==", f"erreur : {e}", ""]
    n = len(SECTIONS)
    for i, (title, cmd, limit) in enumerate(SECTIONS):
        progress(int(100 * i / n), f"{title}…")
        r = adb.shell(*cmd, timeout=40)
        lines = r.out.splitlines()
        if cmd == ["getprop"]:
            lines = [l for l in lines if any(f"[{p}" in l for p in PROPS)]
        if limit and len(lines) > limit:
            lines = lines[:limit] + [f"… ({len(r.out.splitlines()) - limit} lignes coupées)"]
        out += [f"== {title} ==  ({' '.join(cmd)})", *lines, ""]
    progress(100, "Terminé")
    return "\n".join(out)
