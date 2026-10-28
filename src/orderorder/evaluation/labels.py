"""A sheet for the one thing the gold set does not say: how far a paragraph supports its claim.

`labels.support` is null on every item in `evals/gold.jsonl` and on 274 of the 313 in
`evals/holdout.jsonl` at the time of writing, so the engine's headline claim has no ground truth
behind it. This module turns a gold file into a CSV a person can fill in, and copies the answers back.

A blank cell means "not judged yet". It never means "not supported", and `apply_sheet` leaves it
alone.
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from orderorder.db.models import Judgment
from orderorder.engine.schemas import SUPPORT_LEVELS
from orderorder.ingest.store import load_paragraphs

COLUMNS = ["item_id", "claim", "citation", "paragraph_label", "paragraph_text", "support", "note"]
PARAGRAPH_CHARS = 1200


def load_gold(path: Path | str) -> list[dict]:
    """Read a gold JSONL file as dictionaries, keeping the nested `labels` object the file uses."""
    text = Path(path).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _labels(item: dict) -> dict:
    return item.get("labels") or {}


def _paragraph_text(session: Session, judgment_key: str | None, label: str | None, cache: dict) -> str:
    """The cited paragraph's words, from the judgment's preferred text version."""
    if not judgment_key or not label:
        return ""
    if judgment_key not in cache:
        judgment = session.scalars(
            select(Judgment).where(Judgment.canonical_key == judgment_key)
        ).first()
        cache[judgment_key] = (
            {p.printed_label: p.body for p in load_paragraphs(session, judgment.id) if p.printed_label}
            if judgment
            else {}
        )
    return cache[judgment_key].get(label, "")


def export_sheet(
    items: list[dict],
    session: Session,
    *,
    limit: int,
    seed: int,
    out: Path | str,
) -> Path:
    """Write a CSV with one row per unlabelled item, drawn deterministically from `seed`.

    Items already carrying a support label are left out. The draw is over ids sorted first, so the
    same set of items and seed produce the same sheet even if the file order changes.
    """
    eligible = sorted(
        (item for item in items if _labels(item).get("support") is None),
        key=lambda item: item.get("id", ""),
    )
    random.Random(seed).shuffle(eligible)

    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    cache: dict = {}
    rows = []
    for item in eligible[: max(limit, 0)]:
        labels = _labels(item)
        paragraph = " ".join(
            _paragraph_text(
                session, labels.get("judgment_key"), labels.get("paragraph_label"), cache
            ).split()
        )
        rows.append(
            {
                "item_id": item.get("id", ""),
                "claim": item.get("claim_text", ""),
                "citation": item.get("citation_raw", ""),
                "paragraph_label": labels.get("paragraph_label") or "",
                "paragraph_text": paragraph[:PARAGRAPH_CHARS],
                "support": "",
                "note": "",
            }
        )

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def apply_sheet(items: list[dict], sheet: Path | str) -> list[dict]:
    """Copy filled support cells onto the items. A blank cell leaves the item untouched.

    Every value is checked before any item changes, so a bad sheet cannot half-apply. A value outside
    the allowlist raises ValueError naming the item and the value.
    """
    by_id = {item.get("id"): item for item in items}
    filled: list[tuple[dict, str]] = []
    with Path(sheet).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            value = (row.get("support") or "").strip()
            if not value:
                continue
            item_id = row.get("item_id") or ""
            if value not in SUPPORT_LEVELS:
                raise ValueError(
                    f"item {item_id}: {value!r} is not a support value; "
                    f"use one of {', '.join(SUPPORT_LEVELS)}"
                )
            item = by_id.get(item_id)
            if item is not None:
                filled.append((item, value))

    for item, value in filled:
        labels = item.get("labels")
        if labels is None:
            labels = item["labels"] = {}
        labels["support"] = value
    return items
