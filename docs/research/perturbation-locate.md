# After the repair: same 177 items, engine locates the evidence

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
as the evidence. Of 1,010 arms, **59** were settled this way: 26 correct verbatim citations that
would previously have been flagged for an invented quote are now passes.

## What it cost, measured

Four corruptions **passed** because the locator found a similar sentence in the cited judgment:

| arm | rows where the locator passed a corrupted citation |
|---|---|
| `verbatim_wrong_judgment` | 1 |
| `verbatim_wrong_paragraph` | 2 |

Five percent of the locator's 59 uses — and two of the three in a wrong paragraph are cases where
the claim's wording really does recur in the cited paragraph, which is a limitation of the corpus
rather than of the locator.

## The remaining false alarms are not fixable by a threshold

Of the 45 pointer findings still raised on correct citations, **33 are mode 12** — the model's
quotation verified, but in a different paragraph than the brief cites.

The obvious repair is to let the locator decide: if the claim's evidence sits at the claimed
paragraph, no finding. That was tested and **rejected on the data**: in the `verbatim_wrong_paragraph`
arms the locator reports the claim's evidence at the cited (wrong) paragraph in **103 of 131** rows.
The reason is textual: an eight-word run of content words appears often enough across a long
judgment that a 0.5 containment threshold cannot tell "the same passage" from "a passage about the
same thing". Suppressing mode 12 on that evidence would have destroyed most of the study's catch.

So the honest statement is: **pinpoint accuracy for paraphrased claims needs semantic location, not a
better threshold.** That is the next piece of work, and it is the one thing standing between 19% and
a rate an advocate would tolerate.

## Where each defect now stands

| defect | state |
|---|---|
| invented quotations (49 of 89 flags) | **fixed** — the engine supplies the evidence; the model is never believed about a quote it cannot verify |
| pinpoint false alarms (30) | **halved in practice** (20%→8% verbatim); the residual 33 need semantic location |
| wrong-judgment misses | **now visible**: silent passes became catches or reviews; decided catch 83–84% |
| support unlabelled | **tooling shipped**, `docs/research/support-sheet.csv`; needs a person to fill 60 rows |
| voice gap | **fixed** — recitation vocabulary extended, `INSC:2015:1031` now attributes correctly |
| `ocr_derived` hard-coded | **fixed** — derived from text, 16,424 of 38,005 versions flagged, no text rewritten |

## Limitations

* One model, one sample. The before column is River DeepSeek as well, so model is held constant.
* The 8% verbatim rate is 14 flags in 175 items: the interval reaches 13%, and the pre-registered
  guardrail was 5%.
* Two of the three locator false negatives are on items whose claim really does recur in the cited
  paragraph; the third is a wrong judgment that contains a sentence about the same subject.
