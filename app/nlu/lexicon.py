"""Spoken-form lexicon: digit words, number words, letter names, multipliers.

Native-script tables are unambiguous and always active. Romanised tables for a
language are active only when that language is the session language (to avoid
clashes like Hindi "do" = 2 vs English "do"). English + Hindi roman are always on.

These lists are a starting point; native speakers should verify them
(see README "Language coverage").
"""
from __future__ import annotations

from .textutil import key

# ---------------------------------------------------------------- single digits
# value -> list of words
_DIGITS_NATIVE: dict[str, list[list[str]]] = {
    # Hindi + Marathi (Devanagari); includes English digit names written in Devanagari
    "deva": [
        ["शून्य", "शुन्य", "सुन्य", "ज़ीरो", "जीरो", "झीरो", "शून्या"],
        ["एक", "वन"],
        ["दो", "दोन", "टू"],
        ["तीन", "थ्री", "त्री"],
        ["चार", "फोर", "फ़ोर"],
        ["पांच", "पाँच", "पाच", "फाइव", "फ़ाइव", "फाईव"],
        ["छह", "छः", "छे", "छै", "छ", "सहा", "सिक्स"],
        ["सात", "सेवन"],
        ["आठ", "एट", "एइट", "ऐट"],
        ["नौ", "नऊ", "नाइन", "नाईन"],
    ],
    "kn": [
        ["ಸೊನ್ನೆ", "ಶೂನ್ಯ", "ಜೀರೋ", "ಝೀರೋ"],
        ["ಒಂದು", "ವನ್", "ಒನ್"],
        ["ಎರಡು", "ಟೂ", "ಟು"],
        ["ಮೂರು", "ತ್ರೀ"],
        ["ನಾಲ್ಕು", "ಫೋರ್"],
        ["ಐದು", "ಫೈವ್"],
        ["ಆರು", "ಸಿಕ್ಸ್"],
        ["ಏಳು", "ಸೆವೆನ್", "ಸೆವನ್"],
        ["ಎಂಟು", "ಎಯ್ಟ್", "ಏಟ್"],
        ["ಒಂಬತ್ತು", "ಒಂಭತ್ತು", "ನೈನ್"],
    ],
    "ta": [
        ["பூஜ்ஜியம்", "பூஜ்யம்", "சைபர்", "ஜீரோ"],
        ["ஒன்று", "ஒண்ணு", "ஒன்னு", "ஒன்"],
        ["இரண்டு", "ரெண்டு", "டூ"],
        ["மூன்று", "மூணு", "த்ரீ"],
        ["நான்கு", "நாலு", "ஃபோர்"],
        ["ஐந்து", "அஞ்சு", "ஃபைவ்"],
        ["ஆறு", "சிக்ஸ்"],
        ["ஏழு", "செவன்"],
        ["எட்டு", "எயிட்"],
        ["ஒன்பது", "ஒம்பது", "நைன்"],
    ],
    "te": [
        ["సున్నా", "సున్న", "జీరో"],
        ["ఒకటి", "వన్"],
        ["రెండు", "టూ"],
        ["మూడు", "త్రీ"],
        ["నాలుగు", "ఫోర్"],
        ["ఐదు", "అయిదు", "ఫైవ్"],
        ["ఆరు", "సిక్స్"],
        ["ఏడు", "సెవెన్"],
        ["ఎనిమిది", "ఎయిట్"],
        ["తొమ్మిది", "నైన్"],
    ],
    "ml": [
        ["പൂജ്യം", "സീറോ"],
        ["ഒന്ന്", "വൺ"],
        ["രണ്ട്", "ടു"],
        ["മൂന്ന്", "ത്രീ"],
        ["നാല്", "ഫോർ"],
        ["അഞ്ച്", "ഫൈവ്"],
        ["ആറ്", "സിക്സ്"],
        ["ഏഴ്", "സെവൻ"],
        ["എട്ട്", "എയ്റ്റ്"],
        ["ഒൻപത്", "ഒമ്പത്", "നൈൻ"],
    ],
    "bn": [
        ["শূন্য", "শুন্য", "জিরো"],
        ["এক", "ওয়ান"],
        ["দুই", "দু", "টু"],
        ["তিন", "থ্রি"],
        ["চার", "ফোর"],
        ["পাঁচ", "পাচ", "ফাইভ"],
        ["ছয়", "ছয়", "ছ", "সিক্স"],
        ["সাত", "সেভেন"],
        ["আট", "এইট"],
        ["নয়", "নয়", "নাইন"],
    ],
    "gu": [
        ["શૂન્ય", "ઝીરો"],
        ["એક", "વન"],
        ["બે", "ટુ"],
        ["ત્રણ", "થ્રી"],
        ["ચાર", "ફોર"],
        ["પાંચ", "ફાઇવ"],
        ["છ", "સિક્સ"],
        ["સાત", "સેવન"],
        ["આઠ", "એઇટ"],
        ["નવ", "નાઇન"],
    ],
    "pa": [
        ["ਸਿਫ਼ਰ", "ਸਿਫਰ", "ਜ਼ੀਰੋ", "ਜੀਰੋ"],
        ["ਇੱਕ", "ਇਕ", "ਵਨ"],
        ["ਦੋ", "ਟੂ"],
        ["ਤਿੰਨ", "ਥ੍ਰੀ"],
        ["ਚਾਰ", "ਫੋਰ"],
        ["ਪੰਜ", "ਫਾਈਵ"],
        ["ਛੇ", "ਸਿਕਸ"],
        ["ਸੱਤ", "ਸੇਵਨ"],
        ["ਅੱਠ", "ਏਟ"],
        ["ਨੌਂ", "ਨੌ", "ਨਾਈਨ"],
    ],
}

