#!/usr/bin/env python
"""Compare the v1 and v2 paraphrase arms on the items both variants cover.

Both caches must come from the same engine, model and prompts; only the paraphrase text differs.
The paired table uses the item ids present in both sets, so a difference is a rewrite effect rather
than a change in which items were drawn. The v2 all-item table is reported separately, because the
accepted v2 set is selected by the guards and is not a random sample.

    python scripts/perturb-v1-v2-compare.py \
        --v1 evals/perturb/responses-v1-head.jsonl \
        --v2 evals/perturb/responses-v2.jsonl \
        --out docs/research/perturbation-v1-v2.md
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from orderorder.evaluation.perturb import (  # noqa: E402
    ArmItem,
    _errored,
    classify,
    wilson,
)

OUTCOMES = ("pass", "wrong_flag", "caught", "not_caught", "abstain", "error")
ARMS = (
    "paraphrase_clean",
    "paraphrase_wrong_paragraph",
    "paraphrase_wrong_judgment",
)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def collapse(rows: list[dict]) -> list[dict]:
    """One row per arm/item, last non-errored attempt wins, as `summarise` does."""
    latest: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = (row.get("arm"), row.get("item_id"))
        if key not in latest or not _errored(row) or _errored(latest[key]):
            latest[key] = row
    return list(latest.values())


def arms_of(rows: list[dict]) -> list[ArmItem]:
    # classify only reads the arm name; the claim and citation are not needed for the outcome.
    return [
        ArmItem(arm=row["arm"], item_id=row["item_id"], claim="", citation="", expected_modes=())
        for row in rows
    ]


def rate(k: int, n: int) -> str:
    if n == 0:
        return "n/a"
    point, low, high = wilson(k, n)
    return f"{point:.0%} [{low:.0%}-{high:.0%}]"


def counts(rows: list[dict]) -> dict[str, Counter[str]]:
    table: dict[str, Counter[str]] = defaultdict(Counter)
    for arm, row in zip(arms_of(rows), rows, strict=True):
        table[row["arm"]][classify(arm, row)] += 1
    return table


def counts_text(counter: Counter[str]) -> str:
    return ", ".join(f"{name} {counter[name]}" for name in OUTCOMES if counter[name]) or "none"


def metric(arm: str, counter: Counter[str]) -> str:
    total = sum(counter.values())
    if arm.endswith("clean"):
        decided = counter["pass"] + counter["wrong_flag"]
        return (
            f"false alarms {rate(counter['wrong_flag'], decided)} "
            f"(decided {decided}/{total}, abstain {counter['abstain']})"
        )
    decided = counter["caught"] + counter["not_caught"]
    return (
        f"all-in catch {rate(counter['caught'], total)}, "
        f"decided catch {rate(counter['caught'], decided)}, abstain {counter['abstain']}"
    )


def table(title: str, rows: list[dict]) -> list[str]:
    table_counts = counts(rows)
    lines = [f"## {title}", "", "| arm | outcomes | rate |", "|---|---|---|"]
    for arm in ARMS:
        if arm in table_counts:
            lines.append(f"| `{arm}` | {counts_text(table_counts[arm])} | {metric(arm, table_counts[arm])} |")
    lines.append("")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v1", default=str(REPO / "evals" / "perturb" / "responses-v1-head.jsonl"))
    parser.add_argument("--v2", default=str(REPO / "evals" / "perturb" / "responses-v2.jsonl"))
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    raw1, raw2 = read_jsonl(Path(args.v1)), read_jsonl(Path(args.v2))
    v1, v2 = collapse(raw1), collapse(raw2)
    models = {row.get("model_id") for row in v1 + v2 if row.get("model_id")}
    if len(models) > 1:
        print(f"warning: more than one model id in the caches: {sorted(models)}", file=sys.stderr)

    v1_by = {(row["arm"], row["item_id"]): row for row in v1}
    v2_by = {(row["arm"], row["item_id"]): row for row in v2}
    ids1 = {row["item_id"] for row in v1}
    ids2 = {row["item_id"] for row in v2}
    shared = ids1 & ids2

    lines: list[str] = [
        "# v1 against v2 paraphrases, under the same engine",
        "",
        f"* v1 rows: {len(raw1)}, unique arm/item pairs: {len(v1)}",
        f"* v2 rows: {len(raw2)}, unique arm/item pairs: {len(v2)}",
        f"* items: v1 {len(ids1)}, v2 {len(ids2)}, shared {len(shared)} "
        f"(v2 only {len(ids2 - ids1)}, v1 only {len(ids1 - ids2)})",
        f"* model ids: {', '.join(sorted(models)) or 'none recorded'}",
        "",
        "The paired table uses the shared item ids only. The v2 all-item table is conditional on the",
        "guards having accepted the rewrite, so it is not a general estimate for v2 generation.",
        "",
    ]
    lines += table("v1, all items", v1)
    lines += table("v2, all items (guard-selected)", v2)

    lines += [
        "## Paired, shared items only",
        "",
        "| arm | pairs | v1 outcome | v2 outcome | transitions |",
        "|---|---|---|---|---|",
    ]
    for arm in ARMS:
        pairs = [
            (v1_by[(arm, item_id)], v2_by[(arm, item_id)])
            for item_id in sorted(shared)
            if (arm, item_id) in v1_by and (arm, item_id) in v2_by
        ]
        if not pairs:
            continue
        stub = ArmItem(arm=arm, item_id="", claim="", citation="", expected_modes=())
        transitions: Counter[tuple[str, str]] = Counter(
            (classify(stub, left), classify(stub, right)) for left, right in pairs
        )
        before = Counter(classify(stub, left) for left, _ in pairs)
        after = Counter(classify(stub, right) for _, right in pairs)
        if arm.endswith("clean"):
            before_text = f"wrong flags {before['wrong_flag']}, abstain {before['abstain']}"
            after_text = f"wrong flags {after['wrong_flag']}, abstain {after['abstain']}"
        else:
            before_text = f"caught {before['caught']}, abstain {before['abstain']}"
            after_text = f"caught {after['caught']}, abstain {after['abstain']}"
        detail = "; ".join(
            f"{old}->{new} {count}"
            for (old, new), count in transitions.most_common()
            if old != new
        ) or "none"
        lines.append(f"| `{arm}` | {len(pairs)} | {before_text} | {after_text} | {detail} |")
    lines.append("")

    report = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(report + "\n", encoding="utf-8")
        print(f"written to {args.out}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
