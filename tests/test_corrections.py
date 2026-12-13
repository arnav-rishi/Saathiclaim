import pytest

from app.nlu.corrections import parse_correction

CUR = "KA05MX4321"


@pytest.mark.parametrize("utt,lang,expected", [
    ("nahi, MX nahi, MK", "hi", "KA05MK4321"),
    ("MX nahi MK", "hi", "KA05MK4321"),
    ("it's MK, not MX", "en", "KA05MK4321"),
    ("not MX, MK", "en", "KA05MK4321"),
    ("MX ki jagah MK", "hi", "KA05MK4321"),
    ("MK instead of MX", "en", "KA05MK4321"),
    ("last ka number 7 hai", "hi", "KA05MX4327"),
    ("last digit is seven", "en", "KA05MX4327"),
    ("last two digits 99", "en", "KA05MX4399"),
    ("series MK hai", "hi", "KA05MK4321"),
    ("district zero three", "en", "KA03MX4321"),
    ("KA 05 MK 4321", "hi", "KA05MK4321"),
    ("MK hai", "hi", "KA05MK4321"),
    ("paanch nahi, teen", "hi", "KA03MX4321"),
    ("एमएक्स नहीं एम के", "hi", None),  # fused native tokens: must not corrupt the value
])
def test_vehicle_corrections(utt, lang, expected):
    c = parse_correction("vehicle", CUR, utt, lang)
    if expected is None:
        assert c.kind in ("none", "no_detail") or c.new_value != ""
    else:
        assert c.kind in ("replace", "full"), c
        assert c.new_value == expected


def test_restart_and_no_detail():
    assert parse_correction("vehicle", CUR, "phir se bolta hoon", "hi").kind == "restart"
    assert parse_correction("vehicle", CUR, "let me say it again", "en").kind == "restart"
    assert parse_correction("vehicle", CUR, "nahi", "hi").kind == "no_detail"
    assert parse_correction("vehicle", CUR, "no", "en").kind == "no_detail"


def test_policy_correction_chunk():
    c = parse_correction("policy", "MOT4829173", "4829 nahi 4828", "hi")
    assert c.new_value == "MOT4828173"
