"""Per-language phrase packs for the simulated caller (eval only)."""
from __future__ import annotations

from app.nlu import lexicon as lx

# first native digit word per language (index = digit)
NATIVE_DIGITS = {
    "hi": [w[0] for w in lx._DIGITS_NATIVE["deva"]],
    "kn": [w[0] for w in lx._DIGITS_NATIVE["kn"]],
    "ta": [w[0] for w in lx._DIGITS_NATIVE["ta"]],
    "te": [w[0] for w in lx._DIGITS_NATIVE["te"]],
    "en": ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"],
}
ROMAN_HI_DIGITS = ["shunya", "ek", "do", "teen", "chaar", "paanch", "chhe", "saat", "aath", "nau"]
ENGLISH_DIGITS = NATIVE_DIGITS["en"]

_BLOCKS = {"hi": (0x0900, 0x097F), "kn": (0x0C80, 0x0CFF), "ta": (0x0B80, 0x0BFF), "te": (0x0C00, 0x0C7F)}


def native_letters(lang: str) -> dict[str, str]:
    if lang not in _BLOCKS:
        return {}
    lo, hi = _BLOCKS[lang]
    out = {}
    for L, words in lx._LETTERS_NATIVE.items():
        for w in words:
            if w and lo <= ord(w[0]) <= hi:
                out[L] = w
                break
    return out


