"""Synthetic multilingual claim utterances generated with Claude (offline only, never on the live voice path).

Generates labelled caller utterances: injury / no-injury (incl. negations and ambiguous phrasing),
messy spoken IDs, corrections, and STT-style errors. Output feeds:
  - tools/export_adaption.py         -> dataset for training the custom injury model on Adaption
  - eval/run_injury_eval.py --extra  -> more test cases

Routing:
  - PRUNE_API_KEY set  -> the official `anthropic` SDK pointed at Prune (base_url api.withprune.com, Prune
                          key; your Anthropic key is vaulted in Prune). Model: PRUNE_MODEL.
  - otherwise          -> the same SDK straight to Anthropic (ANTHROPIC_API_KEY or `ant auth login`).
                          Model: ANTHROPIC_MODEL.
The JSON contract is stated in the prompt and parsed leniently (Prune strips output_config); direct calls
also get structured outputs.
Default model: Claude Haiku 5.5 (cheapest). Refusals are skipped.

Usage: python -m tools.gen_synthetic --per-lang 40 --langs hi,en,kn,ta,te
Writes data/synthetic/gen_<ts>.jsonl (rows: {lang, text, injury, kind, source_model})
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import anthropic  # noqa: E402

from app.config import ROOT, settings  # noqa: E402
from app.nlu.langdetect import LANG_NAMES  # noqa: E402
from app.services import prune  # noqa: E402

OUT_DIR = ROOT / "data" / "synthetic"

KINDS = {
    "injury_clear": (True, "a caller at a road accident clearly says someone (themselves, a passenger, a pedestrian or the other driver) is hurt, bleeding, unconscious or needs an ambulance"),
    "injury_ambiguous": (True, "a caller vaguely or uncertainly suggests someone might be slightly hurt (e.g. 'thodi chot', 'I think he hurt his hand', 'not sure if she is okay')"),
    "no_injury_negated": (False, "a caller explicitly says nobody is hurt, using a negation (e.g. 'koi hurt nahi hua', 'no one is injured')"),
    "damage_only": (False, "a caller describes only vehicle damage (bumper, headlight, mudguard, door, scratches, dents), no people mentioned"),
    "id_spoken": (False, "a caller dictates an Indian vehicle registration number or an insurance policy number in a messy spoken way (double/triple digits, 'M for Mango', native number words, fillers)"),
    "correction": (False, "a caller corrects a single part of a number the agent read back, like 'nahi, MX nahi, MK' or 'last digit 7 hai'"),
}

SYSTEM = ("You write realistic test data for a roadside motor-insurance voice agent in India. "
          "All names, numbers and places you produce are fictional.")

PROMPT = """Write {n} different, realistic, SHORT utterances (max 25 words each) in {lang_name}, as actually spoken
by people in India on a phone at a noisy roadside. Natural code-mixing with English is welcome; use the
script people would normally use for {lang_name}. Scenario: {desc}.
Make about a third of them look like imperfect speech-recognition output (a missing word, wrong spacing,
a misheard letter). No translations, numbering or notes.
Reply with ONLY this JSON object and nothing else: {{"utterances": ["...", "..."]}}"""

SCHEMA = {
    "type": "object",
    "properties": {"utterances": {"type": "array", "items": {"type": "string"}}},
    "required": ["utterances"],
    "additionalProperties": False,
}


def generate(client: anthropic.Anthropic, model: str, lang: str, kind: str, n: int) -> list[str]:
    prompt = PROMPT.format(n=n, lang_name=LANG_NAMES[lang], desc=KINDS[kind][1])
    response = client.messages.create(
        model=model,
        max_tokens=4096,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason in ("refusal", "max_tokens"):
        print(f"  skipped {lang}/{kind}: stop_reason={response.stop_reason}")
        return []
    text = next((b.text for b in response.content if b.type == "text"), "")
    return _clean(_parse_json(text).get("utterances", []), n)


def _parse_json(text: str) -> dict:
    """Prune drops output_config, so tolerate ```json fences or text around the object."""
    text = text.strip()
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def _clean(items: list, n: int) -> list[str]:
    return [s.strip() for s in items if isinstance(s, str) and 2 < len(s.strip()) < 300][:n]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-lang", type=int, default=40, help="utterances per language (split across kinds)")
    ap.add_argument("--langs", default="hi,en,kn,ta,te")
    a = ap.parse_args()
    via_prune = prune.enabled()
    client = prune.client() if via_prune else anthropic.Anthropic()
    model = settings.prune_model if via_prune else settings.anthropic_model
    print(f"Generating with {model} {'via Prune' if via_prune else 'directly on Anthropic'}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"gen_{int(time.time())}.jsonl"
    per_kind = max(2, a.per_lang // len(KINDS))
    total = 0
    with out.open("w", encoding="utf-8") as f:
        for lang in a.langs.split(","):
            for kind, (label, _) in KINDS.items():
                try:
                    rows = generate(client, model, lang, kind, per_kind)
                except anthropic.AuthenticationError:
                    sys.exit("Auth failed: check PRUNE_API_KEY (via Prune) or ANTHROPIC_API_KEY (direct) in .env.")
                except anthropic.RateLimitError:
                    print(f"  rate limited on {lang}/{kind} after retries; skipping")
                    continue
                except anthropic.APIStatusError as e:
                    print(f"  FAIL {lang}/{kind}: {e.status_code} {e.message}")
                    continue
                except ValueError as e:
                    print(f"  FAIL {lang}/{kind}: bad JSON ({e})")
                    continue
                except anthropic.APIConnectionError:
                    print(f"  network error on {lang}/{kind}; skipping")
                    continue
                for t in rows:
                    f.write(json.dumps({"lang": lang, "text": t, "injury": label, "kind": kind,
                                        "source_model": model}, ensure_ascii=False) + "\n")
                total += len(rows)
                print(f"ok {lang}/{kind}: {len(rows)}")
    print(f"\nWrote {total} rows -> {out}")


if __name__ == "__main__":
    main()
