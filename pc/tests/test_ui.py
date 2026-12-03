"""Tests de l'interface avec un faux téléphone (pytest-qt, sans écran)."""

import time

import pytest
from PySide6.QtCore import QMimeData, QTimer, QUrl

from qinkosher.adb import Adb
from qinkosher.app import _selftest, demo_adb, make_app
from qinkosher.demo import FakeApp, FakePhone
from qinkosher.gardien import PKG
from qinkosher.ui.main_window import MainWindow


@pytest.fixture(scope="session")
def qapp():
    return make_app()


@pytest.fixture
def make_window(qtbot, gardien_apk):
    made = []

    def make(phone: FakePhone, apk=gardien_apk):
        w = MainWindow(Adb(path="adb", runner=phone), apk, poll_ms=40)
        qtbot.addWidget(w)
        w.show()
        made.append(w)
        return w
    yield make
    for w in made:
        w.runner.wait(5000)


def settle(qtbot, w, cond, timeout=4000):
    qtbot.waitUntil(lambda: cond() and w.runner.idle(), timeout=timeout)


@pytest.fixture
def ready(qtbot, make_window, installed):
    """Fenêtre ouverte sur un téléphone installé (non verrouillé)."""
    w = make_window(installed)
    settle(qtbot, w, lambda: len(w.rows) > 5)
    return w, installed


# ------------------------------------------------------------------ états

def test_no_phone(qtbot, make_window):
    w = make_window(FakePhone(state="none"))
    settle(qtbot, w, lambda: w.seal.state() == "none")
    assert w.empty_title.text() == "Branchez le Qin J36"
    assert not w.btn_add.isEnabled()
    assert not w.tools.isVisible()


def test_unauthorized(qtbot, make_window):
    w = make_window(FakePhone(state="unauthorized"))
    settle(qtbot, w, lambda: w.seal.state() == "unauthorized")
    assert "Autorisez" in w.empty_title.text()


def test_offline(qtbot, make_window):
    w = make_window(FakePhone(state="offline"))
    settle(qtbot, w, lambda: w.seal.state() == "offline")
    assert "ne répond pas" in w.empty_title.text()


def test_phone_without_gardien(qtbot, make_window):
    w = make_window(FakePhone())
    settle(qtbot, w, lambda: w.seal.state() == "setup")
    assert w.empty_btn.isVisible()
    assert w.steps[0].done and not w.steps[1].done
    assert w.btn_install.isEnabled()


def test_plug_and_unplug_live(qtbot, make_window):
    phone = FakePhone(state="none")
    w = make_window(phone)
    settle(qtbot, w, lambda: w.seal.state() == "none")
    phone.state = "device"
    settle(qtbot, w, lambda: w.seal.state() == "setup")
    phone.state = "none"
    settle(qtbot, w, lambda: w.seal.state() == "none")


# ------------------------------------------------------------------ installation

def test_first_install_from_ui(qtbot, make_window, monkeypatch):
    phone = FakePhone()
    w = make_window(phone)
    settle(qtbot, w, lambda: w.seal.state() == "setup")
    monkeypatch.setattr(w, "ask_pin", lambda title: "2468")
    w.go("install")
    w.btn_install.click()
    settle(qtbot, w, lambda: w.seal.state() == "open")
    assert phone.owner and phone.pin == "2468"
    assert w.steps[1].done and not w.steps[4].done
    assert w.btn_lock_step.isEnabled()
    assert any("Gardien installé" in t for t in w.toasts.texts())
    assert PKG not in w.rows  # le Gardien ne s'affiche pas lui-même


def test_first_install_cancelled_pin(qtbot, make_window, monkeypatch):
    phone = FakePhone()
    w = make_window(phone)
    settle(qtbot, w, lambda: w.seal.state() == "setup")
    monkeypatch.setattr(w, "ask_pin", lambda title: None)
    w.first_install()
    assert not phone.gardien_installed


def test_first_install_with_accounts_shows_error(qtbot, make_window, monkeypatch):
    phone = FakePhone(accounts=1)
    w = make_window(phone)
    settle(qtbot, w, lambda: w.seal.state() == "setup")
    monkeypatch.setattr(w, "ask_pin", lambda title: "1234")
    w.first_install()
    settle(qtbot, w, lambda: any("comptes" in t for t in w.toasts.texts()))
    assert not phone.owner
    assert not w.install_strip.isVisible()


def test_first_install_without_apk(qtbot, make_window, tmp_path):
    w = make_window(FakePhone(), apk=str(tmp_path / "absent.apk"))
    settle(qtbot, w, lambda: w.seal.state() == "setup")
    w.first_install()
    assert any("introuvable" in t for t in w.toasts.texts())


