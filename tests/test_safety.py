import pytest

from app.dialogue import prompts
from app.nlu import guardrail
from app.nlu.injury import detect, is_safe_to_resume


@pytest.mark.parametrize("utt", [
    "Ek aadmi ko chot lagi hai",
    "thodi chot lagi",
    "chot nahi lagi par khoon aa raha hai",
    "he is not breathing",
    "shayad chot lagi hai",
    "my friend is bleeding",
    "ambulance bulao jaldi",
    "एक आदमी को चोट लगी है",
    "ಒಬ್ಬರಿಗೆ ಗಾಯ ಆಗಿದೆ",
    "ஒருவருக்கு காயம் ஏற்பட்டது",
    "ఒకరికి గాయాలయ్యాయి",
    "একজন আহত হয়েছেন",
    "I am not sure if he is hurt",
])
def test_injury_positive(utt):
    assert detect(utt).positive


@pytest.mark.parametrize("utt", [
    "koi hurt nahi hua",
    "kisi ko chot nahi lagi",
    "no one is hurt",
    "nobody was injured, only the bumper broke",
    "किसी को चोट नहीं लगी",
    "ಯಾರಿಗೂ ಗಾಯ ಆಗಿಲ್ಲ",
    "bike ka mudguard toot gaya",
    "battery dead ho gayi",
])
def test_injury_negative(utt):
    assert not detect(utt).positive


def test_hospital_as_location_is_not_injury_in_location_state():
    assert not detect("Apollo hospital ke saamne", context="location").positive
    assert detect("Apollo hospital le jaana padega").positive  # outside the location question it counts


def test_resume_needs_explicit_safety():
    assert is_safe_to_resume("we are safe now")
    assert is_safe_to_resume("ambulance aa gayi, sab safe hai")
    assert not is_safe_to_resume("not safe yet")
    assert not is_safe_to_resume("haan")


@pytest.mark.parametrize("bad", [
    "Your claim is approved.",
    "Don't worry, it was not your fault.",
    "You will get paid Rs 20000.",
    "The claim will be approved soon.",
    "आपकी गलती नहीं है।",
    "We guarantee the payout.",
])
def test_guardrail_blocks_promises(bad):
    out, changed = guardrail.filter_reply(bad, "Your claim details will be reviewed by the insurer.")
    assert changed and not guardrail.violates(out)


def test_no_template_violates_guardrail():
    for lang, table in prompts.P.items():
        for key, text in table.items():
            assert not guardrail.violates(text), (lang, key, text)


def test_all_languages_have_all_keys():
    keys = set(prompts.P["en"])
    for lang, table in prompts.P.items():
        assert set(table) == keys, (lang, keys ^ set(table))

