# After the repair: same 177 items, engine locates the evidence

> **Correction, 2026-10-31.** The section "The remaining false alarms are not fixable by a threshold"
> compared the locator's paragraph with `items.jsonl`'s `cited_paragraph_id`, the paragraph the quote
> really came from, not the wrong paragraph the arm's citation names. Against the arm's own pinpoint
> the locator placed the claim at the cited paragraph in **0 of 131** rows, not 103, so the rule was
> never tested here. Commit `64b1e3a` now implements it, and `perturbation-mode12-replay.md` measures
> its effect on the stored answers. Two counts below are also corrected: 15 of the 26 locator-settled
> verbatim-clean rows changed from flag to pass (8 already passed, 3 remain flagged), and three
> corruptions passed, not four. `scripts/perturb-mode12-replay.py` reproduces the diagnostic.

* Run date: 2026-10-28 · model `openai:deepseek-ai/DeepSeek-V4.1-Flash` via River, no fallbacks
* Same sample, arms and scoring rules as `perturbation-river.md`
* Changes measured here: the engine locates the supporting sentence instead of trusting the model's
  quotation; the voice vocabulary gained the recitation forms Indian judgments use; `ocr_derived`
  is derived from text and was backfilled (16,424 of 38,005 versions now flagged)
* Rows: 1,004 · provider errors: 1

## Before and after, same items

| arm | before | after |
|---|---|---|
| `verbatim_clean` false alarms | 20% [15–27] | **8% [5–13]** |
| `paraphrase_clean` false alarms | 32% [25–39] | **19% [14–26]** |
| `verbatim_wrong_paragraph` decided catch | 96% [91–98] | 94% [89–97] |
| `paraphrase_wrong_paragraph` decided catch | 91% [85–95] | 90% [83–94] |
| `verbatim_wrong_judgment` decided catch | 83% [77–88] | 84% [78–89] |
| `paraphrase_wrong_judgment` decided catch | 82% [75–87] | 83% [76–88] |

False alarms on correct verbatim citations fell from one in five to one in twelve; on paraphrases
from one in three to one in five. Catch rates are unchanged within their intervals. All-in catch
fell on the wrong-paragraph arms (84% → 81%, 80% → 72%) because more items are now left for review
rather than decided.

## What did the work

The model's quotation is no longer the only evidence. When it fails to verify, the engine searches
the cited judgment for the sentence that best matches the claim and, if it finds one, records that
as the evidence. Of 1,010 arms, **59** were settled this way. Of the 26 verbatim-clean rows among
them, **15** changed from a flag to a pass, 8 were already passes, and 3 remain flagged.

## What it cost, measured

Three corruptions **passed** because the locator found a similar sentence in the cited judgment:

| arm | rows where the locator passed a corrupted citation |
|---|---|
| `verbatim_wrong_judgment` | 1 |
| `verbatim_wrong_paragraph` | 2 |

Five percent of the locator's 59 uses — and two of the three in a wrong paragraph are cases where
the claim's wording really does recur in the cited paragraph, which is a limitation of the corpus
rather than of the locator.

## The remaining false alarms: the threshold rule was never tested

Of the 45 pointer findings still raised on correct citations, **33 are mode 12** — the model's
quotation verified, but in a different paragraph than the brief cites.

The obvious repair is to let the locator decide: if the claim's evidence sits at the claimed
paragraph, no finding. The first version of this report said that was tested and rejected, with the
locator finding the claim at the cited (wrong) paragraph in 103 of 131 rows. That comparison was
against the paragraph the quote really came from, not the paragraph the arm cites. Against the arm's
own pinpoint the locator places the claim at that paragraph in **0 of the 131 mode-12 rows** (129 of
them scope findings): 103 land at the true source, 17 elsewhere, and 11 are unlocated. The rule would
have suppressed none of those catches. The "eight-word run" explanation was also wrong:
`engine/locate.py` scores the share of the claim's content words a sentence carries, not consecutive
runs.

Commit `64b1e3a` implements the rule — a verified quote at the claimed pinpoint corroborates it;
otherwise the claim itself has to be located, and a failed lookup is a review rather than a finding.
`perturbation-mode12-replay.md` applies it to the stored answers: on verbatim citations the rule is
close to free (false alarms fall to the guardrail, wrong-paragraph catch unchanged, because
`check_pinpoint` catches that corruption independently), while on paraphrases most wrong-paragraph
catches become reviews. The case for semantic location now rests on those reviews, not on the
103/131 comparison. The cheap CPU encoder was measured separately: top-1 58% at the true source and
a 0.02 cosine margin between right and wrong, so it does not decide those reviews
(`semantic-locate-minilm.md`).

## Where each defect now stands

| defect | state |
|---|---|
| invented quotations (49 of 89 flags) | **fixed** — the engine supplies the evidence; the model is never believed about a quote it cannot verify |
| pinpoint false alarms (30) | **halved in practice** (20%→8% verbatim); the replay shows the rule is safe on verbatim and costly on paraphrase, so the 93 paraphrase reviews are the semantic-location target |
| wrong-judgment misses | **now visible**: silent passes became catches or reviews; decided catch 83–84% |
| support unlabelled | **tooling shipped**, `docs/research/support-sheet.csv`; needs a person to fill 60 rows |
| voice gap | **fixed** — recitation vocabulary extended, `INSC:2015:1031` now attributes correctly |
| `ocr_derived` hard-coded | **fixed** — derived from text, 16,424 of 38,005 versions flagged, no text rewritten |

## Limitations

* One model, one sample. The before column is River DeepSeek as well, so model is held constant.
* The suppression rule was not tested by this run; the correction at the top and
  `perturbation-mode12-replay.md` replace the conclusion this run drew from the 103/131 comparison.
* The 8% verbatim rate is 14 flags in 175 items: the interval reaches 13%, and the pre-registered
  guardrail was 5%.
* Two of the three locator false negatives are on items whose claim really does recur in the cited
  paragraph; the third is a wrong judgment that contains a sentence about the same subject.
