"""Find the sentence in a judgment that best states a claim.

The scope check used to ask the model for a quotation and then verify it. Measured on 1,010 real
citations, 49 were flagged wrong because the model returned a sentence that appears nowhere in the
judgment: asked to copy a sentence it could not find, it wrote a plausible one rather than decline.
So the engine finds the sentence here, by the content words the claim and the sentence share, and the
model is only asked whether the paragraph supports the claim. A sentence the engine cannot find is
not evidence, and it cannot be manufactured by a fluent answer.

This is deliberately lexical rather than semantic. It answers "where are the words of this claim in
this judgment", not "does this judgment support this claim"; the second question still needs a reader
and is put to the model. The score is a share of the claim's content words, so a sentence that states
most of the claim in its own words wins over one that repeats a few long terms.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from orderorder.engine.lexical import tokenize

# A sentence must carry at least half of the claim's content words to be offered as its evidence.
LOCATE_MIN_SCORE = 0.5
# And six of them, so a brief claim cannot score highly on a couple of common terms.
MIN_SHARED_CONTENT_WORDS = 6
# Content words are lower-case tokens of four letters or more, with the engine's stopwords removed.

# Legal shorthand that ends in a full stop and is routinely followed by a number or a capital inside
# the same sentence. `sentences.py` handles case names; these are the statutory and citation forms,
# and splitting at "s." or "Art." would hand back half of the sentence that carries the rule.
_ABBREVIATIONS = (
    "s",
    "S",
    "no",
    "No",
    "art",
    "Art",
    "arts",
    "Arts",
    "sec",
    "Sec",
    "para",
    "Para",
    "paras",
    "Paras",
    "p",
    "P",
    "pp",
    "cl",
    "Cl",
    "r",
    "R",
    "v",
    "V",
    "vs",
    "Vs",
    "mr",
    "Mr",
    "mrs",
    "Mrs",
    "dr",
    "Dr",
    "ltd",
    "Ltd",
    "pvt",
    "Pvt",
    "anr",
    "Anr",
    "ors",
    "Ors",
)

_SENTENCE_BREAK = re.compile(
    "(?:"
    + "".join(rf"(?<!\b{abbreviation})" for abbreviation in _ABBREVIATIONS)
    + r"[.!?]\s+(?=[A-Z0-9\"'“‘(])"
    + r")|\n\s*\n"
)


@dataclass(frozen=True)
class Evidence:
    """The sentence that carries a claim, and where it sits in the paragraph it came from."""

    paragraph_id: str
    paragraph_label: str | None
    sentence: str
    score: float  # 0..1
    start: int  # offset of the sentence inside the paragraph body
    end: int


def _content_words(text: str) -> set[str]:
    return {word for word in tokenize(text) if len(word) >= 4}


def _sentences(body: str) -> list[tuple[str, int, int]]:
    """Every sentence with its exact offsets, keeping abbreviations inside the sentence."""
    if not body.strip():
        return []
    bounds = [0, *(match.end() for match in _SENTENCE_BREAK.finditer(body)), len(body)]
    sentences: list[tuple[str, int, int]] = []
    for start, end in zip(bounds, bounds[1:], strict=False):
        raw = body[start:end]
        stripped = raw.strip()
        if not stripped:
            continue
        offset = start + (len(raw) - len(raw.lstrip()))
        sentences.append((stripped, offset, offset + len(stripped)))
    return sentences


def locate(claim: str, paragraphs: Sequence[tuple[str, str | None, str]]) -> Evidence | None:
    """Best sentence in `paragraphs` for `claim`, or None below the threshold.

    paragraphs are (paragraph_id, printed_label, body).
    """
    wanted = _content_words(claim)
    if len(wanted) < MIN_SHARED_CONTENT_WORDS:
        return None

    best: Evidence | None = None
    for paragraph_id, paragraph_label, body in paragraphs:
        for sentence, start, end in _sentences(body):
            shared = len(wanted & _content_words(sentence))
            if shared < MIN_SHARED_CONTENT_WORDS:
                continue
            score = shared / len(wanted)
            if score < LOCATE_MIN_SCORE:
                continue
            # Strictly greater, so an equal score keeps the earliest paragraph and sentence.
            if best is None or score > best.score:
                best = Evidence(paragraph_id, paragraph_label, sentence, score, start, end)
    return best
