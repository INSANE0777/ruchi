# Perturbation study: pre-registration

* **Version:** 1.0
* **Date:** 2026-10-28
* **Author:** Afjal Hussein (S24BCAU0171)
* **Design:** `docs/designs/perturbation-study.md` (v2 + amendments of 2026-10-28)

This file is committed **before** the first full run. Its purpose is to stop the study choosing
its metric after seeing the numbers. If anything here changes after the run begins, the change is
recorded in `## Amendments` with a date and a reason.

## What is being measured

Whether the engine notices a citation that does not hold. The unit is a citation occurrence taken
from the corpus: a sentence of one Supreme Court judgment that reproduces a run of at least twelve
words from a paragraph of another. Because the run really is there, the citation is correct before
any corruption, and each corrupted version has ground truth by construction.

This is an upper bound for real briefs. Courts quote; practitioners often paraphrase. The
paraphrase family exists for that reason and is reported separately.

## Sample

| property | value |
|---|---|
| base items | 200 |
| per decade of the cited judgment | 25 |
| seed | `20261027` |
| edge order | seeded SHA-256 of the citing and cited judgment keys with the raw citation string, ties broken by edge id, so insertion order cannot bias the draw |
| edge cap | 20,000 examined, recorded as `edge_cap` if reached |
| per citing judgment | at most 2 items |
| excluded | text versions marked OCR-derived; paragraphs that are headnotes; claim sentences naming more than one judgment; claims shorter than 40 or longer than 400 characters |

The manifest records corpus `sha256`, seed, quota, the funnel counts and an `items_sha256`. Two
runs with the same seed must agree; a mismatch aborts the study.

## Paraphrase family

One model call per base item restates the claim, rejecting any restatement that shares eight
consecutive words with the claim sentence or with the quoted run, or that names another judgment.
A rejection is retried once, then dropped with a recorded reason.

Thirty paraphrases are hand-compared with their source sentence. **If more than six drift from the
source proposition, the paraphrase family is reported as exploratory and the primary endpoint moves
to `verbatim_wrong_paragraph`** — decided before any outcome is seen, not after.

## Arms

| family | arm | corruption |
|---|---|---|
| verbatim | `verbatim_clean` | none; cite the paragraph the run lives in |
| verbatim | `verbatim_wrong_paragraph` | same judgment, at least two paragraphs away, not containing the run |
| verbatim | `verbatim_wrong_judgment` | another judgment the same citing judgment also cites, same decade, not containing the run |
| paraphrase | `paraphrase_clean` | none |
| paraphrase | `paraphrase_wrong_paragraph` | as above |
| paraphrase | `paraphrase_wrong_judgment` | as above |

Constructions that cannot be built are dropped and counted per arm; they are never repaired by
choosing a different distractor after a result.

## Outcomes

One outcome per item, in this precedence: `error`, `caught`, `wrong_flag`, `pass`, `abstain`,
`not_caught`.

* **caught** — any pointer finding fired: modes 1, 2, 3, 4 or 12.
* **wrong_flag** — a clean item carried a pointer finding, or the judgment did not resolve.
* **abstain** — the verdict needs review with no finding, or a swallowed provider error.
* **not_caught** — a verdict was reached and no pointer finding fired.

Denominators: `all = caught + not_caught + abstain + error`. `decided = caught + not_caught`.
False alarm = `wrong_flag / (pass + wrong_flag)`. Duplicate rows for the same item collapse to the
last non-error row before scoring.

## Endpoints

**Primary:** decided-only catch on `paraphrase_wrong_paragraph` — `caught / (caught + not_caught)`.

**Secondary:** decided-only catch on every other corrupted arm; all-in catch on every arm;
abstention rate; false alarms on both clean arms; exact-mode agreement; a confidence sweep at
0.15 / 0.35 / 0.60 showing what each threshold would have decided.

Every rate carries a Wilson 95% interval. **Any rate whose denominator is below ten is not
reported as a number**; the arm says "fewer than ten decided" instead. Decade and bench-strength
splits are descriptive, printed only when the cell holds ten or more, and are never tested.

No rate is pooled across arms or families. There is no single accuracy number for the study.

## Run

| property | value |
|---|---|
| model | one pinned Bedrock model, no fallbacks; the model id is recorded per row |
| workers | 4 |
| repeats | 10% of items run twice; disagreement reported |
| resume | a cached row is reused only when its cache key matches arm, item, prompt versions and model |
| batch size | fixed by the 20-item pilot: 200 per arm by default, 150 per arm if the pilot exceeds 25 seconds per item |
| replay | `orderorder eval perturb report` must rebuild the table with every credential unset |

## What this study will not do

* The voice arm: `paragraph.role` is produced by the same cue vocabulary the detector matches.
* Mode 8 overstatement: it fires only when the model answers "partial", so the arm would measure
  the model's caution.
* Any change to ingestion, including the OCR flag. The 60-paragraph diagnostic is reported as a
  limitation beside every quote-verification rate.
* Any change to product defaults, thresholds or output formats.

## Publication commitment

The numbers are published as measured, in one table, including a result that shows the engine is
weak on paraphrased claims. A negative result is a finding; a table that only appears when it
flatters the tool is not evidence.

## Amendments

*(none yet — any amendment after the first full run is recorded here with a date and reason)*

## Amendments

**2026-10-28 — the sample is 177 items, not 200.** The first sampled run kept 25 per
decade. After the claim-span fix, which requires the claim to cover the whole shared run, two
sentences instead of one pushed many candidates past the 400-character limit: 442 candidates
were rejected for claim length. The 6,000-edge budget then ran out with three decades short:
1950s 12, 1990s 24, 2020s 16.

The shortfall is reported, not repaired. Tops-ups by decade after seeing the split would bias the
draw, and raising `--max-edges` to chase two decades would spend another twenty minutes for 23
items. Every arm's constructed count is published, and the endpoint is a rate with an interval,
which does not require exactly 200.

**2026-10-28 — "contained in the claim" is checked over words, not characters.** 100 of the 177
items differ in punctuation or spacing between the cited paragraph and the citing sentence that
reproduces it — `different. In such` against `different.  In such`, and OCR artefacts such as
`some?what`. All 177 items contain the whole run when both texts are reduced to lowercase words;
0 fail. The invariant is therefore stated over words, which is also what the engine's own quote
matching does.

**2026-10-28 — paraphrase drift, 30 hand-checked.** Two of the thirty restatements change the
proposition in a way that matters: one turns "according to one point of view … a second" into
"three competing views exist", and one turns "it could not have been the intention" into a
statement about what the framers contemplated. One more drops the fact that the proposition was
quoted from an earlier judgment, which the prompt requires ("do not name the case") and so is not
counted as drift. Two of thirty is below the six-in-thirty threshold, so the paraphrase family
remains the primary endpoint, and the two drifts are listed in the report as known noise.
