"""Injury-first safety detector (layer 1: keywords + negation).

Runs on EVERY utterance before slot filling. Biased toward positive:
  - any injury mention that is not clearly negated -> positive
  - uncertainty ("maybe", "pata nahi", "lagta hai") next to an injury word -> positive
  - "not breathing", "hosh nahi" etc. are positive even though they contain a negation
Layer 2 (Evon classifier) and layer 3 (optional custom model) run in services/.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .textutil import clean, contains_any, find_any, key

INJURY_TERMS = [
    # English (Latin script, word-boundary prefix handled below)
    "hurt", "hurts", "injured", "injury", "injuries", "bleeding", "bleed", "blood", "unconscious", "fainted", "faint",
    "ambulance", "hospital", "fracture", "fractured", "broken leg", "broken arm", "broken bone", "wound", "wounded",
    "pain", "dead", "died", "dying", "killed", "critical", "head injury", "not breathing", "can't move", "cannot move",
    "trapped", "stuck inside", "passed out", "collapsed", "serious condition",
    # Hindi roman
    "chot", "choat", "chott", "zakhmi", "jakhmi", "ghayal", "khoon", "khun", "behosh", "aspatal", "dard", "haddi",
    "mar gaya", "mar gayi", "maut", "lahuluhan", "sar phat", "sir phat", "hosh nahi", "saans nahi", "uth nahi",
    "lag gayi", "lagi hai", "lagi",
    # Devanagari (hi / mr)
    "चोट", "जख्मी", "ज़ख्मी", "घायल", "खून", "ख़ून", "बेहोश", "एम्बुलेंस", "एंबुलेंस", "अस्पताल", "हॉस्पिटल", "दर्द",
    "हड्डी", "मौत", "मर गया", "मर गई", "हर्ट", "इंजर्ड", "ब्लीडिंग", "होश नहीं", "सांस नहीं",
    "दुखापत", "जखमी", "रक्त", "बेशुद्ध", "रुग्णालय", "लागलं", "लागले",
    # Kannada
    "ಗಾಯ", "ಪೆಟ್ಟು", "ರಕ್ತ", "ಪ್ರಜ್ಞೆ", "ಆಸ್ಪತ್ರೆ", "ಆಂಬ್ಯುಲೆನ್ಸ್", "ನೋವು", "ಸತ್ತ",
    # Tamil
    "காயம", "ரத்தம",  "மயக்கம்", "மருத்துவமனை", "ஆம்புலன்ஸ்", "வலி", "அடிபட்ட", "இறந்த",
    # Telugu
    "గాయ", "దెబ్బ", "రక్తం", "స్పృహ", "ఆసుపత్రి", "అంబులెన్స్", "నొప్పి", "చనిపో",
    # Bengali
    "আঘাত", "চোট", "রক্ত", "অজ্ঞান", "হাসপাতাল", "অ্যাম্বুলেন্স", "আহত", "ব্যথা", "মারা",
    # Gujarati
    "ઈજા", "ઇજા", "ઘાયલ", "લોહી", "બેભાન", "હોસ્પિટલ", "એમ્બ્યુલન્સ", "દુખાવો",
    # Punjabi
    "ਸੱਟ", "ਜ਼ਖਮੀ", "ਜ਼ਖ਼ਮੀ", "ਖੂਨ", "ਬੇਹੋਸ਼", "ਹਸਪਤਾਲ", "ਐਂਬੂਲੈਂਸ", "ਦਰਦ",
    # Malayalam
    "പരിക്ക", "മുറിവ", "രക്ത", "ബോധം", "ആശുപത്രി", "ആംബുലൻസ്", "വേദന",
]

# Phrases that are positive even though they contain a negation word
POSITIVE_WITH_NEGATION = [
    "not breathing", "can't breathe", "cannot breathe", "not moving", "can't move", "cannot move", "not responding",
    "not waking", "won't wake", "can't get up", "cannot get up", "not conscious",
    "hosh nahi", "hosh me nahi", "hosh mein nahi", "saans nahi", "uth nahi", "hil nahi", "bol nahi raha",
    "होश नहीं", "होश में नहीं", "सांस नहीं", "साँस नहीं", "उठ नहीं", "हिल नहीं",
    "ಪ್ರಜ್ಞೆ ಇಲ್ಲ", "ಉಸಿರಾಡುತ್ತಿಲ್ಲ", "மூச்சு இல்லை", "நினைவு இல்லை", "స్పృహ లేదు", "শ্বাস নিচ্ছে না", "জ্ঞান নেই",
]

UNCERTAIN = [
    "maybe", "may be", "might", "not sure", "i think", "probably", "possibly", "don't know", "dont know",
    "shayad", "pata nahi", "lagta hai", "lag raha", "ho sakta",
    "शायद", "पता नहीं", "लगता है", "हो सकता",
    "ಗೊತ್ತಿಲ್ಲ", "ಇರಬಹುದು", "தெரியல", "இருக்கலாம்", "తెలియదు", "ఉండొచ్చు", "হয়তো", "জানি না", "કદાચ", "ਸ਼ਾਇਦ", "ഒരുപക്ഷേ",
]

NEGATIONS = [
    "no", "not", "nobody", "no one", "noone", "none", "nothing", "neither", "never", "didn't", "didnt", "wasn't", "wasnt",
    "isn't", "isnt", "aren't", "arent", "weren't", "werent", "don't", "dont", "doesn't", "doesnt", "without", "no need",
    "nahi", "nahin", "nai", "koi nahi", "kisi ko nahi", "bilkul nahi", "zarurat nahi",
    "नहीं", "नही", "ना", "न", "कोई नहीं", "नाही",
    "ಇಲ್ಲ", "ಿಲ್ಲ", "ಅಲ್ಲ", "இல்லை", "இல்ல", "வில்லை", "లేదు", "కాలేదు", "కాదు",
    "না", "নেই", "য়নি", "েনি", "নি", "નથી", "ના", "નહીં", "ਨਹੀਂ", "ਨਹੀ", "ഇല്ല", "ില്ല",
]

CLAUSE_SPLIT = re.compile(
    r"[.;!?।]|,|\b(?:but|however|though|although|par|lekin|magar|kintu|aur|and)\b|\s(?:पर|लेकिन|मगर|और|ಆದರೆ|ஆனால்|కానీ|কিন্তু|પણ|ਪਰ|പക്ഷേ)\s"
)

# A lot of injury words also appear as harmless damage words; only these exact readings count.
_FALSE_FRIENDS = ["painting", "paint", "lagi hai line", "deadline", "dead battery", "battery dead", "battery dead ho"]


@dataclass
class InjuryResult:
    positive: bool
    reason: str  # matched term / 'negated' / 'none'
    uncertain: bool = False


def _clause_positive(clause: str) -> tuple[bool | None, str, bool]:
    """None = no injury mention in clause; True/False = positive/negated."""
    if not clause.strip():
        return None, "", False
    for ff in _FALSE_FRIENDS:
        clause = clause.replace(ff, " ")
    if contains_any(clause, POSITIVE_WITH_NEGATION):
        return True, "positive-negation-phrase", False
    hits = find_any(clause, INJURY_TERMS)
    # 'lagi' alone is only an injury signal in Hindi when about a person; treat as weak
    strong = [h for h in hits if h[1] not in ("lagi", "lagi hai", "lag gayi")]
    weak_only = not strong and hits
    if not hits:
        return None, "", False
    if weak_only and not contains_any(clause, ["kisi", "ko", "mujhe", "unko", "usko", "aadmi", "insaan", "driver", "rider", "bachche", "log"]):
        return None, "", False
    term = (strong or hits)[0][1]
    uncertain = contains_any(clause, UNCERTAIN)
    if uncertain:
        return True, term, True
    if contains_any(clause, NEGATIONS):
        return False, "negated", False
    return True, term, False


# Place-name words that would cause false alarms while the caller is describing the location
_LOCATION_SAFE_TERMS = ["hospital", "aspatal", "अस्पताल", "हॉस्पिटल", "ಆಸ್ಪತ್ರೆ", "மருத்துவமனை", "ఆసుపత్రి", "হাসপাতাল", "હોસ્પિટલ", "ਹਸਪਤਾਲ", "ആശുപത്രി", "रुग्णालय"]


def detect(text: str, context: str | None = None) -> InjuryResult:
    t = clean(text)
    if context == "location":
        for w in _LOCATION_SAFE_TERMS:
            t = t.replace(w, " ")
    if not t:
        return InjuryResult(False, "none")
    clauses = [c for c in CLAUSE_SPLIT.split(t) if c and c.strip()]
    saw_negated = False
    for c in clauses or [t]:
        pos, why, unc = _clause_positive(" " + c.strip() + " ")
        if pos:
            return InjuryResult(True, why, unc)
        if pos is False:
            saw_negated = True
    return InjuryResult(False, "negated" if saw_negated else "none")


SAFE_PHRASES = [
    "we are safe", "we're safe", "i am safe", "i'm safe", "everyone is safe", "everyone safe", "all safe", "safe now", "we are ok", "we're ok", "i'm ok now", "i am fine",
    "ambulance arrived", "ambulance has arrived", "ambulance is here", "ambulance came", "help arrived", "help is here", "called 112", "i called", "police is here", "continue", "resume", "go ahead", "let's continue",
    "safe", "surakshit", "sab safe", "sab theek", "sab thik", "theek hoon", "thik hu", "theek hu", "main theek", "ambulance aa gayi", "ambulance aa gaya", "ambulance aagayi", "madad aa gayi", "call kar diya", "112 call", "aage badho", "aage chalo", "continue karo",
    "सुरक्षित", "सेफ", "सब ठीक", "ठीक हूँ", "ठीक हूं", "एम्बुलेंस आ गई", "एंबुलेंस आ गई", "कॉल कर दिया", "आगे बढ़ो", "आगे चलो",
    "ಸುರಕ್ಷಿತ", "ಸೇಫ್", "ಆಂಬ್ಯುಲೆನ್ಸ್ ಬಂತು", "ಮುಂದುವರಿಸಿ", "பாதுகாப்பாக", "சேஃப்", "ஆம்புலன்ஸ் வந்துவிட்டது", "தொடருங்கள்",
    "సురక్షితం", "సేఫ్", "అంబులెన్స్ వచ్చింది", "కొనసాగించండి", "নিরাপদ", "অ্যাম্বুলেন্স এসেছে", "চালিয়ে যান",
    "સુરક્ષિત", "આગળ વધો", "ਸੁਰੱਖਿਅਤ", "ਅੱਗੇ ਚੱਲੋ", "സുരക്ഷിത", "തുടരൂ", "सुरक्षित आहोत", "पुढे चला",
]


_HELP_WORDS = ["ambulance", "hospital", "aspatal", "एम्बुलेंस", "एंबुलेंस", "अस्पताल", "हॉस्पिटल", "ಆಂಬ್ಯುಲೆನ್ಸ್", "ಆಸ್ಪತ್ರೆ",
               "ஆம்புலன்ஸ்", "மருத்துவமனை", "అంబులెన్స్", "ఆసుపత్రి", "অ্যাম্বুলেন্স", "হাসপাতাল", "એમ્બ્યુલન્સ", "હોસ્પિટલ",
               "ਐਂਬੂਲੈਂਸ", "ਹਸਪਤਾਲ", "ആംബുലൻസ്", "ആശുപത്രി", "रुग्णालय"]


def is_safe_to_resume(text: str) -> bool:
    t = clean(text)
    if not t:
        return False
    # "not safe" / "safe nahi" must not resume
    if contains_any(t, ["not safe", "unsafe", "safe nahi", "safe nahin", "सुरक्षित नहीं", "सेफ नहीं", "not ok", "not fine"]):
        return False
    # "ambulance arrived / hospital" are expected in a safety update; only other injury words block resuming
    probe = t
    for w in _HELP_WORDS:
        probe = probe.replace(key(w), " ")
    if detect(probe).positive:
        return False
    return contains_any(t, SAFE_PHRASES)
