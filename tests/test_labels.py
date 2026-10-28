"""The labelling sheet: the one measure of whether a paragraph carries the claim it is cited for.

`labels.support` is blank on every gold item, so the engine's headline number has no ground truth.
These tests are about the instrument: a sheet that is reproducible, that leaves labelled items alone,
and that writes back nothing it should not.
"""

from __future__ import annotations

import csv
import json

import pytest
from typer.testing import CliRunner

from orderorder import cli
from orderorder.db.models import Judgment, JudgmentTextVersion, Paragraph
from orderorder.evaluation.labels import COLUMNS, apply_sheet, export_sheet

runner = CliRunner()

PARAGRAPHS = {
    "1": "Leave granted in the special leave petition filed by the appellant.",
    "2": "It was contended that any misrepresentation vitiates consent.",
    "3": "A misrepresentation of a material fact vitiates consent only where it induced the contract.",
}


def _seed(session, bodies: dict[str, str], key: str = "TEST:0001:1") -> None:
    judgment = Judgment(
        canonical_key=key,
        court="Supreme Court of India",
        title="ALPHA versus BETA",
        source="test",
    )
    session.add(judgment)
    session.flush()
    version = JudgmentTextVersion(judgment_id=judgment.id, version_key="test", preferred=True)
    session.add(version)
    session.flush()
    for seq, (label, body) in enumerate(bodies.items(), start=1):
        session.add(
            Paragraph(
                text_version_id=version.id,
                seq=seq,
                printed_label=label,
                body=body,
                char_start=0,
                char_end=len(body),
            )
        )
    session.commit()


def _item(
    item_id: str, *, support: str | None = None, label: str = "3", key: str = "TEST:0001:1"
) -> dict:
    return {
        "id": item_id,
        "claim_text": f"claim for {item_id}",
        "citation_raw": "(2019) 4 SCC 118, para 3",
        "labels": {"judgment_key": key, "paragraph_label": label, "support": support},
    }


def _sheet(path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def test_export_is_deterministic_and_skips_labelled_items(tmp_path, session) -> None:
    _seed(session, PARAGRAPHS)
    items = [_item(f"item-{n}") for n in range(6)] + [_item("already-done", support="full")]
    first = tmp_path / "first.csv"
    second = tmp_path / "second.csv"

    export_sheet(items, session, limit=4, seed=7, out=first)
    export_sheet(items, session, limit=4, seed=7, out=second)

    with first.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 4
    assert first.read_bytes() == second.read_bytes()
    assert "already-done" not in {row["item_id"] for row in rows}
    assert all(row["support"] == "" and row["paragraph_text"] for row in rows)
    assert set(rows[0]) == set(COLUMNS)


def test_export_truncates_the_paragraph_to_1200_characters(tmp_path, session) -> None:
    body = "word " * 1000  # 5,000 characters
    _seed(session, {"3": body})

    path = export_sheet([_item("long")], session, limit=1, seed=7, out=tmp_path / "sheet.csv")

    with path.open(encoding="utf-8", newline="") as handle:
        row = next(csv.DictReader(handle))
    assert len(row["paragraph_text"]) <= 1200
    assert "  " not in row["paragraph_text"]


def test_apply_sets_the_four_values_and_leaves_blanks_alone(tmp_path) -> None:
    items = [_item(name) for name in ["full", "partial", "none", "contradicted", "blank"]]
    sheet = tmp_path / "sheet.csv"
    _sheet(
        sheet,
        [
            {"item_id": "full", "support": "full"},
            {"item_id": "partial", "support": "partial"},
            {"item_id": "none", "support": "none"},
            {"item_id": "contradicted", "support": "contradicted"},
            {"item_id": "blank", "support": ""},
        ],
    )

    apply_sheet(items, sheet)

    assert [item["labels"]["support"] for item in items] == [
        "full",
        "partial",
        "none",
        "contradicted",
        None,
    ]


def test_apply_rejects_a_value_outside_the_allowlist(tmp_path) -> None:
    items = [_item("item-7")]
    sheet = tmp_path / "sheet.csv"
    _sheet(sheet, [{"item_id": "item-7", "support": "yes"}])

    with pytest.raises(ValueError) as error:
        apply_sheet(items, sheet)

    assert "item-7" in str(error.value)
    assert "yes" in str(error.value)
    assert items[0]["labels"]["support"] is None


def test_label_apply_is_a_dry_run_until_write_and_then_idempotent(tmp_path) -> None:
    gold = tmp_path / "gold.jsonl"
    gold.write_text(
        json.dumps(_item("a")) + "\n" + json.dumps(_item("b")) + "\n", encoding="utf-8"
    )
    sheet = tmp_path / "sheet.csv"
    _sheet(sheet, [{"item_id": "a", "support": "partial"}])
    command = ["eval", "label-apply", "--gold", str(gold), "--sheet", str(sheet)]

    before = gold.read_bytes()
    result = runner.invoke(cli.app, command)
    assert result.exit_code == 0, result.output
    assert gold.read_bytes() == before
    assert "dry run" in result.output.lower()

    result = runner.invoke(cli.app, [*command, "--write"])
    assert result.exit_code == 0, result.output
    labelled = [json.loads(line) for line in gold.read_text(encoding="utf-8").splitlines()]
    assert labelled[0]["labels"]["support"] == "partial"
    assert labelled[1]["labels"]["support"] is None
    after = gold.read_bytes()

    result = runner.invoke(cli.app, [*command, "--write"])
    assert result.exit_code == 0, result.output
    assert gold.read_bytes() == after
