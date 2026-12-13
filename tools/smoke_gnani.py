"""Verify every external contract with your real keys (run this first after filling .env).

Checks: Evon JSON extraction, Timbre REST + streaming TTS, Prisma REST + streaming STT
(round trip on Timbre audio), and one Prune request (which also unlocks Prune's 30-day Pro).
Uses the app's own service code, so a pass here means the live agent's code paths work.

Usage: python -m tools.smoke_gnani
"""
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.config import settings  # noqa: E402
from app.services import evon, prune  # noqa: E402
from app.services.gnani_stt import SttStream, transcribe_rest  # noqa: E402
from app.services.gnani_tts import TtsSession  # noqa: E402

OK, FAIL = "PASS", "FAIL"


def line(name: str, ok: bool, detail: str = "") -> None:
    print(f"[{OK if ok else FAIL}] {name}{(' - ' + detail) if detail else ''}")


async def tts16k_rest(text: str, lang: str) -> bytes | None:
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"{settings.gnani_base_url}/api/v1/tts/inference", headers={"X-API-Key-ID": settings.gnani_api_key},
                         json={"text": text, "model": settings.tts_model, "voice": settings.tts_voice, "language": lang,
                               "audio_config": {"sample_rate": 16000, "container": "raw", "encoding": "linear_pcm"}})
    if r.status_code != 200:
        print("   TTS REST body:", r.text[:300])
        return None
    return r.content


def check_prune() -> None:
    if not prune.enabled():
        print("[SKIP] Prune: PRUNE_API_KEY not set")
        return
    import anthropic
    t = time.perf_counter()
    name = f"Prune gateway request ({settings.prune_model}, Anthropic SDK)"
    try:
        raw = prune.client().messages.with_raw_response.create(
            model=settings.prune_model, max_tokens=64,
            system="You are a concise assistant.",  # Prune needs a top-level system prompt (see app/services/prune.py)
            messages=[{"role": "user", "content": "Reply with just the word OK."}],
        )
        msg = raw.parse()
        text = next((b.text for b in msg.content if b.type == "text"), "")
        provider = raw.headers.get("x-prune-provider", "?")
        line(name, bool(text), f"{int((time.perf_counter() - t) * 1000)} ms, provider={provider}, cache_hit={raw.headers.get('x-prune-cache-hit', 'false')} -> {text!r}")
    except anthropic.APIStatusError as e:
        line(name, False, f"{e.status_code} {str(e.message)[:300]}")
    except anthropic.APIConnectionError as e:
        line(name, False, f"connection error: {e}")


async def main() -> None:
    if not settings.gnani_api_key:
        print("GNANI_API_KEY not set: skipping Gnani checks.\n")
        check_prune()
        return
    print(f"Base {settings.gnani_base_url} | STT {settings.stt_model}/{settings.stt_format} | LLM {settings.llm_model} | TTS {settings.tts_model}/{settings.tts_voice}\n")

    t = time.perf_counter()
    a = await evon.analyze("kal raat 9 baje Indiranagar signal pe meri bike ka mudguard toot gaya, kisi ko chot nahi lagi",
                           "Please tell me briefly what happened.", "greeting", "hi")
    line("Evon analyze (json_schema, thinking off)", a is not None, f"{int((time.perf_counter() - t) * 1000)} ms -> {a}")
    inj = await evon.classify_injury("ek aadmi ko chot lagi hai")
    line("Evon injury classifier", inj is True, f"returned {inj}")

    text = "Mera gaadi number K A zero five M X four three two one hai"
    t = time.perf_counter()
    pcm = await tts16k_rest(text, "hi-IN")
    line("Timbre REST TTS (16 kHz raw)", bool(pcm), f"{len(pcm or b'')} bytes in {int((time.perf_counter() - t) * 1000)} ms")
    if pcm:
        Path("scratch_smoke.pcm").write_bytes(pcm)
        r = await transcribe_rest(pcm, "hi-IN,en-IN")
        line("Prisma REST STT", bool(r.text), f"{r.latency_ms} ms -> '{r.text}' ({r.language})")
        r2 = await transcribe_rest(pcm, "indic-auto")
        line("Prisma REST STT indic-auto", bool(r2.text), f"'{r2.text}' detected={r2.language}")

        for lang_param in ("hi-IN,en-IN", "indic-auto"):
            s = SttStream(lang_param)
            await s.start()
            for i in range(0, len(pcm), 1024):
                await s.send(pcm[i:i + 1024])
                await asyncio.sleep(0.032)
            t = time.perf_counter()
            res = await s.finish()
            line(f"Prisma streaming STT + commit ({lang_param})", res.source == "stream" and bool(res.text),
                 f"source={res.source}, finalize {int((time.perf_counter() - t) * 1000)} ms -> '{res.text}'")

    tts = TtsSession()
    t = time.perf_counter()
    first, total = None, 0
    async for chunk in tts.synth("Kya kisi ko chot lagi hai?", "hi"):
        first = first or (time.perf_counter() - t)
        total += len(chunk)
    await tts.close()
    line("Timbre streaming TTS", total > 0, f"first chunk {int((first or 0) * 1000)} ms, {total} bytes")

    check_prune()

if __name__ == "__main__":
    asyncio.run(main())