# ------------------------------------------------------------------ liste

def test_list_content_and_counts(ready):
    w, phone = ready
    assert "com.android.chrome" in w.rows
    assert not w.rows["com.android.chrome"].app.allowed
    assert w.rows["com.android.dialer"].toggle is None  # protégé
    n_vis = sum(1 for r in w.rows.values() if r.app.allowed)
    assert w.apps_sub.text().startswith(f"{n_vis} visibles")
    assert "Navigateurs  2" == w.filter.buttons["browsers"].text()


def test_toggle_shows_app_on_phone(qtbot, ready):
    w, phone = ready
    row = w.rows["com.duoqin.music"]
    assert not row.app.allowed
    row.toggle._user_toggle()
    assert row.app.allowed  # optimiste : immédiat
    settle(qtbot, w, lambda: "com.duoqin.music" not in phone.hidden)
    assert w.rows["com.duoqin.music"] is row  # pas de reconstruction
    assert any("Musique est visible" in t for t in w.toasts.texts())
    row.toggle._user_toggle()
    settle(qtbot, w, lambda: "com.duoqin.music" in phone.hidden)


def test_toggle_failure_reverts(qtbot, ready):
    w, phone = ready
    phone.locked = True  # le téléphone refuse désormais
    row = w.rows["com.duoqin.music"]
    row.toggle._user_toggle()
    settle(qtbot, w, lambda: any("verrouillé" in t for t in w.toasts.texts()))
    qtbot.waitUntil(lambda: not w.rows["com.duoqin.music"].app.allowed)


def test_search_and_filters(qtbot, ready):
    w, _ = ready
    w.search.setText("chr")
    visible = [p for p, r in w.rows.items() if not r.isHidden()]
    assert visible == ["com.android.chrome"]
    w.search.setText("COM.ANDROID.CAMERA")
    assert [p for p, r in w.rows.items() if not r.isHidden()] == ["com.android.camera2"]
    w.search.setText("zzz")
    assert w.no_match.isVisibleTo(w.rows_host)
    w.search.clear()
    w.filter.buttons["browsers"].click()
    assert sorted(p for p, r in w.rows.items() if not r.isHidden()) == ["com.android.browser",
                                                                         "com.android.chrome"]
    w.filter.buttons["hidden"].click()
    assert all(not r.app.allowed for r in w.rows.values() if not r.isHidden())
    w.filter.buttons["visible"].click()
    assert all(r.app.allowed for r in w.rows.values() if not r.isHidden())


def test_hebrew_labels(qtbot, make_window, installed):
    installed.apps["com.example.tehilim"] = FakeApp("תהילים", system=False)
    w = make_window(installed)
    settle(qtbot, w, lambda: "com.example.tehilim" in w.rows)
    assert w.rows["com.example.tehilim"].name.text() == "תהילים"


# ------------------------------------------------------------------ ajout d'applis

def test_add_apps(qtbot, ready, tmp_path, monkeypatch):
    w, phone = ready
    a = tmp_path / "com.whatsapp.apk"
    a.write_bytes(b"x")
    monkeypatch.setattr(w, "pick_apks", lambda: [str(a)])
    w.add_apps()
    settle(qtbot, w, lambda: "com.whatsapp" in w.rows)
    assert w.rows["com.whatsapp"].app.allowed
    assert "com.whatsapp" not in phone.hidden
    assert not w.strip.isVisible()
    assert any("1 appli installée" in t for t in w.toasts.texts())


def test_add_apps_failure_reported(qtbot, ready, tmp_path):
    w, _ = ready
    bad = tmp_path / "bad.apk"
    bad.write_bytes(b"x")
    w.add_apps([str(bad)])
    settle(qtbot, w, lambda: any("bad.apk" in t for t in w.toasts.texts()))


def test_drop_filters_files(tmp_path):
    md = QMimeData()
    files = [tmp_path / n for n in ("a.apk", "b.XAPK", "c.txt", "d.apks")]
    md.setUrls([QUrl.fromLocalFile(str(f)) for f in files])
    got = MainWindow._dropped_files(md)
    assert [p.split("/")[-1] for p in got] == ["a.apk", "b.XAPK", "d.apks"]


def test_add_apps_refused_without_phone(qtbot, make_window):
    w = make_window(FakePhone(state="none"))
    settle(qtbot, w, lambda: w.seal.state() == "none")
    w.add_apps(["/tmp/x.apk"])
    assert any("Branchez" in t for t in w.toasts.texts())


