"""Build the injury-classification dataset for Adaption (dataset optimisation + small custom model).

Inputs : data/synthetic/*.jsonl (Claude generations) + data/synthetic/sample.jsonl (hand-written seed rows).
Held out: eval/injury_cases.jsonl is NEVER used for training (it is the test set for the before/after table).
Outputs: data/adaption/train.jsonl, data/adaption/val.jsonl, data/adaption/train.csv
         rows: {"text": ..., "label": "injury" | "no_injury", "lang": ...}

Then follow Adaption's docs / workshop: upload train (+val), let it optimise the dataset, train a small
classifier, deploy or download the weights, and point INJURY_MODEL_URL at it (see tools/injury_model_server.py).
Measure with: python -m eval.run_injury_eval --model

Usage: python -m tools.export_adaption [--val 0.15]
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import ROOT  # noqa: E402

SYN = ROOT / "data" / "synthetic"
OUT = ROOT / "data" / "adaption"
TEST = ROOT / "eval" / "injury_cases.jsonl"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--val", type=float, default=0.15)
    a = ap.parse_args()
    test_texts = {json.loads(line)["text"].strip().lower() for line in TEST.read_text(encoding="utf-8").splitlines() if line.strip()}
    rows, seen = [], set()
    for f in sorted(SYN.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            t = r["text"].strip()
            k = t.lower()
            if k in seen or k in test_texts:  # dedupe and never leak test rows
                continue
            seen.add(k)
            rows.append({"text": t, "label": "injury" if r["injury"] else "no_injury", "lang": r.get("lang", "")})
    if not rows:
        sys.exit("No synthetic rows found. Run tools/gen_synthetic.py first (data/synthetic/sample.jsonl is only a seed).")
    random.seed(13)
    random.shuffle(rows)
    n_val = int(len(rows) * a.val)
    val, train = rows[:n_val], rows[n_val:]
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("train", train), ("val", val)):
        with (OUT / f"{name}.jsonl").open("w", encoding="utf-8") as fh:
            for r in data:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (OUT / "train.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["text", "label", "lang"])
        w.writeheader()
        w.writerows(train)
    pos = sum(r["label"] == "injury" for r in rows)
    print(f"train={len(train)} val={len(val)} (injury {pos}, no_injury {len(rows) - pos}) -> {OUT}")


if __name__ == "__main__":
    main()
