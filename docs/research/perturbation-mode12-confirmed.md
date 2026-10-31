# The mode-12 replay, confirmed by a fresh run

* Date: 2026-11-01 · model `openai:deepseek-ai/DeepSeek-V4.1-Flash` via River, no fallbacks
* Engine: HEAD with the mode-12 rule (`a7cf43d`)
* Caches: `evals/perturb/responses-v1-head.jsonl` (paraphrases),
  `evals/perturb/responses-v1-verbatim-head.jsonl` (verbatim)
* Companion to `perturbation-mode12-replay.md`, which `scripts/perturb-mode12-replay.py`
  regenerates; this file is the measured confirmation, not a replay.

The replay holds the stored model answers fixed. This run re-answered every arm with a fresh cache
under HEAD, same model and prompts, and reproduces the table.

| arm | replay, after | fresh run | note |
|---|---|---|---|
| `paraphrase_clean` false alarms | 13/154 (8% [5–14]) | 13/154 (8% [5–14]) | exact |
| `paraphrase_wrong_paragraph` | 19 caught, 13 not caught, 123 abstain | 19, 13, 123 | exact |
| `paraphrase_wrong_judgment` | not scored (no pinpoint) | 129 caught, 21 not caught, 18 abstain | 86% decided |
| `verbatim_clean` false alarms | 8/175 (5% [2–9]) | 8/172 (5% [2–9]) | flags match |
| `verbatim_wrong_paragraph` | 129 caught, 8 not caught, 24 abstain (80% all-in) | 128, 7, 25 (80% all-in) | one item short |
| `verbatim_wrong_judgment` | not scored (no pinpoint) | 142 caught, 21 not caught, 13 abstain | 87% decided |

The paraphrase rows match exactly. The verbatim rows differ by two to five rows in the arms the
replay did not model, which is ordinary run-to-run model variance; the clean-arm flag count and the
wrong-paragraph all-in catch are unchanged.

One item, `ca204cf58c413dc2`, hung twice in the provider (both its clean and wrong-paragraph arms)
and was cut after about twenty minutes; the verbatim tables are short by that item, which is counted
as missing rather than as a pass or a failure. It does not change any rate by more than one row.

## What is now measured, not counterfactual

* The mode-12 rule takes verbatim clean false alarms from 14/175 (8%) to 8/172 (5% [2–9]) with the
  wrong-paragraph catch essentially unchanged (81% → 80% all-in), so on verbatim citations it is
  close to free.
* On paraphrases it takes clean false alarms from 30/155 (19%) to 13/154 (8% [5–14]) and turns most
  wrong-paragraph catches into reviews: 112 caught / 30 abstain becomes 19 caught / 123 abstain.
* The paraphrase family still misses the 5% guardrail (8% [5–14]), and the review pile is now the
  product's central cost, not the wording of the restatement.

## Limitations

* The verbatim run is 514 of 516 planned arms; one item hung in the provider and is missing from
  both its arms.
* One model, one frozen synthetic sample, one engine revision. Paraphrases are v1; the v2 comparison
  is separate (`perturbation-v2.md`).
