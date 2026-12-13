"""Vehicle and policy number validation, repair, segmentation and read-back."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .lexicon import DIGIT_SPEECH, STATE_CODES

VEHICLE_RE = re.compile(r"^([A-Z]{2})(\d{1,2})([A-Z]{1,3})(\d{1,4})$")
BH_RE = re.compile(r"^(\d{2})(BH)(\d{4})([A-Z]{1,2})$")
POLICY_RE = re.compile(r"^[A-Z0-9]{6,20}$")

# Characters that STT/ASR confuses between letter and digit slots
TO_LETTER = {"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B", "6": "G", "4": "A"}
TO_DIGIT = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8", "G": "6"}


@dataclass
class VehicleParse:
    value: str           # compact, e.g. KA05MX4321
    segments: list[str]  # [state, district, series, number] or BH: [year, 'BH', number, letters]
    kind: str            # standard | bh
    repairs: int         # characters changed by slot repair
    state_valid: bool

    @property
    def display(self) -> str:
        return " ".join(self.segments)


def _fit_slot(ch: str, want: str) -> tuple[str, int] | None:
    if want == "L":
        if ch.isalpha():
            return ch, 0
        if ch in TO_LETTER:
            return TO_LETTER[ch], 1
        return None
    if ch.isdigit():
        return ch, 0
    if ch in TO_DIGIT:
        return TO_DIGIT[ch], 1
    return None


def _fit(s: str, pattern: list[tuple[str, int]]) -> tuple[list[str], int] | None:
    """pattern: list of (slot type 'L'/'D', length). Returns segments and repair count."""
    segs, pos, repairs = [], 0, 0
    for want, n in pattern:
        seg = []
        for ch in s[pos:pos + n]:
            f = _fit_slot(ch, want)
            if f is None:
                return None
            seg.append(f[0])
            repairs += f[1]
        segs.append("".join(seg))
        pos += n
    if pos != len(s):
        return None
    return segs, repairs


def parse_vehicle(s: str, max_repairs: int = 2) -> VehicleParse | None:
    """Parse a compact candidate (whole string) as an Indian registration number."""
    s = re.sub(r"[^A-Z0-9]", "", s.upper())
    best: VehicleParse | None = None

    def better(a: VehicleParse, b: VehicleParse | None) -> bool:
        if b is None:
            return True
        def k(p: VehicleParse) -> tuple:
            two_digit_district = len(p.segments[1]) == 2 or p.segments[0] == "DL"
            return (p.state_valid, two_digit_district, -p.repairs, len(p.segments[3]) == 4)
        ka, kb = k(a), k(b)
        return ka > kb

    if 4 <= len(s) <= 11:
        for d in (2, 1):
            for se in (2, 1, 3):
                n = len(s) - 2 - d - se
                if not 1 <= n <= 4:
                    continue
                fit = _fit(s, [("L", 2), ("D", d), ("L", se), ("D", n)])
                if fit and fit[1] <= max_repairs:
                    segs, rep = fit
                    cand = VehicleParse("".join(segs), segs, "standard", rep, segs[0] in STATE_CODES)
                    if better(cand, best):
                        best = cand
    if 9 <= len(s) <= 10:
        for tail in (2, 1):
            if len(s) != 2 + 2 + 4 + tail:
                continue
            fit = _fit(s, [("D", 2), ("L", 2), ("D", 4), ("L", tail)])
            if fit and fit[0][1] == "BH" and fit[1] <= max_repairs:
                segs, rep = fit
                cand = VehicleParse("".join(segs), segs, "bh", rep, True)
                if best is None or (not best.state_valid) or rep < best.repairs:
                    best = cand
    return best


def extract_vehicle(stream: str) -> VehicleParse | None:
    """Find the best registration number inside a longer character stream (junk around it)."""
    s = re.sub(r"[^A-Z0-9]", "", stream.upper())
    if not s:
        return None
    best: tuple | None = None
    best_parse: VehicleParse | None = None
    for i in range(len(s)):
        for j in range(len(s), i + 3, -1):
            p = parse_vehicle(s[i:j])
            if not p:
                continue
            score = (p.state_valid, -p.repairs, j - i, j == len(s), -i)
            if best is None or score > best:
                best, best_parse = score, p
    return best_parse


def valid_vehicle(value: str) -> bool:
    m = VEHICLE_RE.match(value)
    if m:
        return m.group(1) in STATE_CODES
    return bool(BH_RE.match(value))


def segment_vehicle(value: str) -> list[str]:
    m = VEHICLE_RE.match(value)
    if m:
        return list(m.groups())
    m = BH_RE.match(value)
    if m:
        return list(m.groups())
    p = parse_vehicle(value, max_repairs=0)
    if p:
        return p.segments
    return chunk_generic(value)


def clean_policy(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def valid_policy(value: str) -> bool:
    return bool(POLICY_RE.match(value))


def chunk_generic(value: str) -> list[str]:
    """Split into chunks of 3-4 chars, preferring letter/digit boundaries."""
    runs = re.findall(r"[A-Z]+|[0-9]+", value)
    out: list[str] = []
    for r in runs:
        if len(r) <= 4:
            out.append(r)
            continue
        groups = [r[i:i + 4] for i in range(0, len(r), 4)]
        if len(groups) > 1 and len(groups[-1]) == 1:
            merged = groups[-2] + groups[-1]
            groups = groups[:-2] + [merged[:3], merged[3:]]
        out.extend(groups)
    # merge tiny neighbours so read-back stays rhythmic (e.g. 'A' '12' -> 'A12'), but never cross >4
    merged: list[str] = []
    for g in out:
        if merged and len(merged[-1]) + len(g) <= 3:
            merged[-1] += g
        else:
            merged.append(g)
    return merged


def segment_policy(value: str) -> list[str]:
    return chunk_generic(value)


def speak_chars(seg: str) -> str:
    return " ".join(DIGIT_SPEECH[int(c)] if c.isdigit() else c for c in seg)


def readback(segments: list[str]) -> str:
    """'K A, zero five, M X, four three two one'"""
    return ", ".join(speak_chars(s) for s in segments)


def display(segments: list[str]) -> str:
    return " ".join(segments)
