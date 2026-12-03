"""Accès à ADB : lancement des commandes et lecture de leurs réponses.

Tout passe par un « runner » injectable, ce qui permet de tester l'appli
entière avec un faux téléphone (voir tests/fakephone.py).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

NO_WINDOW = 0x08000000 if os.name == "nt" else 0


@dataclass(frozen=True)
class Result:
    code: int
    out: str

    @property
    def ok(self) -> bool:
        return self.code == 0


Runner = Callable[[Sequence[str], float], Result]


def base_dir() -> str:
    """Dossier de l'exe (version compilée) ou du dossier pc/ (développement)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_adb(base: Optional[str] = None) -> str:
    base = base or base_dir()
    for folder in (base, os.path.dirname(base)):
        for name in ("adb.exe", "adb"):
            p = os.path.join(folder, "platform-tools", name)
            if os.path.isfile(p):
                return p
    return shutil.which("adb") or "adb"


def subprocess_runner(args: Sequence[str], timeout: float) -> Result:
    try:
        r = subprocess.run(list(args), capture_output=True, text=True, timeout=timeout,
                           creationflags=NO_WINDOW, encoding="utf-8", errors="replace")
        return Result(r.returncode, ((r.stdout or "") + (r.stderr or "")).strip())
    except FileNotFoundError:
        return Result(127, "adb introuvable : le dossier platform-tools doit être à côté de QinKosher.exe.")
    except subprocess.TimeoutExpired:
        return Result(124, "Délai dépassé : le téléphone ne répond pas.")
    except OSError as e:
        return Result(126, f"Impossible de lancer adb : {e}")


# ------------------------------------------------------------------ parsing

DEVICE = "device"
UNAUTHORIZED = "unauthorized"
OFFLINE = "offline"
NO_PERMISSIONS = "no_permissions"
NONE = "none"


def parse_devices(out: str) -> list[tuple[str, str]]:
    """Lit la sortie de `adb devices` → [(numéro de série, état)]."""
    devices = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("*") or line.lower().startswith("list of devices"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        if state == "no":  # "no permissions (…)"
            state = NO_PERMISSIONS
        devices.append((serial, state))
    return devices


_BROADCAST_RE = re.compile(r'Broadcast completed: result=(-?\d+)(?:, data="(.*)")?', re.S)


@dataclass(frozen=True)
class BroadcastResult:
    code: Optional[int]  # None = pas de réponse lisible
    data: str
    raw: str


def parse_broadcast(out: str) -> BroadcastResult:
    m = _BROADCAST_RE.search(out)
    if not m:
        return BroadcastResult(None, "", out)
    return BroadcastResult(int(m.group(1)), (m.group(2) or "").strip(), out)


def shell_quote(value: str) -> str:
    """Les arguments de `adb shell` passent par le shell du téléphone."""
    return "'" + value.replace("'", "'\\''") + "'"


# ------------------------------------------------------------------ client

class Adb:
    def __init__(self, path: Optional[str] = None, runner: Optional[Runner] = None):
        self.path = path or find_adb()
        self.runner: Runner = runner or subprocess_runner
        self.serial: Optional[str] = None

    def run(self, *args: str, timeout: float = 60) -> Result:
        cmd = [self.path]
        if self.serial:
            cmd += ["-s", self.serial]
        cmd += list(args)
        return self.runner(cmd, timeout)

    def devices(self) -> list[tuple[str, str]]:
        r = self.runner([self.path, "devices"], 15)
        return parse_devices(r.out) if r.code in (0, 1) else []

    def state(self) -> str:
        """État du téléphone : device, unauthorized, offline, no_permissions ou none."""
        devs = self.devices()
        for wanted in (DEVICE, UNAUTHORIZED, OFFLINE, NO_PERMISSIONS):
            for serial, st in devs:
                if st == wanted:
                    self.serial = serial if wanted == DEVICE else None
                    return wanted
        self.serial = None
        return NONE

    def shell(self, *args: str, timeout: float = 60) -> Result:
        return self.run("shell", *args, timeout=timeout)

    def packages(self) -> set[str]:
        r = self.shell("pm", "list", "packages")
        return {line[8:].strip() for line in r.out.splitlines() if line.startswith("package:")}

    def install(self, apk: str, timeout: float = 600) -> Result:
        return self.run("install", "-r", apk, timeout=timeout)

    def install_multiple(self, apks: Sequence[str], timeout: float = 900) -> Result:
        return self.run("install-multiple", "-r", *apks, timeout=timeout)

    def broadcast(self, component: str, action: str, extras: dict[str, str]) -> BroadcastResult:
        args = ["am", "broadcast", "-n", component, "-a", action]
        for k, v in extras.items():
            args += ["--es", k, shell_quote(v)]
        return parse_broadcast(self.shell(*args, timeout=60).out)
