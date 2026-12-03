"""Profils : listes d'applis autorisées enregistrées dans un fichier .json."""

from __future__ import annotations

import json
from typing import Iterable

from .i18n import tr
from .gardien import GardienError, validate_packages

FORMAT = 1


def save(path: str, pkgs: Iterable[str], name: str = "") -> int:
    pkgs = sorted(set(validate_packages(pkgs)))
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"format": FORMAT, "name": name, "allow": pkgs}, f, indent=2, ensure_ascii=False)
    return len(pkgs)


def load(path: str) -> list[str]:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise GardienError(tr("Profil illisible : {e}", e=e)) from e
    if isinstance(data, list):  # ancien format : simple liste
        pkgs = data
    elif isinstance(data, dict) and isinstance(data.get("allow"), list):
        pkgs = data["allow"]
    else:
        raise GardienError(tr("Ce fichier n'est pas un profil Qin."))
    if not all(isinstance(p, str) for p in pkgs):
        raise GardienError(tr("Ce fichier n'est pas un profil Qin."))
    pkgs = validate_packages(pkgs)
    if not pkgs:
        raise GardienError(tr("Le profil est vide."))
    return pkgs
