#!/usr/bin/env python
"""Re-score the frozen perturbation rows under the mode-12 rule at HEAD.

The 2026-10-28 locate report compared the locator's answer with `items.jsonl`'s
`cited_paragraph_id` - the paragraph the quote really came from - not the wrong paragraph the arm's
citation names. It then concluded that letting the locator decide mode 12 would destroy most of the
study's catch. Against the arm's own claimed pinpoint the comparison is different, and commit
64b1e3a now implements the rule. This script applies that rule to the stored model answers, holding
every other finding fixed, and reports what changes. No model is called.

Run with the corpus available:

    $env:ORDERORDER_DATA_DIR = 'A:\\Order\\data'
    python scripts/perturb-mode12-replay.py

The four pinpoint arms are committed in `evals/perturb/arms.jsonl`; pass that file to skip the
twenty-minute rebuild:

    python scripts/perturb-mode12-replay.py --arms evals/perturb/arms.jsonl

Without `--arms` the script rebuilds the arms with `build_arms`, which is the independently
reproducible route but slow over the full sample.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from orderorder.citations.grammar import parse_citation  # noqa: E402
from orderorder.db.session import get_session  # noqa: E402
from orderorder.engine.locate import locate  # noqa: E402
from orderorder.engine.locator import pinpoint_covers  # noqa: E402
from orderorder.evaluation.perturb import (  # noqa: E402
    ArmItem,
    BaseItem,
    Paraphrase,
    _errored,
    build_arms,
    classify,
    wilson,
)
from orderorder.ingest.store import load_paragraphs  # noqa: E402

SCOPE_LABEL = "quote is in a different paragraph"
OUTCOMES = ("pass", "wrong_flag", "caught", "not_caught", "abstain", "error")


def counts_text(counter: Counter[str]) -> str:
    return ", ".join(f"{name} {counter[name]}" for name in OUTCOMES if counter[name]) or "none"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def arms_from_jsonl(path: Path) -> list[ArmItem]:
    arms: list[ArmItem] = []
    for row in read_jsonl(path):
        row = dict(row)
        row.setdefault("expected_modes", ())
        row["expected_modes"] = tuple(row["expected_modes"])
        arms.append(ArmItem(**row))
    return arms


def build_all_arms(items_path: Path, paraphrases_path: Path) -> list[ArmItem]:
    print(
        "rebuilding arms with build_arms; about twenty minutes on the full sample",
        file=sys.stderr,
    )
    base = [BaseItem(**row) for row in read_jsonl(items_path)]
    paraphrases = (
        [Paraphrase(**row) for row in read_jsonl(paraphrases_path)]
        if paraphrases_path.exists()
        else []
    )
    with get_session() as session:
        return build_arms(session, base, paraphrases)


def claimed_of(arm: ArmItem) -> str | None:
    """The paragraph the arm's citation names, or None when the citation has no pinpoint."""
    citation = parse_citation(arm.citation)
    if citation is None or citation.pinpoint is None:
        return None
    return citation.pinpoint.start


def scope_findings(findings: list[dict]) -> tuple[bool, list[dict]]:
    """(a scope mode-12 finding is present, the findings without it)."""
    kept = [
        finding
        for finding in findings
        if not (finding.get("mode") == 12 and finding.get("label") == SCOPE_LABEL)
    ]
    return len(kept) != len(findings), kept


