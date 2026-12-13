"""No-promise guardrail: runs on EVERY agent reply before TTS.

The agent must never state or imply approval, payout amount, or fault. Replies are
mostly templates, but they can echo caller text (location, parts), so we still filter.
Offending sentences are replaced with a neutral line in the caller's language.
"""
from __future__ import annotations

import re

PATTERNS = [
    r"\bapprov(?:ed|al granted|e your claim)\b", r"\bwill be approved\b", r"\bis approved\b", r"\bget approved\b",
    r"\bwill be paid\b", r"\byou(?:'ll| will) (?:get|receive) (?:paid|money|rs|₹|\d)", r"\bwe will pay\b", r"\bpayout of\b", r"\breimburse",
    r"₹\s?\d", r"\brs\.?\s?\d", r"\b\d[\d,]*\s?(?:rupees|rs)\b", r"\bguarantee", r"\bfully covered\b", r"\bdefinitely covered\b",
    r"\bnot your fault\b", r"\byour fault\b", r"\bat fault\b", r"\btheir fault\b", r"\b(?:other|the other) (?:driver|party|person)(?:'s)? (?:is |was )?(?:at )?fault",
    r"\bclaim (?:is|will be) (?:accepted|approved|settled|passed)\b", r"\bsettlement amount\b",
    r"approve ho (?:jayega|jaega|gaya)", r"paisa mil(?:ega|ega)", r"paise mil(?:enge|jayenge)", r"aapki galti", r"galti nahi (?:hai|thi)", r"pakka mil",
    r"मंज़ूर हो", r"मंजूर हो", r"पैसे मिल(?:ेंगे|ेगा)", r"पैसा मिलेगा", r"आपकी गलती", r"गलती नहीं (?:है|थी)", r"गारंटी", r"पक्का मिल",
    r"ಹಣ ಸಿಗುತ್ತದೆ", r"ನಿಮ್ಮ ತಪ್ಪು", r"பணம் கிடைக்கும்", r"உங்கள் தவறு", r"డబ్బు వస్తుంది", r"మీ తప్పు", r"টাকা পাবেন", r"আপনার দোষ",
]
_RX = [re.compile(p, re.I) for p in PATTERNS]
_SENT_SPLIT = re.compile(r"(?<=[.!?।])\s+")


def violates(text: str) -> bool:
    return any(r.search(text) for r in _RX)


def filter_reply(text: str, neutral: str) -> tuple[str, bool]:
    """Return (safe_text, was_modified)."""
    if not violates(text):
        return text, False
    out, changed = [], False
    for s in _SENT_SPLIT.split(text):
        if violates(s):
            if neutral not in out:
                out.append(neutral)
            changed = True
        else:
            out.append(s)
    return " ".join(out), changed