_DIGITS_ROMAN_ALWAYS: list[list[str]] = [
    ["zero", "zeero", "jero", "shunya", "shoonya", "sunya", "shunye"],
    ["one", "won", "ek", "ekk"],
    ["two", "too"],
    ["three", "tree", "teen", "tin"],
    ["four", "fore", "char", "chaar"],
    ["five", "faiv", "paanch", "panch", "paach", "pach"],
    ["six", "siks", "chhe", "chhah", "chah", "chhey", "cheh"],
    ["seven", "sevan", "saat", "sat"],
    ["eight", "ate", "aath", "aat"],
    ["nine", "nain", "nau", "nao"],
]

# Romanised words that clash with common words; only active for that session language.
_DIGITS_ROMAN_LANG: dict[str, list[list[str]]] = {
    "hi": [[], [], ["do", "dho"], [], [], [], ["che"], [], [], []],
    "mr": [[], [], ["don"], [], [], [], ["saha"], [], [], ["nau"]],
    "gu": [[], [], ["be"], ["tran", "tren"], [], [], ["chha"], [], [], ["nav"]],
    "pa": [[], ["ikk", "ik"], ["do"], ["tinn"], [], ["panj"], ["chhe"], ["satt"], ["atth"], ["naun"]],
    "bn": [["shunno"], [], ["dui"], [], [], [], ["chhoy", "choy"], [], [], ["noy"]],
    "kn": [["sonne"], ["ondu"], ["eradu", "yeradu"], ["mooru", "muru"], ["naalku", "nalku"], ["aidu", "aydu"], ["aaru"], ["elu", "yelu"], ["entu", "yentu"], ["ombattu", "ombhattu"]],
    "ta": [["poojiyam", "pujyam"], ["onnu", "ondru"], ["rendu", "irandu"], ["moonu", "moondru"], ["naalu", "nangu"], ["anju", "ainthu"], ["aaru"], ["ezhu", "elu"], ["ettu"], ["onbadhu", "ombadhu"]],
    "te": [["sunna"], ["okati"], ["rendu"], ["moodu", "mudu"], ["naalugu", "nalugu"], ["aidu", "ayidu"], ["aaru"], ["edu", "yedu"], ["enimidi"], ["tommidi"]],
    "ml": [["poojyam"], ["onnu"], ["randu"], ["moonnu"], ["naalu"], ["anchu"], ["aaru"], ["ezhu"], ["ettu"], ["onpathu", "ombathu"]],
}

