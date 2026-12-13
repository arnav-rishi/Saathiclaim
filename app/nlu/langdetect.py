"""Cheap language detection for typed input / fallback (STT gives detected_language_code when live)."""
from __future__ import annotations

from .textutil import tokenize

LANGS = ["hi", "en", "kn", "ta", "te", "ml", "mr", "bn", "gu", "pa"]
LANG_NAMES = {
    "hi": "Hindi", "en": "English", "kn": "Kannada", "ta": "Tamil", "te": "Telugu",
    "ml": "Malayalam", "mr": "Marathi", "bn": "Bengali", "gu": "Gujarati", "pa": "Punjabi",
}

_SCRIPTS = [
    ("kn", 0x0C80, 0x0CFF), ("ta", 0x0B80, 0x0BFF), ("te", 0x0C00, 0x0C7F), ("ml", 0x0D00, 0x0D7F),
    ("bn", 0x0980, 0x09FF), ("gu", 0x0A80, 0x0AFF), ("pa", 0x0A00, 0x0A7F), ("deva", 0x0900, 0x097F),
]
_MARATHI_MARKERS = {"आहे", "नाही", "माझी", "माझा", "मला", "झाला", "झाली", "काल", "आज", "होते", "आणि", "पण", "गाडी", "आहेत", "केले"}
_HINGLISH_MARKERS = {
    "hai", "hain", "nahi", "nahin", "mera", "meri", "mere", "kya", "kal", "aaj", "gaadi", "gadi", "haan", "ji", "ka", "ki", "ke",
    "ko", "lagi", "hua", "hui", "toot", "tut", "gaya", "gayi", "pe", "par", "mein", "se", "bhai", "chot", "kisi", "koi", "baje", "raat",
    "subah", "shaam", "accha", "theek", "sahi", "galat", "bolta", "hoon", "aur", "bhi", "wala", "wali",
}


def detect(text: str) -> str | None:
    counts: dict[str, int] = {}
    latin = 0
    for ch in text:
        cp = ord(ch)
        if ch.isascii() and ch.isalpha():
            latin += 1
            continue
        for lang, lo, hi in _SCRIPTS:
            if lo <= cp <= hi:
                counts[lang] = counts.get(lang, 0) + 1
                break
    if counts:
        lang = max(counts, key=lambda k: counts[k])
        if lang == "deva":
            toks = set(tokenize(text))
            return "mr" if len(toks & _MARATHI_MARKERS) >= 2 or (toks & {"आहे", "नाही", "झाला", "झाली"}) else "hi"
        return lang
    if latin:
        toks = tokenize(text)
        if not toks:
            return None
        hits = sum(1 for t in toks if t in _HINGLISH_MARKERS)
        if hits >= 2 or (hits >= 1 and len(toks) <= 3):
            return "hi"
        return "en"
    return None


def to_bcp47(lang: str) -> str:
    return f"{lang}-IN"


def from_bcp47(code: str | None) -> str | None:
    if not code:
        return None
    c = code.split("-")[0].lower()
    return c if c in LANGS else None
