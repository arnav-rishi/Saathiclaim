"""Rule-based intents (multilingual). Evon is used only when these are inconclusive."""
from __future__ import annotations

from .textutil import clean, contains_any, tokenize

YES = [
    "yes", "yeah", "yep", "yup", "yes it is", "correct", "right", "that's right", "thats right", "sure", "ok", "okay", "confirm", "confirmed", "perfect", "exactly", "absolutely",
    "haan", "han", "haa", "ha", "haanji", "haan ji", "ji haan", "ji", "sahi", "sahi hai", "bilkul", "theek hai", "thik hai", "theek", "thik", "hanji", "ho", "hoy",
    "हाँ", "हां", "हा", "जी", "जी हाँ", "सही", "सही है", "बिल्कुल", "ठीक है", "हो", "होय", "बरोबर",
    "ಹೌದು", "ಹೌದ್", "ಸರಿ", "ಸರಿ ಇದೆ", "ಓಕೆ",
    "ஆம்", "ஆமா", "ஆமாம்", "சரி", "சரிதான்", "ஓகே",
    "అవును", "సరే", "సరైనది", "కరెక్ట్", "ఓకే",
    "হ্যাঁ", "হ্যা", "ঠিক", "ঠিক আছে", "সঠিক",
    "હા", "હાં", "બરાબર", "સાચું",
    "ਹਾਂ", "ਹਾਂਜੀ", "ਠੀਕ", "ਸਹੀ",
    "അതെ", "ശരി", "ഉവ്വ്",
]
NO = [
    "no", "nope", "nah", "not", "wrong", "incorrect", "not correct", "that's wrong", "negative",
    "nahi", "nahin", "nai", "na", "galat", "nahi hai", "sahi nahi",
    "नहीं", "नही", "ना", "न", "गलत", "ग़लत", "नाही", "चूक",
    "ಇಲ್ಲ", "ಅಲ್ಲ", "ತಪ್ಪು",
    "இல்லை", "இல்ல", "அல்ல", "தப்பு", "தவறு",
    "కాదు", "లేదు", "తప్పు",
    "না", "নয়", "ভুল",
    "ના", "નહીં", "ખોટું",
    "ਨਹੀਂ", "ਨਹੀ", "ਗਲਤ",
    "ഇല്ല", "അല്ല", "തെറ്റ്",
]
REPEAT = [
    "repeat", "say again", "say that again", "come again", "pardon", "sorry what", "what did you say", "once more", "again please", "didn't get", "didnt get", "didn't hear",
    "phir se boliye", "phir se bolo", "fir se boliye", "fir se bolo", "dobara boliye", "dobara bolo", "kya bola", "kya kaha", "samjha nahi", "samajh nahi aaya", "sunai nahi diya", "ek baar aur",
    "फिर से बोलिए", "फिर से बोलो", "दोबारा बोलिए", "क्या बोला", "क्या कहा", "समझ नहीं आया", "सुनाई नहीं दिया",
    "ಮತ್ತೆ ಹೇಳಿ", "ಇನ್ನೊಮ್ಮೆ ಹೇಳಿ", "ಮತ್ತೊಮ್ಮೆ", "திரும்ப சொல்லுங்க", "மறுபடியும் சொல்லுங்கள்", "మళ్ళీ చెప్పండి", "আবার বলুন", "ફરીથી બોલો", "ਦੁਬਾਰਾ ਬੋਲੋ", "വീണ്ടും പറയൂ", "पुन्हा सांगा",
]
RESTART_FIELD = [
    "phir se bolta", "phir se bolti", "fir se bolta", "fir se bolti", "dobara bolta", "dobara bolti", "phir se batata", "phir se batati", "shuru se", "starting se",
    "let me say again", "let me repeat", "let me say it again", "start over", "from the start", "from the beginning", "restart", "i'll say again", "i will say again", "i'll repeat",
    "फिर से बोलता", "फिर से बोलती", "दोबारा बोलता", "दोबारा बोलती", "शुरू से",
    "ಮತ್ತೆ ಹೇಳುತ್ತೇನೆ", "மறுபடியும் சொல்றேன்", "మళ్ళీ చెప్తాను", "আবার বলছি", "ફરીથી કહું", "ਦੁਬਾਰਾ ਦੱਸਦਾ", "വീണ്ടും പറയാം", "पुन्हा सांगतो",
]
OUTCOME = [
    "approve", "approved", "approval", "will i get", "how much", "payout", "pay me", "paid", "money", "compensation", "claim amount", "settlement", "whose fault", "my fault", "his fault", "their fault", "fault", "reject", "rejected", "covered",
    "paisa", "paise", "kitna milega", "milega kya", "kitne paise", "galti kiski", "kiski galti", "meri galti", "pass hoga", "approve hoga", "claim milega", "mil jayega",
    "पैसा", "पैसे", "कितना मिलेगा", "मिलेगा क्या", "गलती किसकी", "किसकी गलती", "मंजूर", "मंज़ूर", "अप्रूव",
    "ಎಷ್ಟು ಹಣ", "ಹಣ ಸಿಗುತ್ತ", "ತಪ್ಪು ಯಾರದು", "எவ்வளவு பணம்", "பணம் கிடைக்கும", "யார் தவறு", "ఎంత డబ్బు", "డబ్బు వస్తుంద", "ఎవరి తప్పు", "কত টাকা", "কার দোষ", "કેટલા પૈસા", "ਕਿੰਨੇ ਪੈਸੇ", "എത്ര പണം",
]
DONT_KNOW = [
    "don't know", "dont know", "do not know", "not sure", "no idea", "can't remember", "cant remember", "don't remember", "didn't see", "didnt see", "skip",
    "pata nahi", "pata nahin", "maloom nahi", "malum nahi", "yaad nahi", "nahi pata", "nahi dekha", "dekha nahi",
    "पता नहीं", "मालूम नहीं", "याद नहीं", "नहीं पता", "नहीं देखा",
    "ಗೊತ್ತಿಲ್ಲ", "ತಿಳಿದಿಲ್ಲ", "தெரியாது", "தெரியல", "తెలియదు", "জানি না", "ખબર નથી", "ਪਤਾ ਨਹੀਂ", "അറിയില്ല", "माहित नाही",
]


