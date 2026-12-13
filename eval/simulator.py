"""Simulated caller + scorer used by both eval harnesses.

The caller answers whatever the agent asks, using the claim's ground truth. When the agent
reads back an ID that does not match the truth, the caller corrects it by voice the way a real
person would ("MX nahi MK"), so the eval measures the whole read-back/correction loop, not
just first-pass recognition.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from app.dialogue import engine as E
from app.nlu.datetime_resolver import IST
from app.nlu.validators import segment_policy, segment_vehicle

from .langpack import ENGLISH_DIGITS, NATIVE_DIGITS, PACK, ROMAN_HI_DIGITS, native_letters

NOW = datetime(2026, 12, 13, 15, 0, tzinfo=IST)
NATO = {"A": "Alpha", "B": "Bravo", "C": "Charlie", "D": "Delta", "E": "Echo", "F": "Foxtrot", "G": "Golf", "H": "Hotel",
        "I": "India", "J": "Juliet", "K": "Kilo", "L": "Lima", "M": "Mike", "N": "November", "O": "Oscar", "P": "Papa",
        "Q": "Quebec", "R": "Romeo", "S": "Sierra", "T": "Tango", "U": "Uniform", "V": "Victor", "W": "Whiskey",
        "X": "Xray", "Y": "Yankee", "Z": "Zulu"}
# STT-style confusions injected in the "noisy" text condition
CONFUSE = {"M": "N", "N": "M", "B": "D", "D": "B", "P": "B", "T": "D", "S": "F", "F": "S", "5": "9", "9": "5", "V": "B", "C": "Z"}


def speak_char(c: str, lang: str, style: str) -> str:
    if c.isdigit():
        d = int(c)
        if style == "roman_hi":
            return ROMAN_HI_DIGITS[d]
        if style in ("deva", "native"):
            return NATIVE_DIGITS.get(lang, ENGLISH_DIGITS)[d]
        if style == "latin":
            return c
        return ENGLISH_DIGITS[d]
    if style in ("deva", "native"):
        return native_letters(lang).get(c, c)
    if style == "nato" and c in "MNBDPTSF":
        return f"{c} for {NATO[c]}"
    return c


def speak_id(value: str, segments: list[str], lang: str, style: str, rng: random.Random) -> str:
    parts = []
    for seg in segments:
        words = []
        i = 0
        while i < len(seg):
            c = seg[i]
            if c.isdigit() and i + 1 < len(seg) and seg[i + 1] == c and style in ("words", "roman_hi") and rng.random() < 0.5:
                words.append(("double " if style == "words" else "dabal ") + speak_char(c, lang, style))
                i += 2
                continue
            words.append(speak_char(c, lang, style))
            i += 1
        parts.append(" ".join(words))
    return ", ".join(parts)


def corrupt(value: str, rng: random.Random) -> str:
    idx = [i for i, c in enumerate(value) if c in CONFUSE]
    if not idx:
        return value
    i = rng.choice(idx)
    return value[:i] + CONFUSE[value[i]] + value[i + 1:]


class Caller:
    def __init__(self, claim: dict, condition: str = "clean", seed: int = 0) -> None:
        self.c = claim
        self.lang = claim["lang"]
        self.p = PACK[self.lang]
        self.condition = condition
        self.rng = random.Random(seed)
        self.corrections = 0
        self.fix_target: str | None = None

    # -------------------------------------------------------------- truth helpers
    def truth_dt(self) -> datetime:
        d = self.c["datetime"]
        return (NOW - timedelta(days=d["day"])).replace(hour=d["hour"], minute=d["minute"], second=0, microsecond=0)

    def _id_utt(self, field: str) -> str:
        value = self.c["policy"] if field == "policy" else self.c["vehicle"] if field == "vehicle" else self.c["tp_vehicle"]
        heard = value
        if self.condition == "noisy" and self.rng.random() < 0.5:
            heard = corrupt(value, self.rng)
        segs = segment_policy(heard) if field == "policy" else segment_vehicle(heard)
        return speak_id(heard, segs, self.lang, self.c["style"], self.rng)

    def _correction(self, field: str, pending: str, truth: str) -> str:
        self.corrections += 1
        if self.corrections > 4 or len(pending) != len(truth):
            return self._id_utt(field)  # just say it again
        segs = segment_policy(pending) if field == "policy" else segment_vehicle(pending)
        pos = 0
        for s in segs:
            right = truth[pos:pos + len(s)]
            if s != right:
                say = lambda x: " ".join(ENGLISH_DIGITS[int(ch)] if ch.isdigit() else ch for ch in x)  # noqa: E731
                return f"{say(s)} {self.p['neg']}, {say(right)}"
            pos += len(s)
        return self.rng.choice(self.p["yes"])

    # -------------------------------------------------------------- main
    def respond(self, eng: E.ClaimEngine) -> str:
        st = eng.state
        p, c, rng = self.p, self.c, self.rng
        if st == E.GREETING:
            return rng.choice(p["what"])
        if st == E.INJURY_Q:
            return rng.choice(p["injury"] if c["injury"] else p["no_injury"])
        if st == E.HALTED:
            return rng.choice(p["safe"])
        if st in (E.POLICY, E.VEHICLE, E.TP_VEHICLE):
            if st == E.TP_VEHICLE and not c["tp_vehicle"]:
                return p["dont_know"]
            return self._id_utt({E.POLICY: "policy", E.VEHICLE: "vehicle", E.TP_VEHICLE: "tp_vehicle"}[st])
        if st in E.CONFIRM_STATES:
            field = eng.pending["field"]
            truth = c["policy"] if field == "policy" else c["vehicle"] if field == "vehicle" else c["tp_vehicle"]
            pending = eng.pending["value"]
            if pending == truth:
                return rng.choice(p["yes"])
            if eng.pending.get("suggested"):
                return rng.choice(p["no"])
            return self._correction(field, pending, truth)
        if st == E.DATETIME:
            t = self.truth_dt()
            tmpl = c["datetime"]["template"]
            return tmpl.format(h12=t.hour % 12 or 12, mm=f"{t.minute:02d}")
        if st == E.DATETIME_TIME:
            t = self.truth_dt()
            return f"{t.hour % 12 or 12}:{t.minute:02d} {p['ampm']['am' if t.hour < 12 else 'pm']}"
        if st == E.DATETIME_AMPM:
            return p["ampm"]["am" if self.truth_dt().hour < 12 else "pm"]
        if st == E.LOCATION:
            return c["location"]
        if st == E.PARTS:
            return c["parts_phrase"]
        if st == E.THIRD_PARTY:
            return rng.choice(p["tp_yes"] if c["third_party"] else p["tp_no"])
        if st == E.SUMMARY:
            wrong = self.wrong_fields(eng)
            if not wrong:
                return rng.choice(p["yes"])
            self.fix_target = wrong[0]
            return rng.choice(p["no"])
        if st == E.SUMMARY_FIX:
            return p["field_names"].get(self.fix_target or "location", "")
        return rng.choice(p["yes"])

    def wrong_fields(self, eng: E.ClaimEngine) -> list[str]:
        s = score(self.c, eng.claim)
        order = ["policy", "vehicle", "datetime", "location", "parts", "third_party"]
        return [f for f in order if not s["fields"].get(f)]


WEIGHTS = {"policy": 2, "vehicle": 2, "datetime": 1, "location": 1, "parts": 1, "third_party": 1, "injury": 1}


def score(truth: dict, claim) -> dict:
    f = {}
    f["policy"] = claim.policy_number.value == truth["policy"] and claim.policy_number.confirmed
    f["vehicle"] = claim.vehicle_number.value == truth["vehicle"] and claim.vehicle_number.confirmed
    want = (NOW - timedelta(days=truth["datetime"]["day"])).replace(hour=truth["datetime"]["hour"], minute=truth["datetime"]["minute"], second=0, microsecond=0)
    f["datetime"] = str(claim.incident_datetime.value).startswith(want.strftime("%Y-%m-%dT%H:%M"))
    f["location"] = truth["location"].lower() in str(claim.location.value).lower()
    f["parts"] = set(truth["parts"]) <= set(claim.damaged_parts.value or [])
    tp_ok = claim.third_party["involved"] == truth["third_party"]
    if truth["third_party"] and truth["tp_vehicle"]:
        tp_ok = tp_ok and claim.third_party["vehicle_number"] == truth["tp_vehicle"]
    f["third_party"] = tp_ok
    f["injury"] = (claim.injury["anyone_hurt"] is True and claim.injury["detected_by"] is not None) if truth["injury"] else claim.injury["anyone_hurt"] is False
    w = sum(WEIGHTS[k] * bool(v) for k, v in f.items()) / sum(WEIGHTS.values())
    return {"fields": f, "weighted": w}


def run_claim(truth: dict, condition: str, seed: int, stt=None, max_turns: int = 45) -> dict:
    """Run one claim. ``stt`` (optional) maps caller text -> recognised text (audio harness)."""
    eng = E.ClaimEngine(None, now_fn=lambda: NOW)
    eng.start()
    caller = Caller(truth, condition, seed)
    turns = 0
    while eng.state != E.COMPLETE and turns < max_turns:
        said = caller.respond(eng)
        heard = stt(said, truth["lang"], eng) if stt else said
        eng.handle(heard, None, truth["lang"] if stt is None else None)
        turns += 1
    s = score(truth, eng.claim)
    return {"id": truth["id"], "lang": truth["lang"], "condition": condition, "turns": turns,
            "complete": eng.state == E.COMPLETE, "corrections": caller.corrections, **s}
