"""Dialogue avec le Gardien installé sur le téléphone."""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional, Sequence

from .i18n import tr
from .adb import Adb

PKG = "com.qin.gardien"
RECEIVER = f"{PKG}/.CommandReceiver"
ACTION = f"{PKG}.CMD"
ADMIN = f"{PKG}/.AdminReceiver"
CALL_KEYS = f"{PKG}/{PKG}.CallKeysService"
NOTIF = f"{PKG}/{PKG}.NotifHider"

PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$", re.ASCII)
PIN_RE = re.compile(r"^[0-9]{4,12}$")
BUNDLE_EXT = (".xapk", ".apks", ".apkm")

Progress = Callable[[int, str], None]


class GardienError(Exception):
    """Erreur affichable telle quelle à l'utilisateur."""


class NoResponse(GardienError):
    pass


class Refused(GardienError):
    pass


def _noop(_p: int, _m: str) -> None:
    pass


# ------------------------------------------------------------------ données

@dataclass
class AppInfo:
    pkg: str
    label: str
    allowed: bool
    visible: bool
    browser: bool = False
    system: bool = False
    protected: bool = False
    discreet: bool = False

    @property
    def kind(self) -> str:
        if self.protected:
            return "Protégée"
        if self.browser:
            return "Navigateur"
        if self.system:
            return "Système"
        return "Ajoutée"


@dataclass
class Status:
    owner: bool = False
    locked: bool = False
    pin: bool = False
    maintenance: bool = False
    maint_left_ms: int = 0
    version: str = "?"
    launcher: bool = False
    error: str = ""
    apps: list[AppInfo] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict) -> "Status":
        apps = []
        for a in d.get("apps", []) or []:
            if not isinstance(a, dict) or "pkg" not in a:
                continue
            apps.append(AppInfo(
                pkg=str(a["pkg"]),
                label=str(a.get("label") or a["pkg"]),
                allowed=bool(a.get("allowed")),
                visible=bool(a.get("visible", True)),
                browser=bool(a.get("browser")),
                system=bool(a.get("system")),
                protected=bool(a.get("protected")),
                discreet=bool(a.get("discreet")),
            ))
        apps.sort(key=lambda x: (not x.allowed, x.label.lower()))
        return cls(
            owner=bool(d.get("owner")),
            locked=bool(d.get("locked")),
            pin=bool(d.get("pin")),
            maintenance=bool(d.get("maintenance")),
            maint_left_ms=int(d.get("maint_left_ms") or 0),
            version=str(d.get("version") or "?"),
            launcher=bool(d.get("launcher")),
            error=str(d.get("error") or ""),
            apps=apps,
        )

    @property
    def phase(self) -> str:
        """setup = pas encore propriétaire, open = installé non verrouillé,
        maintenance = PIN entré, locked = protégé."""
        if not self.owner:
            return "setup"
        if not self.locked:
            return "open"
        return "maintenance" if self.maintenance else "locked"


@dataclass
class InstallReport:
    installed: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    new_packages: list[str] = field(default_factory=list)


# ------------------------------------------------------------- messages

_LOCKED_MSG = "Installation bloquée : le téléphone est verrouillé. Entrez le PIN dans l'appli Gardien."
_INSTALL_ERRORS = [
    ("USER_RESTRICTED", _LOCKED_MSG),
    ("User restriction prevents installing", _LOCKED_MSG),
    ("VERSION_DOWNGRADE", "Une version plus récente de cette appli est déjà installée."),
    ("UPDATE_INCOMPATIBLE", "Signature différente de la version installée : il faut d'abord la désinstaller."),
    ("NO_MATCHING_ABIS", "Cette appli n'est pas faite pour le processeur de ce téléphone."),
    ("OLDER_SDK", "Cette appli demande une version d'Android plus récente."),
    ("DEPRECATED_SDK", "Cette appli est trop ancienne pour Android 13."),
    ("INSUFFICIENT_STORAGE", "Plus assez d'espace sur le téléphone."),
    ("PARSE_FAILED", "Fichier invalide : ce n'est pas une appli Android lisible."),
    ("INVALID_APK", "Fichier invalide : ce n'est pas une appli Android lisible."),
    ("MISSING_SPLIT", "Appli incomplète : utilisez le fichier .xapk / .apks complet."),
    ("Délai dépassé", "Le téléphone ne répond pas (délai dépassé)."),
    ("no devices", "Téléphone déconnecté pendant l'installation."),
    ("device offline", "Téléphone déconnecté pendant l'installation."),
]


