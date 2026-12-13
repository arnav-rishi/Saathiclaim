"""Structured understanding of one utterance (from Evon, or from rules as fallback).

IDs are deliberately NOT part of this object: policy/vehicle numbers are only ever
read from the raw transcript by code (normalizer + validators).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Analysis:
    injury: str | None = None          # yes | no | unclear
    intent: str | None = None          # yes | no | correction | restart | repeat | ask_outcome | safe | dont_know | other
    language: str | None = None        # hi, en, kn ...
    location: str | None = None
    damaged_parts: list[str] = field(default_factory=list)
    datetime: dict | None = None       # {day: today|yesterday|day_before|unknown, time: "HH:MM"|"", ampm: am|pm|unknown}
    third_party: bool | None = None
    source: str = "rules"
    latency_ms: int | None = None
