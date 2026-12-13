"""Markdown tables for eval results."""
from __future__ import annotations

from collections import defaultdict

FIELDS = ["policy", "vehicle", "datetime", "location", "parts", "third_party", "injury"]


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def table(results: list[dict], group_keys: tuple[str, ...]) -> str:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in results:
        groups[tuple(r[k] for k in group_keys)].append(r)
    head = "| " + " | ".join(group_keys) + " | n | weighted score | policy (x2) | vehicle (x2) | date/time | location | parts | third party | injury | completed | avg turns | voice corrections |"
    sep = "|" + "---|" * (len(group_keys) + 13)
    lines = [head, sep]
    for k in sorted(groups):
        rs = groups[k]
        n = len(rs)
        f = {fld: sum(r["fields"][fld] for r in rs) / n for fld in FIELDS}
        lines.append("| " + " | ".join(k) + f" | {n} | **{pct(sum(r['weighted'] for r in rs) / n)}** | "
                     + " | ".join(pct(f[x]) for x in FIELDS)
                     + f" | {pct(sum(r['complete'] for r in rs) / n)} | {sum(r['turns'] for r in rs) / n:.1f} | {sum(r['corrections'] for r in rs) / n:.1f} |")
    return "\n".join(lines)
