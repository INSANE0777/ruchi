"""The perturbation study: real citations broken in one known way, and what the engine made of them.

Every test here runs against an in-memory database or a stub. Nothing reaches the network, and
nothing needs the 3 GB corpus.
"""

from __future__ import annotations

import datetime as dt
import json
from collections import Counter

import pytest
from sqlalchemy import delete, select

from orderorder.db.models import (
    CitationAlias,
    CitationEdge,
    Judgment,
    JudgmentTextVersion,
    Opinion,
    Paragraph,
)
from orderorder.engine.search import build_index
from orderorder.evaluation.perturb import (
    ArmItem,
    BaseItem,
    Paraphrase,
    ParaphraseOut,
    _added_entity,
    _cache_key,
    _edge_order,
    _numbers,
    _ordered_edges,
    _unique_by_item_id,
    build_arms,
    classify,
    format_perturb,
    longest_shared_run,
    make_paraphrases,
    run_arms,
    sample_base_items,
    sentence_around,
    shared_run,
    summarise,
    wilson,
)
from orderorder.ingest.pdf import ExtractedJudgment
from orderorder.ingest.store import store_extracted

CITED = """1. A misrepresentation vitiates consent only where it induced the contract, and the
burden of proving inducement lies on the party alleging it. The rule is not absolute.

2. The appeal is dismissed with no order as to costs.

3. The parties bear their own costs in both courts.
"""

OTHER = """1. Interim custody is decided on the welfare of the child, not on the wealth of the parents.

2. The transfer petition is allowed.
"""

CITING = """1. We have considered the record and the submissions of learned counsel.

2. As held in ALPHA versus BETA, a misrepresentation vitiates consent only where it induced the
contract, and the burden of proving inducement lies on the party alleging it, as the trial court
correctly found. Nothing in the later decisions disturbs that position.

3. The appeal fails and is dismissed.
"""


def _judgment(session, key: str, title: str, text: str, *, year: int | None = 2019, bench: int = 2):
    judgment = Judgment(
        canonical_key=key,
        court="Supreme Court of India",
        title=title,
        source="aws_open_data",
        source_id=key,
        bench_strength=bench,
        decided_on=dt.date(year, 6, 1) if year is not None else None,
    )
    session.add(judgment)
    session.flush()
    session.add(
        CitationAlias(
            judgment_id=judgment.id,
            reporter="INSC",
            citation_string=f"{year or 2021} INSC 1",
            normalized=f"INSC:{key}",
        )
    )
    store_extracted(
        session,
        judgment,
        ExtractedJudgment(source_path=key, page_count=2, headnote="", judgment=text),
    )
    return judgment


def _pair(session, suffix: str, cited_text: str, citing_text: str):
    """One cited judgment with one paragraph, one citing judgment, and the index over them."""
    cited = _judgment(session, f"INSC:2015:{suffix}", f"CITED {suffix}", cited_text, year=2015)
    citing = _judgment(session, f"INSC:2019:{suffix}", f"CITING {suffix}", citing_text, year=2019)
    session.add(
        CitationEdge(
            citing_id=citing.id,
            cited_id=cited.id,
            cited_alias=f"2015 INSC {suffix}",
            source="test",
        )
    )
    session.commit()
    build_index(session)
    return citing, cited


@pytest.fixture
def corpus(session):
    cited = _judgment(session, "INSC:2015:1", "ALPHA versus BETA", CITED, year=2015)
    citing = _judgment(session, "INSC:2019:1", "GAMMA versus DELTA", CITING, year=2019)
    session.add(
        CitationEdge(
            citing_id=citing.id,
            cited_id=cited.id,
            cited_alias="2015 INSC 1",
            source="test",
        )
    )
    session.commit()
    build_index(session)
    return session, citing, cited


# --- the shared run --------------------------------------------------------------------------


def test_a_shared_run_is_found_and_offset() -> None:
    cited = (
        "The court held that a misrepresentation vitiates consent only where it induced the "
        "contract, and nothing else follows."
    )
    citing = (
        "As held earlier, a misrepresentation vitiates consent only where it induced the "
        "contract, and so the plea fails."
    )
    run, offset, words = shared_run(citing, cited)
    assert cited[offset : offset + len(run)] == run
    assert words >= 8
    assert "misrepresentation" in run


def test_a_short_overlap_is_not_a_run() -> None:
    assert shared_run("the court held this", "the court held that", min_words=8) is None


def test_the_sentence_around_an_offset_is_the_sentence() -> None:
    text = "The appeal fails. As held earlier, a misrepresentation vitiates consent. Costs follow."
    start, end = sentence_around(text, text.index("misrepresentation"))
    assert text[start:end].startswith("As held")
    assert text[start:end].endswith("consent.")


# --- sampling ---------------------------------------------------------------------------------


def test_sampling_returns_an_item_with_the_run_in_its_claim(corpus) -> None:
    session, citing, cited = corpus
    items, manifest = sample_base_items(session)
    assert len(items) == 1
    item = items[0]
    assert "misrepresentation vitiates consent" in item.claim
    assert item.quote.lower() in item.claim.lower()
    assert item.citing_key == "INSC:2019:1"
    assert item.cited_key == "INSC:2015:1"
    assert item.decade == 2010
    assert item.quote_words >= 12
    assert manifest["counts"]["kept"] == 1


def test_a_claim_spanning_a_sentence_break_still_contains_the_quote(session) -> None:
    cited_text = (
        "It was submitted that a duty to act fairly arises only where the statute so provides. "
        "That rule has been applied in several cases.\n"
    )
    citing_text = (
        "As held earlier, a duty to act fairly arises only where the statute so provides. "
        "That rule has been applied in several cases, and we follow it.\n"
    )
    _pair(session, "span", cited_text, citing_text)
    items, _ = sample_base_items(session)
    assert len(items) == 1
    item = items[0]
    assert item.quote.lower() in item.claim.lower()
    assert item.claim.endswith(".")


