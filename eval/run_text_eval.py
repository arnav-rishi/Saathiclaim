"""Text-level eval (offline, no credits): scripted claims through the real dialogue engine.

Conditions:
  clean - the transcript equals what the caller said (spoken-form IDs in 5 languages, 4 styles)
  noisy - ~50% of ID utterances get an STT-style confusion (M/N, B/D, 5/9, S/F ...), so the agent
          must read back, the caller must correct by voice, and the engine must apply segment fixes.

Usage: python -m eval.run_text_eval
Writes eval/results_text.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.report import table  # noqa: E402
from eval.simulator import run_claim  # noqa: E402

HERE = Path(__file__).resolve().parent


def main() -> None:
    claims = json.loads((HERE / "claims.json").read_text(encoding="utf-8"))["claims"]
    results = []
    for cond in ("clean", "noisy"):
        for i, c in enumerate(claims):
            results.append(run_claim(c, cond, seed=i))
    md = ["# Text-level eval (rules only, no LLM, no audio)", "",
          f"{len(claims)} synthetic claims x 2 conditions. Policy and vehicle numbers weigh double, like the judging rubric. "
          "A field counts only if it is exactly right AND (for IDs) confirmed by the caller.", "",
          "## By condition", "", table(results, ("condition",)), "",
          "## By language and condition", "", table(results, ("lang", "condition")), ""]
    fails = [r for r in results if r["weighted"] < 1]
    if fails:
        md += ["## Claims with any wrong field", ""] + [f"- {r['id']} ({r['condition']}): " + ", ".join(k for k, v in r["fields"].items() if not v) for r in fails]
    out = "\n".join(md)
    (HERE / "results_text.md").write_text(out + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