# ------------------------------------------------------------------ verrouillage

def test_lock_and_maintenance_cycle(qtbot, ready, monkeypatch):
    w, phone = ready
    monkeypatch.setattr(w, "confirm", lambda *a: True)
    w.go("security")
    assert w.btn_lock.isEnabled()
    w.btn_lock.click()
    settle(qtbot, w, lambda: w.seal.state() == "locked")
    assert phone.locked
    assert w.empty_title.text() == "Téléphone protégé"
    assert all(s.done for s in w.steps)
    # sur le téléphone : PIN → maintenance, débogage USB réactivé
    assert phone.enter_pin("1234")
    settle(qtbot, w, lambda: w.seal.state() == "maintenance")
    assert not w.banner.isHidden() and "Maintenance ouverte" in w.banner_text.text()
    assert w.editable()
    assert w.rows["com.duoqin.music"].toggle.isEnabled()
    # verrouiller à nouveau depuis la bannière
    w.banner_btn.click()
    settle(qtbot, w, lambda: w.seal.state() == "locked" and phone.state == "none")


def test_lock_cancelled(qtbot, ready, monkeypatch):
    w, phone = ready
    monkeypatch.setattr(w, "confirm", lambda *a: False)
    w.lock_phone()
    assert not phone.locked


def test_locked_but_reachable_is_read_only(qtbot, make_window, installed):
    installed.locked = True
    w = make_window(installed)
    settle(qtbot, w, lambda: w.seal.state() == "locked" and w.rows)
    assert not w.editable()
    assert not any(r.toggle.isEnabled() for r in w.rows.values() if r.toggle)
    assert "entrez le PIN" in w.banner_text.text()
    assert not w.btn_add.isEnabled()


def test_maintenance_expiry_triggers_refresh(qtbot, make_window, installed):
    installed.locked = True
    installed.enter_pin("1234")
    installed.maint_until = time.time() + 1.2
    w = make_window(installed)
    settle(qtbot, w, lambda: w.seal.state() == "maintenance")
    qtbot.waitUntil(lambda: w.seal.state() == "locked", timeout=6000)


def test_change_pin(qtbot, ready, monkeypatch):
    w, phone = ready
    monkeypatch.setattr(w, "ask_pin", lambda title: "97531")
    w.btn_pin.click()
    settle(qtbot, w, lambda: phone.pin == "97531")
    assert any("PIN changé" in t for t in w.toasts.texts())


# ------------------------------------------------------------------ profils

def test_profile_roundtrip(qtbot, ready, tmp_path, monkeypatch):
    w, phone = ready
    path = str(tmp_path / "famille.json")
    monkeypatch.setattr(w, "pick_save", lambda: path)
    w.btn_save.click()
    assert any("Profil enregistré" in t for t in w.toasts.texts())
    w.rows["com.android.calculator2"].toggle._user_toggle()
    settle(qtbot, w, lambda: "com.android.calculator2" in phone.hidden)
    monkeypatch.setattr(w, "pick_open", lambda: path)
    w.btn_load.click()
    settle(qtbot, w, lambda: "com.android.calculator2" not in phone.hidden)


def test_bad_profile(qtbot, ready, tmp_path, monkeypatch):
    w, _ = ready
    p = tmp_path / "x.json"
    p.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(w, "pick_open", lambda: str(p))
    w.load_profile()
    assert any("pas un profil" in t for t in w.toasts.texts())


def test_reset_defaults(qtbot, ready, monkeypatch):
    w, phone = ready
    w.rows["com.android.chrome"].toggle._user_toggle()
    settle(qtbot, w, lambda: "com.android.chrome" not in phone.hidden)
    monkeypatch.setattr(w, "confirm", lambda *a: True)
    w.btn_reset.click()
    settle(qtbot, w, lambda: "com.android.chrome" in phone.hidden)


# ------------------------------------------------------------------ fluidité

def test_ui_never_freezes_during_slow_phone(qtbot, make_window, installed):
    installed.latency = 0.4
    w = make_window(installed)
    w.refresh()
    stamps = []
    t0 = time.monotonic()
    timer = QTimer(w, interval=20, timeout=lambda: stamps.append(time.monotonic()))
    timer.start()
    qtbot.wait(900)
    timer.stop()
    gaps = [b - a for a, b in zip([t0] + stamps, stamps)]
    assert len(stamps) > 25 and max(gaps) < 0.15, f"interface bloquée : {max(gaps):.2f}s"