PACK: dict[str, dict] = {
    "hi": {
        "what": ["kal raat meri bike ka accident ho gaya", "signal pe meri car ko peeche se thoka", "meri scooty fisal gayi"],
        "no_injury": ["nahi, kisi ko chot nahi lagi", "koi hurt nahi hua", "नहीं, किसी को चोट नहीं लगी"],
        "injury": ["haan, ek aadmi ko chot lagi hai", "mere dost ke sir se khoon aa raha hai"],
        "safe": ["ambulance aa gayi, hum safe hain", "ab sab theek hai, hum surakshit hain"],
        "yes": ["haan", "haan sahi hai", "ji haan", "हाँ सही है"],
        "no": ["nahi", "galat hai"],
        "neg": "nahi",
        "dt": [("kal raat {h12} baje", 1, "pm"), ("kal raat {h12}:{mm} baje", 1, "pm"), ("aaj subah {h12} baje", 0, "am"), ("parso shaam {h12} baje", 2, "pm")],
        "ampm": {"am": "subah", "pm": "raat"},
        "tp_yes": ["haan, ek car ne maara", "haan doosri gaadi thi"],
        "tp_no": ["nahi, koi aur gaadi nahi thi", "nahi, main akela tha"],
        "dont_know": "pata nahi",
        "parts": [("bike ka mudguard aur headlight", ["mudguard", "headlight"]), ("aage ka bumper toot gaya", ["front bumper"]), ("darwaza aur side mirror", ["door", "side mirror"])],
        "field_names": {"policy": "policy number galat hai", "vehicle": "gaadi number galat hai", "datetime": "samay galat hai", "location": "jagah galat hai", "parts": "nuksaan galat hai", "third_party": "doosri gaadi wali baat galat hai"},
    },
    "en": {
        "what": ["my car was hit at a traffic signal", "I had an accident on my bike this morning", "a truck scraped my car"],
        "no_injury": ["no, nobody is hurt", "no one is injured", "no"],
        "injury": ["yes, the other rider is bleeding", "my friend is hurt"],
        "safe": ["the ambulance has arrived, we are safe", "we are safe now"],
        "yes": ["yes", "yes that's correct", "correct"],
        "no": ["no", "that's wrong"],
        "neg": "not",
        "dt": [("yesterday at {h12}:{mm} pm", 1, "pm"), ("today around {h12} in the morning", 0, "am"), ("yesterday night around {h12}", 1, "pm")],
        "ampm": {"am": "morning", "pm": "night"},
        "tp_yes": ["yes, another car hit me", "yes, there was another vehicle"],
        "tp_no": ["no, no other vehicle", "no, I skidded on my own"],
        "dont_know": "I don't know",
        "parts": [("the front bumper and the left door", ["front bumper", "door"]), ("headlight and bonnet", ["headlight", "bonnet"]), ("windshield is cracked", ["windshield"])],
        "field_names": {"policy": "the policy number", "vehicle": "the vehicle number", "datetime": "the time", "location": "the place", "parts": "the damage", "third_party": "the other vehicle"},
    },
    "kn": {
        "what": ["ನನ್ನ ಕಾರಿಗೆ ಅಪಘಾತ ಆಯಿತು", "ನನ್ನ ಬೈಕ್ ಜಾರಿ ಬಿತ್ತು"],
        "no_injury": ["ಇಲ್ಲ, ಯಾರಿಗೂ ಗಾಯ ಆಗಿಲ್ಲ", "ಇಲ್ಲ"],
        "injury": ["ಹೌದು, ಒಬ್ಬರಿಗೆ ಗಾಯ ಆಗಿದೆ"],
        "safe": ["ಆಂಬ್ಯುಲೆನ್ಸ್ ಬಂತು, ನಾವು ಸುರಕ್ಷಿತ"],
        "yes": ["ಹೌದು", "ಹೌದು ಸರಿ"],
        "no": ["ಇಲ್ಲ"],
        "neg": "ಅಲ್ಲ",
        "dt": [("ನಿನ್ನೆ ರಾತ್ರಿ {h12} ಗಂಟೆಗೆ", 1, "pm"), ("ಇಂದು ಬೆಳಿಗ್ಗೆ {h12}:{mm} ಗಂಟೆಗೆ", 0, "am")],
        "ampm": {"am": "ಬೆಳಿಗ್ಗೆ", "pm": "ರಾತ್ರಿ"},
        "tp_yes": ["ಹೌದು, ಬೇರೆ ವಾಹನ ಇತ್ತು"],
        "tp_no": ["ಇಲ್ಲ, ಯಾವುದೇ ವಾಹನ ಇಲ್ಲ"],
        "dont_know": "ಗೊತ್ತಿಲ್ಲ",
        "parts": [("ಬಂಪರ್ ಮತ್ತು ಹೆಡ್‌ಲೈಟ್", ["bumper", "headlight"]), ("ಬಾಗಿಲು ಮತ್ತು ಗಾಜು", ["door", "windshield"])],
        "field_names": {"policy": "policy number", "vehicle": "ವಾಹನ ಸಂಖ್ಯೆ", "datetime": "ಸಮಯ", "location": "ಸ್ಥಳ", "parts": "ಹಾನಿ", "third_party": "ಇನ್ನೊಂದು ವಾಹನ"},
    },
    "ta": {
        "what": ["என் காருக்கு விபத்து நடந்தது", "என் பைக் சறுக்கி விழுந்தது"],
        "no_injury": ["இல்லை, யாருக்கும் காயம் இல்லை", "இல்லை"],
        "injury": ["ஆம், ஒருவருக்கு காயம் ஏற்பட்டது"],
        "safe": ["ஆம்புலன்ஸ் வந்துவிட்டது, நாங்கள் பாதுகாப்பாக இருக்கிறோம்"],
        "yes": ["ஆம்", "ஆமாம் சரி"],
        "no": ["இல்லை"],
        "neg": "இல்லை",
        "dt": [("நேற்று இரவு {h12} மணிக்கு", 1, "pm"), ("இன்று காலை {h12}:{mm} மணிக்கு", 0, "am")],
        "ampm": {"am": "காலை", "pm": "இரவு"},
        "tp_yes": ["ஆம், வேறு வண்டி இருந்தது"],
        "tp_no": ["இல்லை, வேறு வண்டி இல்லை"],
        "dont_know": "தெரியாது",
        "parts": [("பம்பர் மற்றும் கதவு", ["bumper", "door"]), ("ஹெட்லைட் மற்றும் டயர்", ["headlight", "tyre"])],
        "field_names": {"policy": "policy number", "vehicle": "வாகன எண்", "datetime": "நேரம்", "location": "இடம்", "parts": "சேதம்", "third_party": "மற்ற வாகனம்"},
    },
    "te": {
        "what": ["నా కారుకు ప్రమాదం జరిగింది", "నా బైక్ జారి పడింది"],
        "no_injury": ["లేదు, ఎవరికీ గాయాలు కాలేదు", "లేదు"],
        "injury": ["అవును, ఒకరికి గాయాలయ్యాయి"],
        "safe": ["అంబులెన్స్ వచ్చింది, మేము సురక్షితం"],
        "yes": ["అవును", "అవును సరే"],
        "no": ["లేదు"],
        "neg": "కాదు",
        "dt": [("నిన్న రాత్రి {h12} గంటలకు", 1, "pm"), ("ఈరోజు ఉదయం {h12}:{mm} గంటలకు", 0, "am")],
        "ampm": {"am": "ఉదయం", "pm": "రాత్రి"},
        "tp_yes": ["అవును, ఇంకో వాహనం ఉంది"],
        "tp_no": ["లేదు, వేరే వాహనం లేదు"],
        "dont_know": "తెలియదు",
        "parts": [("బంపర్ మరియు అద్దం", ["bumper", "windshield"]), ("హెడ్‌లైట్ మరియు తలుపు", ["headlight", "door"])],
        "field_names": {"policy": "policy number", "vehicle": "వాహన నంబర్", "datetime": "సమయం", "location": "ప్రదేశం", "parts": "నష్టం", "third_party": "ఇతర వాహనం"},
    },
}

LOCATIONS = ["Indiranagar signal", "MG Road metro station", "Hosur Road flyover", "Anna Nagar roundabout", "Jubilee Hills checkpost",
             "Patia square", "Andheri east station road", "Sector 18 market", "Salt Lake bypass", "Koramangala water tank"]