# ---------------------------------------------------------------- teens / tens / magnitudes
_NUMBERS_EXTRA: dict[int, list[str]] = {
    10: ["ten", "das", "दस"],
    11: ["eleven", "gyarah", "gyara", "ग्यारह"],
    12: ["twelve", "barah", "bara", "बारह"],
    13: ["thirteen", "terah", "तेरह"],
    14: ["fourteen", "chaudah", "चौदह"],
    15: ["fifteen", "pandrah", "पंद्रह", "पन्द्रह"],
    16: ["sixteen", "solah", "सोलह"],
    17: ["seventeen", "satrah", "सत्रह"],
    18: ["eighteen", "atharah", "athara", "अठारह"],
    19: ["nineteen", "unnis", "उन्नीस"],
    20: ["twenty", "bees", "बीस"],
    30: ["thirty", "tees", "तीस"],
    40: ["forty", "fourty", "chalis", "chaalis", "चालीस"],
    50: ["fifty", "pachas", "pachaas", "पचास"],
    60: ["sixty", "saath", "साठ"],
    70: ["seventy", "sattar", "सत्तर"],
    80: ["eighty", "assi", "अस्सी"],
    90: ["ninety", "nabbe", "नब्बे"],
}
_MAGNITUDES: dict[int, list[str]] = {
    100: ["hundred", "sau", "सौ"],
    1000: ["thousand", "hazaar", "hazar", "हज़ार", "हजार"],
}

MULTIPLIERS: dict[str, int] = {
    **{key(w): 2 for w in ["double", "dabal", "dable", "dubble", "डबल", "ಡಬಲ್", "டபுள்", "డబుల్", "ডাবল", "ડબલ", "ਡਬਲ", "ഡബിൾ"]},
    **{key(w): 3 for w in ["triple", "tripal", "tripple", "ट्रिपल", "ಟ್ರಿಪಲ್", "ட்ரிபிள்", "ట్రిపుల్", "ট্রিপল", "ટ્રિપલ", "ਟ੍ਰਿਪਲ", "ട്രിപ്പിൾ"]},
}

# ---------------------------------------------------------------- letter names
_LETTERS_ROMAN: dict[str, list[str]] = {
    "A": ["a", "ay", "ei", "aye"],
    "B": ["b", "bee", "bi"],
    "C": ["c", "see", "cee", "sea", "si"],
    "D": ["d", "dee", "di"],
    "E": ["e", "ee"],
    "F": ["f", "ef", "eff"],
    "G": ["g", "gee"],
    "H": ["h", "aitch", "ech", "edge", "etch", "haich"],
    "I": ["i", "eye", "aai"],
    "J": ["j", "jay", "jey"],
    "K": ["k", "kay", "kei"],
    "L": ["l", "el", "ell"],
    "M": ["m", "em"],
    "N": ["n", "en"],
    "O": ["o"],
    "P": ["p", "pee", "pi"],
    "Q": ["q", "queue", "cue", "kyu", "kyoo"],
    "R": ["r", "ar", "are", "aar"],
    "S": ["s", "es", "ess"],
    "T": ["t", "tee", "ti"],
    "U": ["u", "you", "yu"],
    "V": ["v", "vee", "vi"],
    "W": ["w", "dubya", "doubleyou", "dabalyu"],
    "X": ["x", "ex", "eks", "ax"],
    "Y": ["y", "why", "wai", "vai"],
    "Z": ["z", "zed", "zee", "jed"],
}

_NATO: dict[str, str] = {
    "alpha": "A", "alfa": "A", "bravo": "B", "charlie": "C", "delta": "D", "echo": "E",
    "foxtrot": "F", "golf": "G", "juliet": "J", "juliett": "J", "kilo": "K",
    "lima": "L", "mike": "M", "november": "N", "oscar": "O", "papa": "P", "quebec": "Q",
    "romeo": "R", "sierra": "S", "tango": "T", "uniform": "U", "victor": "V",
    "whiskey": "W", "whisky": "W", "xray": "X", "x-ray": "X", "yankee": "Y", "zulu": "Z",
}

