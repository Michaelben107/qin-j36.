"""Faux téléphone : imite `adb` + le Gardien pour tester l'appli PC sans téléphone.

Le comportement copie celui du vrai Gardien (android/…/Policy.java et
CommandReceiver.java). Les tests sur émulateur (pc/e2e) vérifient que le vrai
Gardien se comporte bien pareil.
"""

from __future__ import annotations

import base64
import json
import os
import shlex
import threading
import time
from dataclasses import dataclass, field

from qinkosher.adb import Result
from qinkosher.gardien import ADMIN, PKG

SERIAL = "QINJ36FAKE"


@dataclass
class FakeApp:
    label: str
    system: bool = True
    browser: bool = False
    home: bool = False


def default_apps() -> dict[str, FakeApp]:
    return {
        "com.android.dialer": FakeApp("Téléphone"),
        "com.android.messaging": FakeApp("Messages"),
        "com.android.contacts": FakeApp("Contacts"),
        "com.android.camera2": FakeApp("Appareil photo"),
        "com.android.gallery3d": FakeApp("Galerie"),
        "com.android.settings": FakeApp("Paramètres"),
        "com.android.deskclock": FakeApp("Horloge"),
        "com.android.calculator2": FakeApp("Calculatrice"),
        "com.android.browser": FakeApp("Navigateur", browser=True),
        "com.android.chrome": FakeApp("Chrome", browser=True),
        "com.duoqin.appstore": FakeApp("Qin Store"),
        "com.duoqin.music": FakeApp("Musique"),
        "com.android.launcher3": FakeApp("Accueil", home=True),
    }


DEFAULT_ALLOWED = {
    "com.android.dialer", "com.android.messaging", "com.android.contacts", "com.android.camera2",
    "com.android.gallery3d", "com.android.settings", "com.android.deskclock", "com.android.calculator2",
    "com.whatsapp", "com.waze", "com.google.android.gm",
}