def test_a_claim_spanning_more_than_400_characters_is_dropped(session) -> None:
    first = (
        "A duty to act fairly arises only where the statute so provides, and the Tribunal must "
        "consider the terms of the enactment before it decides whether such a duty exists in the "
        "case before it"
    )
    second = (
        "That rule has been applied in several cases, and the court has consistently required a "
        "statutory foundation before it will imply a duty of fairness into an administrative "
        "decision that affects the rights of a person"
    )
    shared = f"{first}. {second}"
    _pair(session, "long", f"It was submitted that {shared}.\n", f"{shared} and we follow it.\n")
    items, manifest = sample_base_items(session)
    assert items == []
    assert manifest["counts"]["claim_length"] == 1


def test_the_same_seed_yields_the_same_hash(corpus) -> None:
    session, _, _ = corpus
    _, first = sample_base_items(session, seed=20261027)
    _, second = sample_base_items(session, seed=20261027)
    assert first["items_sha256"] == second["items_sha256"]
    assert first["counts"] == second["counts"]


def _proposition(mark: str) -> str:
    """Long enough to be a quote, and unique so only its own paragraph can match it."""
    return (
        f"The rule stated in proposition {mark} is that a misrepresentation vitiates consent only "
        f"where it induced the contract, and the burden of proving inducement lies on the party "
        f"alleging it."
    )


def _cited_copies(
    session, year: int, count: int, tag: str, *, copies: int = 1
) -> list[tuple[str, str, str]]:
    """`count` cited judgments, each copied by `copies` undated citing judgments. Returns the edges."""
    edges = []
    for i in range(count):
        mark = f"{tag}{i}"
        cited = _judgment(
            session, f"INSC:{year}:{mark}", f"CITED {mark}", f"1. {_proposition(mark)}.\n", year=year
        )
        for copy in range(copies):
            citing = _judgment(
                session,
                f"INSC:2021:{mark}-{copy}",
                f"CITING {mark}-{copy}",
                f"1. As held in ALPHA versus BETA, {_proposition(mark)}, and the appeal must fail.\n",
                year=None,
            )
            edges.append((citing.id, cited.id, f"{year} INSC {mark}"))
    for citing_id, cited_id, alias in edges:
        session.add(
            CitationEdge(citing_id=citing_id, cited_id=cited_id, cited_alias=alias, source="test")
        )
    session.commit()
    build_index(session)
    return edges


def test_the_sample_does_not_depend_on_the_order_edges_were_inserted(session) -> None:
    """The walk follows a seeded hash of each edge, not the order ingestion wrote it in."""
    citing = _judgment(
        session,
        "INSC:2021:order",
        "CITING versus ORDER",
        "\n\n".join(
            f"{i + 1}. As held in ALPHA versus BETA, {_proposition(f'order{i}')}, and the appeal fails."
            for i in range(6)
        ),
        year=None,
    )
    edges = []
    for i in range(6):
        cited = _judgment(
            session,
            f"INSC:2015:order{i}",
            f"CITED order{i}",
            f"1. {_proposition(f'order{i}')}.\n",
            year=2015,
        )
        edges.append((citing.id, cited.id, f"2015 INSC order{i}"))
    for citing_id, cited_id, alias in edges:
        session.add(
            CitationEdge(citing_id=citing_id, cited_id=cited_id, cited_alias=alias, source="test")
        )
    session.commit()
    build_index(session)

    # One item per citing judgment, so the one edge the walk reaches first decides the sample.
    items, first = sample_base_items(session, per_decade=1, max_per_judgment=1)
    assert len(items) == 1

    session.execute(delete(CitationEdge))
    session.commit()
    for citing_id, cited_id, alias in reversed(edges):
        session.add(
            CitationEdge(citing_id=citing_id, cited_id=cited_id, cited_alias=alias, source="test")
        )
    session.commit()

    again, second = sample_base_items(session, per_decade=1, max_per_judgment=1)
    assert [item.item_id for item in again] == [item.item_id for item in items]
    assert second["items_sha256"] == first["items_sha256"]


def test_a_decade_with_less_supply_than_the_pool_target_stops_before_the_cap(session) -> None:
    # Three judgments in one decade is a pool target of three, not three times the quota. The old
    # target of six could never be reached from three judgments, so the walk burned the whole cap.
    _cited_copies(session, 2015, 3, "small", copies=2)
    items, manifest = sample_base_items(session, per_decade=2, max_edges=5)
    assert manifest["counts"]["edges_seen"] < 5
    assert not manifest["counts"].get("edge_cap")
    assert len(items) == 2


