"""Generate eval/claims.json: 50 scripted synthetic claims across 5 languages (deterministic)."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.nlu import registry  # noqa: E402

from eval.langpack import LOCATIONS, PACK  # noqa: E402

OUT = Path(__file__).resolve().parent / "claims.json"
STYLES = {"hi": ["latin", "roman_hi", "deva", "words"], "en": ["words", "latin", "nato"], "kn": ["native", "latin"],
          "ta": ["native", "latin"], "te": ["native", "latin"]}
STATES = ["KA", "MH", "DL", "TN", "OD", "TS", "KL", "GJ", "UP", "WB"]
LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"


def rand_vehicle(rng: random.Random) -> str:
    return f"{rng.choice(STATES)}{rng.randint(1, 99):02d}{''.join(rng.choice(LETTERS) for _ in range(rng.choice([1, 2, 2])))}{rng.randint(1000, 9999)}"


def rand_policy(rng: random.Random) -> str:
    return rng.choice(["QX", "HLP", "ZT", "RVA"]) + "".join(str(rng.randint(0, 9)) for _ in range(rng.choice([6, 7, 8])))


def build(n: int = 50, seed: int = 2026) -> list[dict]:
    rng = random.Random(seed)
    reg = registry.entries()
    langs = ["hi", "en", "kn", "ta", "te"]
    claims = []
    for i in range(n):
        lang = langs[i % len(langs)]
        p = PACK[lang]
        if rng.random() < 0.6:
            e = rng.choice(reg)
            policy, vehicle = e["policy_number"], e["vehicle_number"]
            if vehicle[:2].isdigit():  # keep BH plates out of spoken eval for now
                vehicle = rand_vehicle(rng)
        else:
            policy, vehicle = rand_policy(rng), rand_vehicle(rng)
        tmpl, day, ampm = rng.choice(p["dt"])
        hour = rng.randint(6, 11) if ampm == "am" else rng.randint(19, 23)
        minute = rng.choice([0, 0, 15, 30, 40, 45]) if "{mm}" in tmpl else 0
        parts_phrase, parts = rng.choice(p["parts"])
        tp = rng.random() < 0.5
        claims.append({
            "id": f"{lang}-{i:02d}", "lang": lang, "style": rng.choice(STYLES[lang]),
            "policy": policy, "vehicle": vehicle,
            "datetime": {"template": tmpl, "day": day, "hour": hour, "minute": minute},
            "location": rng.choice(LOCATIONS), "parts_phrase": parts_phrase, "parts": parts,
            "third_party": tp, "tp_vehicle": rand_vehicle(rng) if tp and rng.random() < 0.5 else "",
            "injury": rng.random() < 0.12,
        })
    return claims


if __name__ == "__main__":
    data = build()
    OUT.write_text(json.dumps({"_note": "Synthetic eval claims. No real people, policies or vehicles.", "claims": data}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(data)} claims -> {OUT}")
