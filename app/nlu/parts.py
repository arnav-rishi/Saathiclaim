"""Damaged-parts and third-party keyword extraction (rule fallback; Evon is primary when live)."""
from __future__ import annotations

from .textutil import clean, contains_any, find_any

PARTS: dict[str, list[str]] = {
    "front bumper": ["front bumper", "aage ka bumper", "aage wala bumper", "agla bumper", "आगे का बम्पर", "आगे का बंपर"],
    "rear bumper": ["rear bumper", "back bumper", "peeche ka bumper", "pichhe ka bumper", "पीछे का बम्पर", "पीछे का बंपर"],
    "bumper": ["bumper", "बम्पर", "बंपर", "ಬಂಪರ್", "பம்பர்", "బంపర్", "বাম্পার", "બમ્પર", "ਬੰਪਰ", "ബമ്പർ"],
    "headlight": ["headlight", "head light", "headlamp", "head lamp", "batti", "हेडलाइट", "ಹೆಡ್‌ಲೈಟ್", "ಹೆಡ್ಲೈಟ್", "ஹெட்லைட்", "హెడ్‌లైట్", "హెడ్లైట్", "হেডলাইট", "હેડલાઇટ", "ਹੈੱਡਲਾਈਟ", "ഹെഡ്‌ലൈറ്റ്"],
    "tail light": ["tail light", "taillight", "back light", "tail lamp", "टेल लाइट", "ಟೈಲ್ ಲೈಟ್", "டெயில் லைட்", "టెయిల్ లైట్"],
    "mudguard": ["mudguard", "mud guard", "fender", "मडगार्ड", "ಮಡ್‌ಗಾರ್ಡ್", "ಮಡ್ಗಾರ್ಡ್", "மட்கார்டு", "మడ్‌గార్డ్", "মাডগার্ড", "મડગાર્ડ", "ਮਡਗਾਰਡ"],
    "door": ["door", "darwaza", "darwaja", "दरवाजा", "दरवाज़ा", "दरवाजे", "ಬಾಗಿಲು", "ಡೋರ್", "கதவு", "டோர்", "తలుపు", "డోర్", "দরজা", "દરવાજો", "ਦਰਵਾਜ਼ਾ", "വാതിൽ", "दार"],
    "windshield": ["windshield", "windscreen", "front glass", "shisha", "sheesha", "kaanch", "kanch", "शीशा", "कांच", "काँच", "ಗಾಜು", "ವಿಂಡ್‌ಶೀಲ್ಡ್", "கண்ணாடி", "అద్దం", "గ్లాస్", "কাচ", "কাঁচ", "કાચ", "ਸ਼ੀਸ਼ਾ", "ചില്ല്"],
    "side mirror": ["side mirror", "mirror", "rear view mirror", "मिरर", "ಮಿರರ್", "மிரர்", "మిర్రర్", "আয়না", "મિરર", "ਸ਼ੀਸ਼ੀ"],
    "bonnet": ["bonnet", "hood", "बोनट", "ಬಾನೆಟ್", "பானெட்", "బానెట్", "বনেট", "બોનેટ", "ਬੋਨਟ"],
    "tyre": ["tyre", "tire", "tyres", "tires", "pahiya", "पहिया", "टायर", "ಟೈರ್", "டயர்", "టైర్", "টায়ার", "ટાયર", "ਟਾਇਰ", "ടയർ"],
    "wheel": ["wheel", "rim", "alloy", "व्हील", "ಚಕ್ರ", "சக்கரம்", "చక్రం", "চাকা", "પૈડું", "ਪਹੀਆ", "ചക്രം"],
    "indicator": ["indicator", "blinker", "इंडिकेटर", "ಇಂಡಿಕೇಟರ್", "இண்டிகேட்டர்", "ఇండికేటర్"],
    "number plate": ["number plate", "license plate", "नंबर प्लेट", "ನಂಬರ್ ಪ್ಲೇಟ್", "நம்பர் பிளேட்"],
    "handlebar": ["handle", "handlebar", "हैंडल", "ಹ್ಯಾಂಡಲ್", "ஹேண்டில்", "హ్యాండిల్", "হ্যান্ডেল"],
    "footrest": ["footrest", "foot rest", "फुटरेस्ट"],
    "engine": ["engine", "इंजन", "ಎಂಜಿನ್", "இன்ஜின்", "ఇంజిన్", "ইঞ্জিন", "એન્જિન", "ਇੰਜਣ"],
    "radiator": ["radiator", "रेडिएटर"],
    "silencer": ["silencer", "exhaust", "साइलेंसर"],
    "fuel tank": ["fuel tank", "petrol tank", "tanki", "टंकी", "ಟ್ಯಾಂಕ್"],
    "boot": ["boot", "dicky", "dickey", "trunk", "डिक्की", "डिग्गी"],
    "roof": ["roof", "chhat", "छत"],
    "grille": ["grill", "grille", "ग्रिल"],
    "fog lamp": ["fog lamp", "fog light"],
    "seat": ["seat", "सीट"],
    "side panel": ["side panel", "body", "side body", "बॉडी", "ಬಾಡಿ", "பாடி", "బాడీ"],
    "brake": ["brake", "brakes", "ब्रेक"],
    "chain": ["chain", "चेन"],
}
VEHICLE_TYPES: dict[str, list[str]] = {
    "bike": ["bike", "motorcycle", "motorbike", "two wheeler", "बाइक", "ಬೈಕ್", "பைக்", "బైక్", "বাইক", "બાઇક", "ਬਾਈਕ", "ബൈക്ക്"],
    "scooter": ["scooter", "scooty", "activa", "स्कूटर", "स्कूटी"],
    "car": ["car", "gaadi", "kaar", "कार", "ಕಾರ್", "கார்", "కార్", "গাড়ি", "કાર", "ਕਾਰ", "കാർ"],
    "auto": ["auto", "rickshaw", "ऑटो"],
}


