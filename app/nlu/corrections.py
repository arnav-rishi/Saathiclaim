"""Segment-level corrections for IDs.

Supported (any order, Hindi/English and native negation words):
  "nahi, MX nahi, MK"           replace segment MX with MK
  "it's MK, not MX" / "not MX, MK"
  "MX ki jagah MK" / "MK instead of MX"
  "last ka number 7 hai"        position-based (last/first/second/... digit/letter)
  "last two digits 21"
  "series MK hai" / "state code TN"  segment by name
  "phir se bolta hoon"          restart the field
  full new value                replace everything
  bare fragment "MK"            replaces the one segment it is confusable with
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import intents
from .lexicon import NEGATION_WORDS
from .normalizer import normalize_id
from .registry import weighted_distance
from .textutil import clean, contains_any, tokenize
from .validators import extract_vehicle, parse_vehicle, segment_policy, segment_vehicle


@dataclass
class Correction:
    kind: str                 # none | no_detail | restart | replace | full
    new_value: str = ""
    old_part: str = ""
    new_part: str = ""


INSTEAD_OF = ["ki jagah", "ke jagah", "ke badle", "ki bajaye", "की जगह", "के बदले", "instead of", "in place of", "rather than"]
ORDINALS: dict[str, object] = {
    "last": "last", "aakhri": "last", "akhri": "last", "aakhiri": "last", "antim": "last", "end": "last", "ending": "last", "final": "last",
    "आखिरी": "last", "आख़िरी": "last", "अंतिम": "last", "ಕೊನೆಯ": "last", "கடைசி": "last", "చివరి": "last", "শেষ": "last", "છેલ્લો": "last", "ਆਖਰੀ": "last", "അവസാന": "last", "शेवटचा": "last",
    "first": "first", "pehla": "first", "pehli": "first", "pahla": "first", "starting": "first", "shuru": "first", "पहला": "first", "पहली": "first", "ಮೊದಲ": "first", "முதல்": "first", "మొదటి": "first", "প্রথম": "first", "પહેલો": "first", "ਪਹਿਲਾ": "first", "ആദ്യ": "first", "पहिला": "first",
    "second": 2, "doosra": 2, "dusra": 2, "doosri": 2, "dusri": 2, "दूसरा": 2, "दूसरी": 2, "ಎರಡನೇ": 2, "இரண்டாவது": 2, "రెండవ": 2, "দ্বিতীয়": 2,
    "third": 3, "teesra": 3, "tisra": 3, "teesri": 3, "तीसरा": 3, "तीसरी": 3, "ಮೂರನೇ": 3, "மூன்றாவது": 3, "మూడవ": 3, "তৃতীয়": 3,
    "fourth": 4, "chautha": 4, "chauthi": 4, "चौथा": 4, "चौथी": 4,
    "fifth": 5, "paanchwa": 5, "paanchva": 5, "पांचवा": 5, "पाँचवां": 5,
    "sixth": 6, "chhatha": 6, "छठा": 6, "seventh": 7, "saatwa": 7, "सातवां": 7, "eighth": 8, "aathwa": 8, "आठवां": 8,
}
COUNT_WORDS = {"two": 2, "2": 2, "do": 2, "दो": 2, "three": 3, "3": 3, "teen": 3, "तीन": 3, "four": 4, "4": 4, "char": 4, "chaar": 4, "चार": 4}
LETTER_Q = ["letter", "letters", "akshar", "alphabet", "अक्षर", "लेटर", "ಅಕ್ಷರ", "எழுத்து", "అక్షరం"]
DIGIT_Q = ["digit", "digits", "ank", "ankh", "अंक", "डिजिट", "ಅಂಕೆ", "இலக்கம்", "అంకె"]
SEGMENT_NAMES_VEHICLE = {
    0: ["state code", "state", "rajya", "राज्य", "स्टेट", "ರಾಜ್ಯ", "மாநிலம்", "రాష్ట్రం"],
    1: ["district", "rto", "rto code", "zila", "jila", "जिला", "ज़िला", "डिस्ट्रिक्ट", "ಜಿಲ್ಲೆ", "மாவட்டம்", "జిల్లా"],
    2: ["series", "सीरीज", "सीरीज़", "ಸೀರೀಸ್", "சீரிஸ்", "సిరీస్"],
}
_SPLITTERS = {"but", "its", "it's", "itis", "should", "balki", "actually", "lekin", "par", "बल्कि", "लेकिन"}
_FILLER = {"number", "digit", "digits", "letter", "letters", "character", "char", "wala", "wali", "hai", "is", "should", "be", "ka", "ki", "ke", "the", "it", "its", "it's"}


def _norm(tokens: list[str], lang: str | None) -> str:
    return normalize_id(" ".join(t for t in tokens if t != ","), lang).text


def _segments(field: str, value: str) -> list[str]:
    return segment_vehicle(value) if field == "vehicle" else segment_policy(value)


def _spans(segs: list[str]) -> list[tuple[int, int]]:
    out, pos = [], 0
    for s in segs:
        out.append((pos, pos + len(s)))
        pos += len(s)
    return out


def locate_q(current: str, segs: list[str], x: str) -> tuple[tuple[int, int], float] | None:
    """Find x in the current value. Returns (span, quality); quality 3 exact segment, 2 unique substring, 1 confusable."""
    if not x:
        return None
    spans = _spans(segs)
    exact = [sp for sp, s in zip(spans, segs) if s == x]
    if len(exact) == 1:
        return exact[0], 3.0
    occ = [m.start() for m in re.finditer(f"(?={re.escape(x)})", current)]
    if len(occ) == 1:
        return (occ[0], occ[0] + len(x)), 2.0
    conf = [sp for sp, s in zip(spans, segs) if len(s) == len(x) and weighted_distance(s, x) <= 1.0]
    if len(conf) == 1:
        return conf[0], 1.0
    windows = [(i, i + len(x)) for i in range(len(current) - len(x) + 1) if weighted_distance(current[i:i + len(x)], x) <= 0.5]
    if len(windows) == 1:
        return windows[0], 0.5
    return None


def locate(current: str, segs: list[str], x: str) -> tuple[int, int] | None:
    r = locate_q(current, segs, x)
    return r[0] if r else None


def _finish(field: str, value: str) -> str:
    if field == "vehicle":
        p = parse_vehicle(value)
        return p.value if p else value
    return value


def _replace(field: str, current: str, span: tuple[int, int], y: str) -> str:
    return _finish(field, current[: span[0]] + y + current[span[1]:])


def _full_value(field: str, text: str, lang: str | None, current: str) -> str | None:
    stream = normalize_id(text, lang).text
    if field == "vehicle":
        p = extract_vehicle(stream)
        if p and p.state_valid and len(p.value) >= 7 and p.value != current:
            return p.value
        return None
    if 6 <= len(stream) <= 20 and stream != current:
        return stream
    return None


def parse_correction(field: str, current: str, text: str, lang: str | None = None) -> Correction:
    t = clean(text)
    toks = tokenize(text, keep_commas=True)
    segs = _segments(field, current)

    # 1. restart the field
    if intents.is_restart(text):
        full = _full_value(field, text, lang, current)
        return Correction("full", full) if full else Correction("restart")

    # 2. "X ki jagah Y" / "Y instead of X"
    for phrase in INSTEAD_OF:
        if contains_any(t, [phrase]):
            left, _, right = t.partition(clean(phrase))
            a, b = _norm(tokenize(left), lang), _norm(tokenize(right), lang)
            if a and b:
                # Hindi: "<old> ki jagah <new>" ; English: "<new> instead of <old>"
                old, new = (b, a) if clean(phrase) in ("instead of", "in place of", "rather than") else (a, b)
                sp = locate(current, segs, old)
                if sp:
                    return Correction("replace", _replace(field, current, sp, new), old, new)

    # 3. negation splits: "X nahi Y", "not X, Y", "Y, not X"
    neg_idx = [i for i, tk in enumerate(toks) if tk in NEGATION_WORDS]
    for k in neg_idx:
        left, right = toks[:k], toks[k + 1:]
        a = _norm(left, lang)
        # English order "not X, Y": split right part at first comma/splitter
        cut = next((i for i, tk in enumerate(right) if tk == "," or tk in _SPLITTERS), None)
        candidates: list[tuple[str, str]] = []
        b_all = _norm(right, lang)
        if a and b_all:
            candidates.append((a, b_all))   # Hindi: X nahi Y
            candidates.append((b_all, a))   # English: Y, not X
        if cut is not None:
            x, y = _norm(right[:cut], lang), _norm(right[cut + 1:], lang)
            if x and y:
                candidates.append((x, y))
        best = None
        for old, new in candidates:
            if old == new:
                continue
            found = locate_q(current, segs, old)
            if not found:
                continue
            sp, q = found
            if current[sp[0]:sp[1]] == new:
                continue  # would be a no-op: this is the wrong reading of the sentence
            if best is None or q > best[0]:
                best = (q, sp, old, new)
        if best:
            _, sp, old, new = best
            return Correction("replace", _replace(field, current, sp, new), old, new)
        # unsplittable "not MXMK": try every split point of the right side
        if not a and b_all and cut is None:
            for i in range(1, len(b_all)):
                old, new = b_all[:i], b_all[i:]
                sp = locate(current, segs, old)
                if sp and len(old) == len(new):
                    return Correction("replace", _replace(field, current, sp, new), old, new)

    # 4. position based
    pos = _position_correction(field, current, t, toks, lang)
    if pos:
        return pos

    # 5. named segment (vehicle)
    if field == "vehicle":
        for idx, names in SEGMENT_NAMES_VEHICLE.items():
            if contains_any(t, names) and idx < len(segs):
                rest = t
                for n in sorted(names, key=len, reverse=True):
                    rest = rest.replace(clean(n), " ")
                y = _norm(tokenize(rest), lang)
                if y:
                    sp = _spans(segs)[idx]
                    return Correction("replace", _replace(field, current, sp, y), segs[idx], y)

    # 6. full replacement
    full = _full_value(field, text, lang, current)
    if full:
        return Correction("full", full)

    # 7. bare fragment that is confusable with exactly one segment ("MK hai")
    frag = normalize_id(text, lang).text
    if frag and len(frag) <= 4:
        spans = _spans(segs)
        cands = [i for i, s in enumerate(segs) if len(s) == len(frag) and s != frag and weighted_distance(s, frag) <= 1.0]
        if len(cands) == 1:
            i = cands[0]
            return Correction("replace", _replace(field, current, spans[i], frag), segs[i], frag)

    if neg_idx or intents.yes_no(text) == "no":
        return Correction("no_detail")
    return Correction("none")


_COUNT_RX = re.compile(r"(last|aakhri|akhri|first|pehle|pehla|starting|आखिरी|पहले)\s+(two|three|four|2|3|4|do|teen|chaar|char|दो|तीन|चार)\b")


def _position_correction(field: str, current: str, t: str, toks: list[str], lang: str | None) -> Correction | None:
    which = None
    for tk in toks:
        if tk in ORDINALS:
            which = ORDINALS[tk]
            break
    if which is None:
        return None
    count = None
    m = _COUNT_RX.search(t)
    rest_text = t
    if m:
        count = COUNT_WORDS.get(m.group(2))
        rest_text = t[: m.start()] + " " + t[m.end():]
    rest = [tk for tk in tokenize(rest_text) if tk not in ORDINALS and tk not in _FILLER]
    y = normalize_id(" ".join(rest), lang).text
    if not y:
        return None
    letter_q = contains_any(t, LETTER_Q)
    digit_q = contains_any(t, DIGIT_Q)
    if letter_q:
        idxs = [i for i, c in enumerate(current) if c.isalpha()]
    elif digit_q:
        idxs = [i for i, c in enumerate(current) if c.isdigit()]
    else:
        idxs = list(range(len(current)))
    if not idxs:
        return None
    n = count or len(y)
    if which == "last":
        chosen = idxs[-n:]
    elif which == "first":
        chosen = idxs[:n]
    else:
        k = int(which) - 1  # type: ignore[arg-type]
        if k >= len(idxs):
            return None
        chosen = idxs[k:k + n]
    if len(chosen) != len(y):
        if len(y) == 1 and chosen:
            chosen = chosen[:1] if which != "last" else chosen[-1:]
        else:
            return None
    chars = list(current)
    old = "".join(chars[i] for i in chosen)
    for i, c in zip(chosen, y):
        chars[i] = c
    return Correction("replace", _finish(field, "".join(chars)), old, y)
