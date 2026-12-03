"""Les trois langues : chaque texte affiché existe en français, anglais et hébreu."""

import ast
import os
import re
import string

import pytest

from qinkosher import i18n
from qinkosher.translations import TEXTS

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "qinkosher")


def _tr_literals():
    found = []
    for root, _, files in os.walk(SRC):
        for f in files:
            if not f.endswith(".py") or f == "translations.py":
                continue
            path = os.path.join(root, f)
            for node in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "tr" and node.args:
                    a = node.args[0]
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        found.append((f"{f}:{node.lineno}", a.value))
    return found


def test_every_displayed_text_is_translated():
    missing = [(where, t) for where, t in _tr_literals() if t not in TEXTS]
    assert not missing, "textes sans traduction :\n" + "\n".join(f"{w}: {t}" for w, t in missing)


def test_there_are_many_texts():
    assert len(_tr_literals()) > 120


@pytest.mark.parametrize("fr", sorted(TEXTS))
def test_translation_complete_and_placeholders_match(fr):
    names = lambda s: sorted(n for _, n, _, _ in string.Formatter().parse(s) if n)
    for code in ("en", "he"):
        out = TEXTS[fr].get(code, "")
        assert out.strip(), f"{code} manquant pour {fr!r}"
        assert names(out) == names(fr), f"variables différentes en {code} : {fr!r}"
    assert re.search(r"[֐-׿]", TEXTS[fr]["he"]), f"l'hébreu ne contient pas d'hébreu : {fr!r}"


def test_tr_switches_and_falls_back():
    try:
        i18n.set_lang("he")
        assert i18n.tr("Applications") == "אפליקציות"
        assert i18n.tr("Texte inconnu {n}", n=2) == "Texte inconnu 2"
        assert i18n.is_rtl()
        i18n.set_lang("en")
        assert i18n.tr("Visibles  {n}", n=4) == "Visible  4"
        i18n.set_lang("xx")
        assert i18n.lang() == "fr"
    finally:
        i18n.set_lang("fr")


def test_errors_follow_language():
    from qinkosher.gardien import explain_install_error
    try:
        i18n.set_lang("en")
        assert explain_install_error("Failure [INSTALL_FAILED_USER_RESTRICTED]").startswith("Install blocked")
        i18n.set_lang("he")
        assert "נעול" in explain_install_error("User restriction prevents installing")
    finally:
        i18n.set_lang("fr")
