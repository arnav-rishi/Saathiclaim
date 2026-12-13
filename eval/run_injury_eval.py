"""Injury detector eval: recall (missed injuries are the worst error) and false-alarm rate.

Layers compared:
  keyword  - app/nlu/injury.py (always)
  evon     - Evon classifier (needs GNANI_API_KEY; use --evon)
  model    - custom Adaption-trained model behind INJURY_MODEL_URL (use --model)
  combined - OR of available layers (what the live agent does: bias toward positive)

Usage: python -m eval.run_injury_eval [--evon] [--model] [--extra data/synthetic/injury_test.jsonl]
Writes eval/results_injury.md
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.nlu.injury import detect  # noqa: E402
from app.services import evon, injury_model  # noqa: E402

HERE = Path(__file__).resolve().parent


def metrics(rows: list[dict], key: str) -> tuple[str, str, str]:
    rs = [r for r in rows if r.get(key) is not None]
    pos = [r for r in rs if r["injury"]]
    neg = [r for r in rs if not r["injury"]]
    recall = sum(r[key] for r in pos) / len(pos) if pos else float("nan")
    fa = sum(r[key] for r in neg) / len(neg) if neg else float("nan")
    return f"{100 * recall:.0f}% ({sum(r[key] for r in pos)}/{len(pos)})", f"{100 * fa:.0f}% ({sum(r[key] for r in neg)}/{len(neg)})", str(len(rs))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evon", action="store_true")
    ap.add_argument("--model", action="store_true")
    ap.add_argument("--extra", default="")
    a = ap.parse_args()
    files = [HERE / "injury_cases.jsonl"] + ([Path(a.extra)] if a.extra else [])
    rows = [json.loads(line) for f in files for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    for r in rows:
        r["keyword"] = detect(r["text"]).positive
    if a.evon:
        res = await asyncio.gather(*[evon.classify_injury(r["text"]) for r in rows])
        for r, v in zip(rows, res):
            r["evon"] = v
    if a.model:
        res = await asyncio.gather(*[injury_model.classify(r["text"]) for r in rows])
        for r, (v, _) in zip(rows, res):
            r["model"] = v
    for r in rows:
        r["combined"] = any(r.get(k) for k in ("keyword", "evon", "model"))
    layers = ["keyword"] + (["evon"] if a.evon else []) + (["model"] if a.model else []) + (["combined"] if (a.evon or a.model) else [])
    lines = ["# Injury detection eval", "", f"{len(rows)} labelled utterances across 10 languages (positives, negations, ambiguous and hard negatives).", "",
             "| layer | recall (higher = fewer missed injuries) | false alarms | n |", "|---|---|---|---|"]
    for k in layers:
        rc, fa, n = metrics(rows, k)
        lines.append(f"| {k} | {rc} | {fa} | {n} |")
    misses = [r for r in rows if r["injury"] and not r["combined"]]
    alarms = [r for r in rows if not r["injury"] and r["combined"]]
    if misses:
        lines += ["", "Missed:"] + [f"- [{r['lang']}] {r['text']}" for r in misses]
    if alarms:
        lines += ["", "False alarms:"] + [f"- [{r['lang']}] {r['text']}" for r in alarms]
    out = "\n".join(lines) + "\n"
    (HERE / "results_injury.md").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    asyncio.run(main())
