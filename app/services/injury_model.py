"""Layer-3 injury detector: the custom model trained with Adaption (optional).

Endpoint contract (configure INJURY_MODEL_URL): POST {"text": "..."} -> {"injury": bool, "score": float}.
By default it runs in SHADOW mode: its verdict is logged next to the keyword + Evon verdicts
(data/shadow_injury.jsonl, text hashed, no PII) so recall/false-alarm can be compared offline.
Set INJURY_MODEL_LIVE=true only if it improves recall without adding noticeable latency.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path

import httpx

from ..config import ROOT, settings

log = logging.getLogger("claimvoice.injury_model")
SHADOW_LOG = ROOT / "data" / "shadow_injury.jsonl"


async def classify(text: str) -> tuple[bool | None, int]:
    if not settings.injury_model_url:
        return None, 0
    t0 = time.perf_counter()
    headers = {"Content-Type": "application/json"}
    if settings.injury_model_api_key:
        headers["Authorization"] = f"Bearer {settings.injury_model_api_key}"
    try:
        async with httpx.AsyncClient(timeout=2.5) as c:
            r = await c.post(settings.injury_model_url, headers=headers, json={"text": text})
        if r.status_code != 200:
            return None, int((time.perf_counter() - t0) * 1000)
        j = r.json()
        return bool(j.get("injury")), int((time.perf_counter() - t0) * 1000)
    except (httpx.HTTPError, ValueError):
        return None, int((time.perf_counter() - t0) * 1000)


def log_shadow(text: str, keyword: bool, evon: bool | None, model: bool | None, model_ms: int) -> None:
    try:
        SHADOW_LOG.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "ts": time.time(),
            "text_sha1": hashlib.sha1(text.encode()).hexdigest()[:16],
            "keyword": keyword, "evon": evon, "model": model, "model_ms": model_ms,
        }
        with SHADOW_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except OSError:
        pass
