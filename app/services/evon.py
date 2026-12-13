"""Gnani Evon v3.5 (OpenAI-compatible chat completions) for understanding free-text answers.

- Thinking disabled (reasoning_effort=none) for latency.
- json_schema structured output, temperature 0.
- Never asked to extract policy/vehicle numbers (Evon also masks some IDs in output).
- Always called directly on Gnani (Prune's hosted gateway serves Claude/OpenAI/Gemini/OpenRouter only).
- Any failure or timeout -> None, and the engine falls back to rules.
"""
from __future__ import annotations

import json
import logging
import time

import httpx

from ..config import settings
from ..dialogue.analysis import Analysis

log = logging.getLogger("claimvoice.evon")

SYSTEM_PROMPT = """You are the understanding module of a roadside motor-insurance claim voice agent in India.
You receive ONE caller utterance (speech-to-text output, may be noisy, code-mixed, any Indian language)
plus the question the agent just asked. Return ONLY the JSON object described by the schema.

Rules:
- injury: "yes" if the utterance says or suggests that ANY person is hurt, bleeding, unconscious, needs an
  ambulance or hospital, or if it is ambiguous/uncertain ("thodi chot", "maybe hurt"). "no" only if it clearly
  says nobody is hurt. "unclear" if injury is not mentioned at all. When in doubt between yes and no, say "yes".
- intent: yes | no | correction | restart | repeat | ask_outcome (asks about approval, money, payout, fault) |
  safe (says everyone is now safe / help arrived) | dont_know | other.
- language: ISO 639-1 code of the dominant spoken language (hi, en, kn, ta, te, ml, mr, bn, gu, pa).
- location: the place of the accident in the caller's own words (keep landmarks), else "".
- damaged_parts: short English names of damaged vehicle parts (e.g. "front bumper", "mudguard", "headlight").
- datetime: day = today | yesterday | day_before | unknown ("kal" about a past accident = yesterday);
  time = "HH:MM" in 24h ONLY if am/pm is clear from words like subah/shaam/raat/morning/night, otherwise "HH:MM"
  as spoken in 12h; ampm = am | pm | unknown.
- third_party: true if another vehicle/person's vehicle was involved, false if clearly not, null if not mentioned.
- NEVER output policy numbers, vehicle registration numbers or any other identifiers.
- NEVER judge approval, payout or fault."""

SCHEMA = {
    "name": "claim_turn",
    "schema": {
        "type": "object",
        "properties": {
            "injury": {"type": "string", "enum": ["yes", "no", "unclear"]},
            "intent": {"type": "string", "enum": ["yes", "no", "correction", "restart", "repeat", "ask_outcome", "safe", "dont_know", "other"]},
            "language": {"type": "string"},
            "location": {"type": "string"},
            "damaged_parts": {"type": "array", "items": {"type": "string"}},
            "datetime": {
                "type": "object",
                "properties": {
                    "day": {"type": "string", "enum": ["today", "yesterday", "day_before", "unknown"]},
                    "time": {"type": "string"},
                    "ampm": {"type": "string", "enum": ["am", "pm", "unknown"]},
                },
                "required": ["day", "time", "ampm"],
                "additionalProperties": False,
            },
            "third_party": {"type": ["boolean", "null"]},
        },
        "required": ["injury", "intent", "language", "location", "damaged_parts", "datetime", "third_party"],
        "additionalProperties": False,
    },
}

INJURY_ONLY_PROMPT = """Classify whether this roadside accident utterance (any Indian language, may be code-mixed,
may contain speech-recognition errors) says or suggests that ANY person is hurt, injured, bleeding, unconscious,
or needs an ambulance/hospital. Ambiguous or uncertain mentions count as yes. Clear statements that nobody is
hurt are no. If injury is not mentioned, answer no. Reply with JSON {"injury": "yes"|"no"}."""

_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(settings.llm_timeout_s, connect=3.0),
                                    limits=httpx.Limits(max_keepalive_connections=10))
    return _client


async def chat_json(messages: list[dict], schema: dict | None = None, max_tokens: int = 300,
                    timeout: float | None = None) -> dict | None:
    if not settings.gnani_api_key:
        return None
    url = f"{settings.gnani_base_url}/v1/chat/completions"
    headers = {"X-API-Key-ID": settings.gnani_api_key, "Content-Type": "application/json"}
    body: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
        "reasoning_effort": "none",
        "response_format": {"type": "json_schema", "json_schema": schema} if schema else {"type": "json_object"},
    }
    try:
        resp = await client().post(url, headers=headers, json=body, timeout=timeout or settings.llm_timeout_s)
        if resp.status_code != 200:
            log.warning("evon http %s: %s", resp.status_code, resp.text[:200])
            return None
        data = resp.json()
        choice = data["choices"][0]
        if choice.get("finish_reason") not in (None, "stop", "end_turn"):
            log.warning("llm finish_reason=%s", choice.get("finish_reason"))
            return None
        return _parse_json(choice["message"].get("content") or "")
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
        log.warning("llm call failed: %s", type(e).__name__)
        return None


def _parse_json(content: str) -> dict:
    """Parse a JSON object, tolerating ```json fences or text around it."""
    content = content.strip()
    try:
        return json.loads(content)
    except ValueError:
        start, end = content.find("{"), content.rfind("}")
        if start < 0 or end <= start:
            raise
        return json.loads(content[start:end + 1])


async def analyze(text: str, last_question: str, state: str, lang: str) -> Analysis | None:
    t0 = time.perf_counter()
    user = f"Agent asked (state={state}, session language={lang}): {last_question}\nCaller said: {text}"
    data = await chat_json([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}], SCHEMA)
    if not data:
        return None
    dt = data.get("datetime") or {}
    return Analysis(
        injury=data.get("injury"),
        intent=data.get("intent"),
        language=(data.get("language") or "").lower()[:2] or None,
        location=(data.get("location") or "").strip() or None,
        damaged_parts=[p.strip() for p in data.get("damaged_parts") or [] if isinstance(p, str) and p.strip()][:10],
        datetime={"day": dt.get("day", "unknown"), "time": dt.get("time", ""), "ampm": dt.get("ampm", "unknown")} if dt else None,
        third_party=data.get("third_party"),
        source="evon",
        latency_ms=int((time.perf_counter() - t0) * 1000),
    )


async def classify_injury(text: str) -> bool | None:
    data = await chat_json(
        [{"role": "system", "content": INJURY_ONLY_PROMPT}, {"role": "user", "content": text}],
        {"name": "injury", "schema": {"type": "object", "properties": {"injury": {"type": "string", "enum": ["yes", "no"]}}, "required": ["injury"], "additionalProperties": False}},
        max_tokens=20,
    )
    if not data:
        return None
    return data.get("injury") == "yes"
