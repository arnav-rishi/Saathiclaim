from datetime import datetime

from app.dialogue.analysis import Analysis
from app.dialogue.engine import COMPLETE, HALTED, ClaimEngine
from app.nlu.datetime_resolver import IST

NOW = lambda: datetime(2026, 12, 13, 15, 0, tzinfo=IST)  # noqa: E731


def run(turns, lang=None, analyses=None):
    e = ClaimEngine(lang, now_fn=NOW)
    e.start()
    replies = []
    for i, t in enumerate(turns):
        a = (analyses or {}).get(i)
        replies.append(e.handle(t, a))
    return e, replies


HAPPY_HI = [
    "kal raat meri bike ka accident ho gaya", "nahi kisi ko chot nahi lagi",
    "M O T four eight two nine one seven three", "haan",
    "KA zero five MX four three two one", "nahi, MX nahi, MK", "haan sahi hai",
    "kal raat 9:40 baje", "Indiranagar signal pe", "bike ka mudguard aur headlight",
    "haan ek car ne maara", "pata nahi", "haan",
]


def test_happy_path_with_voice_correction():
    e, replies = run(HAPPY_HI)
    c = e.claim
    assert e.state == COMPLETE and c.status == "complete"
    assert c.policy_number.value == "MOT4829173" and c.policy_number.confirmed
    assert c.vehicle_number.value == "KA05MK4321" and c.vehicle_number.confirmed
    assert c.incident_datetime.value.startswith("2026-12-12T21:40")
    assert c.location.value == "Indiranagar signal pe"
    assert c.damaged_parts.value == ["mudguard", "headlight"]
    assert c.third_party["involved"] is True
    assert c.injury["anyone_hurt"] is False
    assert e.lang == "hi"


def test_injury_halts_immediately_and_resumes_only_when_safe():
    e, r = run(["Ek aadmi ko chot lagi hai"])
    assert e.state == HALTED and r[0].injury_alert
    assert "112" in r[0].text
    assert e.claim.status == "halted_injury"
    r2 = e.handle("policy number MOT4829173")
    assert e.state == HALTED and "112" in r2.text   # no slot questions while halted
    r3 = e.handle("ambulance aa gayi, hum safe hain")
    assert e.state != HALTED and e.claim.status == "in_progress"
    assert e.claim.injury["anyone_hurt"] is True and e.claim.injury["resumed_after_safety"]


def test_injury_mid_flow_interrupts_any_state():
    e, r = run(["car accident", "no one is hurt", "M O T 4829173", "wait, my friend is bleeding"])
    assert e.state == HALTED and r[-1].injury_alert


def test_yes_to_injury_question_halts():
    e, r = run(["car accident hua", "haan"])
    assert e.state == HALTED


def test_unclear_injury_twice_biases_to_safety():
    e, r = run(["car accident hua", "hmm", "uh"])
    assert e.state == HALTED


def test_evon_injury_flag_halts_even_without_keywords():
    e, r = run(["something happened"], analyses={0: Analysis(injury="yes", source="evon")})
    assert e.state == HALTED


def test_no_promises_on_outcome_question():
    e, r = run(["car accident", "no one is hurt", "will my claim be approved and how much money will I get?"])
    assert "insurer" in r[-1].text.lower()
    assert "approved" not in r[-1].text.lower().replace("approval", "")


def test_registry_suggestion_then_rejection_falls_back_to_heard():
    # caller says KA05NX4321 (N instead of M); registry has KA05MX4321
    e, r = run(["accident", "no one is hurt", "MOT4829173", "yes", "K A zero five N X four three two one"])
    assert e.pending["value"] == "KA05MX4321" and e.pending["suggested"]
    r2 = e.handle("no")
    assert e.pending["value"] == "KA05NX4321" and not e.pending["suggested"]
    e.handle("yes")
    assert e.claim.vehicle_number.value == "KA05NX4321"  # never block on a registry miss


def test_unknown_policy_is_accepted_after_confirmation():
    e, r = run(["accident", "no one is hurt", "Z Q nine nine one one two two three", "yes"])
    assert e.claim.policy_number.value == "ZQ9911223" and e.claim.policy_number.confirmed
    assert e.claim.meta["policy_registry_match"] == "not_found"


def test_claim_cannot_complete_without_confirmed_ids():
    e, r = run(["accident", "no one is hurt", "MOT4829173"])
    assert not e.claim.policy_number.confirmed
    assert e.claim.status != "complete"


def test_ampm_clarification():
    turns = ["accident", "no one hurt", "MOT4829173", "yes", "KA05MX4321", "yes", "yesterday at 9", "night"]
    e, r = run(turns, "en")
    assert e.claim.incident_datetime.value.startswith("2026-12-12T21:00")


def test_summary_fix_reopens_one_field():
    turns = HAPPY_HI[:-1] + ["nahi", "location galat hai"]
    e, r = run(turns)
    assert e.state == "location"
    e.handle("MG Road metro station")
    assert e.state == "summary"
    assert e.claim.location.value == "MG Road metro station"


def test_kannada_session():
    turns = ["ನನ್ನ ಕಾರಿಗೆ ಅಪಘಾತ ಆಯಿತು", "ಯಾರಿಗೂ ಗಾಯ ಆಗಿಲ್ಲ", "ಎಂ ಓ ಟಿ ನಾಲ್ಕು ಎಂಟು ಎರಡು ಒಂಬತ್ತು ಒಂದು ಏಳು ಮೂರು", "ಹೌದು"]
    e, r = run(turns)
    assert e.lang == "kn"
    assert e.claim.policy_number.value == "MOT4829173" and e.claim.policy_number.confirmed


# ---- regressions found by the eval harness
def test_negated_third_party_in_telugu_is_no():
    from app.nlu.parts import third_party
    assert third_party("లేదు, వేరే వాహనం లేదు") is False
    assert third_party("nahi, koi aur gaadi nahi thi") is False
    assert third_party("haan, ek car ne maara") is True


def test_ambulance_arrival_resumes_in_any_language():
    from app.nlu.injury import is_safe_to_resume
    assert is_safe_to_resume("ஆம்புலன்ஸ் வந்துவிட்டது, நாங்கள் பாதுகாப்பாக இருக்கிறோம்")
    assert is_safe_to_resume("ಆಂಬ್ಯುಲೆನ್ಸ್ ಬಂತು, ನಾವು ಸುರಕ್ಷಿತ")
    assert not is_safe_to_resume("ambulance aa gayi par woh behosh hai")


def test_reopening_third_party_asks_for_its_number():
    turns = HAPPY_HI[:10] + ["nahi, koi aur gaadi nahi thi", "nahi", "doosri gaadi galat hai", "haan doosri gaadi thi"]
    e, r = run(turns)
    assert e.state == "tp_vehicle"


def test_llm_repeat_label_cannot_hijack_an_answer():
    # live bug: Evon tagged real answers as intent="repeat" and the agent re-asked forever
    turns = HAPPY_HI[:9]
    e, r = run(turns)
    assert e.state == "parts"
    e.handle("बाइक का mud guard और headlight खराब हो गया है।", Analysis(intent="repeat", source="evon"))
    assert e.claim.damaged_parts.value == ["mudguard", "headlight"] and e.state != "parts"


def test_bare_kya_repeats_question():
    e, r = run(HAPPY_HI[:9])
    r2 = e.handle("क्या?")
    assert e.state == "parts" and "हिस्से" in r2.text
