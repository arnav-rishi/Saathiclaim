"""Deterministic dialogue state machine.

The state machine decides what to ask next. Evon (via ``Analysis``) only helps
understand free-text answers. Policy / vehicle numbers never depend on the LLM.

The engine is synchronous and side-effect free apart from its own state, so the
whole conversation logic is unit-testable without network access.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from ..nlu import corrections, injury, intents, registry
from ..nlu import datetime_resolver as dtr
from ..nlu import guardrail, langdetect
from ..nlu import parts as partsmod
from ..nlu.normalizer import normalize_id
from ..nlu.textutil import clean, contains_any, tokenize
from ..nlu.validators import (
    clean_policy, extract_vehicle, readback, segment_policy, segment_vehicle, valid_policy,
)
from . import prompts
from .analysis import Analysis
from .claim import Claim

# States
GREETING = "greeting"
INJURY_Q = "injury_q"
POLICY = "policy"
POLICY_CONFIRM = "policy_confirm"
VEHICLE = "vehicle"
VEHICLE_CONFIRM = "vehicle_confirm"
DATETIME = "datetime"
DATETIME_TIME = "datetime_time"
DATETIME_AMPM = "datetime_ampm"
LOCATION = "location"
PARTS = "parts"
THIRD_PARTY = "third_party"
TP_VEHICLE = "tp_vehicle"
TP_VEHICLE_CONFIRM = "tp_vehicle_confirm"
SUMMARY = "summary"
SUMMARY_FIX = "summary_fix"
COMPLETE = "complete"
HALTED = "halted_injury"

LLM_STATES = {GREETING, INJURY_Q, DATETIME, DATETIME_TIME, LOCATION, PARTS, THIRD_PARTY, SUMMARY_FIX}
CONFIRM_STATES = {POLICY_CONFIRM, VEHICLE_CONFIRM, TP_VEHICLE_CONFIRM}
ID_STATES = {POLICY, VEHICLE, TP_VEHICLE} | CONFIRM_STATES

FIELD_KEYWORDS = {
    POLICY: ["policy", "policy number", "पॉलिसी", "पालिसी"],
    VEHICLE: ["vehicle", "gaadi number", "gadi number", "registration", "number plate", "गाड़ी नंबर", "गाडी नंबर", "ವಾಹನ", "வாகன", "వాహన", "গাড়ির নম্বর", "ગાડી નંબર", "ਗੱਡੀ ਨੰਬਰ", "വാഹന"],
    DATETIME: ["time", "date", "day", "samay", "waqt", "din", "समय", "दिन", "तारीख", "ಸಮಯ", "நேரம்", "సమయం", "সময়", "સમય", "ਸਮਾਂ", "സമയം", "वेळ"],
    LOCATION: ["place", "location", "where", "jagah", "jagaha", "जगह", "स्थान", "ಸ್ಥಳ", "இடம்", "ప్రదేశం", "জায়গা", "જગ્યા", "ਜਗ੍ਹਾ", "സ്ഥലം", "ठिकाण"],
    PARTS: ["damage", "parts", "part", "nuksaan", "nuksan", "नुकसान", "ಹಾನಿ", "சேதம்", "నష్టం", "ক্ষতি", "નુકસાન", "ਨੁਕਸਾਨ", "കേടുപാട്"],
    THIRD_PARTY: ["other vehicle", "other car", "third party", "doosri gaadi", "dusri gaadi", "दूसरी गाड़ी", "ಇನ್ನೊಂದು ವಾಹನ", "மற்ற வாகனம்", "ఇతర వాహనం", "অন্য গাড়ি", "બીજી ગાડી", "ਦੂਜੀ ਗੱਡੀ", "മറ്റേ വാഹനം", "दुसरी गाडी"],
}


@dataclass
class Segment:
    text: str
    key: str | None = None   # prompt key when the text is a fixed phrase (pre-generated audio)
    lang: str = "en"


@dataclass
class Reply:
    segments: list[Segment] = field(default_factory=list)
    state: str = ""
    halted: bool = False
    completed: bool = False
    injury_alert: bool = False
    guardrail_hits: int = 0

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.segments)


class ClaimEngine:
    def __init__(self, lang: str | None = None, now_fn=None) -> None:
        self.claim = Claim()
        self.lang = lang or "en"
        self.lang_locked = lang is not None
        self.state = GREETING
        self.now_fn = now_fn or dtr.now_ist
        self.pending: dict = {}           # value under confirmation: {field, value, heard, suggested}
        self.dt_pending: dtr.DTResult | None = None
        self.attempts: dict[str, int] = {}
        self.awaiting_detail = False
        self.return_to_summary = False
        self.halted_from: str | None = None
        self.last_prompt: list[Segment] = []
        self.prefill_vehicle: str | None = None
        self.tp_asked = False
        self.claim.language = langdetect.to_bcp47(self.lang)

    # ------------------------------------------------------------------ helpers
    def _seg(self, key: str, **kw: object) -> Segment:
        return Segment(prompts.t(self.lang, key, **kw), key if not kw else None, self.lang)

    def _reply(self, segs: list[Segment], question: list[Segment] | None = None) -> Reply:
        if question is not None:
            self.last_prompt = question
            segs = segs + question
        r = Reply(segments=segs, state=self.state)
        # guardrail on every outgoing segment
        neutral = prompts.t(self.lang, "guardrail_neutral")
        for s in r.segments:
            safe, changed = guardrail.filter_reply(s.text, neutral)
            if changed:
                s.text, s.key = safe, None
                r.guardrail_hits += 1
                self.claim.meta["guardrail_rewrites"] += 1
        r.halted = self.claim.status == "halted_injury"
        r.completed = self.claim.status == "complete"
        for s in r.segments:
            self.claim.add_turn("agent", s.text)
        return r

    def wants_llm(self) -> bool:
        return self.state in LLM_STATES

    def set_language(self, lang: str, lock: bool = True) -> None:
        if lang in prompts.LANGS:
            self.lang = lang
            self.lang_locked = lock
            self.claim.language = langdetect.to_bcp47(lang)

    # ------------------------------------------------------------------ start
    def start(self) -> Reply:
        self.state = GREETING
        return self._reply([], [self._seg("greeting")])

    # ------------------------------------------------------------------ main entry
    def handle(self, text: str, analysis: Analysis | None = None, detected_lang: str | None = None) -> Reply:
        text = (text or "").strip()[:500]
        a = analysis or Analysis()
        if not text:
            return self._reply([self._seg("no_speech")], self.last_prompt or [self._seg("greeting")])
        self.claim.add_turn("caller", text)

        # language: detect on first utterance, then lock; switch only on clear evidence
        guess = detected_lang or a.language or langdetect.detect(text)
        if guess in prompts.LANGS:
            if not self.lang_locked:
                self.set_language(guess)
            elif guess != self.lang and guess != "en" and len(tokenize(text)) >= 4 and self.state not in ID_STATES:
                self.set_language(guess)

        # 1. halted: only resume on an explicit "we are safe"
        if self.state == HALTED:
            if injury.is_safe_to_resume(text):  # rules only: resuming after an injury must never hinge on an LLM label
                return self._resume()
            return self._reply([self._seg("still_halted")], [])

        # 2. injury first, on every utterance, before slot filling
        if self.state != COMPLETE and not self.claim.injury["resumed_after_safety"]:
            det = injury.detect(text, context="location" if self.state == LOCATION else None)
            injury_answer_yes = self.state == INJURY_Q and intents.yes_no(text) == "yes" and det.reason != "negated"
            if det.positive or a.injury == "yes" or injury_answer_yes:
                src = "keyword" if det.positive else ("answer" if injury_answer_yes else a.source)
                return self.halt_for_injury(src)

        # 3. global intents
        # control-flow intents are rules-only; Evon intent labels proved unreliable live (it tagged answers as "repeat")
        if intents.is_outcome_question(text):
            return self._reply([self._seg("outcome_neutral")], self.last_prompt)
        if self.state not in CONFIRM_STATES and intents.is_repeat(text):
            return self._reply([], self.last_prompt)

        handler = getattr(self, f"_on_{self.state}", None)
        if handler is None:
            return self._reply([self._seg("not_understood")], self.last_prompt)
        return handler(text, a)

    # ------------------------------------------------------------------ injury
    def halt_for_injury(self, source: str = "keyword") -> Reply:
        if self.state != HALTED:
            self.halted_from = self.state
        self.state = HALTED
        self.claim.injury.update({"anyone_hurt": True, "halted": True, "detected_by": source})
        self.claim.status = "halted_injury"
        r = self._reply([self._seg("injury_halt")], [])
        r.injury_alert = True
        r.state = self.state
        return r

    def _resume(self) -> Reply:
        self.claim.injury["halted"] = False
        self.claim.injury["resumed_after_safety"] = True
        self.claim.status = "in_progress"
        prev = self.halted_from or GREETING
        self.halted_from = None
        # re-ask whatever was interrupted; injury question is already answered (yes)
        if prev in (GREETING, INJURY_Q):
            return self._next([self._seg("resume")])
        self.state = prev
        return self._reply([self._seg("resume")], self.last_prompt or self._question_for(prev))

    # ------------------------------------------------------------------ flow
    def _next_state(self) -> str:
        c = self.claim
        if c.injury["anyone_hurt"] is None:
            return INJURY_Q
        if not c.policy_number.confirmed:
            return POLICY
        if not c.vehicle_number.confirmed:
            return VEHICLE
        if not c.incident_datetime.value:
            return DATETIME
        if not c.location.value:
            return LOCATION
        if not c.damaged_parts.value:
            return PARTS
        if c.third_party["involved"] is None:
            return THIRD_PARTY
        if c.third_party["involved"] and not self.tp_asked:
            return TP_VEHICLE
        return SUMMARY

    def _question_for(self, state: str) -> list[Segment]:
        if state == INJURY_Q:
            return [self._seg("ask_injury")]
        if state == POLICY:
            return [self._seg("ask_policy")]
        if state == VEHICLE:
            return [self._seg("ask_vehicle")]
        if state == DATETIME:
            return [self._seg("ask_datetime")]
        if state == LOCATION:
            return [self._seg("ask_location")]
        if state == PARTS:
            return [self._seg("ask_parts")]
        if state == THIRD_PARTY:
            return [self._seg("ask_third_party")]
        if state == TP_VEHICLE:
            return [self._seg("ask_tp_vehicle")]
        if state == SUMMARY:
            return [self._summary_segment()]
        return list(self.last_prompt)

    def _next(self, pre: list[Segment]) -> Reply:
        nxt = self._next_state()
        if nxt == VEHICLE and self.prefill_vehicle:
            value = self.prefill_vehicle
            self.prefill_vehicle = None
            self.state = VEHICLE
            self._trace("vehicle", "heard_in_story", chars=value)
            return self._propose_id("vehicle", value, value, pre)
        self.state = nxt
        if nxt == SUMMARY:
            self.return_to_summary = False
        return self._reply(pre, self._question_for(nxt))

    # ------------------------------------------------------------------ opportunistic fill
    def _opportunistic(self, text: str, a: Analysis) -> None:
        c = self.claim
        if not c.incident_datetime.value and self.state not in (DATETIME, DATETIME_TIME, DATETIME_AMPM):
            res = dtr.parse(text, self.now_fn(), self.lang, a.datetime)
            if res.complete and (res.day_offset is not None or res.hour is not None):
                self._set_datetime(res)
        if not c.location.value and a.location and self.state != LOCATION:
            c.location.value = a.location.strip()[:160]
        if not c.damaged_parts.value and self.state != PARTS:
            found = a.damaged_parts or partsmod.extract_parts(text)
            if found:
                c.damaged_parts.value = found
        if c.third_party["involved"] is None and self.state != THIRD_PARTY:
            tp = a.third_party if a.third_party is not None else partsmod.third_party(text)
            if tp is True:  # only a clear "another vehicle hit me" skips the question; "no" is always asked
                c.third_party["involved"] = tp
        if not c.meta.get("vehicle_type"):
            c.meta["vehicle_type"] = partsmod.vehicle_type(text)
        if not c.vehicle_number.confirmed and not self.prefill_vehicle and self.state in (GREETING, INJURY_Q):
            p = extract_vehicle(normalize_id(text, self.lang).text)
            if p and p.state_valid and len(p.value) >= 8:
                self.prefill_vehicle = p.value

    def _set_datetime(self, res: dtr.DTResult) -> None:
        assert res.value is not None
        self.claim.incident_datetime.value = res.value.isoformat()
        self.claim.meta["incident_datetime_display"] = dtr.fmt(res.value)

    # ------------------------------------------------------------------ state handlers
    def _on_greeting(self, text: str, a: Analysis) -> Reply:
        self._opportunistic(text, a)
        det = injury.detect(text)
        if det.reason == "negated":
            # "kisi ko chot nahi lagi" already answered the injury question
            self.claim.injury["anyone_hurt"] = False
            return self._next([self._seg("no_injury")])
        self.state = INJURY_Q
        return self._reply([], [self._seg("ask_injury")])

    def _on_injury_q(self, text: str, a: Analysis) -> Reply:
        det = injury.detect(text)
        yn = intents.yes_no(text)
        if yn == "no" or det.reason == "negated" or a.injury == "no":
            self.claim.injury["anyone_hurt"] = False
            self._opportunistic(text, a)
            return self._next([self._seg("no_injury")])
        n = self.attempts.get(INJURY_Q, 0) + 1
        self.attempts[INJURY_Q] = n
        if n >= 2:
            # still unclear after asking twice -> bias toward safety
            return self.halt_for_injury("unclear_bias_positive")
        return self._reply([], [self._seg("injury_unclear")])

    # ---- IDs
    def _on_policy(self, text: str, a: Analysis) -> Reply:
        return self._take_id("policy", text)

    def _on_vehicle(self, text: str, a: Analysis) -> Reply:
        return self._take_id("vehicle", text)

    def _on_tp_vehicle(self, text: str, a: Analysis) -> Reply:
        if intents.is_dont_know(text) or (intents.yes_no(text) == "no" and not normalize_id(text, self.lang).text):
            self.tp_asked = True
            return self._next([self._seg("tp_skip")])
        return self._take_id("tp_vehicle", text)

    def _trace(self, field: str, step: str, **data: object) -> None:
        """Explainability: every step from raw speech to confirmed ID, shown in the UI and stored on the claim."""
        tr = self.claim.meta.setdefault("id_trace", {}).setdefault(field, [])
        if len(tr) < 40:
            tr.append({"step": step, **{k: (str(v)[:120] if isinstance(v, str) else v) for k, v in data.items()}})

    def _take_id(self, field: str, text: str) -> Reply:
        stream = normalize_id(text, self.lang).text
        self._trace(field, "heard", said=text, chars=stream)
        key = f"attempts_{field}"
        n = self.attempts.get(key, 0) + 1
        self.attempts[key] = n
        if field == "policy":
            value = clean_policy(stream)
            if len(value) > 20:
                value = value[-20:] if n >= 2 else ""
            if not valid_policy(value):
                self._trace(field, "rejected", reason="policy numbers have 6-20 letters/digits", chars=value)
                return self._reply([self._seg("policy_invalid")], [self._seg("ask_policy")]) if n < 3 else self._reply([self._seg("policy_invalid")], [])
            return self._propose_id(field, value, stream, [])
        # vehicle / third-party vehicle
        p = extract_vehicle(stream)
        if p and p.state_valid:
            self.claim.meta["vehicle_format_valid" if field == "vehicle" else "tp_format_valid"] = True
            if p.value != stream:
                self._trace(field, "repaired", before=stream, after=p.value, repairs=p.repairs,
                            reason="kept only the plate pattern; fixed letter/digit look-alikes by position" if p.repairs else "dropped extra words around the plate")
            self._trace(field, "validated", value=p.value, state=p.segments[0], segments=p.segments)
            return self._propose_id(field, p.value, stream, [])
        if n >= 2 and 6 <= len(stream) <= 12:
            # never block: read back exactly what we heard and let the caller confirm or correct
            self.claim.meta["vehicle_format_valid" if field == "vehicle" else "tp_format_valid"] = False
            self._trace(field, "unusual_format", value=stream, reason="not a standard plate; reading back exactly what was heard")
            return self._propose_id(field, stream, stream, [])
        q = [self._seg("ask_vehicle")] if field == "vehicle" else [self._seg("ask_tp_vehicle")]
        self._trace(field, "rejected", reason="not a valid Indian plate (state code + district + series + number)", chars=stream)
        return self._reply([self._seg("vehicle_invalid")], q if n == 1 else [])

    def _segments(self, field: str, value: str) -> list[str]:
        return segment_policy(value) if field == "policy" else segment_vehicle(value)

    def _propose_id(self, field: str, value: str, heard: str, pre: list[Segment]) -> Reply:
        suggested = False
        if field in ("policy", "vehicle"):
            m = registry.best_match(value, "policy_number" if field == "policy" else "vehicle_number")
            if m and not m.exact:
                suggested = True
                self._trace(field, "registry_suggest", heard=value, suggestion=m.value, distance=m.distance,
                            reason="within sound-alike distance of a known record (e.g. M/N, B/D, 5/9)")
                heard, value = value, m.value
            elif m and m.exact:
                self._trace(field, "registry_match", value=value)
            else:
                self._trace(field, "registry_miss", value=value, reason="not in registry; never blocks, caller confirms")
        self.pending = {"field": field, "value": value, "heard": heard, "suggested": suggested, "rounds": 0}
        self.awaiting_detail = False
        self.state = {"policy": POLICY_CONFIRM, "vehicle": VEHICLE_CONFIRM, "tp_vehicle": TP_VEHICLE_CONFIRM}[field]
        return self._reply(pre, [self._readback_segment()])

    def _readback_segment(self) -> Segment:
        f, v = self.pending["field"], self.pending["value"]
        rb = readback(self._segments(f, v))
        if self.pending.get("suggested"):
            return Segment(prompts.t(self.lang, "suggest", rb=rb), None, self.lang)
        key = {"policy": "readback_policy", "vehicle": "readback_vehicle", "tp_vehicle": "readback_tp_vehicle"}[f]
        return Segment(prompts.t(self.lang, key, rb=rb), None, self.lang)

    def _on_policy_confirm(self, text: str, a: Analysis) -> Reply:
        return self._confirm(text)

    def _on_vehicle_confirm(self, text: str, a: Analysis) -> Reply:
        return self._confirm(text)

    def _on_tp_vehicle_confirm(self, text: str, a: Analysis) -> Reply:
        return self._confirm(text)

    def _confirm(self, text: str) -> Reply:
        f = self.pending["field"]
        cur = self.pending["value"]
        corr_field = "policy" if f == "policy" else "vehicle"
        yn = intents.yes_no(text)
        c = corrections.parse_correction(corr_field, cur, text, self.lang)
        if c.kind in ("replace", "full") and c.new_value and c.new_value != cur:
            self._trace(f, "correction", said=text, kind=c.kind, old=c.old_part or cur, new=c.new_part or c.new_value, value=c.new_value)
            self.pending.update({"value": c.new_value, "suggested": False})
            self.pending["rounds"] += 1
            self.awaiting_detail = False
            if self.pending["rounds"] > 5:
                return self._restart_field(f)
            return self._reply([], [self._readback_segment()])
        if yn == "yes" and c.kind not in ("restart", "no_detail"):
            return self._commit_id()
        if c.kind == "restart":
            return self._restart_field(f)
        if c.kind == "no_detail" or yn == "no":
            if self.pending.get("suggested"):
                # caller rejected the registry suggestion -> read back exactly what was heard
                self._trace(f, "suggestion_rejected", said=text, value=self.pending["heard"])
                self.pending.update({"value": self.pending["heard"], "suggested": False})
                return self._reply([self._seg("ok")], [self._readback_segment()])
            self.awaiting_detail = True
            self._trace(f, "which_part", said=text)
            return self._reply([], [self._seg("which_part")])
        if self.awaiting_detail:
            # The caller tried to say the correct part but we could not place it -> take it as a full re-say
            stream = normalize_id(text, self.lang).text
            if len(stream) >= 6:
                return self._take_id(f, text)
        rb = readback(self._segments(f, cur))
        return self._reply([], [Segment(prompts.t(self.lang, "confirm_yesno", rb=rb), None, self.lang)])

    def _restart_field(self, f: str) -> Reply:
        self._trace(f, "restart")
        self.pending = {}
        self.awaiting_detail = False
        self.attempts[f"attempts_{f}"] = 0
        self.state = {"policy": POLICY, "vehicle": VEHICLE, "tp_vehicle": TP_VEHICLE}[f]
        return self._reply([self._seg("restart_field")], self._question_for(self.state) if f != "tp_vehicle" else [self._seg("ask_tp_vehicle")])

    def _commit_id(self) -> Reply:
        f, v = self.pending["field"], self.pending["value"]
        self._trace(f, "confirmed", value=v)
        c = self.claim
        if f == "policy":
            c.policy_number.value, c.policy_number.confirmed = v, True
            c.meta["policy_registry_match"] = "exact" if registry.lookup(policy=v) else "not_found"
        elif f == "vehicle":
            c.vehicle_number.value, c.vehicle_number.confirmed = v, True
            c.meta["vehicle_registry_match"] = "exact" if registry.lookup(vehicle=v) else "not_found"
        else:
            c.third_party["vehicle_number"], c.third_party["vehicle_confirmed"] = v, True
            self.tp_asked = True
        self.pending = {}
        self.awaiting_detail = False
        return self._next([self._seg("confirmed")])

    # ---- date / time
    def _on_datetime(self, text: str, a: Analysis) -> Reply:
        res = dtr.parse(text, self.now_fn(), self.lang, a.datetime, bare_hour=True)
        self._opportunistic(text, a)
        return self._dt_result(res, text)

    def _dt_result(self, res: dtr.DTResult, text: str) -> Reply:
        if res.complete:
            self._set_datetime(res)
            self.dt_pending = None
            return self._next([Segment(prompts.t(self.lang, "datetime_ack", dt=self.claim.meta["incident_datetime_display"]), None, self.lang)])
        if res.needs_ampm:
            self.dt_pending = res
            self.state = DATETIME_AMPM
            tstr = f"{res.hour}:{(res.minute or 0):02d}"
            return self._reply([], [Segment(prompts.t(self.lang, "ask_ampm", time=tstr), None, self.lang)])
        if res.needs_time and res.day_offset is not None:
            if intents.is_dont_know(text):
                return self._accept_day_only(res)
            self.dt_pending = res
            self.state = DATETIME_TIME
            return self._reply([], [self._seg("ask_time")])
        n = self.attempts.get(DATETIME, 0) + 1
        self.attempts[DATETIME] = n
        if n >= 3 or intents.is_dont_know(text):
            self.claim.incident_datetime.value = "unknown"
            self.claim.meta["incident_datetime_display"] = prompts.t(self.lang, "unknown")
            return self._next([self._seg("ok")])
        self.state = DATETIME
        return self._reply([self._seg("not_understood")], [self._seg("ask_datetime")])

    def _accept_day_only(self, res: dtr.DTResult) -> Reply:
        now = self.now_fn()
        from datetime import timedelta
        d = (now - timedelta(days=res.day_offset or 0)).date()
        self.claim.incident_datetime.value = d.isoformat()
        self.claim.meta["incident_datetime_display"] = f"{d.day} {d.strftime('%b')} {d.year}, time {prompts.t(self.lang, 'unknown')}"
        self.dt_pending = None
        return self._next([self._seg("ok")])

    def _on_datetime_time(self, text: str, a: Analysis) -> Reply:
        pend = self.dt_pending or dtr.DTResult()
        if intents.is_dont_know(text) and pend.day_offset is not None:
            return self._accept_day_only(pend)
        res = dtr.parse(text, self.now_fn(), self.lang, a.datetime, bare_hour=True)
        if res.day_offset is None and pend.day_offset is not None:
            # evaluate the time against the day the caller already gave
            day_hint = dict(a.datetime or {})
            day_hint["day"] = {0: "today", 1: "yesterday", 2: "day_before"}[pend.day_offset]
            res = dtr.parse(text, self.now_fn(), self.lang, day_hint, bare_hour=True)
        return self._dt_result(res, text)

    def _on_datetime_ampm(self, text: str, a: Analysis) -> Reply:
        pend = self.dt_pending
        if pend is None:
            self.state = DATETIME
            return self._reply([], [self._seg("ask_datetime")])
        hint_ampm = (a.datetime or {}).get("ampm") if a.datetime else None
        res = dtr.apply_ampm(pend, text if not hint_ampm or hint_ampm == "unknown" else f"{text} {hint_ampm}", self.now_fn())
        if res.complete:
            return self._dt_result(res, text)
        n = self.attempts.get(DATETIME_AMPM, 0) + 1
        self.attempts[DATETIME_AMPM] = n
        if n >= 2:
            # pick the most recent past reading and keep it unconfirmed; summary read-back will confirm
            now = self.now_fn()
            h = pend.hour or 0
            cand = [x for x in ((h % 12) + 12, h % 12)]
            for hh in cand:
                pend.hour = hh
                r2 = dtr.finalize(dtr.DTResult(day_offset=pend.day_offset, hour=hh, minute=pend.minute), now)
                if r2.value and r2.value <= now:
                    return self._dt_result(r2, text)
        tstr = f"{pend.hour}:{(pend.minute or 0):02d}"
        return self._reply([], [Segment(prompts.t(self.lang, "ask_ampm", time=tstr), None, self.lang)])

    # ---- location / parts / third party
    _LOC_FILLERS = ["accident", "hua", "hua tha", "hui", "it happened", "happened", "at", "near", "mein", "pe hua", "the", "was", "on", "हुआ", "हुआ था", "पर हुआ", "में"]

    def _on_location(self, text: str, a: Analysis) -> Reply:
        loc = (a.location or "").strip()
        if not loc:
            loc = text.strip().strip(".,!?। ")
        if intents.is_dont_know(text) and not a.location:
            loc = prompts.t(self.lang, "unknown")
        if len(loc) < 2:
            return self._reply([self._seg("not_understood")], [self._seg("ask_location")])
        self.claim.location.value = loc[:160]
        self._opportunistic(text, a)
        return self._next([Segment(prompts.t(self.lang, "location_ack", loc=self.claim.location.value), None, self.lang)])

    def _on_parts(self, text: str, a: Analysis) -> Reply:
        found = a.damaged_parts or partsmod.extract_parts(text)
        n = self.attempts.get(PARTS, 0) + 1
        self.attempts[PARTS] = n
        if not found:
            if n >= 2 and len(tokenize(text)) >= 1 and not intents.yes_no(text):
                found = [text.strip()[:80]]
            else:
                return self._reply([], [self._seg("ask_parts_again")])
        self.claim.damaged_parts.value = found
        self._opportunistic(text, a)
        return self._next([Segment(prompts.t(self.lang, "parts_ack", parts=", ".join(found)), None, self.lang)])

    def _on_third_party(self, text: str, a: Analysis) -> Reply:
        tp = partsmod.third_party(text)
        if tp is None:
            yn = intents.yes_no(text)
            tp = True if yn == "yes" else False if yn == "no" else a.third_party
        if tp is None:
            n = self.attempts.get(THIRD_PARTY, 0) + 1
            self.attempts[THIRD_PARTY] = n
            return self._reply([self._seg("not_understood")], [self._seg("ask_third_party")])
        self.claim.third_party["involved"] = tp
        if tp:
            p = extract_vehicle(normalize_id(text, self.lang).text)
            if p and p.state_valid and len(p.value) >= 8:
                self.state = TP_VEHICLE
                return self._propose_id("tp_vehicle", p.value, p.value, [])
        return self._next([self._seg("ok")])

    # ---- summary
    def _summary_segment(self) -> Segment:
        c = self.claim
        tp = c.third_party
        if tp["involved"]:
            tp_txt = prompts.t(self.lang, "yes") + (", " + readback(segment_vehicle(tp["vehicle_number"])) if tp["vehicle_number"] else "")
        else:
            tp_txt = prompts.t(self.lang, "no")
        inj = prompts.t(self.lang, "yes") if c.injury["anyone_hurt"] else prompts.t(self.lang, "no")
        txt = prompts.t(
            self.lang, "summary",
            policy=readback(segment_policy(str(c.policy_number.value))),
            vehicle=readback(segment_vehicle(str(c.vehicle_number.value))),
            dt=c.meta.get("incident_datetime_display") or prompts.t(self.lang, "unknown"),
            loc=c.location.value or prompts.t(self.lang, "unknown"),
            parts=", ".join(c.damaged_parts.value) if c.damaged_parts.value else prompts.t(self.lang, "none"),
            tp=tp_txt, inj=inj,
        )
        return Segment(txt, None, self.lang)

    def _field_from_text(self, text: str) -> str | None:
        t = clean(text)
        # check more specific phrases first (vehicle before policy, since 'vehicle number' contains 'number')
        for st in (THIRD_PARTY, VEHICLE, POLICY, DATETIME, LOCATION, PARTS):
            if contains_any(t, FIELD_KEYWORDS[st]):
                return st
        return None

    def _on_summary(self, text: str, a: Analysis) -> Reply:
        yn = intents.yes_no(text)
        target = self._field_from_text(text)
        if yn == "yes" and not target:
            c = self.claim
            for f in (c.incident_datetime, c.location, c.damaged_parts):
                f.confirmed = True
            c.status = "complete"
            c.meta["completed_at"] = datetime.now().isoformat()
            self.state = COMPLETE
            return self._reply([Segment(prompts.t(self.lang, "complete", ref=" ".join(c.reference)), None, self.lang)], [])
        if target:
            return self._reopen(target)
        if yn == "no":
            self.state = SUMMARY_FIX
            return self._reply([], [self._seg("summary_fix")])
        return self._reply([], [self._summary_segment()])

    def _on_summary_fix(self, text: str, a: Analysis) -> Reply:
        target = self._field_from_text(text)
        if not target:
            return self._reply([self._seg("not_understood")], [self._seg("summary_fix")])
        return self._reopen(target)

    def _reopen(self, target: str) -> Reply:
        c = self.claim
        self.return_to_summary = True
        if target == POLICY:
            c.policy_number.value, c.policy_number.confirmed = "", False
            self.attempts["attempts_policy"] = 0
        elif target == VEHICLE:
            c.vehicle_number.value, c.vehicle_number.confirmed = "", False
            self.attempts["attempts_vehicle"] = 0
        elif target == DATETIME:
            c.incident_datetime.value = ""
            c.meta["incident_datetime_display"] = ""
            self.attempts[DATETIME] = 0
        elif target == LOCATION:
            c.location.value = ""
        elif target == PARTS:
            c.damaged_parts.value = []
            self.attempts[PARTS] = 0
        elif target == THIRD_PARTY:
            c.third_party.update({"involved": None, "vehicle_number": "", "vehicle_confirmed": False})
            self.tp_asked = False
        self.state = target
        return self._reply([self._seg("ok")], self._question_for(target))

    def _on_complete(self, text: str, a: Analysis) -> Reply:
        return self._reply([Segment(prompts.t(self.lang, "complete", ref=" ".join(self.claim.reference)), None, self.lang)], [])