@dataclass
class FakePhone:
    state: str = "device"           # device / unauthorized / offline / none
    apps: dict[str, FakeApp] = field(default_factory=default_apps)
    accounts: int = 0
    gardien_installed: bool = False
    owner: bool = False
    locked: bool = False
    pin: str | None = None
    maint_until: float = 0.0
    allow: set[str] = field(default_factory=set)
    hidden: set[str] = field(default_factory=set)
    discreet: set[str] = field(default_factory=set)
    launcher: bool = False
    latency: float = 0.0
    calls: list[list[str]] = field(default_factory=list)
    secure: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        self._lock = threading.Lock()

    # ------------------------------------------------------------ état

    @property
    def maintenance(self) -> bool:
        return time.time() < self.maint_until

    def accepts(self) -> bool:
        return not self.locked or self.maintenance

    def enter_pin(self, pin: str) -> bool:
        """Simule la saisie du PIN dans l'appli Gardien du téléphone."""
        if self.pin and pin == self.pin:
            self.maint_until = time.time() + 600
            self.state = "device"
            return True
        return False

    def protected(self) -> set[str]:
        out = {p for p, a in self.apps.items() if a.home} | {"com.android.dialer"}
        if self.gardien_installed:
            out.add(PKG)
        return out

    def apply(self) -> None:
        if not self.owner:
            return
        keep = self.protected()
        for p in list(self.apps) + [PKG]:
            if p not in self.apps and p != PKG:
                continue
            show = p in keep or p in self.allow
            if show:
                self.hidden.discard(p)
            else:
                self.hidden.add(p)

    def status_json(self) -> dict:
        keep = self.protected()
        all_pkgs = dict(self.apps)
        if self.gardien_installed:
            all_pkgs[PKG] = FakeApp("Gardien")
        apps = []
        for p, a in sorted(all_pkgs.items()):
            if a.home:
                continue
            apps.append({
                "pkg": p, "label": a.label, "allowed": p in self.allow or p in keep,
                "visible": p not in self.hidden, "browser": a.browser, "system": a.system,
                "protected": p in keep,
                "discreet": p in self.discreet,
            })
        left = max(0, int((self.maint_until - time.time()) * 1000))
        return {"owner": self.owner, "locked": self.locked, "pin": self.pin is not None,
                "maintenance": self.maintenance, "maint_left_ms": left, "version": "1.0.test",
                "launcher": bool(self.discreet) or self.launcher, "apps": apps}

    # ------------------------------------------------------------ adb

    def __call__(self, args, timeout):
        with self._lock:
            if self.latency:
                time.sleep(self.latency)
            args = list(args)[1:]
            if args[:1] == ["-s"]:
                args = args[2:]
            self.calls.append(args)
            return self._dispatch(args)

    def _dispatch(self, args: list[str]) -> Result:
        if args == ["devices"]:
            lines = ["List of devices attached"]
            if self.state != "none":
                lines.append(f"{SERIAL}\t{self.state}")
            return Result(0, "\n".join(lines) + "\n")
        if self.state != "device":
            return Result(1, "error: no devices/emulators found")
        if args[:1] == ["install"]:
            return self._install([args[-1]])
        if args[:1] == ["install-multiple"]:
            return self._install([a for a in args[1:] if not a.startswith("-")])
        if args[:1] != ["shell"]:
            return Result(1, f"unknown command {args}")
        sh = shlex.split(" ".join(args[1:]))
        if sh[:3] == ["pm", "list", "packages"]:
            pkgs = list(self.apps) + ([PKG] if self.gardien_installed else [])
            return Result(0, "\n".join(f"package:{p}" for p in pkgs))
        if sh[:2] == ["dpm", "set-device-owner"]:
            if not self.gardien_installed or sh[2] != ADMIN:
                return Result(255, "java.lang.IllegalArgumentException: Unknown admin: " + sh[2])
            if self.owner:
                return Result(255, f"java.lang.IllegalStateException: Trying to set the device owner "
                                   f"({ADMIN}), but device owner ({ADMIN}) is already set.")
            if self.accounts:
                return Result(255, "java.lang.IllegalStateException: Not allowed to set the device owner "
                                   "because there are already some accounts on the device")
            self.owner = True
            return Result(0, f"Success: Device owner set to package ComponentInfo{{{ADMIN}}}")
        if sh[:2] == ["am", "broadcast"]:
            return self._broadcast(sh)
        if sh[:3] == ["settings", "get", "secure"]:
            return Result(0, self.secure.get(sh[3], "null"))
        if sh[:3] == ["settings", "put", "secure"]:
            self.secure[sh[3]] = sh[4]
            return Result(0, "")
        return Result(1, f"/system/bin/sh: {sh[0]}: not found")

    def _install(self, paths: list[str]) -> Result:
        if self.locked and not self.maintenance:
            return Result(1, "Performing Streamed Install\nadb: failed to install: "
                             "Failure [INSTALL_FAILED_USER_RESTRICTED: Install canceled by user]")
        for path in paths:
            name = os.path.basename(path)
            if "bad" in name:
                return Result(1, "Performing Streamed Install\nadb: failed to install: "
                                 "Failure [INSTALL_PARSE_FAILED_NOT_APK: Failed to parse]")
        for path in paths:
            name = os.path.basename(path)
            if name.startswith("gardien"):
                self.gardien_installed = True
            elif name.startswith("split_") or name.startswith("config."):
                continue
            else:
                pkg = name[:-4] if name.endswith(".apk") else name
                pkg = pkg.replace("base-", "")
                self.apps.setdefault(pkg, FakeApp(pkg.split(".")[-1].capitalize(), system=False))
        return Result(0, "Performing Streamed Install\nSuccess")

    def _broadcast(self, sh: list[str]) -> Result:
        extras = {}
        i = 0
        while i < len(sh):
            if sh[i] == "--es":
                extras[sh[i + 1]] = sh[i + 2]
                i += 3
            else:
                i += 1
        head = "Broadcasting: Intent { act=com.qin.gardien.CMD flg=0x400000 }\n"
        if not self.gardien_installed:
            return Result(0, head + "Broadcast completed: result=0")
        code, data = self._command(extras.get("cmd", ""), extras.get("arg"))
        if extras.get("cmd") == "LOCK" and code == 1:
            self.state = "none"  # DISALLOW_DEBUGGING_FEATURES coupe ADB
            return Result(0, head)
        return Result(0, head + f'Broadcast completed: result={code}, data="{data}"')

    def _command(self, cmd: str, arg: str | None) -> tuple[int, str]:
        if cmd == "STATUS":
            return 1, base64.b64encode(json.dumps(self.status_json()).encode()).decode()
        if not self.accepts():
            return 0, "REFUSE: telephone verrouille, entrez le PIN dans l'appli Gardien"
        if not self.owner:
            return 0, "REFUSE: le Gardien n'est pas proprietaire de l'appareil"
        pkgs = [p.strip() for p in (arg or "").split(",") if p.strip()]
        if cmd == "SET_PIN":
            if not arg or not arg.isdigit() or not 4 <= len(arg) <= 12:
                return 0, "PIN invalide (4 a 12 chiffres)"
            self.pin = arg
        elif cmd == "INIT":
            self.allow = {p for p in DEFAULT_ALLOWED if p in self.apps} | {PKG}
            self.apply()
        elif cmd == "ALLOW":
            self.allow |= set(pkgs)
            self.apply()
        elif cmd == "DENY":
            self.allow -= set(pkgs) - {PKG}
            self.apply()
        elif cmd == "SET_ALLOW":
            self.allow = set(pkgs) | {PKG}
            self.apply()
        elif cmd == "APPLY":
            self.apply()
        elif cmd == "DISCREET":
            self.discreet |= set(pkgs)
            self.allow |= set(pkgs)
            self.apply()
        elif cmd == "UNDISCREET":
            self.discreet -= set(pkgs)
            self.apply()
        elif cmd == "LOCK":
            if self.pin is None:
                return 0, "Definissez d'abord un PIN"
            self.locked = True
            self.maint_until = 0
            self.apply()
        else:
            return 0, f"Commande inconnue: {cmd}"
        return 1, "OK"
