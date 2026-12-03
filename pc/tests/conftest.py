import os
import sys

import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["QINKOSHER_LANG"] = "fr"
os.environ["QINKOSHER_SETTINGS"] = os.path.join(tempfile.mkdtemp(), "qinkosher-test.ini")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest  # noqa: E402

from qinkosher.demo import FakePhone  # noqa: E402
from qinkosher.adb import Adb  # noqa: E402
from qinkosher.gardien import Gardien  # noqa: E402


@pytest.fixture
def phone():
    return FakePhone()


@pytest.fixture
def adb(phone):
    return Adb(path="adb", runner=phone)


@pytest.fixture
def gardien(adb):
    return Gardien(adb)


@pytest.fixture
def gardien_apk(tmp_path):
    p = tmp_path / "gardien.apk"
    p.write_bytes(b"PK\x03\x04fake")
    return str(p)


@pytest.fixture
def installed(phone, adb, gardien, gardien_apk):
    """Téléphone avec le Gardien installé, propriétaire, PIN 1234, liste par défaut."""
    adb.state()
    gardien.first_install(gardien_apk, "1234")
    return phone
