import pytest

from app.nlu.normalizer import normalize_id, numbers_to_digits
from app.nlu.validators import extract_vehicle


@pytest.mark.parametrize("spoken,lang,expected", [
    ("double four", None, "44"),
    ("dabal chaar", "hi", "44"),
    ("triple zero", None, "000"),
    ("nine oh one", None, "901"),
    ("chaar teen do ek", "hi", "4321"),
    ("M for Mango", None, "M"),
    ("M as in Mike", None, "M"),
    ("M se Mango", "hi", "M"),
    ("K A zero five", None, "KA05"),
    ("KA05MX4321", None, "KA05MX4321"),
    ("ka 05 mx 4321", "hi", "KA05MX4321"),
    ("के ए शून्य पाँच एम एक्स चार तीन दो एक", "hi", "KA05MX4321"),
    ("ಕೆ ಎ ಸೊನ್ನೆ ಐದು ಎಂ ಎಕ್ಸ್ ನಾಲ್ಕು ಮೂರು ಎರಡು ಒಂದು", "kn", "KA05MX4321"),
    ("டி என் ஜீரோ நைன் ஏ பி ஒன்று இரண்டு மூன்று நான்கு", "ta", "TN09AB1234"),
    ("టి ఎస్ సున్నా తొమ్మిది ఏ బీ ఒకటి రెండు మూడు నాలుగు", "te", "TS09AB1234"),
    ("twenty one", "en", "21"),
    ("chaar sau bees", "hi", "420"),
    ("double you", None, "W"),
    ("x ray", None, "X"),
    ("४३२१", "hi", "4321"),
    ("it's K A zero five", "en", "KA05"),
])
def test_spoken_forms(spoken, lang, expected):
    assert normalize_id(spoken, lang).text == expected


def test_fillers_are_dropped_around_vehicle():
    s = normalize_id("mera gaadi number KA zero five MX double four two one hai", "hi").text
    assert extract_vehicle(s).value == "KA05MX4421"


def test_numbers_to_digits_in_free_text():
    assert numbers_to_digits("around nine forty", "en") == "around 9 40"
