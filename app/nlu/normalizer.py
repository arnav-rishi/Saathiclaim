"""Spoken-form normalizer: what people say -> ID characters.

Examples (all covered by tests):
  "double four"            -> "44"
  "dabal chaar"            -> "44"
  "triple zero"            -> "000"
  "nine oh one"            -> "901"
  "chaar teen do ek"       -> "4321"
  "M for Mango"            -> "M"
  "K A zero five"          -> "KA05"
  "KA05MX4321"             -> "KA05MX4321"
  "के ए शून्य पाँच एम एक्स"  -> "KA05MX"
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from . import lexicon as lx
from .textutil import key, raw_tokens

LETTER_ALIASES_LOWER = set("abcdefghijklmnopqrstuvwxyz")


@dataclass
class Piece:
    token: str
    out: str
    kind: str  # digit | letter | chunk | number | dropped


@dataclass
class NormResult:
    text: str
    pieces: list[Piece] = field(default_factory=list)

    @property
    def has_content(self) -> bool:
        return bool(self.text)


def _native_digit(tok: str) -> str | None:
    """Convert a token made only of (any-script) decimal digits, e.g. '४३' or '೪೩'."""
    if tok and all(unicodedata.category(c) == "Nd" for c in tok):
        return "".join(str(unicodedata.digit(c)) for c in tok)
    return None


def _classify(tok: str, orig: str, digits: dict[str, str]) -> tuple[str, str] | None:
    """Return (kind, chars) for one token, or None if it is not ID material."""
    nd = _native_digit(tok)
    if nd is not None:
        return ("digit", nd)
    if tok in lx.MULTIPLIERS:
        return ("mult", str(lx.MULTIPLIERS[tok]))
    if tok in lx.MAGNITUDE_WORDS:
        return ("mag", str(lx.MAGNITUDE_WORDS[tok]))
    if tok in lx.NUMBER_WORDS:
        return ("number", str(lx.NUMBER_WORDS[tok]))
    if tok == "oh":
        return ("oh", "0")
    if tok in digits:
        return ("digit", digits[tok])
    if tok in lx.LETTER_WORDS and tok not in lx.STOPWORDS:
        return ("letter", lx.LETTER_WORDS[tok])
    if tok.isascii() and tok.isalnum():
        has_digit = any(c.isdigit() for c in tok)
        if has_digit:
            return ("chunk", tok.upper())
        # pure Latin letters
        if orig.isupper() and len(tok) <= 6:
            return ("chunk", tok.upper())
        if tok in lx.STOPWORDS:
            return None
        if len(tok) <= 3:
            return ("chunk", tok.upper())
        return None
    # mixed native-digit + latin, e.g. 'KA०५'
    if any(unicodedata.category(c) == "Nd" for c in tok):
        chars = []
        for c in tok:
            if unicodedata.category(c) == "Nd":
                chars.append(str(unicodedata.digit(c)))
            elif c.isascii() and c.isalpha():
                chars.append(c.upper())
        if chars:
            return ("chunk", "".join(chars))
    return None


def normalize_id(text: str, lang: str | None = None) -> NormResult:
    """Convert a spoken ID utterance into its characters (uppercase letters + digits)."""
    digits = lx.digit_words_for(lang)
    origs = raw_tokens(text)
    toks = [key(t) for t in origs]
    # join "double you" -> W, "x ray" -> X
    i = 0
    pieces: list[Piece] = []
    classified: list[tuple[str, str, str] | None] = []  # (kind, chars, tok)
    while i < len(toks):
        t = toks[i]
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if t in ("double", "dabal", "डबल") and nxt in ("you", "yu"):
            classified.append(("letter", "W", t + " " + nxt))
            i += 2
            continue
        if t == "x" and nxt == "ray":
            classified.append(("letter", "X", "x ray"))
            i += 2
            continue
        c = _classify(t, origs[i], digits)
        classified.append((c[0], c[1], t) if c else (None, "", t))  # type: ignore[arg-type]
        i += 1

    # A filler-looking 2-letter word that is a state code and is followed by digits is a state code ("ka 05")
    for idx, (kind, chars, tok) in enumerate(classified):  # type: ignore[misc]
        # A letter name that doubles as a particle ("के" = K / "ke") is a letter when followed by ID material
        if kind is None and tok in lx.LETTER_WORDS and idx + 1 < len(classified):
            nk = classified[idx + 1][0]
            if nk in ("letter", "digit", "number", "oh", "mult", "chunk"):
                classified[idx] = ("letter", lx.LETTER_WORDS[tok], tok)
                continue
        if kind is None and tok.upper() in lx.STATE_CODES and idx + 1 < len(classified):
            nk, nchars = classified[idx + 1][0], classified[idx + 1][1]
            if nk in ("digit", "number", "oh", "mult") or (nk == "chunk" and nchars[:1].isdigit()):
                classified[idx] = ("chunk", tok.upper(), tok)

    # Spelling connectors: "<letter> for <word>" / "<letter> as in <word>" -> drop connector+word
    j = 0
    filtered: list[tuple[str | None, str, str]] = []
    while j < len(classified):
        kind, chars, tok = classified[j]  # type: ignore[misc]
        filtered.append((kind, chars, tok))
        if kind in ("letter", "chunk") and len(chars) == 1 and j + 2 < len(classified):
            conn = classified[j + 1][2]
            if conn in lx.SPELL_CONNECTORS:
                skip = 2
                if conn == "as" and j + 3 < len(classified) and classified[j + 2][2] == "in":
                    skip = 3
                word_kind, word_chars, word_tok = classified[j + skip] if j + skip < len(classified) else (None, "", "")
                # The spelled word should start with the letter (Mango for M); accept any word that is not itself a digit
                if word_tok and word_kind not in ("digit", "number", "mult"):
                    j += skip + 1
                    continue
        j += 1

    out: list[str] = []
    k = 0
    while k < len(filtered):
        kind, chars, tok = filtered[k]
        if kind is None:
            pieces.append(Piece(tok, "", "dropped"))
            k += 1
            continue
        if kind == "mult":
            # repeat the next unit
            if k + 1 < len(filtered) and filtered[k + 1][0] in ("digit", "letter", "oh", "chunk", "number"):
                nk, nchars, ntok = filtered[k + 1]
                unit = "0" if nk == "oh" else nchars
                rep = unit * int(chars)
                out.append(rep)
                pieces.append(Piece(f"{tok} {ntok}", rep, "digit"))
                k += 2
                continue
            pieces.append(Piece(tok, "", "dropped"))
            k += 1
            continue
        if kind in ("number", "mag"):
            # gather a run of number words to compose a cardinal: "forty two" / "chaar sau bees"
            run = []
            m = k
            while m < len(filtered) and filtered[m][0] in ("number", "mag", "digit"):
                run.append(filtered[m])
                m += 1
            value_str, used = _compose(run)
            out.append(value_str)
            pieces.append(Piece(" ".join(r[2] for r in run[:used]), value_str, "number"))
            k += used
            continue
        if kind == "oh":
            prev_digit = bool(out) and out[-1][-1:].isdigit()
            next_digit = k + 1 < len(filtered) and filtered[k + 1][0] in ("digit", "number", "oh")
            ch = "0" if (prev_digit or next_digit) else "O"
            out.append(ch)
            pieces.append(Piece(tok, ch, "digit" if ch == "0" else "letter"))
            k += 1
            continue
        if kind == "digit" and k + 1 < len(filtered) and filtered[k + 1][0] == "mag":
            value_str, used = _compose(filtered[k:])
            out.append(value_str)
            pieces.append(Piece(tok, value_str, "number"))
            k += used
            continue
        out.append(chars)
        pieces.append(Piece(tok, chars, kind))
        k += 1
    return NormResult("".join(out), pieces)


def _compose(run: list[tuple]) -> tuple[str, int]:
    """Compose number words. Returns (digits, tokens consumed).

    With a magnitude word -> cardinal ("chaar sau bees" -> 420).
    Without -> tens+unit merge ("twenty one" -> 21), otherwise a single token.
    """
    has_mag = any(r[0] == "mag" for r in run)
    if has_mag:
        total, cur, used = 0, 0, 0
        for kind, chars, _ in run:
            v = int(chars)
            if kind == "mag":
                if v == 100:
                    cur = max(cur, 1) * 100
                else:
                    total += max(cur, 1) * v
                    cur = 0
            else:
                cur += v
            used += 1
        return str(total + cur), used
    first_kind, first_chars, _ = run[0]
    v = int(first_chars)
    if first_kind == "number" and v >= 20 and v % 10 == 0 and len(run) > 1 and run[1][0] == "digit" and run[1][1] != "0":
        return str(v + int(run[1][1])), 2
    return first_chars, 1


def numbers_to_digits(text: str, lang: str | None = None) -> str:
    """Replace spoken number words inside free text with digits (used by the datetime parser)."""
    digits = lx.digit_words_for(lang)
    toks = raw_tokens(text)
    out: list[str] = []
    i = 0
    while i < len(toks):
        t = key(toks[i])
        if t in lx.NUMBER_WORDS or t in digits or _native_digit(t) is not None:
            run_vals = []
            j = i
            while j < len(toks):
                tk = key(toks[j])
                if tk in lx.NUMBER_WORDS:
                    run_vals.append(("number", str(lx.NUMBER_WORDS[tk]), tk))
                elif tk in digits:
                    run_vals.append(("digit", digits[tk], tk))
                elif _native_digit(tk) is not None:
                    run_vals.append(("digit", _native_digit(tk), tk))
                else:
                    break
                j += 1
            # Compose greedily: "nine forty" -> "9 40", "twenty one" -> "21"
            p = 0
            while p < len(run_vals):
                s, used = _compose(run_vals[p:])
                out.append(s)
                p += used
            i = j
        else:
            out.append(toks[i])
            i += 1
    return " ".join(out)