_LETTERS_NATIVE: dict[str, list[str]] = {
    # Devanagari (Hindi / Marathi)
    "A": ["ए", "ऐ", "ಎ", "ஏ", "ఏ", "എ", "এ", "એ", "ਏ"],
    "B": ["बी", "ಬಿ", "ಬೀ", "பி", "బీ", "బి", "ബി", "বি", "બી", "ਬੀ"],
    "C": ["सी", "ಸಿ", "ಸೀ", "சி", "సీ", "సి", "സി", "সি", "સી", "ਸੀ"],
    "D": ["डी", "ಡಿ", "ಡೀ", "డీ", "డి", "ഡി", "ডি", "ડી", "ਡੀ"],
    "E": ["ई", "ಇ", "ಈ", "ஈ", "ఈ", "ഇ", "ই", "ઈ", "ਈ"],
    "F": ["एफ", "एफ़", "ಎಫ್", "எஃப்", "ఎఫ్", "എഫ്", "এফ", "એફ", "ਐਫ", "ਐੱਫ"],
    "G": ["जी", "ಜಿ", "ಜೀ", "ஜி", "జీ", "ജി", "জি", "જી", "ਜੀ"],
    "H": ["एच", "ऐच", "ಎಚ್", "ಹೆಚ್", "எச்", "ஹெச்", "హెచ్", "എച്ച്", "এইচ", "એચ", "ਐਚ"],
    "I": ["आई", "ಐ", "ஐ", "ఐ", "ഐ", "আই", "આઈ", "ਆਈ"],
    "J": ["जे", "ಜೆ", "ಜೇ", "ஜே", "జే", "ജെ", "জে", "જે", "ਜੇ"],
    "K": ["के", "ಕೆ", "ಕೇ", "கே", "కే", "കെ", "কে", "કે", "ਕੇ"],
    "L": ["एल", "ಎಲ್", "எல்", "ఎల్", "എൽ", "এল", "એલ", "ਐਲ"],
    "M": ["एम", "ऍम", "ಎಂ", "ಎಮ್", "எம்", "ఎం", "ఎమ్", "എം", "এম", "એમ", "ਐਮ"],
    "N": ["एन", "ಎನ್", "என்", "ఎన్", "എൻ", "এন", "એન", "ਐਨ"],
    "O": ["ओ", "ಒ", "ಓ", "ஓ", "ఓ", "ഒ", "ઓ", "ਓ"],
    "P": ["पी", "ಪಿ", "ಪೀ", "பீ", "పీ", "పి", "പി", "পি", "પી", "ਪੀ"],
    "Q": ["क्यू", "ಕ್ಯೂ", "க்யூ", "క్యూ", "ക്യു", "কিউ", "ક્યૂ", "ਕਿਊ"],
    "R": ["आर", "ಆರ್", "ஆர்", "ఆర్", "ആർ", "আর", "આર", "ਆਰ"],
    "S": ["एस", "ಎಸ್", "எஸ்", "ఎస్", "എസ്", "এস", "એસ", "ਐਸ"],
    "T": ["टी", "ಟಿ", "ಟೀ", "டீ", "டி", "టీ", "టి", "ടി", "টি", "ટી", "ਟੀ"],
    "U": ["यू", "ಯು", "ಯೂ", "யூ", "యూ", "യു", "ইউ", "યુ", "ਯੂ"],
    "V": ["वी", "ವಿ", "ವೀ", "வி", "వీ", "വി", "ভি", "વી", "ਵੀ"],
    "W": ["डब्ल्यू", "डबल्यू", "ಡಬ್ಲ್ಯೂ", "டபிள்யூ", "డబ్ల్యూ", "ഡബ്ല്യു", "ডাবলিউ", "ડબલ્યુ", "ਡਬਲਯੂ"],
    "X": ["एक्स", "ಎಕ್ಸ್", "எக்ஸ்", "ఎక్స్", "എക്സ്", "এক্স", "એક્સ", "ਐਕਸ"],
    "Y": ["वाई", "वाय", "ವೈ", "ஒய்", "వై", "വൈ", "ওয়াই", "વાય", "ਵਾਈ"],
    "Z": ["ज़ेड", "जेड", "ज़ी", "ಜೆಡ್", "ಝೆಡ್", "இசட்", "జెడ్", "ഇസഡ്", "জেড", "ઝેડ", "ਜ਼ੈੱਡ", "ਜ਼ੈਡ"],
}

# Connectors used when spelling with a word: "M for Mango", "M as in Mike", "M se Mango"
SPELL_CONNECTORS = [key(w) for w in ["for", "as", "se", "jaise", "matlab", "फॉर", "फोर", "से", "जैसे", "ಫಾರ್", "ஃபார்", "ఫర్", "ফর"]]

