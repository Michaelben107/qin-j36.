"""Tests de bout en bout : le VRAI Gardien sur un émulateur Android 13.

Lancés par GitHub (job « Tests sur émulateur »). Ils utilisent le même code
PC que QinKosher.exe (qinkosher.adb / qinkosher.gardien) : on teste donc les
deux côtés d'un coup.

La version de test du Gardien (debug) garde le débogage USB actif une fois
verrouillée, sinon l'émulateur deviendrait injoignable. Tout le reste est
identique à la version des téléphones.

Variables : GARDIEN_APK (apk debug), TESTAPP_APK (petite appli de test).
"""

import os
import re
import sys
import time
import xml.etree.ElementTree as ET

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from qinkosher.adb import Adb  # noqa: E402
from qinkosher.gardien import PKG, Gardien, GardienError, Refused  # noqa: E402

GARDIEN_APK = os.environ.get("GARDIEN_APK")
TESTAPP_APK = os.environ.get("TESTAPP_APK")
TESTAPP = "com.qin.testapp"

pytestmark = pytest.mark.skipif(not (GARDIEN_APK and TESTAPP_APK), reason="pas d'émulateur")

adb = Adb()
g = Gardien(adb)


def sh(*args, timeout=60) -> str:
    return adb.shell(*args, timeout=timeout).out


def wait_for(cond, timeout=30, every=0.5, what="condition"):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            last = cond()
            if last:
                return last
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(every)
    raise AssertionError(f"{what} : délai dépassé (dernier résultat : {last!r})")


def status():
    st = g.status()
    assert st is not None, "le Gardien ne répond pas"
    return st


def app(st, pkg):
    return next((a for a in st.apps if a.pkg == pkg), None)


def browsers(st):
    return [a for a in st.apps if a.browser]


def can_open_web() -> bool:
    out = sh("cmd", "package", "resolve-activity", "--brief", "-a", "android.intent.action.VIEW",
             "-c", "android.intent.category.BROWSABLE", "-d", "https://example.com/")
    return "No activity found" not in out


