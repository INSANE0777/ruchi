# Results — a citation that does not hold

* Run date: 2026-10-28
* Model: `bedrock:global.anthropic.claude-sonnet-4-6`, region us-west-2, no fallbacks
* Sample: 177 base items, 8 decades, seed `20261027`, `items_sha256` 98d722a0c0207c8e…
* Arm results: 1,010 rows, 0 errors, replayed offline byte-identically with every credential unset
* Pre-registration: `docs/research/perturbation-protocol.md`

## The table

| arm | n | caught | not caught | abstain | decided catch | all-in | false alarms |
|---|---|---|---|---|---|---|---|
| `verbatim_clean` | 176 | — | — | — | — | — | **16%** [11–22] |
| `verbatim_wrong_paragraph` | 161 | 137 | 13 | 11 | **91%** [86–95] | 85% | — |
| `verbatim_wrong_judgment` | 176 | 157 | 16 | 3 | **91%** [86–94] | 89% | — |
| `paraphrase_clean` | 168 | — | — | — | — | — | **36%** [29–43] |
| `paraphrase_wrong_paragraph` | 155 | 137 | 12 | 6 | **92%** [86–95] | 88% | — |
| `paraphrase_wrong_judgment` | 168 | 151 | 15 | 2 | **91%** [86–94] | 90% | — |

Primary endpoint — decided-only catch on `paraphrase_wrong_paragraph` — **92%** (137/149,
95% interval 86–95%). All-in 88%, abstention 4%.

## What this says, and what it does not

**The mechanism works for wrong pointers, in both families.** A citation pointing at the wrong
paragraph or the wrong judgment is caught about nine times in ten, whether the brief copied the
words or restated them. Six of six corrupted arms land between 85% and 92% all-in.

**It is caught structurally, not semantically.** The findings on the wrong-paragraph arms are
dominated by mode 12 (`wrong pinpoint`, 242 and 93 occurrences) and mode 4 (`quote not in this
paragraph`, 15 and 45). That is the quote-or-nothing rule doing its work: the model is asked for
the words, and the words are not where the citation says they are. Mode 8 (overstatement) fires
too — 61 and 88 — but is never the reason an item counts as caught.

**The cost is the finding.** On citations that are *correct*, the engine raises a pointer finding
on **16%** of verbatim items and **36%** of paraphrased ones, against a pre-registered guardrail of
5%. The flagged cases are almost all mode 4 or mode 12: the model produced a quotation that could
not be grounded in the paragraph the citation names. On the paraphrase arm that number should be
read as the price of asking a model for a verbatim quote when the brief itself did not quote.

**Two qualifications that keep the table honest.**

1. The paraphrase family is not a clean test of semantic support. A paraphrased claim gives the
   model nothing to copy, so a wrong pinpoint is still caught by the model quoting the paragraph it
   *finds* and failing to match it at the claimed one. The 92% is real, but it measures
   quote-grounding, not understanding.
2. The false-alarm rates measure the pair — model and checker — not the checker alone. A model that
   invents a quotation will be flagged on a correct citation, and 65 of the 89 clean-arm flags are
   exactly that (mode 4).

**The published comparison, stated carefully.** *Is this Citation on Point?* reports 37–61% on
wrong pinpoints for models reading a supplied page under fourteen configurations. This study
measures a different thing: one model, Indian paragraph-level pinpoints, a string check behind the
model, decided-only rates. It is the same perturbation family, not the same experiment. The
comparable claim is: a quote-grounding check behind a model raises wrong-pinpoint detection above
that band on this corpus, at a false-alarm cost a practitioner would notice.

## What changes as a result

* The tool is defensible as a **quotation-level** checker and not yet as a **paraphrase-level**
  one. A UI that reports "supported" on a paraphrased claim is overclaiming.
* False alarms need an operating point, not more checks: the review threshold should be tuned
  against this table before the default changes.
* A real fix for mode 4 is to let the model answer "no verbatim quotation available" instead of
  forcing a quote, and to treat that as *unverified* rather than *wrong*. That is a design change
  for after the milestone.
