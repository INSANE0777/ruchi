"""The engine finds the sentence, so the model is never asked to quote one.

The perturbation study measured 49 of 1,010 correct citations flagged because the model returned a
quotation that does not appear in the judgment. A model asked to produce a quotation will invent a
plausible sentence rather than decline, so the sentence is located here by the words the claim and
the paragraph share, and the model only answers how far the paragraph supports the claim.
"""

from __future__ import annotations

from orderorder.engine.locate import LOCATE_MIN_SCORE, locate

CLAIM = "A misrepresentation of a material fact vitiates the consent of the contracting party."

PARAGRAPH = (
    "A misrepresentation of a material fact vitiates the consent of the contracting party, and the "
    "burden of proving it lies upon the party alleging it."
)

OTHER = "The plaintiff is the dominus litis and cannot be compelled to implead an unwilling party."


def _paragraph(body: str = PARAGRAPH, *, paragraph_id: str = "p1", label: str = "3"):
    return (paragraph_id, label, body)


def test_the_default_threshold_is_one_half() -> None:
    assert LOCATE_MIN_SCORE == 0.5


def test_the_exact_sentence_is_found() -> None:
    evidence = locate(CLAIM, [_paragraph()])
    assert evidence is not None
    assert evidence.paragraph_id == "p1"
    assert evidence.paragraph_label == "3"
    assert evidence.score == 1.0
    assert evidence.sentence.startswith("A misrepresentation of a material fact")
    assert PARAGRAPH[evidence.start : evidence.end] == evidence.sentence


def test_a_paraphrase_sharing_most_content_words_is_found() -> None:
    body = (
        "Consent obtained through a misrepresentation about a material fact makes the contract "
        "voidable at the instance of the contracting party."
    )
    evidence = locate(CLAIM, [_paragraph(body)])
    assert evidence is not None
    assert evidence.score >= LOCATE_MIN_SCORE
    assert "voidable" in evidence.sentence


def test_an_unrelated_paragraph_is_not_evidence() -> None:
    assert locate(CLAIM, [_paragraph(OTHER)]) is None


def test_abbreviations_do_not_end_a_sentence() -> None:
    """A splitter that breaks at "s." or "Art." hands back half of the statutory sentence."""
    body = (
        "The limitation period is governed by the statute in s. 300 of the Code and Art. 19 of the "
        "Constitution. The appeal is otherwise dismissed."
    )
    claim = (
        "The limitation period is governed by the statute in s. 300 of the Code and Art. 19 of the "
        "Constitution."
    )
    evidence = locate(claim, [_paragraph(body, label="4")])
    assert evidence is not None
    assert evidence.sentence == claim
    assert "s. 300" in evidence.sentence
    assert "Art. 19" in evidence.sentence
    assert "The appeal" not in evidence.sentence


def test_five_shared_content_words_are_not_enough() -> None:
    """Five words score highly on a six-word claim but are too little to be the sentence."""
    claim = (
        "The limitation period is governed by the statute in s. 300 of the Code and the Constitution."
    )
    body = "The limitation period is governed by the statute in s. 300 of the Code."
    assert locate(claim, [_paragraph(body)]) is None


def test_the_earliest_paragraph_wins_on_a_tie() -> None:
    evidence = locate(
        CLAIM,
        [_paragraph(paragraph_id="first", label="1"), _paragraph(paragraph_id="second", label="2")],
    )
    assert evidence is not None
    assert evidence.paragraph_id == "first"
    assert evidence.paragraph_label == "1"
