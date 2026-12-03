import json

import pytest

from qinkosher import profiles
from qinkosher.gardien import GardienError


def test_roundtrip(tmp_path):
    p = tmp_path / "p.json"
    n = profiles.save(str(p), ["com.b", "com.a", "com.a"], "Famille")
    assert n == 2
    assert profiles.load(str(p)) == ["com.a", "com.b"]
    assert json.loads(p.read_text(encoding="utf-8"))["name"] == "Famille"


def test_legacy_list_format(tmp_path):
    p = tmp_path / "old.json"
    p.write_text('["com.whatsapp", "com.waze"]', encoding="utf-8")
    assert profiles.load(str(p)) == ["com.whatsapp", "com.waze"]


def test_v1_app_format(tmp_path):
    p = tmp_path / "v1.json"
    p.write_text('{"allow": ["com.whatsapp"]}', encoding="utf-8")
    assert profiles.load(str(p)) == ["com.whatsapp"]


@pytest.mark.parametrize("content,needle", [
    ("pas du json", "illisible"),
    ('{"autre": 1}', "pas un profil"),
    ('{"allow": []}', "vide"),
    ('{"allow": [1, 2]}', "pas un profil"),
    ('{"allow": ["rm -rf"]}', "invalide"),
    ('"texte"', "pas un profil"),
])
def test_invalid_profiles(tmp_path, content, needle):
    p = tmp_path / "x.json"
    p.write_text(content, encoding="utf-8")
    with pytest.raises(GardienError, match=needle):
        profiles.load(str(p))


def test_missing_file(tmp_path):
    with pytest.raises(GardienError, match="illisible"):
        profiles.load(str(tmp_path / "absent.json"))