# Filler words dropped from ID utterances (only matters for short Latin tokens; longer unknown words are dropped anyway)
STOPWORDS = {key(w) for w in """
my the is it its it's and of so um uh umm hmm ok okay please number no. num policy vehicle registration reg
car bike scooter scooty plate gaadi gadi gaddi mera meri mere hamara ka ki ke hai hain he h ye yeh wo woh
toh to aur bhi haan han ha ji jee accha acha theek thik sir madam mam bolta bolti bol raha rahi hoon hu hun
main mai me am was that this there here then what number's nambar namber hai. likh likho likhiye note karo kar
jo tha thi the ok. right yeah yes yep yup na nahin nahi nai not wrong galat sahi correct
मेरा मेरी मेरे हमारा का की के है हैं नंबर नम्बर पॉलिसी पालिसी गाड़ी गाडी व्हीकल ये यह वो तो और भी हाँ हां जी अच्छा ठीक
बोल रहा रही हूँ हूं हु नहीं नही गलत सही
""".split()}

NEGATION_WORDS = [key(w) for w in [
    "nahi", "nahin", "nai", "nahi.", "not", "no", "galat", "wrong", "instead",
    "नहीं", "नही", "नाही", "गलत", "ग़लत",
    "ಅಲ್ಲ", "ಇಲ್ಲ", "ತಪ್ಪು", "இல்லை", "அல்ல", "தப்பு", "తప్పు", "కాదు", "లేదు",
    "না", "নয়", "ভুল", "નહીં", "ના", "ખોટું", "ਨਹੀਂ", "ਗਲਤ", "അല്ല", "ഇല്ല", "തെറ്റ്",
]]


def _build() -> tuple[dict[str, str], dict[str, dict[str, str]], dict[str, int], dict[str, int], dict[str, str]]:
    native_digits: dict[str, str] = {}
    for table in _DIGITS_NATIVE.values():
        for d, words in enumerate(table):
            for w in words:
                native_digits[key(w)] = str(d)
    for d, words in enumerate(_DIGITS_ROMAN_ALWAYS):
        for w in words:
            native_digits[key(w)] = str(d)

    lang_digits: dict[str, dict[str, str]] = {}
    for lang, table in _DIGITS_ROMAN_LANG.items():
        m: dict[str, str] = {}
        for d, words in enumerate(table):
            for w in words:
                m[key(w)] = str(d)
        lang_digits[lang] = m

    numbers: dict[str, int] = {}
    for v, words in _NUMBERS_EXTRA.items():
        for w in words:
            numbers[key(w)] = v
    mags: dict[str, int] = {}
    for v, words in _MAGNITUDES.items():
        for w in words:
            mags[key(w)] = v

    letters: dict[str, str] = {}
    for L, words in _LETTERS_ROMAN.items():
        for w in words:
            letters[key(w)] = L
    for L, words in _LETTERS_NATIVE.items():
        for w in words:
            letters[key(w)] = L
    for w, L in _NATO.items():
        letters[key(w)] = L
    return native_digits, lang_digits, numbers, mags, letters


DIGIT_WORDS, LANG_DIGIT_WORDS, NUMBER_WORDS, MAGNITUDE_WORDS, LETTER_WORDS = _build()


def digit_words_for(lang: str | None) -> dict[str, str]:
    m = dict(DIGIT_WORDS)
    if lang:
        m.update(LANG_DIGIT_WORDS.get(lang, {}))
    # Hindi roman extras are useful for Hinglish callers in any session
    m.update(LANG_DIGIT_WORDS["hi"] if lang in (None, "hi", "en") else {})
    return m


# Spoken names used in read-back (English, universally understood for IDs in India)
DIGIT_SPEECH = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]

# Indian state / UT registration codes (incl. legacy OR, UA and new TG)
STATE_CODES = {
    "AN", "AP", "AR", "AS", "BR", "CG", "CH", "DD", "DL", "DN", "GA", "GJ", "HP", "HR", "JH", "JK",
    "KA", "KL", "LA", "LD", "MH", "ML", "MN", "MP", "MZ", "NL", "OD", "OR", "PB", "PY", "RJ", "SK",
    "TN", "TR", "TS", "TG", "UK", "UA", "UP", "WB",
}
