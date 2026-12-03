import base64
import json
import zipfile

import pytest

from qinkosher.adb import Adb, Result
from qinkosher.gardien import (PKG, GardienError, NoResponse, Refused, Status, explain_install_error,
                               explain_owner_error, validate_packages)


# ------------------------------------------------------------ première installation

def test_status_none_when_not_installed(adb, gardien):
    adb.state()
    assert gardien.status() is None


def test_first_install_full_flow(phone, adb, gardien, gardien_apk):
    adb.state()
    steps = []
    st = gardien.first_install(gardien_apk, "4321", lambda p, m: steps.append(p))
    assert st.owner and st.pin and not st.locked
    assert st.phase == "open"
    assert steps == sorted(steps) and steps[-1] == 100
    assert phone.pin == "4321"
    assert "com.android.chrome" in phone.hidden
    assert "com.android.browser" in phone.hidden
    assert "com.duoqin.appstore" in phone.hidden
    assert "com.android.dialer" not in phone.hidden
    assert PKG not in phone.hidden


def test_first_install_enables_call_keys(phone, adb, gardien, gardien_apk):
    adb.state()
    phone.secure["enabled_accessibility_services"] = "com.other/.Svc"
    gardien.first_install(gardien_apk, "1234")
    assert phone.secure["enabled_accessibility_services"] == "com.other/.Svc:" + \
        "com.qin.gardien/com.qin.gardien.CallKeysService"
    assert phone.secure["accessibility_enabled"] == "1"
    assert gardien.call_keys_enabled()
    gardien.enable_call_keys()  # pas de doublon
    assert phone.secure["enabled_accessibility_services"].count("CallKeysService") == 1


def test_first_install_is_idempotent(installed, adb, gardien, gardien_apk):
    st = gardien.first_install(gardien_apk, "1234")
    assert st.owner


def test_first_install_with_accounts_explains(phone, adb, gardien, gardien_apk):
    phone.accounts = 1
    adb.state()
    with pytest.raises(GardienError, match="comptes"):
        gardien.first_install(gardien_apk, "1234")


@pytest.mark.parametrize("pin", ["1234\n", "", "12", "123", "abcd", "12345678901234", "12 34", "１２３４"])
def test_first_install_rejects_bad_pin_before_touching_phone(phone, adb, gardien, gardien_apk, pin):
    adb.state()
    with pytest.raises(GardienError, match="PIN"):
        gardien.first_install(gardien_apk, pin)
    assert not phone.gardien_installed


def test_first_install_missing_apk(adb, gardien, tmp_path):
    adb.state()
    with pytest.raises(GardienError, match="introuvable"):
        gardien.first_install(str(tmp_path / "nope.apk"), "1234")


# ------------------------------------------------------------ visible / caché

def test_allow_and_deny(installed, gardien):
    gardien.allow(["com.duoqin.music"])
    assert "com.duoqin.music" not in installed.hidden
    gardien.deny(["com.duoqin.music", "com.android.calculator2"])
    assert {"com.duoqin.music", "com.android.calculator2"} <= installed.hidden


def test_cannot_hide_protected(installed, gardien):
    gardien.deny(["com.android.dialer", PKG])
    assert "com.android.dialer" not in installed.hidden
    assert PKG not in installed.hidden


def test_set_allow_replaces_everything(installed, gardien):
    gardien.set_allow(["com.android.contacts"])
    st = gardien.status()
    allowed = {a.pkg for a in st.apps if a.allowed}
    assert allowed == {"com.android.contacts", "com.android.dialer", PKG}


def test_empty_lists_send_nothing(installed, gardien, phone):
    n = len(phone.calls)
    gardien.allow([])
    gardien.deny(["", "  "])
    assert len(phone.calls) == n


@pytest.mark.parametrize("bad", ["com.a\nreboot", "rm -rf /", "com.a;reboot", "com", "1com.a", "com.a b", "com.a'x", "$(id)"])
def test_invalid_package_names_rejected(installed, gardien, bad):
    with pytest.raises(GardienError):
        gardien.allow([bad])


def test_validate_packages_dedupes():
    assert validate_packages(["com.a", " com.a ", "com.b_c.d1"]) == ["com.a", "com.b_c.d1"]


# ------------------------------------------------------------ verrouillage

