"""Pre-generate audio for every FIXED phrase in every language (greeting, 112 warning, confirmations ...).

Fixed phrases then start playing instantly (no TTS round trip) and cost no credits at runtime.
Output: audio_cache/<lang>/<hash>.pcm (raw PCM16 mono at TTS_SAMPLE_RATE) - commit this folder.

Usage: python -m tools.pregen_audio [--langs hi,en,kn] [--force]
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.dialogue import prompts  # noqa: E402
from app.services.gnani_tts import cache_path, synth_rest  # noqa: E402


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", default=",".join(prompts.LANGS))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if not settings.gnani_api_key:
        sys.exit("Set GNANI_API_KEY in .env first.")
    keys = prompts.fixed_keys()
    # injury warning first: it is the most latency-critical phrase
    keys.sort(key=lambda k: (k not in ("injury_halt", "still_halted", "ask_injury"), k))
    made = skipped = failed = chars = 0
    for lang in a.langs.split(","):
        for k in keys:
            text = prompts.t(lang, k)
            p = cache_path(text, lang)
            if p.exists() and not a.force:
                skipped += 1
                continue
            data = await synth_rest(text, lang)
            if not data:
                failed += 1
                print(f"FAIL {lang}/{k}")
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            made += 1
            chars += len(text)
            print(f"ok   {lang}/{k} ({len(data) / (2 * settings.tts_sample_rate):.1f}s)")
    print(f"\nGenerated {made}, cached {skipped}, failed {failed}. Characters synthesised: {chars}.")


if __name__ == "__main__":
    asyncio.run(main())
