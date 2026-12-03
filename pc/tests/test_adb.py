import os
import sys

import pytest

from qinkosher import adb as adbmod
from qinkosher.adb import Adb, Result, parse_broadcast, parse_devices, shell_quote


@pytest.mark.parametrize("out,expected", [
    ("List of devices attached\n\n", []),
    ("List of devices attached\nABC123\tdevice\n", [("ABC123", "device")]),
    ("* daemon not running; starting now at tcp:5037\n* daemon started successfully\n"
     "List of devices attached\nABC\tunauthorized\n", [("ABC", "unauthorized")]),
    ("List of devices attached\nABC\toffline\nDEF\tdevice\n", [("ABC", "offline"), ("DEF", "device")]),
    ("List of devices attached\nABC\tno permissions (user in plugdev group); see [http://x]\n",
     [("ABC", "no_permissions")]),
    ("List of devices attached\nemulator-5554 device product:sdk model:x\n", [("emulator-5554", "device")]),
    ("", []),
    ("garbage", []),
])
def test_parse_devices(out, expected):
    assert parse_devices(out) == expected


@pytest.mark.parametrize("out,code,data", [
    ('Broadcasting: Intent { act=x }\nBroadcast completed: result=1, data="OK"', 1, "OK"),
    ('Broadcast completed: result=0, data="REFUSE: telephone verrouille"', 0, "REFUSE: telephone verrouille"),
    ("Broadcasting: Intent { act=x }\nBroadcast completed: result=0", 0, ""),
    ('Broadcast completed: result=1, data="eyJhIjoxfQ=="\r\n', 1, "eyJhIjoxfQ=="),
    ('Broadcast completed: result=1, data="a "quoted" thing"', 1, 'a "quoted" thing'),
    ("Broadcasting: Intent { act=x }\n", None, ""),
    ("error: no devices/emulators found", None, ""),
    ('Broadcast completed: result=-1, data="x"', -1, "x"),
])
def test_parse_broadcast(out, code, data):
    r = parse_broadcast(out)
    assert r.code == code
    assert r.data == data


def test_shell_quote():
    assert shell_quote("abc") == "'abc'"
    assert shell_quote("a'b") == "'a'\\''b'"
    assert shell_quote("com.a,com.b") == "'com.a,com.b'"


def _runner(outputs):
    calls = []

    def run(args, timeout):
        calls.append(list(args))
        return outputs.pop(0) if outputs else Result(0, "")
    run.calls = calls
    return run


def test_state_prefers_ready_device_and_sets_serial():
    r = _runner([Result(0, "List of devices attached\nOLD\toffline\nNEW\tdevice\n"), Result(0, "")])
    a = Adb("adb", r)
    assert a.state() == "device"
    assert a.serial == "NEW"
    a.shell("echo", "hi")
    assert r.calls[-1] == ["adb", "-s", "NEW", "shell", "echo", "hi"]


@pytest.mark.parametrize("out,state", [
    ("List of devices attached\nA\tunauthorized\n", "unauthorized"),
    ("List of devices attached\nA\toffline\n", "offline"),
    ("List of devices attached\nA\tno permissions (x)\n", "no_permissions"),
    ("List of devices attached\n", "none"),
])
def test_state_other(out, state):
    a = Adb("adb", _runner([Result(0, out)]))
    a.serial = "STALE"
    assert a.state() == state
    assert a.serial is None


def test_devices_when_adb_missing():
    a = Adb("adb", _runner([Result(127, "adb introuvable")]))
    assert a.state() == "none"


def test_packages_parsing():
    a = Adb("adb", _runner([Result(0, "package:com.a\npackage:com.b\r\nWARNING: x\n")]))
    assert a.packages() == {"com.a", "com.b"}


def test_broadcast_quotes_extras():
    r = _runner([Result(0, 'Broadcast completed: result=1, data="OK"')])
    a = Adb("adb", r)
    res = a.broadcast("p/.R", "p.CMD", {"cmd": "ALLOW", "arg": "com.a,com.b"})
    assert res.code == 1
    assert r.calls[0] == ["adb", "shell", "am", "broadcast", "-n", "p/.R", "-a", "p.CMD",
                          "--es", "cmd", "'ALLOW'", "--es", "arg", "'com.a,com.b'"]


def test_subprocess_runner_missing_binary():
    r = adbmod.subprocess_runner(["/nonexistent/adb-xyz", "devices"], 5)
    assert r.code == 127
    assert "introuvable" in r.out


def test_subprocess_runner_real_command():
    # adb renvoie toujours de l'UTF-8 brut (même sous Windows) : on imite ça
    code = "import sys; sys.stdout.buffer.write('bonjour é שלום'.encode('utf-8'))"
    r = adbmod.subprocess_runner([sys.executable, "-c", code], 10)
    assert r.ok and r.out == "bonjour é שלום"


def test_subprocess_runner_timeout():
    r = adbmod.subprocess_runner([sys.executable, "-c", "import time; time.sleep(5)"], 0.5)
    assert r.code == 124


def test_find_adb_prefers_bundled(tmp_path):
    pt = tmp_path / "platform-tools"
    pt.mkdir()
    exe = pt / ("adb.exe" if os.name == "nt" else "adb")
    exe.write_text("")
    assert adbmod.find_adb(str(tmp_path)) == str(exe)


def test_find_adb_parent_folder(tmp_path):
    pt = tmp_path / "platform-tools"
    pt.mkdir()
    (pt / "adb").write_text("")
    sub = tmp_path / "QinKosher"
    sub.mkdir()
    assert adbmod.find_adb(str(sub)).startswith(str(pt))