def explain_install_error(out: str) -> str:
    for key, msg in _INSTALL_ERRORS:
        if key.lower() in out.lower():
            return tr(msg)
    lines = [l.strip() for l in out.strip().splitlines() if l.strip()]
    if not lines:
        return tr("Échec : {d}", d=tr("erreur inconnue"))
    # la ligne utile : « Failure [...] » ou l'exception, jamais une ligne de pile « at ... »
    useful = next((l for l in lines if "Failure [" in l), None) \
        or next((l for l in lines if "Exception" in l), None) \
        or next((l for l in reversed(lines) if not l.startswith("at ")), lines[-1])
    return tr("Échec : {d}", d=useful[:200])


def explain_owner_error(out: str) -> str:
    low = out.lower()
    if "account" in low:
        return (tr("Des comptes (Google ou autre) existent sur le téléphone. "
                "Supprimez-les dans Paramètres > Comptes, ou réinitialisez le téléphone."))
    if "already" in low and "user" in low:
        return tr("Plusieurs utilisateurs existent sur le téléphone : réinitialisez-le.")
    if "already" in low and "owner" in low:
        return tr("Un autre propriétaire est déjà installé sur ce téléphone : réinitialisez-le.")
    if "unknown admin" in low or "not found" in low:
        return tr("Le Gardien n'est pas correctement installé. Réessayez.")
    return tr("Impossible de rendre le Gardien propriétaire : {d}", d=out.strip() or tr("pas de réponse"))


def validate_packages(pkgs: Iterable[str]) -> list[str]:
    out = []
    for p in pkgs:
        p = p.strip()
        if not p:
            continue
        if not PKG_RE.fullmatch(p):
            raise GardienError(tr("Nom d'appli invalide : {p}", p=p))
        if p not in out:
            out.append(p)
    return out


# ------------------------------------------------------------------ client

