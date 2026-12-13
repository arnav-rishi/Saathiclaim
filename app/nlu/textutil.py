"""Small text helpers shared by every NLU module.

Python's ``\\w`` does not match Indic combining vowel signs, so we never split
words with regex word classes. We split on whitespace and strip punctuation.
"""
from __future__ import annotations

import re
import unicodedata

# Nukta and zero-width joiners vary between STT outputs; drop them for lookups.
_DROP = dict.fromkeys(map(ord, "़়਼઼଼಼‌‍﻿"), None)

# Punctuation we turn into spaces. Commas are kept as a separate token by tokenize(keep_commas=True).
_PUNCT = set("!\"#$%&'()*+-./:;<=>?@[\\]^_`{|}~“”‘’…–—।॥")


def key(s: str) -> str:
    """Canonical lookup key: NFC, lowercase, nukta/zero-width removed."""
    return unicodedata.normalize("NFC", s).translate(_DROP).lower().strip()


def clean(s: str) -> str:
    return " ".join(key(s).split())


def tokenize(text: str, keep_commas: bool = False) -> list[str]:
    """Split into lowercase-keyed tokens. Optionally keep ',' as its own token."""
    out: list[str] = []
    buf: list[str] = []
    for ch in unicodedata.normalize("NFC", text).replace("'", "").replace("’", ""):
        if ch.isspace():
            if buf:
                out.append("".join(buf))
                buf = []
        elif ch == "," or ch == "،":
            if buf:
                out.append("".join(buf))
                buf = []
            if keep_commas:
                out.append(",")
        elif ch in _PUNCT:
            # keep ':' or '.' inside digit groups (9:40) is handled by datetime module separately
            if buf:
                out.append("".join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        out.append("".join(buf))
    return [key(t) for t in out if key(t)]


def raw_tokens(text: str) -> list[str]:
    """Like tokenize() but preserves the original case (used to spot spelled capitals)."""
    out: list[str] = []
    buf: list[str] = []
    for ch in unicodedata.normalize("NFC", text).replace("'", "").replace("’", ""):
        if ch.isspace() or ch == "," or ch in _PUNCT:
            if buf:
                out.append("".join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        out.append("".join(buf))
    return out


def is_latin(s: str) -> bool:
    return all(("a" <= c.lower() <= "z") or c.isdigit() for c in s)


def _native_hit(text_key: str, pk: str) -> bool:
    """Indic matching: substring (agglutinative suffixes), but very short words (<=2 code points,
    e.g. 'न', 'ना', 'নি') must match a whole token, otherwise 'न' would match inside 'खून'."""
    if len(pk) <= 2:
        return pk in text_key.split()
    return pk in text_key


def contains_any(text_key: str, phrases: list[str]) -> bool:
    """Phrase matching. Latin phrases use word boundaries; Indic phrases use substring (see _native_hit)."""
    padded = f" {text_key} "
    for p in phrases:
        pk = key(p)
        if not pk:
            continue
        if is_latin(pk.replace(" ", "")):
            if re.search(rf"(?<![a-z0-9]){re.escape(pk)}(?![a-z0-9])", padded):
                return True
        elif _native_hit(text_key, pk):
            return True
    return False


def find_any(text_key: str, phrases: list[str]) -> list[tuple[int, str]]:
    """Return (position, phrase) of every phrase occurrence (same matching rules as contains_any)."""
    hits: list[tuple[int, str]] = []
    for p in phrases:
        pk = key(p)
        if not pk:
            continue
        if is_latin(pk.replace(" ", "")):
            for m in re.finditer(rf"(?<![a-z0-9]){re.escape(pk)}(?![a-z0-9])", text_key):
                hits.append((m.start(), p))
        elif len(pk) <= 2:
            pos = 0
            for tok in text_key.split():
                i = text_key.find(tok, pos)
                if tok == pk:
                    hits.append((i, p))
                pos = i + len(tok)
        else:
            start = 0
            while True:
                i = text_key.find(pk, start)
                if i < 0:
                    break
                hits.append((i, p))
                start = i + 1
    return sorted(hits)