def test_large_list_is_fast(qtbot, make_window, installed):
    for i in range(300):
        installed.apps[f"com.example.app{i}"] = FakeApp(f"Appli {i}", system=False)
    w = make_window(installed)
    t = time.monotonic()
    settle(qtbot, w, lambda: len(w.rows) > 300, timeout=8000)
    t0 = time.monotonic()
    w.search.setText("Appli 29")
    w.search.clear()
    assert time.monotonic() - t0 < 0.5
    assert time.monotonic() - t < 6


def test_status_refresh_does_not_rebuild_rows(qtbot, ready):
    w, _ = ready
    before = dict(w.rows)
    w.refresh()
    settle(qtbot, w, lambda: True)
    qtbot.wait(100)
    assert all(w.rows[k] is v for k, v in before.items())


def test_keyboard_toggle(qtbot, ready):
    from PySide6.QtCore import Qt
    w, phone = ready
    t = w.rows["com.duoqin.music"].toggle
    t.setFocus()
    qtbot.keyClick(t, Qt.Key_Space)
    settle(qtbot, w, lambda: "com.duoqin.music" not in phone.hidden)


# ------------------------------------------------------------------ autotest de l'exe

def test_selftest(qapp, tmp_path):
    out = tmp_path / "selftest.txt"
    assert _selftest(qapp, str(out)) == 0
    text = out.read_text(encoding="utf-8")
    assert "RESULTAT=OK" in text and "police=Rubik" in text


def test_demo_phases():
    for ph in ("open", "none", "maintenance"):
        adb, phone = demo_adb(ph)
        assert adb.state() in ("device", "none")


def test_diagnostic_report(qtbot, ready, tmp_path, monkeypatch):
    w, _ = ready
    path = str(tmp_path / "diag.txt")
    monkeypatch.setattr(w, "pick_report", lambda: path)
    w.go("security")
    assert w.btn_diag.isEnabled()
    w.btn_diag.click()
    settle(qtbot, w, lambda: any("Rapport enregistré" in t for t in w.toasts.texts()))
    text = open(path, encoding="utf-8").read()
    assert "== Gardien ==" in text and "owner=True" in text
    assert "== Clavier et touches ==" in text


def test_diagnostic_needs_phone(qtbot, make_window):
    w = make_window(FakePhone(state="none"))
    settle(qtbot, w, lambda: w.seal.state() == "none")
    assert not w.btn_diag.isEnabled()


# ------------------------------------------------------------------ langues

@pytest.mark.parametrize("code,title,rtl", [("he", "אפליקציות", True), ("en", "Apps", False)])
def test_switch_language(qtbot, ready, code, title, rtl):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from qinkosher import i18n
    from qinkosher.ui import theme as T
    w, phone = ready
    try:
        new = w.switch_language(code)
        qtbot.addWidget(new)
        settle(qtbot, new, lambda: len(new.rows) > 5)
        assert new.nav_buttons["apps"].text() == title
        assert (QApplication.layoutDirection() == Qt.RightToLeft) == rtl
        assert new.lang_buttons[code].isChecked()
        assert i18n._settings().value("lang") == code
        new.rows["com.duoqin.music"].toggle._user_toggle()
        settle(qtbot, new, lambda: "com.duoqin.music" not in phone.hidden)
        if code == "he":
            assert any("גלויה" in t for t in new.toasts.texts())
        new.runner.wait(3000)
    finally:
        T.apply_language("fr")


# ------------------------------------------------------------------ discrétion

def test_discreet_page(qtbot, ready):
    w, phone = ready
    w.go("discreet")
    settle(qtbot, w, lambda: len(w.discreet_rows) > 3)
    assert "com.android.chrome" not in w.discreet_rows      # navigateurs exclus
    assert "com.android.dialer" not in w.discreet_rows      # protégés exclus
    row = w.discreet_rows["com.android.calculator2"]
    row._toggle._user_toggle()
    settle(qtbot, w, lambda: "com.android.calculator2" in phone.discreet)
    assert any("discrète" in t for t in w.toasts.texts())
    assert not w.launcher_note.isHidden()
    assert "1 appli discrète" == w.discreet_sub.text() or "discrète" in w.discreet_sub.text()


def test_discreet_toggle_failure_reverts(qtbot, ready):
    w, phone = ready
    w.go("discreet")
    settle(qtbot, w, lambda: len(w.discreet_rows) > 3)
    phone.locked = True
    row = w.discreet_rows["com.android.calculator2"]
    row._toggle._user_toggle()
    settle(qtbot, w, lambda: any("verrouillé" in t for t in w.toasts.texts()))
    qtbot.waitUntil(lambda: not w.discreet_rows["com.android.calculator2"]._toggle.isChecked())
