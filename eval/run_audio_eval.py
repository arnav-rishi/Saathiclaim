"""Audio-level eval (spends Gnani credits; capped).

Pipeline per caller utterance:
  Timbre TTS (16 kHz PCM, cached on disk) -> traffic noise at SNR -> Prisma v3.0 REST STT -> dialogue engine.
The simulated caller reacts to the agent's read-backs exactly like the text eval, so the score includes
the read-back + correction loop. We also log first-pass ID accuracy (before any correction).

Usage:
  python -m eval.run_audio_eval --limit 10 --snr clean,10,5          # dry run: prints the budget
  python -m eval.run_audio_eval --limit 10 --snr clean,10,5 --yes    # actually runs
Writes eval/results_audio.md and eval/runs/audio_<ts>.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.dialogue import engine as E  # noqa: E402
from app.nlu.normalizer import normalize_id  # noqa: E402
from app.nlu.validators import clean_policy, extract_vehicle  # noqa: E402
from app.services.gnani_stt import pcm_to_wav, stt_language_param  # noqa: E402

from eval.noise import mix  # noqa: E402
from eval.report import table  # noqa: E402
from eval.simulator import Caller, NOW, score  # noqa: E402

HERE = Path(__file__).resolve().parent
TTS_CACHE = HERE / "audio" / "tts"
FIRST_PASS: list[dict] = []
USAGE = {"tts_chars": 0, "stt_seconds": 0.0, "tts_calls": 0, "stt_calls": 0}


def tts16k(text: str, lang: str, client: httpx.Client) -> bytes:
    h = hashlib.sha1(f"{settings.tts_voice}|{lang}|{text}".encode()).hexdigest()[:20]
    p = TTS_CACHE / lang / f"{h}.pcm"
    if p.exists():
        return p.read_bytes()
    r = client.post(f"{settings.gnani_base_url}/api/v1/tts/inference", headers={"X-API-Key-ID": settings.gnani_api_key},
                    json={"text": text, "model": settings.tts_model, "voice": settings.tts_voice, "language": f"{lang}-IN",
                          "audio_config": {"sample_rate": 16000, "container": "raw", "encoding": "linear_pcm", "num_channels": 1, "sample_width": 2}},
                    timeout=60)
    r.raise_for_status()
    USAGE["tts_chars"] += len(text)
    USAGE["tts_calls"] += 1
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(r.content)
    return r.content


def stt(pcm: bytes, language: str, client: httpx.Client) -> tuple[str, str | None]:
    r = client.post(f"{settings.gnani_base_url}/stt/v3", headers={"X-API-Key-ID": settings.gnani_api_key},
                    files={"audio_file": ("u.wav", pcm_to_wav(pcm), "audio/wav")},
                    data={"model": settings.stt_model, "language_code": language, "format": settings.stt_format}, timeout=60)
    USAGE["stt_seconds"] += len(pcm) / 32000
    USAGE["stt_calls"] += 1
    if r.status_code != 200:
        return "", None
    j = r.json()
    return (j.get("transcript") or "").strip(), j.get("detected_language_code")


def run_one(truth: dict, snr: float | None, seed: int, client: httpx.Client, max_turns: int = 40) -> dict:
    eng = E.ClaimEngine(None, now_fn=lambda: NOW)
    eng.start()
    caller = Caller(truth, "clean", seed)
    turns = 0
    while eng.state != E.COMPLETE and turns < max_turns:
        said = caller.respond(eng)
        audio = mix(tts16k(said, truth["lang"], client), snr, offset=seed * 7919 + turns * 104729)
        heard, det = stt(audio, stt_language_param(eng.lang if eng.lang_locked else None), client)
        if eng.state in (E.POLICY, E.VEHICLE):
            stream = normalize_id(heard, truth["lang"]).text
            got = clean_policy(stream) if eng.state == E.POLICY else ((extract_vehicle(stream) or type("x", (), {"value": stream})).value)
            want = truth["policy"] if eng.state == E.POLICY else truth["vehicle"]
            FIRST_PASS.append({"field": eng.state, "lang": truth["lang"], "snr": "clean" if snr is None else f"{snr:g} dB", "exact": got == want})
        det_lang = (det or "").split("-")[0] or None
        eng.handle(heard, None, det_lang)
        turns += 1
    s = score(truth, eng.claim)
    return {"id": truth["id"], "lang": truth["lang"], "condition": "clean" if snr is None else f"{snr:g} dB SNR",
            "turns": turns, "complete": eng.state == E.COMPLETE, "corrections": caller.corrections, **s}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--snr", default="clean,10,5")
    ap.add_argument("--langs", default="hi,en,kn,ta,te")
    ap.add_argument("--yes", action="store_true", help="actually spend credits")
    a = ap.parse_args()
    if not settings.gnani_api_key:
        sys.exit("GNANI_API_KEY is not set (.env).")
    claims = [c for c in json.loads((HERE / "claims.json").read_text(encoding="utf-8"))["claims"] if c["lang"] in a.langs.split(",")][: a.limit]
    snrs = [None if s.strip() == "clean" else float(s) for s in a.snr.split(",")]
    est_utts = len(claims) * len(snrs) * 13
    print(f"Plan: {len(claims)} claims x {len(snrs)} SNR levels ~ {est_utts} STT calls (~{est_utts * 2.5 / 60:.0f} min audio) "
          f"and ~{len(claims) * 13} TTS calls (cached across SNR levels and reruns).")
    if not a.yes:
        print("Dry run. Re-run with --yes to execute. Check Gnani pricing per STT minute / TTS character first.")
        return
    results = []
    t0 = time.time()
    with httpx.Client() as client:
        for snr in snrs:
            for i, c in enumerate(claims):
                r = run_one(c, snr, i, client)
                results.append(r)
                print(f"{r['condition']:>12} {r['id']}: weighted={r['weighted']:.2f} complete={r['complete']} turns={r['turns']}")
    fp_lines = ["| field | SNR | n | first-pass exact |", "|---|---|---|---|"]
    keys = sorted({(f["field"], f["snr"]) for f in FIRST_PASS})
    for fld, snr in keys:
        rows = [f for f in FIRST_PASS if f["field"] == fld and f["snr"] == snr]
        fp_lines.append(f"| {fld} | {snr} | {len(rows)} | {100 * sum(r['exact'] for r in rows) / len(rows):.0f}% |")
    md = "\n".join([
        "# Audio-level eval (Timbre TTS -> traffic noise -> Prisma v3.0 STT -> engine)", "",
        f"Run {time.strftime('%Y-%m-%d %H:%M')} IST-local, {len(claims)} claims, voice `{settings.tts_voice}`, STT format `{settings.stt_format}`. "
        f"Usage: {USAGE['stt_calls']} STT calls ({USAGE['stt_seconds'] / 60:.1f} min), {USAGE['tts_calls']} new TTS calls ({USAGE['tts_chars']} chars). "
        f"Wall time {time.time() - t0:.0f}s.", "",
        "## Final claim accuracy (after read-back and voice corrections)", "", table(results, ("condition",)), "",
        "## By language", "", table(results, ("lang", "condition")), "",
        "## First-pass ID recognition (before any read-back/correction)", "", *fp_lines, "",
    ])
    (HERE / "results_audio.md").write_text(md, encoding="utf-8")
    (HERE / "runs").mkdir(exist_ok=True)
    (HERE / "runs" / f"audio_{int(time.time())}.json").write_text(json.dumps({"results": results, "first_pass": FIRST_PASS, "usage": USAGE}, indent=1), encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
