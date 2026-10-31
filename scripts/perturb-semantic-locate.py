#!/usr/bin/env python
"""Measure a cheap semantic locator on the perturbation paraphrases.

The mode-12 rule turns a paraphrase whose evidence the content-word locator cannot find into a
review. The question is whether a sentence encoder can place the paraphrase's source paragraph
where the lexical locator cannot. This script gives the upper bound for the cheapest encoder on
CPU: encode every paragraph of each cited judgment, encode the paraphrase, and report how often the
true source paragraph is the top-1 and top-3 hit, with the cosine margin between right and wrong.

It is a diagnostic, not an engine path. It calls no language model; it downloads a
sentence-transformers model on first use.

    $env:ORDERORDER_DATA_DIR = 'A:\\Order\\data'
    $env:HF_HOME = 'A:\\Order\\data\\hf'
    python scripts/perturb-semantic-locate.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from sqlalchemy import text as sql_text

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from orderorder.db.session import get_session  # noqa: E402
from orderorder.engine.embeddings import TRANSFORMER_MODEL, encode  # noqa: E402
from orderorder.ingest.store import load_paragraphs  # noqa: E402


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--paraphrases", default=str(REPO / "evals" / "perturb" / "paraphrases.jsonl")
    )
    parser.add_argument(
        "--items", default=str(REPO / "evals" / "perturb" / "items.jsonl")
    )
    parser.add_argument("--model", default=TRANSFORMER_MODEL)
    args = parser.parse_args()

    items = {row["item_id"]: row for row in read_jsonl(Path(args.items))}
    paraphrases = {
        row["item_id"]: row for row in read_jsonl(Path(args.paraphrases)) if row["item_id"] in items
    }
    ids = sorted(paraphrases)
    print(f"paraphrase items: {len(ids)}", flush=True)

    with get_session() as session:
        seq_of = {pid: str(seq) for pid, seq in session.execute(sql_text("SELECT id, seq FROM paragraph")).all()}
        per_judgment: dict[str, list[tuple[str, str]]] = {}
        for item_id in ids:
            judgment_id = items[item_id]["cited_judgment_id"]
            if judgment_id not in per_judgment:
                per_judgment[judgment_id] = [
                    (str(p.seq), p.body) for p in load_paragraphs(session, judgment_id)
                ]

        started = time.perf_counter()
        vectors = {
            judgment_id: encode([body for _, body in paragraphs], model_name=args.model)
            for judgment_id, paragraphs in per_judgment.items()
        }
        encoded = sum(len(paragraphs) for paragraphs in per_judgment.values())
        print(f"encoded {encoded} paragraphs in {time.perf_counter() - started:.0f}s", flush=True)
        queries = encode([paraphrases[item_id]["text"] for item_id in ids], model_name=args.model)

        top1 = top3 = 0
        right: list[float] = []
        wrong: list[float] = []
        for position, item_id in enumerate(ids):
            item = items[item_id]
            paragraphs = per_judgment[item["cited_judgment_id"]]
            similarities = vectors[item["cited_judgment_id"]] @ queries[position]
            order = np.argsort(-similarities)
            true_seq = seq_of.get(item["cited_paragraph_id"])
            if paragraphs[order[0]][0] == true_seq:
                top1 += 1
                right.append(float(similarities[order[0]]))
            else:
                wrong.append(float(similarities[order[0]]))
            if true_seq in [paragraphs[index][0] for index in order[:3]]:
                top3 += 1

    n = len(ids)
    print(f"top-1 {top1}/{n} ({top1 / n:.0%})  top-3 {top3}/{n} ({top3 / n:.0%})")
    if right and wrong:
        print(f"mean cosine right {np.mean(right):.2f} | wrong {np.mean(wrong):.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
