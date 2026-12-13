"""Train the custom injury model on Adaption (AutoScientist) from code. Spends Adaption credits.

Adaption trains instruction-tuned (prompt -> completion) models, so each row becomes:
  prompt     = PROMPT_TEMPLATE with the caller's utterance
  completion = "injury" or "no_injury"
The held-out eval/injury_cases.jsonl is never uploaded (export_adaption.py already excludes it).

Steps (all automatic):
  1. data/adaption/train.jsonl -> data/adaption/adaption_upload.csv (instruction,response)
  2. upload to Adaption (raw mode) and wait for ingestion
  3. start an AutoScientist run (optionally with Adaption's own data augmentation)
  4. wait, print the best win rate, download the best checkpoint -> data/adaption/best-checkpoint.tgz

Usage:
  python -m tools.export_adaption                              # build train/val first
  python -m tools.adaption_train --list-models                  # see base models
  python -m tools.adaption_train                                # dry run: shows what would happen
  python -m tools.adaption_train --yes --augment 2000           # actually train (spends credits)
  python -m tools.adaption_train --resume <run_id>              # re-attach to a running/finished run
Needs ADAPTION_API_KEY (pt_live_...) in .env.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import ROOT  # noqa: E402  (also loads .env into the environment)

OUT = ROOT / "data" / "adaption"
PROMPT_TEMPLATE = (
    "You are a safety classifier for a roadside motor-insurance voice agent in India. "
    "Read the caller's utterance (any Indian language, may be code-mixed or contain speech-recognition errors). "
    "Answer 'injury' if it says or suggests that any person is hurt, bleeding, unconscious or needs an ambulance, "
    "including uncertain mentions; otherwise answer 'no_injury'. Reply with one word.\n\n"
    "Utterance: {text}"
)


def build_csv() -> Path:
    src = OUT / "train.jsonl"
    if not src.exists():
        sys.exit("data/adaption/train.jsonl not found. Run: python -m tools.export_adaption")
    dst = OUT / "adaption_upload.csv"
    rows = [json.loads(line) for line in src.read_text(encoding="utf-8").splitlines() if line.strip()]
    with dst.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["instruction", "response"])
        for r in rows:
            w.writerow([PROMPT_TEMPLATE.format(text=r["text"]), r["label"]])
    pos = sum(r["label"] == "injury" for r in rows)
    print(f"Prepared {len(rows)} rows ({pos} injury / {len(rows) - pos} no_injury) -> {dst}")
    return dst


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true", help="actually upload and train (spends credits)")
    ap.add_argument("--augment", type=int, default=0, help="extra domain rows Adaption should synthesise (0 = none)")
    ap.add_argument("--general-ratio", type=float, default=0.0, help="share of general-purpose rows (0-0.5)")
    ap.add_argument("--model", default="", help="base model id (see --list-models); default lets AutoScientist choose")
    ap.add_argument("--max-iterations", type=int, default=3)
    ap.add_argument("--voucher", default="", help="hackathon voucher code, if Adaption gave you one")
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--resume", default="", help="existing AutoScientist run id")
    a = ap.parse_args()

    from adaption import Adaption

    def client_or_exit() -> Adaption:
        import os
        if not os.getenv("ADAPTION_API_KEY"):
            sys.exit("Set ADAPTION_API_KEY (pt_live_...) in .env first.")
        return Adaption()  # reads ADAPTION_API_KEY

    if a.list_models:
        client = client_or_exit()
        for m in client.autoscientist.list_models():
            print(m)
        return

    if a.resume:
        client = client_or_exit()
        run_id = a.resume
    else:
        csv_path = build_csv()
        if not a.yes:
            print("\nDry run. Re-run with --yes to upload and train. "
                  f"Plan: AutoScientist, max_iterations={a.max_iterations}, augment={a.augment}, model={a.model or 'auto'}.")
            return
        client = client_or_exit()
        ds = client.datasets.upload_file(str(csv_path), name="claimvoice-injury", processing_mode="raw",
                                         column_mapping={"prompt": "instruction", "completion": "response"})
        dataset_id = ds.dataset_id
        print(f"Uploaded dataset {dataset_id}; waiting for ingestion...")
        while True:
            st = client.datasets.get_status(dataset_id)
            if st.status == "failed":
                err = st.error_data
                sys.exit(f"Ingestion failed: {(err and err.message) or 'unknown error'}")
            if st.row_count is not None:
                print(f"Ingested {st.row_count} rows")
                break
            time.sleep(5)

        params: dict = {"dataset_id": dataset_id, "training_method": "instruction", "data_format": "instruction",
                        "max_iterations": a.max_iterations}
        if a.model:
            params["model"] = a.model
        if a.voucher:
            params["voucher"] = a.voucher
        if a.augment > 0:
            params["augmentation_domain_rows"] = a.augment
            if a.general_ratio > 0:
                total = st.row_count + a.augment
                params["augmentation_general_rows"] = math.ceil(a.general_ratio * total / (1 - a.general_ratio))
        run = client.autoscientist.create(**params)
        run_id = run.id
        (OUT / "run.json").write_text(json.dumps({"run_id": run_id, "dataset_id": dataset_id, "params": params}, indent=1))
        print(f"AutoScientist run {run_id} started ({run.status}). Saved to data/adaption/run.json; "
              f"if this window closes, re-attach with --resume {run_id}")

    print("Waiting for training to finish (can take a while)...")
    run = client.autoscientist.wait_for_completion(run_id)
    if run.status != "succeeded":
        sys.exit(f"Run {run.status}: {run.error}")
    print(f"Best win rate: {run.best_win_rate}")
    if run.download_available:
        dst = OUT / "best-checkpoint.tgz"
        with client.autoscientist.with_streaming_response.download(run_id) as resp:
            resp.stream_to_file(str(dst))
        print(f"Checkpoint -> {dst}\nServe it: see tools/injury_model_server.py, then set INJURY_MODEL_URL and run "
              "python -m eval.run_injury_eval --evon --model")
    else:
        print("Checkpoint not downloadable for this run; check the Adaption dashboard.")


if __name__ == "__main__":
    main()