def can_launch(pkg) -> bool:
    out = sh("monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
    sh("input", "keyevent", "3")
    return "No activities found" not in out and "monkey aborted" not in out.lower()


def restrictions() -> str:
    return sh("dumpsys", "device_policy")


# ------------------------------------------------------------------ écran du Gardien

def wake():
    sh("input", "keyevent", "224")
    sh("wm", "dismiss-keyguard")


def ui_nodes():
    for _ in range(5):
        sh("uiautomator", "dump", "/sdcard/ui.xml")
        xml = sh("cat", "/sdcard/ui.xml")
        if "<hierarchy" in xml:
            return list(ET.fromstring(xml[xml.index("<?xml"):] if "<?xml" in xml else xml).iter("node"))
        time.sleep(1)
    raise AssertionError("impossible de lire l'écran")


def tap(node):
    x1, y1, x2, y2 = map(int, re.findall(r"\d+", node.get("bounds")))
    sh("input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))


def screen_text() -> str:
    return " | ".join(n.get("text", "") for n in ui_nodes() if n.get("text"))


def type_pin_on_phone(pin: str):
    wake()
    # NEW_TASK | CLEAR_TASK : écran neuf (sans « force-stop », qui annulerait l'alarme de reverrouillage)
    sh("am", "start", "-W", "-f", "0x10008000", "-n", f"{PKG}/.MainActivity")
    time.sleep(1.5)
    nodes = ui_nodes()
    field = next(n for n in nodes if n.get("resource-id") == f"{PKG}:id/pin")
    tap(field)
    time.sleep(0.5)
    sh("input", "text", pin)
    time.sleep(0.5)
    button = next(n for n in ui_nodes() if n.get("resource-id") == f"{PKG}:id/unlock")
    tap(button)
    time.sleep(1.5)
    sh("input", "keyevent", "3")


# ================================================================== scénario

def test_01_emulator_ready():
    assert adb.state() == "device"
    wake()
    sh("svc", "power", "stayon", "true")
    assert g.status() is None  # rien d'installé
    assert can_open_web()  # avant le Gardien, le web s'ouvre


def test_02_first_install():
    steps = []
    st = g.first_install(GARDIEN_APK, "1234", lambda p, m: steps.append(m))
    assert st.owner and st.pin and not st.locked
    assert steps[-1].startswith("Terminé")


def test_03_web_is_blocked():
    st = status()
    found = browsers(st)
    assert found, "aucun navigateur détecté sur l'émulateur"
    assert all(not a.visible and not a.allowed for a in found)
    assert not can_open_web()


def test_04_defaults_visible():
    st = status()
    desc = ", ".join(f"{a.pkg}={'visible' if a.visible else 'cachée'}" for a in st.apps)
    print("Applis :", desc)
    assert any("settings" in a.pkg and a.visible for a in st.apps), desc
    # toute appli de base présente sur le téléphone doit rester visible
    for word in ("contacts", "camera", "dialer", "messaging", "gallery", "photos", "deskclock", "calculator"):
        for a in st.apps:
            if word in a.pkg:
                assert a.visible, f"{a.pkg} cachée par erreur ! {desc}"


def test_05_dialer_can_never_be_hidden():
    dialer = sh("telecom", "get-default-dialer").strip().splitlines()[-1].strip()
    assert dialer
    g.deny([dialer])
    a = app(status(), dialer)
    assert a and a.visible and a.protected
    assert "No activity found" not in sh("cmd", "package", "resolve-activity", "--brief",
                                         "-a", "android.intent.action.DIAL", "-d", "tel:123")


def _call_and_press(keys, number="0800000000"):
    """Appelle, fait décrocher, appuie sur de vraies touches matérielles, raccroche."""
    wake()
    sh("am", "start", "-a", "android.intent.action.CALL", "-d", f"tel:{number}")
    time.sleep(5)
    adb.run("emu", "gsm", "accept", number)
    wait_for(lambda: "state=ACTIVE" in sh("dumpsys", "telecom"), timeout=20, what="appel actif")
    time.sleep(2)
    sh("logcat", "-c")
    # Vraies touches matérielles, comme le clavier du J36.
    # (« input keyevent » ne passe pas par le même chemin que le vrai clavier.)
    for key in keys:
        press_hw_key(key)
        time.sleep(1.2)
    text = screen_text().replace(" ", "")
    log = sh("logcat", "-d", "-s", "QinCallKeys:*")
    hang_up_all()
    return text, log


def hang_up_all():
    for _ in range(5):
        out = adb.run("emu", "gsm", "list").out
        nums = re.findall(r"(?:inbound|outbound)\s+(?:from|to)\s+(\S+)", out)
        if not nums and "state=ACTIVE" not in sh("dumpsys", "telecom") and "state=ON_HOLD" not in sh("dumpsys", "telecom"):
            break
        for n in nums:
            adb.run("emu", "gsm", "cancel", n)
        sh("input", "keyevent", "6")  # ENDCALL
        time.sleep(2)
    sh("input", "keyevent", "3")
    time.sleep(1)


LINUX_KEYS = {"1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10, "0": 11}
_KEYBOARD = {}


def keyboard_device():
    """Le clavier virtuel de l'émulateur (/dev/input/eventX) qui sait envoyer KEY_1."""
    if "dev" not in _KEYBOARD:
        adb.run("root", timeout=30)
        time.sleep(3)
        adb.run("wait-for-device", timeout=60)
        adb.state()
        out = sh("getevent", "-pl")
        dev, best = None, None
        for line in out.splitlines():
            if line.startswith("add device"):
                dev = line.split(":")[1].strip()
            elif "KEY_1 " in line or line.strip().startswith("KEY_1") or " KEY_1 " in line:
                best = best or dev
        print("claviers :", out[:3000])
        _KEYBOARD["dev"] = best
    return _KEYBOARD["dev"]


def press_hw_key(key: str):
    dev = keyboard_device()
    code = LINUX_KEYS[key]
    if dev:
        for value in (1, 0):
            sh("sendevent", dev, "1", str(code), str(value))
            sh("sendevent", dev, "0", "0", "0")
    else:
        adb.run("emu", "event", "send", f"EV_KEY:KEY_{key}:1")
        adb.run("emu", "event", "send", f"EV_KEY:KEY_{key}:0")


def _service_bound(on: bool):
    wait_for(lambda: ("com.qin.gardien/com.qin.gardien.CallKeysService" in
                      sh("settings", "get", "secure", "enabled_accessibility_services")) == on,
             what="réglage accessibilité")
    time.sleep(3)


def test_05b_keypad_during_call_bug_exists_without_the_service():
    """Témoin : sans le service, les touches du clavier ne font rien pendant un appel (le bug du J36)."""
    sh("settings", "put", "secure", "enabled_accessibility_services", "null")
    _service_bound(False)
    text, _ = _call_and_press(["4", "5", "6"])
    assert "456" not in text, f"l'émulateur gère déjà les touches : test non significatif ({text[:200]})"


def test_05c_keypad_during_call_fixed_by_the_service():
    g.enable_call_keys()
    _service_bound(True)
    text, log = _call_and_press(["1", "2", "3"])
    assert "123" in text, f"écran : {text[:400]}\njournal : {log[-1500:]}\nclavier : {_KEYBOARD}"
    assert "pavé" in log, log


def test_06_install_app_from_pc_is_allowed():
    rep = g.install_apks([TESTAPP_APK])
    assert rep.failed == []
    assert TESTAPP in rep.new_packages
    a = app(status(), TESTAPP)
    assert a.visible and a.allowed
    assert can_launch(TESTAPP)


def test_07_hide_and_show_for_real():
    g.deny([TESTAPP])
    assert not app(status(), TESTAPP).visible
    assert not can_launch(TESTAPP)
    g.allow([TESTAPP])
    assert app(status(), TESTAPP).visible
    assert can_launch(TESTAPP)


def notif_dump():
    return sh("dumpsys", "notification", "--noredact")


def current_focus():
    out = sh("dumpsys", "window")
    for line in out.splitlines():
        if "mCurrentFocus" in line or "mFocusedApp" in line:
            return line
    return out


def go_home_and_focus():
    for _ in range(10):
        sh("input", "keyevent", "3")
        time.sleep(1.5)
        f = current_focus()
        if "Launcher" in f or "launcher" in f.lower() or "Home" in f:
            return f
    return current_focus()


def test_07b_discreet_notifications_are_neutral():
    """Une notification d'une appli discrète est remplacée par une neutre, sans son contenu."""
    assert g.notifications_enabled()
    sh("pm", "grant", TESTAPP, "android.permission.POST_NOTIFICATIONS")
    # témoin : sans discrétion, le contenu secret apparaît
    sh("am", "start", "-n", f"{TESTAPP}/.MainActivity", "--ez", "notify", "true")
    wait_for(lambda: "CONTENU-SECRET" in notif_dump(), timeout=15, what="notif témoin")
    # on rend l'appli discrète
    g.set_discreet([TESTAPP], True)
    time.sleep(2)
    sh("service", "call", "notification", "1")  # réveille le listener si besoin
    sh("cmd", "notification", "allow_listener", f"{PKG}/{PKG}.NotifHider")
    wait_for(lambda: g.notifications_enabled(), what="listener")
    sh("am", "start", "-n", f"{TESTAPP}/.MainActivity", "--ez", "notify", "true")
    time.sleep(1)
    sh("am", "start", "-n", f"{TESTAPP}/.MainActivity", "--ez", "notify", "true")
    def ok():
        d = notif_dump()
        return "CONTENU-SECRET" not in d and f"pkg={PKG}" in d
    wait_for(ok, timeout=20, what="notif neutre")
    d = notif_dump()
    assert "CONTENU-SECRET-TEXTE" not in d, "le contenu secret est resté visible"
    assert f"pkg={PKG}" in d, "aucune notification neutre du Gardien"


def test_07c_discreet_hides_icon_via_launcher():
    """Rendre une appli discrète fait du Gardien l'écran d'accueil, où l'icône discrète n'apparaît pas."""
    assert g.status().launcher
    wait_for(lambda: f"{PKG}/{PKG}.Launcher" in go_home_and_focus(), timeout=30,
             what="launcher = accueil")
    time.sleep(1)
    txt = screen_text()
    assert "Appli de test" not in txt, f"l'icône discrète est visible : {txt[:300]}"
    # une appli autorisée non discrète reste visible sur l'accueil
    assert "Settings" in txt or "Paramètres" in txt or "Contacts" in txt, f"accueil vide ? {txt[:300]}"
    # on enlève la discrétion : l'accueil repasse au launcher d'origine
    g.set_discreet([TESTAPP], False)
    assert not g.status().launcher
    wait_for(lambda: f"{PKG}/{PKG}.Launcher" not in go_home_and_focus(), timeout=30,
             what="accueil rendu au système")


def test_08_other_apps_cannot_command_the_gardien():
    browser = browsers(status())[0].pkg
    sh("am", "start", "-W", "-n", f"{TESTAPP}/.MainActivity", "--es", "attack", browser)
    time.sleep(3)
    assert not app(status(), browser).visible
    assert not can_open_web()


def test_09_profiles():
    st = status()
    keep = [a.pkg for a in st.apps if a.protected] + [TESTAPP]
    g.set_allow([TESTAPP])
    st = status()
    assert {a.pkg for a in st.apps if a.allowed} == set(keep) | {PKG}
    g.init_defaults()
    st = status()
    assert any("settings" in a.pkg for a in st.apps if a.visible)
    g.allow([TESTAPP])


def test_10_bad_inputs_rejected():
    with pytest.raises(GardienError):
        g.set_pin("12")
    r = adb.broadcast(f"{PKG}/.CommandReceiver", f"{PKG}.CMD", {"cmd": "SET_PIN", "arg": "12ab"})
    assert r.code == 0 and "PIN invalide" in r.data
    r = adb.broadcast(f"{PKG}/.CommandReceiver", f"{PKG}.CMD", {"cmd": "ALLOW", "arg": "rm -rf /,$(id)"})
    assert r.code == 1
    r = adb.broadcast(f"{PKG}/.CommandReceiver", f"{PKG}.CMD", {"cmd": "REBOOT"})
    assert r.code == 0 and "inconnue" in r.data
    assert not can_open_web()


def test_11_lock():
    g.lock()
    st = status()
    assert st.locked and not st.maintenance and st.phase == "locked"
    pol = restrictions()
    for r in ("no_install_apps", "no_factory_reset", "no_safe_boot", "no_add_user", "no_uninstall_apps"):
        assert r in pol, f"restriction absente : {r}"
    out = adb.install(TESTAPP_APK).out
    assert "Success" not in out
    from qinkosher.gardien import explain_install_error
    assert "verrouillé" in explain_install_error(out), out
    with pytest.raises(Refused):
        g.allow([browsers(st)[0].pkg])
    with pytest.raises(Refused):
        g.set_pin("0000")


def test_12_wrong_pin_on_phone_keeps_locked():
    type_pin_on_phone("9999")
    st = status()
    assert st.phase == "locked"


def test_13_right_pin_opens_maintenance():
    type_pin_on_phone("1234")  # l'attaque du test 08 n'a pas changé le PIN
    st = wait_for(lambda: (s := status()).maintenance and s, what="maintenance")
    assert st.maint_left_ms > 9 * 60_000
    assert "no_install_apps" not in restrictions()
    assert "Success" in adb.install(TESTAPP_APK).out
    g.deny([TESTAPP])
    g.allow([TESTAPP])


def test_14_maintenance_relocks_by_itself():
    r = adb.broadcast(f"{PKG}/.CommandReceiver", f"{PKG}.CMD", {"cmd": "TEST_MAINT_MS", "arg": "15000"})
    assert r.code == 1
    g.lock()
    type_pin_on_phone("1234")
    wait_for(lambda: status().maintenance, what="maintenance courte")
    # on n'envoie AUCUNE commande au Gardien : c'est l'alarme seule qui doit reverrouiller
    wait_for(lambda: "no_install_apps" in restrictions(), timeout=60, every=1, what="reverrouillage par l'alarme")
    st = status()
    assert st.phase == "locked"
    out = adb.install(TESTAPP_APK).out
    assert "Success" not in out


def test_15_reboot_keeps_protection():
    adb.run("reboot", timeout=30)
    time.sleep(10)
    adb.run("wait-for-device", timeout=240)
    wait_for(lambda: sh("getprop", "sys.boot_completed").strip() == "1", timeout=240, every=3, what="démarrage")
    time.sleep(8)
    adb.state()
    st = wait_for(lambda: g.status(), timeout=60, every=2, what="Gardien après redémarrage")
    assert st.owner and st.locked and not st.maintenance
    assert all(not a.visible for a in browsers(st))
    assert not can_open_web()
    assert "no_install_apps" in restrictions()


def test_16_five_wrong_pins_block_the_keypad():
    for _ in range(5):
        type_pin_on_phone("0000")
    type_pin_on_phone("1234")  # bloqué : même le bon code est refusé pendant 5 minutes
    st = status()
    assert st.phase == "locked"


def test_17_diagnostic_report_on_real_android():
    from qinkosher.diagnostic import collect
    text = collect(adb)
    assert "owner=True" in text
    dialer = sh("telecom", "get-default-dialer").strip().splitlines()[-1].strip()
    assert dialer in text
    assert "[ro.build.version.sdk]" in text
    assert "== Clavier et touches ==" in text


def test_18_phone_screen_follows_phone_language():
    """L'écran du Gardien sur le téléphone suit la langue du téléphone (anglais par défaut sur l'émulateur)."""
    wake()
    sh("am", "start", "-W", "-f", "0x10008000", "-n", f"{PKG}/.MainActivity")
    time.sleep(1.5)
    text = screen_text()
    sh("input", "keyevent", "3")
    assert "Guardian" in text and "Phone protected" in text, text
