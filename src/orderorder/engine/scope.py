"""Does the paragraph support the claim, and to what extent?

This is the third of the product's three questions and the one nobody else answers. A citation can be
real, and the paragraph can exist, and the brief can still be wrong: the court may have held the point
only where certain conditions were met, or said "may" where the brief says "must", or confined itself
to one statute where the brief claims a general rule.

The model reads the candidate paragraphs and answers whether they support the claim, and how far. It is
not trusted to produce the evidence: when its quote does not verify, or it gives none, the engine
locates the sentence itself in the judgment's paragraphs. Its answer is then **checked, not believed**:

  * a quote that string-matches the stored judgment text is kept, with the paragraph it matched
  * a quote that does not match is replaced by the best sentence the engine can locate
  * if no sentence in the judgment carries the claim, the citation asks for review, not for a finding

That check is why a model's fluency cannot turn into a false verdict. It is ordinary Python, and it
runs whatever model produced the answer.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from orderorder.engine.challenge import Challenge, challenge
from orderorder.engine.locate import locate
from orderorder.engine.locator import Candidate, pinpoint_covers
from orderorder.engine.prompts import (
    DECOMPOSE_PROMPT,
    DECOMPOSE_VERSION,
    SCOPE_PROMPT,
    SCOPE_VERSION,
    format_candidates,
)
from orderorder.engine.providers import StructuredModel
from orderorder.engine.quotes import MIN_QUOTE_WORDS, QuoteMatch, find_quote, word_count
from orderorder.engine.schemas import AtomicClaim, ClaimDecomposition, ScopeAssessment

MIN_CONFIDENCE_FOR_SUPPORT = 0.35
# A rewrite of the claim is a sentence. Past this many words it is not a rewrite, it is the model
# thinking out loud into the wrong field, and putting that in a draft would put an essay where a
# submission goes. Measured against the claim rather than fixed, because a long claim earns a long
# rewrite; the constant is the slack.
NARROWED_WORD_SLACK = 2.0
NARROWED_WORD_FLOOR = 40


@dataclass
class ScopeVerdict:
    """What the model said, what the text actually confirms, and the difference between them."""

    claim: str
    support: str  # final, after verification
    model_support: str  # what the model answered before checking
    paragraph_label: str | None = None
    matched_paragraph_label: str | None = None
    # The paragraph the engine itself placed the claim's evidence in, when the brief claimed a
    # pinpoint. A wrong-pinpoint finding rests on this rather than on where the model said its quote
    # was: on a paraphrased claim the quote cannot be verified, and the model's answer is a coin flip
    # between the cited paragraph and the true one.
    located_label: str | None = None
    pinpoint_unchecked: bool = False
    quote: str | None = None
    quote_verified: bool = False
    quote_match_type: str = "not_attempted"
    quote_absent: bool = False
    evidence_missing: bool = False
    char_start: int | None = None
    char_end: int | None = None
    dropped_conditions: list[str] = field(default_factory=list)
    court_modality: str | None = None
    court_scope: str | None = None
    gap: str | None = None
    narrowed_proposition: str | None = None
    confidence: float | None = None
    challenge: Challenge | None = None
    needs_review: bool = False
    review_reason: str | None = None
    wrong_pinpoint: bool = False
    prompt_version: str = SCOPE_VERSION

    @property
    def is_supported(self) -> bool:
        return self.support in {"full", "partial"}

    @property
    def overstated(self) -> bool:
        """The court said it, but not as broadly as the brief does. Failure modes 8 and 9."""
        return self.support == "partial" and bool(self.dropped_conditions or self.gap)


def decompose_claim(
    proposition: str, model: StructuredModel | None, *, prompt_version: str = DECOMPOSE_VERSION
) -> list[AtomicClaim]:
    """Split a proposition into the assertions it makes.

    With no model available the proposition is treated as a single claim, which keeps the rest of the
    pipeline working; a brief asserting five things then gets checked as one, which is weaker but not
    wrong.
    """
    _ = prompt_version
    if model is None:
        return [AtomicClaim(text=proposition.strip())]
    try:
        result = model.invoke(DECOMPOSE_PROMPT.format(proposition=proposition.strip()))
    except Exception:  # noqa: BLE001 - a provider outage must not lose the other detectors
        # The same rule as every other model call in this engine: an outage degrades the check, it
        # does not raise through it. Nothing calls this yet, and the guard is here so that whoever
        # wires it in does not have to discover the rule from a traceback.
        return [AtomicClaim(text=proposition.strip())]
    if isinstance(result, ClaimDecomposition) and result.claims:
        return result.claims
    return [AtomicClaim(text=proposition.strip())]


def _check_narrowing(verdict: ScopeVerdict, assessment: ScopeAssessment) -> None:
    """Two things the model can say that cannot both be true, checked rather than believed.

    `narrowed_proposition` is specified as "a rewrite of the claim that the paragraph does support".
    Two failures showed up the first time the drafting surface ran against a live model, on a claim
    whose quote plainly did not support it:

    **An essay in the field.** The model wrote four hundred words of analysis there -- correct
    analysis, saying repeatedly that the claim was *not* fully supported -- instead of a sentence. Had
    the verdict been narrowed, `drafting.render` would have set that essay in the submission as the
    proposition to argue. A rewrite is a sentence, so anything long enough not to be one is not a
    rewrite and is dropped, with the citation sent for review.

    **A rewrite offered for a claim said to be fully supported.** If the paragraph states the claim as
    broadly as the brief does, there is nothing to narrow. Offering a narrowing anyway contradicts the
    answer, and between the two the narrowing is the one with the reasoning attached -- so support
    drops to partial and a person is asked to look. This is the same rule as everywhere else in the
    engine: the model is not believed, it is checked, and where it contradicts itself the reading that
    claims less is the one that stands.
    """
    narrowed = (assessment.narrowed_proposition or "").strip()
    if not narrowed:
        return

    limit = max(NARROWED_WORD_FLOOR, int(word_count(verdict.claim) * NARROWED_WORD_SLACK))
    if word_count(narrowed) > limit:
        verdict.narrowed_proposition = None
        verdict.needs_review = True
        verdict.review_reason = (
            f"the model returned {word_count(narrowed)} words where a rewritten claim belongs, which "
            "is reasoning rather than a proposition, so it was discarded"
        )
        return

    if assessment.support == "full":
        verdict.support = "partial"
        verdict.needs_review = True
        verdict.review_reason = (
            "the model answered 'full' and then offered a narrower version of the claim, which it "
            "would not do if the paragraph stated the claim as broadly; recorded as partial"
        )


def _label_key(label: str | None) -> str:
    """The paragraph number a label names, however it was spelled.

    The corpus stores `printed_label` as "7"; a model asked which paragraph it read writes
    "paragraph 7" or "Para. 7". Compared as strings those are different paragraphs, so the engine
    recorded a wrong pinpoint -- and asked for review -- on a quote it had just verified in the very
    paragraph the model had named.
    """
    text = (label or "").strip().lower().rstrip(".:")
    for prefix in ("paragraph", "para", "¶"):
        if text.startswith(prefix):
            text = text[len(prefix) :].strip().lstrip(".: ")
            break
    return text


def _verify(
    assessment: ScopeAssessment, candidates: list[Candidate], *, ocr_derived: bool
) -> tuple[Candidate | None, QuoteMatch | None]:
    """Find which candidate actually contains the model's quote.

    The paragraph the model named is tried first, but every candidate is tried, because a model that
    copies the right sentence from the wrong paragraph is making a different mistake from one that
    invents a sentence, and the two deserve different verdicts.
    """
    quote = (assessment.quote or "").strip()
    if not quote or not candidates:
        return None, None

    wanted = _label_key(assessment.paragraph_label)
    named = next((c for c in candidates if wanted and _label_key(c.printed_label) == wanted), None)
    ordered = ([named] if named else []) + [c for c in candidates if c is not named]
    for candidate in ordered:
        match = find_quote(quote, candidate.body, ocr_derived=ocr_derived)
        if match.found:
            return candidate, match
    return None, find_quote(quote, ordered[0].body, ocr_derived=ocr_derived)


def _accept(
    verdict: ScopeVerdict,
    *,
    quote: str,
    match_type: str,
    paragraph_label: str | None,
    start: int | None,
    end: int | None,
) -> None:
    """Record a quote found in the text, and whether it is where the model said it was."""
    verdict.quote = quote
    verdict.quote_verified = True
    verdict.quote_match_type = match_type
    verdict.char_start = start
    verdict.char_end = end
    verdict.matched_paragraph_label = paragraph_label
    named = _label_key(verdict.paragraph_label)
    if named and _label_key(paragraph_label) != named:
        verdict.wrong_pinpoint = True


def assess_scope(
    claim: str,
    candidates: list[Candidate],
    model: StructuredModel | None,
    *,
    ocr_derived: bool = False,
    challenge_model: StructuredModel | None = None,
    paragraphs: Sequence[tuple[str, str | None, str]] | None = None,
    claimed_pinpoint: str | None = None,
) -> ScopeVerdict:
    """Ask how far the candidate paragraphs support the claim, then verify the answer against the text.

    `paragraphs` is the judgment's full paragraph list as (paragraph_id, printed_label, body). Supplied,
    it lets the engine locate the sentence when the model's quote does not verify, instead of recording
    the claim as unsupported. Without it the old quote-or-nothing behaviour is kept.

    `claimed_pinpoint` is the paragraph the brief cited. Supplied with `paragraphs`, the engine records
    the paragraph it locates the claim's evidence in (`located_label`), and whether that lookup found
    anything at all (`pinpoint_unchecked`), so the verdict can require located evidence before raising
    a wrong-pinpoint finding.
    """
    if model is None:
        return ScopeVerdict(
            claim=claim,
            support="none",
            model_support="not_assessed",
            needs_review=True,
            review_reason="no language model is configured, so extent of support was not assessed",
        )
    if not candidates:
        # Retrieval found nothing sharing vocabulary with the proposition. That is not evidence the
        # judgment fails to support it; it means the question was never put, so it asks for review.
        return ScopeVerdict(
            claim=claim,
            support="none",
            model_support="not_assessed",
            needs_review=True,
            review_reason=(
                "no paragraph of the judgment shares wording with this proposition, so extent of "
                "support was not assessed"
            ),
        )

    prompt = SCOPE_PROMPT.format(
        claim=claim.strip(),
        candidates=format_candidates(
            [(c.printed_label or f"#{c.seq}", c.body) for c in candidates], claim=claim
        ),
    )
    try:
        assessment = model.invoke(prompt)
    except Exception as exc:  # noqa: BLE001 - a provider outage must not lose the other detectors
        return ScopeVerdict(
            claim=claim,
            support="none",
            model_support="error",
            needs_review=True,
            review_reason=(
                f"every configured model provider failed ({type(exc).__name__}), so extent of "
                "support was not assessed"
            ),
        )
    if not isinstance(assessment, ScopeAssessment):
        return ScopeVerdict(
            claim=claim,
            support="none",
            model_support="malformed",
            needs_review=True,
            review_reason="the model did not return a usable assessment",
        )

    verdict = ScopeVerdict(
        claim=claim,
        support=assessment.support,
        model_support=assessment.support,
        paragraph_label=_label_key(assessment.paragraph_label) or None,
        quote=(assessment.quote or "").strip() or None,
        dropped_conditions=list(assessment.dropped_conditions),
        court_modality=assessment.court_modality,
        court_scope=assessment.court_scope,
        gap=assessment.gap,
        narrowed_proposition=assessment.narrowed_proposition,
        confidence=assessment.confidence,
    )

    _check_narrowing(verdict, assessment)

    if assessment.support not in {"full", "partial"}:
        # Nothing to ground: "none" and "contradicted" stand on the model's reading of the text it saw.
        verdict.quote_match_type = "not_required"
        return verdict

    # From here down, a claim of support needs evidence. With no paragraphs supplied this is the old
    # quote-or-nothing path. With them, a quote that does not verify is replaced by the sentence the
    # engine locates, so a model that cannot copy a sentence no longer turns a correct citation into
    # an unsupported one.
    if paragraphs is None:
        if not verdict.quote:
            # No single sentence can be copied word for word -- typically because the brief paraphrases,
            # so the paragraph supports the proposition without containing it. That is "not checked",
            # not "checked and found wanting": calling it unsupported reported a correct citation as
            # broken, which is the false alarm the perturbation study measured at one in three.
            verdict.support = "not_assessed"
            verdict.quote_absent = True
            verdict.needs_review = True
            verdict.quote_match_type = "absent"
            verdict.review_reason = (
                f"the model answered {assessment.support!r} but no single passage could be quoted "
                "word for word, so extent of support was not assessed"
            )
            return verdict

        if word_count(verdict.quote) < MIN_QUOTE_WORDS:
            verdict.support = "none"
            verdict.needs_review = True
            verdict.quote_match_type = "too_short"
            verdict.review_reason = (
                f"the quote is shorter than {MIN_QUOTE_WORDS} words, which is too short to verify"
            )
            return verdict

        candidate, match = _verify(assessment, candidates, ocr_derived=ocr_derived)
        if candidate is None or match is None or not getattr(match, "found", False):
            verdict.support = "none"
            verdict.needs_review = True
            verdict.quote_verified = False
            verdict.quote_match_type = "not_found"
            verdict.review_reason = (
                "the quote the model gave does not appear in the judgment text, so the claim is "
                "recorded as unsupported"
            )
            return verdict

        _accept(
            verdict,
            quote=verdict.quote,
            match_type=match.match_type,
            paragraph_label=candidate.printed_label,
            start=match.char_start,
            end=match.char_end,
        )
    else:
        candidate = None
        match = None
        if verdict.quote and word_count(verdict.quote) >= MIN_QUOTE_WORDS:
            candidate, match = _verify(assessment, candidates, ocr_derived=ocr_derived)

        verified = candidate is not None and match is not None and getattr(match, "found", False)
        evidence = None
        if verified:
            _accept(
                verdict,
                quote=verdict.quote or "",
                match_type=match.match_type,
                paragraph_label=candidate.printed_label,
                start=match.char_start,
                end=match.char_end,
            )
        else:
            evidence = locate(verdict.claim, paragraphs)
            if evidence is None:
                # The model's answer is not believed, and the engine's failure to find a sentence is
                # not a finding against the citation: nothing has shown the judgment does not state
                # the claim, so this asks for review rather than raising mode 4.
                verdict.support = "not_assessed"
                verdict.quote = None
                verdict.quote_verified = False
                verdict.quote_match_type = "not_located"
                verdict.evidence_missing = True
                verdict.needs_review = True
                verdict.pinpoint_unchecked = bool(claimed_pinpoint)
                verdict.review_reason = (
                    "no sentence in the judgment states the claim, so extent of support was not assessed"
                )
                return verdict
            _accept(
                verdict,
                quote=evidence.sentence,
                match_type="located",
                paragraph_label=evidence.paragraph_label,
                start=evidence.start,
                end=evidence.end,
            )

        # A wrong-pinpoint finding rests on evidence the engine placed, never on where the model
        # said its quote was: on a paraphrased claim that is a coin flip between the cited paragraph
        # and the true one. A quote that verifies at the brief's own pinpoint corroborates it;
        # otherwise the claim itself has to be located, and failure to find it is recorded as an
        # unchecked pinpoint rather than as a finding.
        if claimed_pinpoint:
            if verified and pinpoint_covers(claimed_pinpoint, candidate.printed_label):
                verdict.located_label = candidate.printed_label
            else:
                if evidence is None:
                    evidence = locate(verdict.claim, paragraphs)
                if evidence is None:
                    verdict.pinpoint_unchecked = True
                else:
                    verdict.located_label = evidence.paragraph_label

    # `is not None`, not a truth test. 0.0 is the least confident answer there is and the falsy
    # check let it through as though it were the most confident: a run against Gemini returned
    # confidence 0.0 on every citation and none of them was ever sent for review.
    if assessment.confidence is not None and assessment.confidence < MIN_CONFIDENCE_FOR_SUPPORT:
        verdict.needs_review = True
        verdict.review_reason = (
            f"the model's own confidence was {assessment.confidence:.2f}, below the threshold for "
            "reporting support without review"
        )

    _challenge(verdict, challenge_model)
    return verdict


def _challenge(verdict: ScopeVerdict, model: StructuredModel | None) -> None:
    """A second, independent reading of the verified quote against the claim.

    Only reachable with a quote that verified and support the first model was willing to record, which
    is exactly the set where a mistake becomes a citation. It may lower support and never raise it, so
    a model that is absent, broken or wrong can only make the engine more cautious than it was.
    """
    if model is None or not verdict.quote_verified or verdict.support not in {"full", "partial"}:
        return

    verdict.challenge = challenge(verdict.claim, verdict.quote or "", model)
    if not verdict.challenge.found_a_gap:
        return

    verdict.needs_review = True
    detail = verdict.challenge.describe()
    if verdict.support == "full":
        # Not down to "none": the quote did verify and a first reading found the claim in it. What is
        # established is that the two readings disagree about how far it goes, and "partial with the
        # disagreement named" is what that is.
        verdict.support = "partial"
    verdict.gap = verdict.gap or detail or None
    verdict.review_reason = (
        f"a second reading of the quote found the claim asserts more than it states: {detail}"
        if detail
        else "a second reading of the quote found it does not state the claim"
    )