class Gardien:
    def __init__(self, adb: Adb):
        self.adb = adb

    # ---- commandes de base

    def send(self, cmd: str, arg: Optional[str] = None) -> str:
        extras = {"cmd": cmd}
        if arg is not None:
            extras["arg"] = arg
        res = self.adb.broadcast(RECEIVER, ACTION, extras)
        if res.code is None:
            raise NoResponse(tr("Le téléphone ne répond pas. Vérifiez le câble et le débogage USB."))
        if res.code != 1:
            if not res.data:
                raise NoResponse(tr("Le Gardien n'est pas installé sur ce téléphone."))
            raise Refused(_humanize(res.data))
        return res.data

    def status(self) -> Optional[Status]:
        """None si le Gardien n'est pas installé."""
        try:
            data = self.send("STATUS")
        except NoResponse:
            return None
        try:
            return Status.from_dict(json.loads(base64.b64decode(data).decode("utf-8")))
        except (ValueError, json.JSONDecodeError) as e:
            raise GardienError(tr("Réponse illisible du Gardien : {e}", e=e)) from e

    def allow(self, pkgs: Iterable[str]) -> None:
        pkgs = validate_packages(pkgs)
        if pkgs:
            self.send("ALLOW", ",".join(pkgs))

    def deny(self, pkgs: Iterable[str]) -> None:
        pkgs = validate_packages(pkgs)
        if pkgs:
            self.send("DENY", ",".join(pkgs))

    def set_allow(self, pkgs: Iterable[str]) -> None:
        self.send("SET_ALLOW", ",".join(validate_packages(pkgs)))

    def set_pin(self, pin: str) -> None:
        if not PIN_RE.fullmatch(pin or ""):
            raise GardienError(tr("Le PIN doit contenir de 4 à 12 chiffres."))
        self.send("SET_PIN", pin)

    def init_defaults(self) -> None:
        self.send("INIT")

    def set_discreet(self, pkgs: Iterable[str], discreet: bool) -> None:
        pkgs = validate_packages(pkgs)
        if pkgs:
            self.send("DISCREET" if discreet else "UNDISCREET", ",".join(pkgs))

    def enable_notifications(self) -> None:
        """Autorise le service de notifications discrètes (réglage secure, via le PC)."""
        cur = self.adb.shell("settings", "get", "secure", "enabled_notification_listeners").out.strip()
        services = [x for x in cur.split(":") if x and x != "null"]
        if NOTIF not in services:
            services.append(NOTIF)
            self.adb.shell("settings", "put", "secure", "enabled_notification_listeners", ":".join(services))
        # Android récent : liaison explicite du service.
        self.adb.shell("cmd", "notification", "allow_listener", NOTIF)
        # Android 13+ : autoriser le Gardien à poster ses notifications neutres.
        self.adb.shell("pm", "grant", PKG, "android.permission.POST_NOTIFICATIONS")

    def notifications_enabled(self) -> bool:
        cur = self.adb.shell("settings", "get", "secure", "enabled_notification_listeners").out
        return NOTIF in cur

    def lock(self) -> None:
        """Le verrouillage coupe ADB : une absence de réponse est normale."""
        try:
            self.send("LOCK")
        except NoResponse:
            pass

    # ---- installation

    def install_gardien(self, apk: str) -> None:
        if not apk or not os.path.isfile(apk):
            raise GardienError(tr("gardien.apk est introuvable à côté de QinKosher.exe."))
        r = self.adb.install(apk)
        if "Success" not in r.out:
            raise GardienError(explain_install_error(r.out))

    def make_owner(self) -> None:
        r = self.adb.shell("dpm", "set-device-owner", ADMIN)
        if "Success" in r.out or ("already" in r.out.lower() and PKG in r.out):
            return
        raise GardienError(explain_owner_error(r.out))

    def enable_call_keys(self) -> None:
        """Active le service « touches pendant les appels » (réglage d'accessibilité)."""
        cur = self.adb.shell("settings", "get", "secure", "enabled_accessibility_services").out.strip()
        services = [x for x in cur.split(":") if x and x != "null"]
        if CALL_KEYS not in services:
            services.append(CALL_KEYS)
            self.adb.shell("settings", "put", "secure", "enabled_accessibility_services", ":".join(services))
        self.adb.shell("settings", "put", "secure", "accessibility_enabled", "1")

    def call_keys_enabled(self) -> bool:
        cur = self.adb.shell("settings", "get", "secure", "enabled_accessibility_services").out
        return CALL_KEYS in cur

    def first_install(self, apk: str, pin: str, progress: Progress = _noop) -> Status:
        if not PIN_RE.fullmatch(pin or ""):
            raise GardienError(tr("Le PIN doit contenir de 4 à 12 chiffres."))
        progress(10, tr("Installation du Gardien…"))
        self.install_gardien(apk)
        progress(40, tr("Le Gardien devient propriétaire du téléphone…"))
        st = self.status()
        if not (st and st.owner):
            self.make_owner()
        progress(60, tr("Enregistrement du code PIN…"))
        self.set_pin(pin)
        progress(75, tr("Application de la liste par défaut…"))
        self.init_defaults()
        progress(82, tr("Activation des touches pendant les appels…"))
        self.enable_call_keys()
        progress(88, tr("Activation des notifications discrètes…"))
        self.enable_notifications()
        progress(92, tr("Vérification…"))
        st = self.status()
        if not (st and st.owner and st.pin):
            raise GardienError(tr("La vérification a échoué : le Gardien n'est pas actif."))
        progress(100, tr("Terminé ✓"))
        return st

    def install_apks(self, paths: Sequence[str], progress: Progress = _noop) -> InstallReport:
        report = InstallReport()
        before = self.adb.packages()
        n = max(len(paths), 1)
        for i, path in enumerate(paths):
            name = os.path.basename(path)
            progress(int(100 * i / n), tr("Installation de {name}…", name=name))
            try:
                r = self._install_one(path)
            except GardienError as e:
                report.failed.append((name, str(e)))
                continue
            if "Success" in r.out:
                report.installed.append(name)
            else:
                report.failed.append((name, explain_install_error(r.out)))
        after = self.adb.packages()
        report.new_packages = sorted(after - before)
        if report.new_packages:
            progress(95, tr("Autorisation des nouvelles applis…"))
            self.allow(report.new_packages)
        progress(100, tr("Terminé"))
        return report

    def _install_one(self, path: str):
        if not os.path.isfile(path):
            raise GardienError(tr("Fichier introuvable."))
        if not path.lower().endswith(BUNDLE_EXT):
            return self.adb.install(path)
        tmp = tempfile.mkdtemp(prefix="qinkosher-")
        try:
            try:
                with zipfile.ZipFile(path) as z:
                    names = [n for n in z.namelist() if n.lower().endswith(".apk") and "/" not in n.strip("/")]
                    if not names:
                        raise GardienError(tr("Aucune appli trouvée dans ce fichier."))
                    for n in names:
                        z.extract(n, tmp)
            except zipfile.BadZipFile as e:
                raise GardienError(tr("Fichier groupé illisible (peut-être chiffré).")) from e
            return self.adb.install_multiple([os.path.join(tmp, n) for n in names])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def _humanize(data: str) -> str:
    low = data.lower()
    if "verrouille" in low:
        return tr("Le téléphone est verrouillé : entrez le PIN dans l'appli Gardien, puis réessayez.")
    if "proprietaire" in low:
        return tr("Le Gardien n'est pas encore propriétaire du téléphone : lancez la première installation.")
    if "pin invalide" in low:
        return tr("Le PIN doit contenir de 4 à 12 chiffres.")
    if "definissez" in low:
        return tr("Définissez d'abord un code PIN.")
    return data