def test_lock_cuts_adb_and_is_not_an_error(installed, adb, gardien):
    gardien.lock()
    assert installed.locked
    assert adb.state() == "none"


def test_lock_without_pin_refused(phone, adb, gardien, gardien_apk):
    adb.state()
    gardien.install_gardien(gardien_apk)
    gardien.make_owner()
    with pytest.raises(Refused, match="PIN"):
        gardien.lock()


def test_locked_refuses_changes_until_pin(installed, adb, gardien):
    gardien.lock()
    installed.state = "device"   # quelqu'un réactive ADB autrement
    adb.state()
    with pytest.raises(Refused, match="verrouillé"):
        gardien.allow(["com.android.chrome"])
    assert gardien.status().phase == "locked"
    assert not installed.enter_pin("0000")
    assert installed.enter_pin("1234")
    st = gardien.status()
    assert st.phase == "maintenance" and st.maint_left_ms > 0
    gardien.allow(["com.duoqin.music"])
    assert "com.duoqin.music" not in installed.hidden


def test_install_refused_when_locked(installed, adb, gardien, tmp_path):
    gardien.lock()
    installed.state = "device"
    adb.state()
    apk = tmp_path / "com.example.app.apk"
    apk.write_bytes(b"x")
    rep = gardien.install_apks([str(apk)])
    assert rep.installed == []
    assert "verrouillé" in rep.failed[0][1]


# ------------------------------------------------------------ installation d'applis

def test_install_apks_allows_new_packages(installed, gardien, tmp_path):
    a = tmp_path / "com.whatsapp.apk"
    b = tmp_path / "com.waze.apk"
    bad = tmp_path / "bad.apk"
    for f in (a, b, bad):
        f.write_bytes(b"x")
    seen = []
    rep = gardien.install_apks([str(a), str(b), str(bad)], lambda p, m: seen.append(m))
    assert rep.installed == ["com.whatsapp.apk", "com.waze.apk"]
    assert rep.failed == [("bad.apk", "Fichier invalide : ce n'est pas une appli Android lisible.")]
    assert rep.new_packages == ["com.waze", "com.whatsapp"]
    st = gardien.status()
    assert {a.pkg for a in st.apps if a.allowed and a.visible} >= {"com.waze", "com.whatsapp"}
    assert seen[-1] == "Terminé"


def test_install_missing_file(installed, gardien, tmp_path):
    rep = gardien.install_apks([str(tmp_path / "absent.apk")])
    assert rep.failed == [("absent.apk", "Fichier introuvable.")]


def test_install_xapk_bundle(installed, phone, gardien, tmp_path):
    x = tmp_path / "Gmail.xapk"
    with zipfile.ZipFile(x, "w") as z:
        z.writestr("com.google.android.gm.apk", b"x")
        z.writestr("config.arm64_v8a.apk", b"x")
        z.writestr("manifest.json", "{}")
        z.writestr("icon.png", b"x")
    rep = gardien.install_apks([str(x)])
    assert rep.installed == ["Gmail.xapk"]
    assert rep.new_packages == ["com.google.android.gm"]
    assert any(c[0] == "install-multiple" for c in phone.calls)


def test_install_corrupted_bundle(installed, gardien, tmp_path):
    x = tmp_path / "broken.apks"
    x.write_bytes(b"not a zip")
    rep = gardien.install_apks([str(x)])
    assert "illisible" in rep.failed[0][1]


def test_install_empty_bundle(installed, gardien, tmp_path):
    x = tmp_path / "empty.xapk"
    with zipfile.ZipFile(x, "w") as z:
        z.writestr("readme.txt", "x")
    rep = gardien.install_apks([str(x)])
    assert "Aucune appli" in rep.failed[0][1]


# ------------------------------------------------------------ robustesse

def test_disconnected_phone(phone, adb, gardien):
    phone.state = "none"
    adb.state()
    with pytest.raises(NoResponse):
        gardien.send("APPLY")
    assert gardien.status() is None


def test_garbage_status_raises_clean_error():
    def run(args, timeout):
        return Result(0, 'Broadcast completed: result=1, data="%%%pas-du-base64"')
    from qinkosher.gardien import Gardien
    with pytest.raises(GardienError, match="illisible"):
        Gardien(Adb("adb", run)).status()