def is_yes(text: str) -> bool:
    return yes_no(text) == "yes"


def yes_no(text: str) -> str | None:
    """'yes' | 'no' | None. Short utterances only; long ones carry content and go to other parsers."""
    t = clean(text)
    if not t:
        return None
    toks = tokenize(text)
    y = contains_any(t, YES)
    n = contains_any(t, NO)
    # "sahi nahi" / "not correct" -> no wins
    if n and y:
        return "no"
    if y and len(toks) <= 6:
        return "yes"
    if n and len(toks) <= 4:
        return "no"
    return None


_BARE_REPEAT = {"kya", "kyaa", "what", "huh", "sorry", "pardon", "haan?", "hmm?", "क्या", "जी", "ಏನು", "என்ன", "ఏమిటి", "ఏంటి", "কী", "কি", "શું", "ਕੀ", "എന്ത്", "काय"}


def is_repeat(text: str) -> bool:
    """A request to repeat the question. Only short utterances qualify, so an answer that happens to
    contain 'samajh nahi aaya' (with the actual content) is still processed as an answer."""
    t = clean(text)
    toks = tokenize(text)
    if not toks:
        return False
    if len(toks) <= 2 and all(tk.strip("?") in _BARE_REPEAT for tk in toks):
        return True
    return len(toks) <= 6 and contains_any(t, REPEAT) and not contains_any(t, RESTART_FIELD)


def is_restart(text: str) -> bool:
    return contains_any(clean(text), RESTART_FIELD)


def is_outcome_question(text: str) -> bool:
    t = clean(text)
    return contains_any(t, OUTCOME) and ("?" in text or contains_any(t, [
        "will", "kya", "kitna", "kitne", "how", "whose", "kiski", "kab", "hoga", "milega", "क्या", "कितना", "किसकी",
        "ಎಷ್ಟು", "ಯಾರ", "எவ்வளவு", "யார்", "ఎంత", "ఎవరి", "কত", "কার", "કેટલા", "ਕਿੰਨੇ", "എത്ര", "can", "do i", "is it",
    ]))


def is_dont_know(text: str) -> bool:
    return contains_any(clean(text), DONT_KNOW)