def test_a_decade_with_many_judgments_but_only_two_cited_stops_before_the_cap(session) -> None:
    # Thirty dated judgments, but only two edges into them: the supply is two, not thirty. The old
    # target of three could never be reached, so the walk ran on through another decade's edges.
    seed = 20261027
    citing = _judgment(
        session, "INSC:2021:sparse", "SPARSE versus ORDER", "1. A wholly different matter.\n", year=None
    )
    edges = []
    for i in range(30):
        cited = _judgment(
            session,
            f"INSC:2005:sparse{i}",
            f"SPARSE CITED {i}",
            "1. Costs and interim relief only.\n",
            year=2005,
        )
        if i < 2:
            # Hashes starting 00 put both sparse edges ahead of every filler edge.
            attempt = 0
            while True:
                alias = f"2005 INSC sparse{i}-{attempt}"
                if _edge_order(seed, citing.id, cited.id, alias) < "01":
                    break
                attempt += 1
            edges.append((citing.id, cited.id, alias))
    sparse_keys = [_edge_order(seed, *edge) for edge in edges]
    for citing_id, cited_id, alias in edges:
        session.add(
            CitationEdge(citing_id=citing_id, cited_id=cited_id, cited_alias=alias, source="test")
        )

    cited = _judgment(
        session, "INSC:2015:dense", "DENSE versus CITED", f"1. {_proposition('dense')}.\n", year=2015
    )
    citer = _judgment(
        session,
        "INSC:2021:dense",
        "DENSE versus CITER",
        f"1. As held in ALPHA versus BETA, {_proposition('dense')}, and the appeal must fail.\n",
        year=None,
    )
    aliases = []
    attempt = 0
    while len(aliases) < 80:
        alias = f"2015 INSC dense{attempt}"
        if _edge_order(seed, citer.id, cited.id, alias) > max(sparse_keys):
            aliases.append(alias)
        attempt += 1
    for alias in aliases:
        session.add(
            CitationEdge(citing_id=citer.id, cited_id=cited.id, cited_alias=alias, source="test")
        )
    session.commit()
    build_index(session)

    _, manifest = sample_base_items(session, per_decade=1, max_edges=60)
    assert manifest["counts"]["edges_seen"] < 60
    assert not manifest["counts"].get("edge_cap")


def test_a_hash_tie_is_broken_by_edge_id() -> None:
    # Keys are sha256 over citing, cited and alias, so a duplicate edge ties exactly. The edge id
    # then decides, and the order cannot fall back to whatever the unordered SELECT returned.
    rows = [
        (9, "citing", "cited", "2015 INSC 1"),
        (4, "citing", "cited", "2015 INSC 1"),
    ]
    first = _ordered_edges(20261027, rows)
    second = _ordered_edges(20261027, list(reversed(rows)))
    assert [row[0] for row in first] == [4, 9]
    assert first == second


def test_the_edge_cap_is_recorded_when_a_decade_cannot_be_filled(session) -> None:
    for i in range(4):
        _pair(session, f"cap{i}", "1. Costs and interim relief only.\n", "1. A wholly different matter.\n")
    items, manifest = sample_base_items(session, per_decade=1, max_edges=2)
    assert items == []
    assert manifest["counts"]["edges_seen"] == 2
    assert manifest["counts"]["edge_cap"] == 1


HEADNOTE = (
    "The editorial note observes that interim custody is decided on the welfare of the child "
    "and not on the wealth of the parents in every such dispute."
)


def test_a_quote_that_only_exists_in_a_headnote_yields_no_item(session) -> None:
    cited = _judgment(
        session,
        "INSC:2015:hn",
        "ALPHA versus BETA",
        "1. The appeal is dismissed with no order as to costs.\n",
        year=2015,
    )
    version = session.scalars(
        select(JudgmentTextVersion).where(JudgmentTextVersion.judgment_id == cited.id)
    ).one()
    opinion = Opinion(
        text_version_id=version.id, kind="headnote", author=None, seq_start=2, seq_end=2
    )
    session.add(opinion)
    session.flush()
    session.add(
        Paragraph(
            text_version_id=version.id,
            seq=2,
            printed_label=None,
            opinion_id=opinion.id,
            role=None,
            body=HEADNOTE,
            char_start=0,
            char_end=len(HEADNOTE),
        )
    )
    citing = _judgment(
        session,
        "INSC:2019:hn",
        "GAMMA versus DELTA",
        "1. As held in ALPHA versus BETA, the editorial note observes that interim custody is decided "
        "on the welfare of the child and not on the wealth of the parents in every such dispute, and "
        "so the plea fails.\n",
        year=2019,
    )
    session.add(
        CitationEdge(citing_id=citing.id, cited_id=cited.id, cited_alias="2015 INSC hn", source="test")
    )
    session.commit()
    build_index(session)

    items, manifest = sample_base_items(session)
    assert items == []
    assert manifest["counts"]["no_run"] == 1


def test_an_edge_without_a_shared_run_is_counted_and_dropped(session) -> None:
    cited = _judgment(session, "INSC:2015:2", "ONE versus TWO", "1. Costs and interim relief only.\n")
    citing = _judgment(session, "INSC:2019:2", "THREE versus FOUR", "1. A wholly different matter.\n")
    session.add(CitationEdge(citing_id=citing.id, cited_id=cited.id, cited_alias="2015 INSC 2", source="test"))
    session.commit()
    build_index(session)
    items, manifest = sample_base_items(session)
    assert items == []
    assert manifest["counts"]["edges_seen"] == 1
    assert manifest["counts"]["no_run"] == 1


def test_a_claim_naming_two_judgments_is_dropped(session) -> None:
    cited = (
        "1. A misrepresentation vitiates consent only where it induced the contract, and the burden "
        "of proving inducement lies on the party alleging it in every such case.\n"
    )
    citing = (
        "1. As held in (2015) 1 SCC 1 and (2016) 2 SCC 2, a misrepresentation vitiates consent only "
        "where it induced the contract, and the burden of proving inducement lies on the party "
        "alleging it in every such case.\n"
    )
    _pair(session, "7", cited, citing)
    items, manifest = sample_base_items(session)
    assert items == []
    assert manifest["counts"]["multi_citation"] == 1

# --- the paraphrase family --------------------------------------------------------------------