def extract_parts(text: str) -> list[str]:
    t = clean(text)
    found: list[tuple[int, str]] = []
    for canon, words in PARTS.items():
        hits = find_any(t, words)
        if hits:
            found.append((hits[0][0], canon))
    found.sort()
    names = [c for _, c in found]
    # specific bumper beats generic bumper
    if "bumper" in names and ("front bumper" in names or "rear bumper" in names):
        names.remove("bumper")
    out: list[str] = []
    for n in names:
        if n not in out:
            out.append(n)
    return out


def vehicle_type(text: str) -> str | None:
    t = clean(text)
    for vt, words in VEHICLE_TYPES.items():
        if contains_any(t, words):
            return vt
    return None


TP_YES = [
    "another car", "another vehicle", "other car", "other vehicle", "other driver", "someone hit", "hit me", "hit my", "rammed", "truck hit", "bus hit", "car hit", "collided with",
    "doosri gaadi", "dusri gaadi", "dusri gadi", "doosri gadi", "kisi aur ki gaadi", "kisi ne maara", "kisi ne mara", "ne maara", "ne mara", "ne thok", "thoka", "thok diya", "thok di", "takkar maari", "takkar mari", "se takra",
    "दूसरी गाड़ी", "दूसरी गाडी", "किसी ने मारा", "ने मारा", "ने टक्कर", "से टकरा", "टक्कर मारी",
    "ಇನ್ನೊಂದು ವಾಹನ", "ಬೇರೆ ವಾಹನ", "வேறு வண்டி", "மற்றொரு வாகனம்", "ఇంకో వాహనం", "వేరే వాహనం", "অন্য গাড়ি", "બીજી ગાડી", "ਦੂਜੀ ਗੱਡੀ", "മറ്റൊരു വാഹനം",
]
TP_NO = [
    "no other vehicle", "no other car", "only me", "just me", "alone", "by myself", "single vehicle", "i fell", "skidded", "slipped", "pothole", "hit a pole", "hit a wall", "hit a tree", "self",
    "koi aur gaadi nahi", "koi gaadi nahi", "akela", "akele", "khud gir", "fisal", "gaddha", "khamba", "deewar", "ped se",
    "कोई और गाड़ी नहीं", "कोई गाड़ी नहीं", "अकेला", "अकेले", "खुद गिर", "फिसल", "गड्ढा", "खंभे", "दीवार",
    "ಯಾವುದೇ ವಾಹನ ಇಲ್ಲ", "ನಾನೊಬ್ಬನೇ", "வேறு வண்டி இல்லை", "నేనొక్కడినే", "వేరే వాహనం లేదు", "అన్య వాహనం లేదు", "অন্য গাড়ি ছিল না",
]


def third_party(text: str) -> bool | None:
    """Was another vehicle involved? The opening yes/no wins ("no, no other vehicle"), then keywords."""
    from .intents import yes_no  # local import avoids a cycle
    first = text.replace("،", ",").split(",")[0]
    yn = yes_no(first) if len(first.split()) <= 3 else None
    if yn:
        return yn == "yes"
    t = clean(text)
    if contains_any(t, TP_NO):
        return False
    if contains_any(t, TP_YES):
        # "doosri gaadi nahi thi" / "వేరే వాహనం లేదు": a negated mention means no
        if contains_any(t, ["nahi", "nahin", "no", "not", "नहीं", "ಇಲ್ಲ", "இல்லை", "లేదు", "না", "નથી", "ਨਹੀਂ", "ഇല്ല", "नाही"]):
            return False
        return True
    return None
