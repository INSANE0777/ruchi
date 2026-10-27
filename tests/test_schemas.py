"""Assessment schemas accept prose where a list was asked.

A model sometimes answers a `list[str]` field with one sentence instead of a JSON array. Pydantic
rejected the whole assessment, the engine swallowed the error and fell back to "needs review", so a
degraded model looked like a cautious one. These tests pin the coercion, and pin it on a second
model so the validator stays shared rather than copied into `ScopeAssessment` alone.

The same reasoning covers `court_modality`: a court that "will" do something is speaking in a
modality the literal does not name, and the reading is a hint rather than the point of the answer.
"""

from __future__ import annotations

import pytest

from orderorder.engine.schemas import AtomicClaim, ChallengeAssessment, ScopeAssessment

FULL_SCOPE = {
    "paragraph_label": "12",
    "quote": "A misrepresentation vitiates consent only where it induced the contract.",
    "support": "partial",
    "dropped_conditions": ["the misrepresentation induced the contract"],
    "court_modality": "must",
    "court_scope": "contracts induced by misrepresentation",
    "gap": "The brief omits the inducement requirement.",
    "narrowed_proposition": "A misrepresentation that induced the contract vitiates consent.",
    "confidence": 0.7,
}


def test_scope_dropped_conditions_accepts_one_sentence() -> None:
    prose = "  The paragraph does not address the conditions the court attached.  "

    answer = ScopeAssessment.model_validate({"support": "partial", "dropped_conditions": prose})

    assert answer.dropped_conditions == [
        "The paragraph does not address the conditions the court attached."
    ]


def test_scope_dropped_conditions_accepts_none_and_blank() -> None:
    assert ScopeAssessment.model_validate(
        {"support": "none", "dropped_conditions": None}
    ).dropped_conditions == []
    assert ScopeAssessment.model_validate(
        {"support": "none", "dropped_conditions": "   "}
    ).dropped_conditions == []


def test_scope_dropped_conditions_accepts_a_list_unchanged() -> None:
    conditions = ["inducement", "reliance"]

    answer = ScopeAssessment.model_validate({"support": "partial", "dropped_conditions": conditions})

    assert answer.dropped_conditions == conditions
    assert ScopeAssessment.model_validate(
        {"support": "full", "dropped_conditions": []}
    ).dropped_conditions == []


def test_scope_dropped_conditions_stringifies_non_string_members() -> None:
    answer = ScopeAssessment.model_validate(
        {"support": "partial", "dropped_conditions": [1, "reliance"]}
    )

    assert answer.dropped_conditions == ["1", "reliance"]


def test_scope_dropped_conditions_accepts_a_dict() -> None:
    answer = ScopeAssessment.model_validate(
        {"support": "partial", "dropped_conditions": {"a": "inducement", "b": 2}}
    )

    assert answer.dropped_conditions == ["inducement", "2"]


def test_coercion_is_shared_with_the_first_list_field_in_the_file() -> None:
    answer = AtomicClaim.model_validate(
        {"text": "A misrepresentation vitiates consent.", "conditions_stated": "if induced"}
    )

    assert answer.conditions_stated == ["if induced"]


def test_challenge_missing_accepts_one_sentence() -> None:
    answer = ChallengeAssessment.model_validate(
        {"states_the_claim": False, "missing": "The requirement of inducement."}
    )

    assert answer.missing == ["The requirement of inducement."]


def test_full_scope_payload_still_validates() -> None:
    answer = ScopeAssessment.model_validate(FULL_SCOPE)

    assert answer.dropped_conditions == ["the misrepresentation induced the contract"]
    assert answer.support == "partial"
    assert answer.confidence == 0.7


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("will", "unclear"),
        (" Must ", "must"),
        ("may", "may"),
        (None, "unclear"),
    ],
)
def test_court_modality_outside_the_literal_becomes_unclear(given: object, expected: str) -> None:
    answer = ScopeAssessment.model_validate({"support": "partial", "court_modality": given})

    assert answer.court_modality == expected


def test_scope_with_an_unexpected_auxiliary_verb_still_validates() -> None:
    answer = ScopeAssessment.model_validate({**FULL_SCOPE, "court_modality": "will"})

    assert answer.court_modality == "unclear"
    assert answer.support == "partial"
    assert answer.quote == FULL_SCOPE["quote"]



def test_a_claim_modality_the_literal_does_not_name_is_unclear() -> None:
    claim = AtomicClaim.model_validate({"text": "The State will pay the costs.", "modality": "will"})
    assert claim.modality == "unclear"


def test_a_claim_modality_is_normalised() -> None:
    claim = AtomicClaim.model_validate({"text": "The State must pay.", "modality": " Must "})
    assert claim.modality == "must"