def test_status_tolerates_missing_and_extra_fields():
    st = Status.from_dict({"owner": True, "apps": [
        {"pkg": "com.b", "label": "Zèbre", "allowed": False, "futur": 1},
        {"pkg": "com.a"},
        "n'importe quoi",
        {"label": "sans pkg"},
    ], "nouveau_champ": 3})
    assert [a.pkg for a in st.apps] == ["com.a", "com.b"]
    assert st.apps[0].label == "com.a"
    assert st.phase == "open"


def test_status_roundtrip_unicode(installed, gardien):
    installed.apps["com.hebrew"] = installed.apps["com.android.dialer"].__class__("טלפון כשר")
    st = gardien.status()
    assert any(a.label == "טלפון כשר" for a in st.apps)


@pytest.mark.parametrize("out,needle", [
    ("Failure [INSTALL_FAILED_USER_RESTRICTED: x]", "verrouillé"),
    ("Failure [INSTALL_FAILED_VERSION_DOWNGRADE]", "plus récente"),
    ("Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: sig]", "Signature"),
    ("Failure [INSTALL_FAILED_NO_MATCHING_ABIS]", "processeur"),
    ("Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]", "espace"),
    ("Failure [INSTALL_FAILED_MISSING_SPLIT]", "incomplète"),
    ("Failure [INSTALL_FAILED_DEPRECATED_SDK_VERSION]", "trop ancienne"),
    ("error: device offline", "déconnecté"),
    ("Something odd\nFailure [WEIRD]", "Failure [WEIRD]"),
    ("Performing Streamed Install\nadb: failed to install x.apk: \nException occurred while executing 'install':\n"
     "java.lang.SecurityException: User restriction prevents installing\n\tat com.android.server.pm.X(X.java:609)",
     "verrouillé"),
    ("adb: failed\njava.lang.IllegalStateException: boom\n\tat a.b(C.java:1)\n\tat d.e(F.java:2)",
     "IllegalStateException: boom"),
    ("", "inconnue"),
])
def test_explain_install_error(out, needle):
    assert needle in explain_install_error(out)


@pytest.mark.parametrize("out,needle", [
    ("Not allowed to set the device owner because there are already some accounts on the device", "comptes"),
    ("Not allowed to set the device owner because there are already several users on the device", "utilisateurs"),
    ("Trying to set the device owner (x), but device owner (y) is already set.", "propriétaire"),
    ("Unknown admin: ComponentInfo{x}", "installé"),
    ("", "pas de réponse"),
])
def test_explain_owner_error(out, needle):
    assert needle in explain_owner_error(out)


def test_status_payload_is_base64_json(installed, adb):
    res = adb.broadcast("com.qin.gardien/.CommandReceiver", "com.qin.gardien.CMD", {"cmd": "STATUS"})
    payload = json.loads(base64.b64decode(res.data))
    assert payload["owner"] is True


# ------------------------------------------------------------ discrétion

def test_discreet_marks_and_keeps_app_allowed(installed, gardien, phone):
    gardien.set_discreet(["com.whatsapp"] if "com.whatsapp" in phone.apps else ["com.duoqin.music"], True)
    pkg = "com.whatsapp" if "com.whatsapp" in phone.apps else "com.duoqin.music"
    assert pkg in phone.discreet
    assert pkg in phone.allow            # reste autorisée : elle fonctionne
    assert pkg not in phone.hidden       # pas cachée au sens « désactivée »
    st = gardien.status()
    assert next(a for a in st.apps if a.pkg == pkg).discreet
    assert st.launcher                   # l'écran d'accueil s'active


def test_undiscreet(installed, gardien, phone):
    gardien.set_discreet(["com.duoqin.music"], True)
    assert phone.discreet == {"com.duoqin.music"}
    gardien.set_discreet(["com.duoqin.music"], False)
    assert phone.discreet == set()
    assert not gardien.status().launcher


def test_discreet_rejects_bad_names(installed, gardien):
    with pytest.raises(GardienError):
        gardien.set_discreet(["rm -rf /"], True)


def test_first_install_enables_notifications(phone, adb, gardien, gardien_apk):
    adb.state()
    gardien.first_install(gardien_apk, "1234")
    assert gardien.notifications_enabled()
    assert "com.qin.gardien/com.qin.gardien.NotifHider" in phone.secure["enabled_notification_listeners"]
