"""Resolve spoken incident date/time against server time in IST.

Handles: aaj / kal / kal raat / parso / today / yesterday / "2 ghante pehle" / "abhi",
times like 9:40, "9 baje", "around 9:40", "nine forty", "saade nau", "sava das", "paune aath",
and period words (subah/morning = AM, shaam/raat = PM ...). If the hour is 1-12 with no
period and both readings are in the past, we must ask AM or PM.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .normalizer import numbers_to_digits
from .textutil import clean, contains_any

IST = timezone(timedelta(hours=5, minutes=30))

TODAY = ["today", "aaj", "aj", "abhi", "आज", "अभी", "ಇಂದು", "ಇವತ್ತು", "இன்று", "இன்னைக்கு", "ఈరోజు", "ఈ రోజు", "আজ", "આજે", "ਅੱਜ", "ഇന്ന്", "आज"]
YESTERDAY = ["yesterday", "kal", "kal raat", "last night", "कल", "ನಿನ್ನೆ", "நேற்று", "நேத்து", "నిన్న", "গতকাল", "কাল", "काल", "ગઈકાલે", "ગઈ કાલે", "ਕੱਲ੍ਹ", "ਕੱਲ", "ഇന്നലെ"]
DAY_BEFORE = ["day before yesterday", "parso", "parson", "परसों", "ಮೊನ್ನೆ", "முந்தாநாள்", "మొన్న", "পরশু", "परवा", "પરમ દિવસે", "ਪਰਸੋਂ", "മിനിഞ്ഞാന്ന്"]
NOW = ["just now", "right now", "abhi abhi", "abhi", "thodi der pehle", "few minutes ago", "minute pehle", "अभी", "अभी अभी", "थोड़ी देर पहले", "ಈಗ", "இப்போது", "ఇప్పుడే", "এইমাত্র", "હમણાં", "ਹੁਣੇ", "ഇപ്പോൾ"]

MORNING = ["morning", "subah", "savere", "sawere", "सुबह", "सवेरे", "ಬೆಳಿಗ್ಗೆ", "ಬೆಳಗ್ಗೆ", "காலை", "ఉదయం", "সকাল", "સવારે", "ਸਵੇਰੇ", "രാവിലെ", "सकाळी"]
AFTERNOON = ["afternoon", "dopahar", "dopehar", "दोपहर", "ಮಧ್ಯಾಹ್ನ", "மதியம்", "మధ్యాహ్నం", "দুপুর", "બપોરે", "ਦੁਪਹਿਰ", "ഉച്ച", "दुपारी"]
EVENING = ["evening", "shaam", "sham", "शाम", "ಸಂಜೆ", "மாலை", "సాయంత్రం", "সন্ধ্যা", "સાંજે", "ਸ਼ਾਮ", "വൈകുന്നേരം", "संध्याकाळी"]
NIGHT = ["night", "raat", "rat", "रात", "ರಾತ್ರಿ", "இரவு", "రాత్రి", "রাত", "રાત્રે", "ਰਾਤ", "രാത്രി", "रात्री"]

_TIME_HHMM = re.compile(r"\b([01]?\d|2[0-3])\s*[:.]\s*([0-5]\d)\b")
_AMPM = re.compile(r"\b(1[0-2]|0?\d)(?:\s*[:. ]\s*([0-5]\d))?\s*(a\.?\s?m\.?|p\.?\s?m\.?)(?![a-z])", re.I)
_BAJE = re.compile(r"\b(\d{1,2})\s*(?:baje|bje|o'?clock|oclock|बजे|ಗಂಟೆ|மணி|గంటలకు|గంటలు|টায়|টা|વાગ્યે|ਵਜੇ|മണി|वाजता)")
_AT_HOUR = re.compile(r"\b(?:at|around|about|approx|approximately|lagbhag|takriban|kareeb|karib|qareeb)\s+(\d{1,2})\b(?!\s*(?:minute|min|ghant|hour|hr))")
_BARE_HOUR = re.compile(r"^\D*?\b(\d{1,2})\b\D*$")
_HOUR_MIN_WORDS = re.compile(r"\b(\d{1,2})\s+(\d{2})\b")
_AGO = re.compile(r"\b(\d{1,2})\s*(minute|minutes|min|mins|ghante|ghanta|hour|hours|hrs|मिनट|घंटे|घंटा)\s*(pehle|ago|before|पहले)?")


@dataclass
class DTResult:
    day_offset: int | None = None        # 0 today, 1 yesterday, 2 day before
    hour: int | None = None              # 0-23 when resolved, or 1-12 when ampm unknown
    minute: int | None = None
    ampm_known: bool = False
    needs_ampm: bool = False
    needs_time: bool = False
    value: datetime | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return self.value is not None


def now_ist() -> datetime:
    return datetime.now(IST)


def _period(t: str) -> str | None:
    if contains_any(t, MORNING):
        return "am"
    if contains_any(t, AFTERNOON):
        return "afternoon"
    if contains_any(t, EVENING):
        return "pm"
    if contains_any(t, NIGHT):
        return "night"
    return None


def _apply_period(h: int, period: str | None) -> tuple[int, bool]:
    if period is None:
        return h, h == 0 or h >= 13
    if h >= 13:
        return h, True
    if period == "am":
        return (0 if h == 12 else h), True
    if period == "afternoon":
        return (h if h == 12 else h + 12), True
    if period == "pm":
        return (h if h == 12 else h + 12), True
    if period == "night":
        # raat 9 -> 21:00 ; raat 2 -> 02:00 ; raat 12 -> 00:00
        if h == 12:
            return 0, True
        if h <= 4:
            return h, True
        return h + 12, True
    return h, False


def parse(text: str, now: datetime | None = None, lang: str | None = None, hint: dict | None = None,
          bare_hour: bool = False) -> DTResult:
    """Parse a date/time utterance. ``hint`` may come from Evon: {day, time, ampm}."""
    now = now or now_ist()
    raw = text or ""
    t = clean(raw)
    res = DTResult()

    # --- day
    if contains_any(t, DAY_BEFORE):
        res.day_offset = 2
    elif contains_any(t, YESTERDAY):
        res.day_offset = 1
    elif contains_any(t, TODAY):
        res.day_offset = 0

    # --- relative "X minutes/hours ago"
    digits_text = numbers_to_digits(raw, lang).lower()
    m = _AGO.search(digits_text)
    if m and (m.group(3) or "ago" in digits_text or "pehle" in digits_text or "पहले" in digits_text):
        n = int(m.group(1))
        unit = m.group(2)
        delta = timedelta(minutes=n) if unit.startswith(("min", "मिनट")) else timedelta(hours=n)
        res.value = (now - delta).replace(second=0, microsecond=0)
        res.ampm_known = True
        return res
    if contains_any(t, NOW) and not re.search(r"\d", digits_text):
        res.value = now.replace(second=0, microsecond=0)
        res.ampm_known = True
        return res

    # --- time
    hour = minute = None
    explicit_ampm: str | None = None
    m = _AMPM.search(digits_text)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2) or 0)
        explicit_ampm = "am" if m.group(3).lower().startswith("a") else "pm"
    else:
        m = _TIME_HHMM.search(raw) or _TIME_HHMM.search(digits_text)
        if m:
            hour, minute = int(m.group(1)), int(m.group(2))
        else:
            m = _BAJE.search(digits_text)
            if m:
                hour, minute = int(m.group(1)), 0
            else:
                m = _HOUR_MIN_WORDS.search(digits_text)  # "nine forty" -> "9 40"
                if m and int(m.group(1)) <= 23 and int(m.group(2)) < 60:
                    hour, minute = int(m.group(1)), int(m.group(2))
                else:
                    m = _AT_HOUR.search(digits_text) or (_BARE_HOUR.search(digits_text) if bare_hour else None)
                    if m and int(m.group(1)) <= 23:
                        hour, minute = int(m.group(1)), 0
    # saade / sava / paune / dedh / dhai
    if hour is not None:
        if contains_any(t, ["saade", "sade", "साढ़े", "साढे"]):
            minute = 30
        elif contains_any(t, ["sava", "sawa", "सवा"]):
            minute = 15
        elif contains_any(t, ["paune", "पौने"]):
            hour, minute = (hour - 1) % 24, 45
    elif contains_any(t, ["dedh", "डेढ़"]):
        hour, minute = 1, 30
    elif contains_any(t, ["dhai", "ढाई"]):
        hour, minute = 2, 30

    # Evon hint fills gaps only (code stays authoritative)
    if hint:
        if res.day_offset is None and hint.get("day") in ("today", "yesterday", "day_before"):
            res.day_offset = {"today": 0, "yesterday": 1, "day_before": 2}[hint["day"]]
        if hour is None and hint.get("time"):
            hm = re.match(r"^(\d{1,2}):(\d{2})$", str(hint["time"]))
            if hm:
                hour, minute = int(hm.group(1)), int(hm.group(2))
        if explicit_ampm is None and hint.get("ampm") in ("am", "pm"):
            explicit_ampm = hint["ampm"]

    if hour is None:
        res.needs_time = True
        return res

    period = explicit_ampm or _period(t)
    if hour > 23 or (minute or 0) > 59:
        res.needs_time = True
        return res
    h24, known = _apply_period(hour, period)
    res.hour, res.minute, res.ampm_known = h24, minute or 0, known

    if not known:
        # ambiguous 1-12: decide which readings are plausible (in the past)
        day = res.day_offset if res.day_offset is not None else 0
        base = (now - timedelta(days=day)).replace(second=0, microsecond=0)
        am = base.replace(hour=hour % 12, minute=minute or 0)
        pm = base.replace(hour=(hour % 12) + 12, minute=minute or 0)
        am_ok, pm_ok = am <= now, pm <= now
        if am_ok and pm_ok:
            res.needs_ampm = True
            res.hour = hour
            return res
        if am_ok or pm_ok:
            chosen = am if am_ok else pm
            res.hour, res.ampm_known = chosen.hour, True
        else:
            res.needs_ampm = True
            res.hour = hour
            return res

    return finalize(res, now)


def finalize(res: DTResult, now: datetime | None = None) -> DTResult:
    now = now or now_ist()
    if res.hour is None:
        res.needs_time = True
        return res
    day = res.day_offset
    if day is None:
        cand = now.replace(hour=res.hour, minute=res.minute or 0, second=0, microsecond=0)
        day = 0 if cand <= now else 1
        res.day_offset = day
        if day == 1:
            res.notes.append("assumed_yesterday")
    value = (now - timedelta(days=day)).replace(hour=res.hour, minute=res.minute or 0, second=0, microsecond=0)
    res.value = value
    res.needs_ampm = False
    res.needs_time = False
    return res


def apply_ampm(res: DTResult, text: str, now: datetime | None = None) -> DTResult:
    """Follow-up answer to 'AM or PM?'."""
    t = clean(text)
    period = _period(t)
    if period is None:
        if re.search(r"(?<![a-z])p\.?\s?m(?![a-z])", t):
            period = "pm"
        elif re.search(r"(?<![a-z])a\.?\s?m(?![a-z])", t):
            period = "am"
    if period is None:
        return res
    h, _ = _apply_period(res.hour or 0, period)
    res.hour, res.ampm_known = h, True
    return finalize(res, now)


def fmt(dt: datetime) -> str:
    """'12 Dec 2026, 9:40 PM'"""
    h12 = dt.hour % 12 or 12
    return f"{dt.day} {dt.strftime('%b')} {dt.year}, {h12}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"