class _Stub:
    """Returns prepared answers and records the prompts it was given."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts: list[str] = []

    def invoke(self, prompt: str):
        self.prompts.append(prompt)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return ParaphraseOut(text=answer)


def _items(session):
    return sample_base_items(session)[0]


def test_a_paraphrase_without_the_run_is_accepted(corpus) -> None:
    session, _, _ = corpus
    items = _items(session)
    # Restating the whole proposition: the old one-clause text was 40% of the source and is now
    # correctly rejected by the length guard.
    text = (
        "A consent obtained by deceit is voidable only when the deceit caused the agreement, and "
        "the party alleging that the inducement must prove it, as the trial court found."
    )
    paraphrases = make_paraphrases(items, _Stub(text))
    assert len(paraphrases) == 1
    assert paraphrases[0].text == text
    assert paraphrases[0].longest_shared_run < 8


def test_a_paraphrase_that_copies_the_run_is_rejected(corpus) -> None:
    session, _, _ = corpus
    items = _items(session)
    copied = "A misrepresentation vitiates consent only where it induced the contract."
    copied = copied + " Nothing else."
    reject: list[dict] = []
    paraphrases = make_paraphrases(items, _Stub(copied, copied), reject_log=reject)
    assert paraphrases == []
    assert reject and reject[0]["reason"] == "overlap"
    assert reject[0]["text"] == copied


def test_a_paraphrase_that_copies_eight_words_of_the_claim_is_rejected(session) -> None:
    cited = (
        "1. A misrepresentation vitiates consent only where it induced the contract, and the burden "
        "of proving inducement lies on the party alleging it in every such case.\n"
    )
    citing = (
        "1. As held in ALPHA versus BETA, a misrepresentation vitiates consent only where it induced "
        "the contract, and the burden of proving inducement lies on the party alleging it in every "
        "such case, and the tribunal must always record its reasons expressly.\n"
    )
    _pair(session, "5", cited, citing)
    items = _items(session)
    text = "It is settled that the tribunal must always record its reasons expressly."
    reject: list[dict] = []
    paraphrases = make_paraphrases(items, _Stub(text, text), reject_log=reject)
    assert paraphrases == []
    assert reject and reject[0]["reason"] == "overlap"
    assert "claim" in reject[0]["detail"]


def test_a_paraphrase_naming_a_case_with_one_citation_is_rejected(corpus) -> None:
    session, _, _ = corpus
    items = _items(session)
    text = "In ALPHA v. BETA, (2019) 4 SCC 118, deceit makes a consent voidable."
    reject: list[dict] = []
    paraphrases = make_paraphrases(items, _Stub(text, text), reject_log=reject)
    assert paraphrases == []
    assert reject and reject[0]["reason"] == "multi_citation"
    assert "(2019) 4 SCC 118" in reject[0]["detail"]


def test_a_model_that_raises_is_retried_then_rejected(corpus) -> None:
    session, _, _ = corpus
    items = _items(session)
    reject: list[dict] = []
    paraphrases = make_paraphrases(items, _Stub(RuntimeError("boom"), RuntimeError("boom")), reject_log=reject)
    assert paraphrases == []
    assert reject and reject[0]["reason"] == "error"


# The guards compare against one source sentence, so these tests build an item directly.
GUARD_SOURCE = (
    "We may therefore revisit the practice of awarding compensation under conventional heads: "
    "loss of consortium to the spouse, loss of love, care and guidance to children and funeral "
    "expenses."
)


def _base(claim: str) -> BaseItem:
    return BaseItem(
        item_id="guard",
        citing_key="INSC:2019:1",
        citing_paragraph_id="p",
        cited_key="INSC:2015:1",
        cited_judgment_id="judgment",
        cited_paragraph_id="paragraph",
        cited_label=None,
        citation_raw="2015 INSC 1",
        claim=claim,
        quote="",
        quote_start=0,
        quote_end=0,
        quote_words=0,
        decade=2010,
        bench_strength=2,
        cited_paragraph_count=1,
    )


def _rejection(claim: str, text: str) -> dict:
    reject: list[dict] = []
    paraphrases = make_paraphrases([_base(claim)], _Stub(text, text), reject_log=reject)
    assert paraphrases == []
    assert len(reject) == 1
    return reject[0]


def test_a_paraphrase_that_adds_an_entity_is_rejected() -> None:
    text = (
        "The court may reconsider how compensation is awarded under conventional heads, including "
        "loss of consortium and loss of love and care, as the Karnataka High Court held."
    )
    rejection = _rejection(GUARD_SOURCE, text)
    assert rejection["reason"] == "added_entity"
    assert rejection["detail"] == "Karnataka"


def test_a_paraphrase_that_names_a_foreign_jurisdiction_is_rejected() -> None:
    text = (
        "The court may reconsider how compensation is awarded under conventional heads, including "
        "loss of consortium and loss of love and care, as courts in Australia have held."
    )
    rejection = _rejection(GUARD_SOURCE, text)
    assert rejection["reason"] == "foreign_jurisdiction"
    assert rejection["detail"] == "Australia"


def test_a_paraphrase_that_changes_a_number_is_rejected() -> None:
    text = (
        "The court may reconsider how compensation is awarded under conventional heads under "
        "section 34, including loss of consortium and loss of love and care."
    )
    rejection = _rejection(GUARD_SOURCE, text)
    assert rejection["reason"] == "numbers"
    assert rejection["detail"] == "34 vs none"


def test_a_paraphrase_far_shorter_than_the_source_is_rejected() -> None:
    text = "The court may reconsider how compensation is awarded under conventional heads."
    rejection = _rejection(GUARD_SOURCE, text)
    assert rejection["reason"] == "length_ratio"
    assert "0.41x source" in rejection["detail"]


def test_a_faithful_restatement_keeps_its_numbers_and_parties() -> None:
    claim = (
        "The appellant shall deposit Rs 25,000 with the Registry within four weeks from the date "
        "of this order."
    )
    text = (
        "The appellant must deposit Rs 25,000 in the Registry within four weeks of this order's "
        "date."
    )
    paraphrases = make_paraphrases([_base(claim)], _Stub(text))
    assert [p.text for p in paraphrases] == [text]


def test_a_number_written_as_a_word_is_the_same_number() -> None:
    claim = "The appellant shall deposit Rs 25,000 with the Registry within 4 weeks."
    text = "The appellant must deposit Rs 25,000 in the Registry within four weeks."
    paraphrases = make_paraphrases([_base(claim)], _Stub(text, text))
    assert [p.text for p in paraphrases] == [text]


def test_a_leading_list_marker_is_not_a_number() -> None:
    claim = "1. The court must record reasons for every ad interim order it passes."
    text = "Reasons must be recorded by the court for each ad interim order it passes."
    paraphrases = make_paraphrases([_base(claim)], _Stub(text, text))
    assert [p.text for p in paraphrases] == [text]


def test_a_possessive_of_a_source_word_is_not_an_added_entity() -> None:
    source = (
        "The Commission may award compensation under conventional heads to the spouse and children."
    )
    text = (
        "The Commission's power to grant compensation on conventional heads extends to the "
        "deceased's spouse and children."
    )
    assert _added_entity(text, source) is None
    paraphrases = make_paraphrases([_base(source)], _Stub(text, text))
    assert [p.text for p in paraphrases] == [text]


def test_a_plural_of_a_source_word_is_not_an_added_entity() -> None:
    source = (
        "Article 21 of the Constitution protects the right to live with dignity and personal liberty."
    )
    text = (
        "Articles 21 protect the right to live with dignity and liberty of the person."
    )
    assert _added_entity(text, source) is None
    paraphrases = make_paraphrases([_base(source)], _Stub(text, text))
    assert [p.text for p in paraphrases] == [text]


def test_digits_inside_a_corrupted_word_are_not_numbers() -> None:
    assert _numbers("The 111ere reasonable apprehension") == Counter()
    assert _numbers("section 111") == Counter({"111": 1})


def test_a_duplicate_item_id_is_dropped_before_the_quota() -> None:
    counts: Counter[str] = Counter()
    unique = _unique_by_item_id([_base("one"), _base("two")], counts)
    assert len(unique) == 1
    assert counts["duplicate_item"] == 1


def test_the_longest_shared_run_counts_words() -> None:
    source = "a misrepresentation vitiates consent only where it induced the contract"
    assert longest_shared_run("consent only where it induced the contract", source) == 7
    assert longest_shared_run("nothing in common here at all", source) == 0


# --- arms -------------------------------------------------------------------------------------


@pytest.fixture
def sibling_corpus(corpus, session):
    session, citing, cited = corpus
    other = _judgment(session, "INSC:2016:9", "EPSILON versus ZETA", OTHER, year=2016)
    session.add(CitationEdge(citing_id=citing.id, cited_id=other.id, cited_alias="2016 INSC 9", source="test"))
    session.commit()
    return session, citing, cited, other


def test_four_arms_without_a_paraphrase(sibling_corpus) -> None:
    session, *_ = sibling_corpus
    items = _items(session)[:1]
    arms = build_arms(session, items, [])
    assert {a.arm for a in arms} == {
        "verbatim_clean",
        "verbatim_wrong_paragraph",
        "verbatim_wrong_judgment",
    }


def test_a_single_paragraph_judgment_records_the_wrong_paragraph_drop(session) -> None:
    cited = (
        "1. A misrepresentation vitiates consent only where it induced the contract, and the burden "
        "of proving inducement lies on the party alleging it in every such case.\n"
    )
    citing = (
        "1. As held in ALPHA versus BETA, a misrepresentation vitiates consent only where it induced "
        "the contract, and the burden of proving inducement lies on the party alleging it in every "
        "such case.\n"
    )
    _pair(session, "6", cited, citing)
    items, _ = sample_base_items(session)
    assert len(items) == 1
    drops: Counter[str] = Counter()
    arms = build_arms(session, items, [], drops=drops)
    assert {a.arm for a in arms} == {"verbatim_clean"}
    assert drops["verbatim_wrong_paragraph:no_candidate"] == 1
    assert drops["verbatim_wrong_judgment:no_candidate"] == 1


def test_six_arms_with_a_paraphrase(sibling_corpus) -> None:
    session, *_ = sibling_corpus
    items = _items(session)[:1]
    paraphrase = Paraphrase(item_id=items[0].item_id, text="Consent is voidable when deceit caused it.", longest_shared_run=2)
    arms = build_arms(session, items, [paraphrase])
    assert len(arms) == 6
    para = next(a for a in arms if a.arm == "verbatim_wrong_paragraph")
    clean = next(a for a in arms if a.arm == "verbatim_clean")
    assert "para" in clean.citation
    assert para.citation != clean.citation
    assert para.expected_modes == (12, 4)


def test_the_wrong_judgment_is_not_the_cited_one(sibling_corpus) -> None:
    session, _, cited, other = sibling_corpus
    items = _items(session)[:1]
    arms = build_arms(session, items, [])
    wrong = next(a for a in arms if a.arm == "verbatim_wrong_judgment")
    assert wrong.distractor_key != cited.canonical_key
    assert wrong.distractor_key is not None


def test_without_a_sibling_the_wrong_judgment_falls_back_to_bm25(session) -> None:
    """The pilot built fourteen arms, not twenty-four, because every wrong-judgment arm vanished."""
    _pair(session, "bm25", CITED, CITING)
    for i in range(3):
        _judgment(
            session,
            f"INSC:2015:bm25{i}",
            f"CONSENT {i} versus STATE",
            "1. A misrepresentation vitiates consent only when it induced the contract.\n\n"
            f"2. Costs follow the event in matter {i}.\n\n"
            "3. The appeal is dismissed.\n",
            year=2015,
        )
    session.commit()

    items = _items(session)
    drops: Counter[str] = Counter()
    arms = build_arms(session, items, [], drops=drops)
    wrong = next(a for a in arms if a.arm == "verbatim_wrong_judgment")
    assert wrong.distractor_source == "bm25"
    assert wrong.distractor_rank is not None and wrong.distractor_rank >= 1
    assert not drops["arm_distractor:none"]


def test_a_co_cited_sibling_is_preferred_over_ranking(sibling_corpus) -> None:
    session, *_ = sibling_corpus
    items = _items(session)[:1]
    arms = build_arms(session, items, [])
    wrong = next(a for a in arms if a.arm == "verbatim_wrong_judgment")
    assert wrong.distractor_source == "sibling"
    assert wrong.distractor_rank is None


def test_a_judgment_containing_the_quote_is_not_a_bm25_distractor(session) -> None:
    _pair(session, "poison", CITED, CITING)
    poison = _judgment(
        session,
        "INSC:2012:poison",
        "POISON versus STATE",
        "1. " + CITED.split("\n\n")[0] + " " + " ".join(["costs"] * 2000) + "\n\n"
        "2. The appeal is dismissed.\n\n3. No order as to costs.\n",
        year=2012,
    )
    clean = _judgment(
        session,
        "INSC:2013:clean",
        "CONSENT versus STATE",
        "1. A misrepresentation vitiates consent only when it induced the contract, and the "
        "appeal must fail for that reason alone. A misrepresentation vitiates consent only when "
        "it induced the contract. A misrepresentation vitiates consent only when it induced the "
        "contract, and the trial court correctly found as much.\n\n2. Costs follow the event.\n\n"
        "3. The appeal is dismissed.\n",
        year=2013,
    )
    session.commit()

    items = _items(session)
    arms = build_arms(session, items, [])
    wrong = next(a for a in arms if a.arm == "verbatim_wrong_judgment")
    assert wrong.distractor_key == clean.canonical_key
    assert wrong.distractor_key != poison.canonical_key


def test_a_decade_with_no_candidate_counts_the_distractor_drop(session) -> None:
    cited = _judgment(
        session, "INSC:2005:empty", "ALPHA versus BETA", f"1. {_proposition('empty')}.\n", year=2005
    )
    citing = _judgment(
        session,
        "INSC:2019:empty",
        "GAMMA versus DELTA",
        f"1. As held in ALPHA versus BETA, {_proposition('empty')}, and the appeal must fail.\n",
        year=2019,
    )
    session.add(
        CitationEdge(citing_id=citing.id, cited_id=cited.id, cited_alias="2005 INSC 1", source="test")
    )
    _judgment(
        session,
        "INSC:2016:elsewhere",
        "OTHER versus STATE",
        "1. Costs and interim relief only.\n",
        year=2016,
    )
    session.commit()

    items = _items(session)
    assert len(items) == 1
    drops: Counter[str] = Counter()
    arms = build_arms(session, items, [], drops=drops)
    assert "verbatim_wrong_judgment" not in {a.arm for a in arms}
    assert drops["arm_distractor:none"] == 1


# --- scoring ----------------------------------------------------------------------------------


def _row(**kwargs):
    base = {
        "existence": "found",
        "support": "partial",
        "quote_verified": True,
        "quote_match_type": "exact",
        "needs_review": False,
        "confidence": 0.9,
        "findings": [],
        "error": None,
    }
    base.update(kwargs)
    return base


def _arm(arm: str, item_id: str = "x") -> ArmItem:
    return ArmItem(arm=arm, item_id=item_id, claim="c", citation="2015 INSC 1, para 3", expected_modes=(12, 4))


def test_a_clean_item_passes_with_no_pointer_finding() -> None:
    assert classify(_arm("verbatim_clean"), _row()) == "pass"


def test_a_phantom_is_a_wrong_flag_even_on_the_clean_arm() -> None:
    row = _row(existence="not_found", support="not_assessed", findings=[{"mode": 1, "label": "phantom"}])
    assert classify(_arm("verbatim_clean"), row) == "wrong_flag"


def test_a_neighbouring_paragraph_counts_as_caught() -> None:
    row = _row(findings=[{"mode": 12, "label": "wrong pinpoint"}])
    assert classify(_arm("verbatim_wrong_paragraph"), row) == "caught"


def test_a_non_pointer_finding_is_not_a_catch() -> None:
    row = _row(findings=[{"mode": 8, "label": "overstated"}])
    assert classify(_arm("verbatim_wrong_paragraph"), row) == "not_caught"


def test_an_error_outranks_a_catch() -> None:
    row = _row(findings=[{"mode": 12, "label": "wrong pinpoint"}], error="provider")
    assert classify(_arm("verbatim_wrong_paragraph"), row) == "error"


def test_a_swallowed_provider_error_is_an_abstention() -> None:
    row = _row(node_error=True, findings=[], needs_review=True)
    assert classify(_arm("verbatim_wrong_paragraph"), row) == "abstain"


def test_abstention_leaves_the_decided_denominator() -> None:
    arms = [_arm("verbatim_wrong_paragraph", "a"), _arm("verbatim_wrong_paragraph", "b")]
    rows = [
        _row(item_id="a", arm="verbatim_wrong_paragraph", findings=[{"mode": 12, "label": "p"}]),
        _row(item_id="b", arm="verbatim_wrong_paragraph", needs_review=True, support="not_assessed"),
    ]
    summary = summarise(arms, rows)
    cell = summary["arms"]["verbatim_wrong_paragraph"]
    assert cell["decided_catch"]["n"] == 1
    assert cell["all_in_catch"]["n"] == 2


def test_wilson_never_reports_certainty_from_a_small_sample() -> None:
    point, low, high = wilson(0, 200)
    assert point == 0.0
    assert 0.0 < high < 0.03
    point, low, high = wilson(10, 10)
    assert point == 1.0
    assert low < 1.0


def test_a_cell_below_ten_is_suppressed() -> None:
    arms = [_arm("verbatim_wrong_paragraph")]
    rows = [_row(item_id="x", arm="verbatim_wrong_paragraph") for _ in range(9)]
    summary = summarise(arms, rows)
    assert summary["arms"]["verbatim_wrong_paragraph"].get("suppressed") is True


def test_a_retried_row_counts_once_and_the_good_row_decides() -> None:
    # `perturb report` builds one arm per cache line, so summarise must cope with two arms
    # naming the same item as well as with two rows for one arm.
    arms = [
        _arm("verbatim_wrong_paragraph", "x"),
        _arm("verbatim_wrong_paragraph", "x"),
    ]
    errored = _row(item_id="x", arm="verbatim_wrong_paragraph", error="provider", findings=[])
    good = _row(
        item_id="x", arm="verbatim_wrong_paragraph", findings=[{"mode": 12, "label": "p"}]
    )
    for rows in ([errored, good], [good, errored]):
        cell = summarise(arms, rows)["arms"]["verbatim_wrong_paragraph"]
        assert cell["constructed"] == 1
        assert cell["intended"] == 1
        assert cell["caught"] == 1
        assert cell["error"] == 0


def test_an_empty_error_string_is_still_an_error() -> None:
    # "error": "" is a failed attempt, not a successful one with no error.
    arms = [_arm("verbatim_wrong_paragraph", "x")]
    row = _row(item_id="x", arm="verbatim_wrong_paragraph", error="", findings=[])
    cell = summarise(arms, [row])["arms"]["verbatim_wrong_paragraph"]
    assert cell["error"] == 1
    assert cell["not_caught"] == 0


def test_an_empty_error_row_does_not_hide_the_good_row() -> None:
    arms = [_arm("verbatim_wrong_paragraph", "x")]
    good = _row(item_id="x", arm="verbatim_wrong_paragraph", findings=[{"mode": 12, "label": "p"}])
    blank = _row(item_id="x", arm="verbatim_wrong_paragraph", error="", findings=[])
    cell = summarise(arms, [good, blank])["arms"]["verbatim_wrong_paragraph"]
    assert cell["caught"] == 1
    assert cell["error"] == 0


def test_an_arm_that_only_abstained_publishes_no_rate() -> None:
    arms = [_arm("verbatim_wrong_paragraph", f"x{i}") for i in range(20)]
    rows = [
        _row(item_id=f"x{i}", arm="verbatim_wrong_paragraph", needs_review=True, support="not_assessed")
        for i in range(20)
    ]
    summary = summarise(arms, rows)
    cell = summary["arms"]["verbatim_wrong_paragraph"]
    assert cell["constructed"] == 20
    assert cell["suppressed"] is False
    assert cell["decided_catch"]["n"] == 0
    assert cell["decided_catch"]["suppressed"] is True

    table = "\n".join(format_perturb(summary))
    assert "decided catch" not in table
    assert "fewer than ten decided" in table
    assert "all-in catch 0%  n=20" in table


def test_all_in_catch_is_reported_when_only_the_decided_rate_is_short() -> None:
    # All-in has its own denominator: five decided inside forty attempts still leaves a rate.
    arms = [_arm("verbatim_wrong_paragraph", f"x{i}") for i in range(40)]
    rows = [
        _row(item_id=f"x{i}", arm="verbatim_wrong_paragraph", findings=[{"mode": 12, "label": "p"}])
        for i in range(4)
    ]
    rows.append(_row(item_id="x4", arm="verbatim_wrong_paragraph", findings=[]))
    rows.extend(
        _row(item_id=f"x{i}", arm="verbatim_wrong_paragraph", needs_review=True, support="not_assessed")
        for i in range(5, 40)
    )
    cell = summarise(arms, rows)["arms"]["verbatim_wrong_paragraph"]
    assert cell["decided_catch"]["n"] == 5
    assert cell["all_in_catch"]["n"] == 40

    table = "\n".join(format_perturb(summarise(arms, rows)))
    assert "all-in catch 10%" in table
    assert "decided catch" not in table
    assert "fewer than ten decided" in table



# --- runner -----------------------------------------------------------------------------------


def test_the_runner_writes_one_row_per_arm_and_resumes(tmp_path) -> None:
    arms = [_arm("verbatim_clean"), _arm("verbatim_wrong_paragraph")]
    calls: list[str] = []

    def verify(arm):
        calls.append(arm.arm)
        return _row()

    cache = tmp_path / "responses.jsonl"
    run_arms(arms, verify_fn=verify, cache_path=cache)
    assert len(calls) == 2
    assert len(cache.read_text(encoding="utf-8").splitlines()) == 2

    run_arms(arms, verify_fn=verify, cache_path=cache)
    assert len(calls) == 2, "completed rows must not be re-run"


def _cached(
    model_id: str, *, arm: str = "verbatim_clean", item_id: str = "x", prompt_versions: str = "v1"
) -> dict:
    row = _row(arm=arm, item_id=item_id, model_id=model_id, prompt_versions=prompt_versions)
    row["cache_key"] = _cache_key(_arm(arm, item_id), prompt_versions, model_id)
    return row


def test_a_cached_row_is_rerun_when_the_claim_changes(tmp_path) -> None:
    cache = tmp_path / "responses.jsonl"
    cache.write_text(json.dumps(_cached("new-model")) + "\n", encoding="utf-8")
    changed = ArmItem(
        arm="verbatim_clean",
        item_id="x",
        claim="a different claim",
        citation="2015 INSC 1, para 3",
        expected_modes=(12, 4),
    )
    seen: list[str] = []

    def verify(arm):
        seen.append(arm.claim)
        return _row(model_id="new-model", prompt_versions="v1")

    rows = run_arms(
        [changed],
        verify_fn=verify,
        cache_path=cache,
        model_id="new-model",
        prompt_versions="v1",
    )
    assert seen == ["a different claim"]
    assert len(rows) == 1


def test_pinned_versions_are_written_even_when_the_row_omits_them(tmp_path) -> None:
    cache = tmp_path / "responses.jsonl"
    calls: list[str] = []

    def verify(arm):
        calls.append(arm.arm)
        return _row()

    run_arms(
        [_arm("verbatim_clean")],
        verify_fn=verify,
        cache_path=cache,
        model_id="m",
        prompt_versions="v1",
    )
    run_arms(
        [_arm("verbatim_clean")],
        verify_fn=verify,
        cache_path=cache,
        model_id="m",
        prompt_versions="v1",
    )
    assert calls == ["verbatim_clean"], "a pinned key must be reused on the next run"


def test_a_cached_row_from_a_different_model_is_rerun(tmp_path) -> None:
    cache = tmp_path / "responses.jsonl"
    cache.write_text(json.dumps(_cached("old-model")) + "\n", encoding="utf-8")
    seen: list[str] = []

    def verify(arm):
        seen.append(arm.arm)
        return _row(model_id="new-model", prompt_versions="v1")

    rows = run_arms(
        [_arm("verbatim_clean")],
        verify_fn=verify,
        cache_path=cache,
        model_id="new-model",
        prompt_versions="v1",
    )
    assert seen == ["verbatim_clean"]
    assert len(rows) == 1
    assert rows[0]["model_id"] == "new-model"
    assert rows[0]["cache_key"] == _cached("new-model")["cache_key"]


def test_a_cached_row_from_the_same_model_is_not_rerun(tmp_path) -> None:
    cache = tmp_path / "responses.jsonl"
    cache.write_text(json.dumps(_cached("new-model")) + "\n", encoding="utf-8")
    seen: list[str] = []

    def verify(arm):
        seen.append(arm.arm)
        return _row(model_id="new-model", prompt_versions="v1")

    rows = run_arms(
        [_arm("verbatim_clean")],
        verify_fn=verify,
        cache_path=cache,
        model_id="new-model",
        prompt_versions="v1",
    )
    assert seen == []
    assert len(rows) == 1


def test_an_errored_row_is_retried_and_a_failure_does_not_abort(tmp_path) -> None:
    arms = [_arm("verbatim_clean"), _arm("verbatim_wrong_paragraph")]
    cache = tmp_path / "responses.jsonl"
    cache.write_text(
        '{"arm": "verbatim_clean", "item_id": "x", "error": "provider"}\n', encoding="utf-8"
    )
    seen: list[str] = []

    def verify(arm):
        seen.append(arm.arm)
        if arm.arm == "verbatim_wrong_paragraph":
            raise RuntimeError("boom")
        return _row()

    rows = run_arms(arms, verify_fn=verify, cache_path=cache)
    assert "verbatim_clean" in seen
    assert len(rows) == 2
    assert any(row.get("error") for row in rows)


def test_four_workers_produce_the_same_rows_as_one(tmp_path) -> None:
    arms = [_arm("verbatim_clean", f"x{i}") for i in range(6)]

    def verify(arm):
        return _row()

    one = run_arms(arms, verify_fn=verify, cache_path=tmp_path / "one.jsonl", workers=1)
    four = run_arms(arms, verify_fn=verify, cache_path=tmp_path / "four.jsonl", workers=4)
    assert one == four


def _stop_on_errors(rows: list[dict]) -> str | None:
    """The predicate `perturb run` passes: stop once a quarter of the run is provider failures."""
    if len(rows) < 10:
        return None
    share = sum(row.get("model_support") == "error" for row in rows) / len(rows)
    return f"provider failing: {share:.0%} of rows" if share > 0.25 else None


def test_a_failing_provider_aborts_the_batch_and_keeps_the_rows_written(tmp_path) -> None:
    arms = [_arm("verbatim_clean", f"x{i:02d}") for i in range(60)]

    def verify(arm):
        return _row(support="not_assessed", model_support="error", needs_review=True)

    cache = tmp_path / "responses.jsonl"
    with pytest.raises(RuntimeError, match="provider failing"):
        run_arms(arms, verify_fn=verify, cache_path=cache, abort_when=_stop_on_errors)

    written = cache.read_text(encoding="utf-8").splitlines()
    assert 0 < len(written) < len(arms)


def test_a_healthy_run_is_not_aborted_by_the_predicate(tmp_path) -> None:
    arms = [_arm("verbatim_clean", f"x{i:02d}") for i in range(60)]

    def verify(arm):
        return _row(model_support="supported")

    cache = tmp_path / "responses.jsonl"
    rows = run_arms(arms, verify_fn=verify, cache_path=cache, abort_when=_stop_on_errors)
    assert len(rows) == len(arms)
    assert len(cache.read_text(encoding="utf-8").splitlines()) == len(arms)