def rate(k: int, n: int) -> str:
    if n == 0:
        return "n/a"
    point, low, high = wilson(k, n)
    return f"{point:.0%} [{low:.0%}-{high:.0%}]"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--responses", default=str(REPO / "evals" / "perturb" / "responses-locate.jsonl")
    )
    parser.add_argument(
        "--items", default=str(REPO / "evals" / "perturb" / "items.jsonl")
    )
    parser.add_argument(
        "--paraphrases", default=str(REPO / "evals" / "perturb" / "paraphrases.jsonl")
    )
    parser.add_argument("--arms", default="", help="A JSONL of ArmItem rows; omit to rebuild")
    parser.add_argument("--out", default="", help="Write the markdown report here")
    args = parser.parse_args()

    arms_path = Path(args.arms) if args.arms else None
    arms = (
        arms_from_jsonl(arms_path)
        if arms_path is not None
        else build_all_arms(Path(args.items), Path(args.paraphrases))
    )
    by_key = {(arm.arm, arm.item_id): arm for arm in arms}
    raw_rows = read_jsonl(Path(args.responses))
    # A retried item leaves more than one row, and the frozen sample has one duplicated item id.
    # The protocol's summarise collapses to one row per arm/item, last non-errored attempt wins;
    # do the same before scoring or the duplicate is counted twice.
    latest: dict[tuple[str, str], dict] = {}
    for row in raw_rows:
        key = (row.get("arm"), row.get("item_id"))
        if key not in latest or not _errored(row) or _errored(latest[key]):
            latest[key] = row
    rows = list(latest.values())

    before: dict[str, Counter[str]] = defaultdict(Counter)
    after: dict[str, Counter[str]] = defaultdict(Counter)
    diagnostic: dict[str, Counter[str]] = defaultdict(Counter)
    skipped = Counter()

    with get_session() as session:
        paragraphs: dict[str, list[tuple[str, str | None, str]]] = {}
        located: dict[tuple[str, str], object] = {}

        def paragraphs_of(judgment_id: str):
            if judgment_id not in paragraphs:
                paragraphs[judgment_id] = [
                    (str(p.seq), p.printed_label, p.body)
                    for p in load_paragraphs(session, judgment_id)
                ]
            return paragraphs[judgment_id]

        item_by_id = {row["item_id"]: BaseItem(**row) for row in read_jsonl(Path(args.items))}

        for row in rows:
            key = (row.get("arm"), row.get("item_id"))
            arm = by_key.get(key)
            if arm is None:
                name = row.get("arm") or "?"
                skipped["no_pinpoint" if name.endswith("_wrong_judgment") else name] += 1
                continue
            item = item_by_id.get(row["item_id"])
            if item is None:
                skipped[row.get("arm") or "?"] += 1
                continue

            claimed = claimed_of(arm)
            findings = row.get("findings") or []
            had_scope, kept = scope_findings(findings)
            evidence = None
            if claimed is not None:
                cache_key = (item.cited_judgment_id, arm.claim)
                if cache_key not in located:
                    located[cache_key] = locate(arm.claim, paragraphs_of(item.cited_judgment_id))
                evidence = located[cache_key]
                if had_scope:
                    if evidence is None:
                        diagnostic[row["arm"]]["unlocated"] += 1
                    elif pinpoint_covers(claimed, evidence.paragraph_label):
                        diagnostic[row["arm"]]["at_claimed"] += 1
                    else:
                        diagnostic[row["arm"]]["elsewhere"] += 1
                        if pinpoint_covers(str(item.cited_label), evidence.paragraph_label):
                            diagnostic[row["arm"]]["at_true_source"] += 1

            raise_scope = False
            review = False
            if claimed is None:
                # No pinpoint to check: the rule cannot change this row.
                pass
            elif had_scope:
                # The old rule raised on the model's verified quote. HEAD asks the locator where
                # the claim itself sits, and a failed lookup is a review rather than a finding.
                if evidence is None:
                    review = True
                elif not pinpoint_covers(claimed, evidence.paragraph_label):
                    raise_scope = True
            elif not row.get("quote_verified") and row.get("support") in {"full", "partial"}:
                # No verified quote, but the model claimed support, so HEAD locates the claim. A
                # sentence at another paragraph is a new finding; a failed lookup is a review.
                if evidence is None:
                    review = True
                elif not pinpoint_covers(claimed, evidence.paragraph_label):
                    raise_scope = True

            before[row["arm"]][classify(arm, row)] += 1
            new_row = dict(row)
            new_row["findings"] = list(findings) if claimed is None else list(kept)
            if raise_scope:
                new_row["findings"].append(
                    {
                        "mode": 12,
                        "label": SCOPE_LABEL,
                        "detail": f"the supporting text is in paragraph {evidence.paragraph_label}, "
                        f"but the brief cites paragraph {claimed}",
                    }
                )
            if review:
                new_row["needs_review"] = True
            after[row["arm"]][classify(arm, new_row)] += 1

    lines: list[str] = []
    lines.append("# Mode-12 replay under the rule at HEAD")
    lines.append("")
    lines.append(
        "*Replay of the 2026-10-28 locate run. Applies the mode-12 decision from `engine/verdict.py`"
        " and `engine/scope.py` to the stored model answers in `responses-locate.jsonl`. No model"
        " call. Every other finding is held fixed; a fresh-cache re-run is the confirmation, not"
        " this table.*"
    )
    lines.append("")
    lines.append(
        f"* Rows: {len(raw_rows)}; unique arm/item pairs: {len(rows)}; duplicates collapsed: "
        f"{len(raw_rows) - len(rows)}"
    )
    lines.append(f"* Arms reconstructed: {len(arms)}; not scored: {sum(skipped.values())}")
    if skipped:
        lines.append(
            f"* Not scored by reason: {dict(skipped)}. A wrong-judgment citation has no pinpoint, so"
            " the rule cannot change its findings."
        )
    lines.append("")

    lines.append("## The diagnostic, against the arm's own pinpoint")
    lines.append("")
    lines.append(
        "Of the mode-12 rows the old rule raised, where the content-word locator places the claim."
    )
    lines.append("")
    lines.append("| arm | scope mode-12 rows | at the claimed paragraph | at the true source | elsewhere (other) | unlocated |")
    lines.append("|---|---|---|---|---|---|")
    for arm_name in sorted(diagnostic):
        d = diagnostic[arm_name]
        total = d["at_claimed"] + d["elsewhere"] + d["unlocated"]
        other = d["elsewhere"] - d["at_true_source"]
        lines.append(
            f"| `{arm_name}` | {total} | {d['at_claimed']} | {d['at_true_source']} | "
            f"{other} | {d['unlocated']} |"
        )
    lines.append("")

    lines.append("## Outcomes before and after, same model answers")
    lines.append("")
    lines.append(
        "False alarms are pointer findings on the clean arms, over decided clean rows. Decided catch"
        " is caught over caught plus not-caught, so an abstention is neither a catch nor a pass."
    )
    lines.append("")
    lines.append("| arm | before | after | false alarms / catch |")
    lines.append("|---|---|---|---|")
    for arm_name in sorted(before):
        b, a = before[arm_name], after[arm_name]
        if arm_name.endswith("clean"):
            decided_b = b["pass"] + b["wrong_flag"]
            decided_a = a["pass"] + a["wrong_flag"]
            metric = (
                f"false alarms {rate(b['wrong_flag'], decided_b)} -> "
                f"{rate(a['wrong_flag'], decided_a)}; decided {decided_b} -> {decided_a} of "
                f"{sum(b.values())}; abstain {b['abstain']} -> {a['abstain']}"
            )
        else:
            decided_b = b["caught"] + b["not_caught"]
            decided_a = a["caught"] + a["not_caught"]
            metric = (
                f"all-in catch {rate(b['caught'], sum(b.values()))} -> "
                f"{rate(a['caught'], sum(a.values()))}; decided catch {rate(b['caught'], decided_b)} -> "
                f"{rate(a['caught'], decided_a)}; abstain {b['abstain']} -> {a['abstain']}"
            )
        lines.append(
            f"| `{arm_name}` | {counts_text(b)} | {counts_text(a)} | {metric} |"
        )
    lines.append("")
    lines.append(
        "The after column is a counterfactual on the stored answers, not a new measurement: the"
        " model was not asked again, and the rows that become reviews are counted as reviews."
    )
    lines.append("")
    lines.append("## Reading")
    lines.append("")
    lines.append(
        "* On verbatim citations the rule is close to free: false alarms fall to the guardrail and"
        " the wrong-paragraph catch is unchanged, because `check_pinpoint` independently catches"
        " the corruption without the model."
    )
    lines.append(
        "* On paraphrases the rule buys false alarms with reviews: most wrong-paragraph catches"
        " become reviews rather than findings. That is the cost, and it is the precise target for a"
        " semantic locator - place a paraphrase's evidence, or say that it cannot be placed."
    )
    lines.append(
        "* Confirmed on a fresh cache under the same engine: see `perturbation-mode12-confirmed.md`."
    )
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
