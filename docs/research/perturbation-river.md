# Perturbation study, second run: River DeepSeek-V4.1-Flash

* Run date: 2026-10-28
* Model: `openai:deepseek-ai/DeepSeek-V4.1-Flash` via `https://api.river.ai/v1`, no fallbacks
* Sample: identical 177 items and 169 paraphrases as the first run (`items_sha256` 98d722a0…)
* Prompt: the `quote_absent` version, which lets the model leave the quotation empty
* Rows: 1,010 · provider failures: 10 (8 from a rate-limited key, 2 timeouts), all re-run
* Pre-registration: `docs/research/perturbation-protocol.md`

This run changes **two** things against the committed baseline — the model and the prompt — so it
does not measure the prompt change on its own. It measures whether the tool still works when the
verifier runs on a model that costs a tenth as much.

## The table

| arm | n | caught | not caught | abstain | decided catch | all-in | false alarms |
|---|---|---|---|---|---|---|---|
| `verbatim_clean` | 176 | — | — | 2 | — | — | **20%** [15–27] |
| `verbatim_wrong_paragraph` | 161 | 136 | 6 | 19 | **96%** [91–98] | 84% | — |
| `verbatim_wrong_judgment` | 176 | 137 | 28 | 11 | **83%** [77–88] | 78% | — |
| `paraphrase_clean` | 168 | — | — | 2 | — | — | **32%** [25–39] |
| `paraphrase_wrong_paragraph` | 155 | 124 | 12 | 19 | **91%** [85–95] | 80% | — |
| `paraphrase_wrong_judgment` | 168 | 131 | 29 | 8 | **82%** [75–87] | 78% | — |

Primary endpoint — decided-only catch on `paraphrase_wrong_paragraph` — **91%** (124/136,
95% interval 85–95%), against 92% on Bedrock.

## Against the baseline

| | Bedrock Sonnet, old prompt | River DeepSeek, new prompt |
|---|---|---|
| primary endpoint | 92% [86–95] | 91% [85–95] |
| wrong paragraph, verbatim | 91% | **96%** |
| wrong judgment, both families | 91% / 91% | 83% / 82% |
| false alarms, verbatim | 16% | **20%** |
| false alarms, paraphrase | 36% | **32%** |
| abstention, wrong-judgment arms | 2–3 | 8–11 |

Wrong pointers are caught at least as well on the cheaper model; wrong *judgments* less well, and
the model abstains more often on those arms. Both differences are within the reach of a model
change and cannot be attributed to the prompt.

## The prompt change did not fire

The `quote_absent` path was reached **0 times in 346 clean rows**. Every row where the model
claimed support carried a quotation — 100 of them quotes that did not appear in the cited
paragraph at all (`not_found`).

That is the finding, and it is more useful than the intended one. The instruction "if no single
sentence can be copied, leave the quote empty" does not stop a model from producing a sentence
anyway; it prefers a plausible quotation to an honest blank. The false alarms are therefore not
caused by a missing quote — 49 of the 89 clean-arm flags are quotes that failed verification, and
30 more verified but landed in a different paragraph than the one cited (mode 12).

**Conclusion: the fix is inert as a prompt instruction.** Taking the model's word for what the
paragraph says is the defect; asking it more politely to admit ignorance is not a repair.

## What would repair it

The engine already can locate a supporting sentence without the model: `find_quote` and the
paragraph index. The model's job should be to answer the support question, and the *engine's* job
should be to find the sentence and hand it back. That inverts the current order — model quotes,
engine checks — into engine searches, model judges — and it removes the motive to invent a
quotation, because the model is never asked for one.

That is a design change with its own measurement, not a prompt edit, and it belongs after the
milestone.

## Limitations

* Cross-model: the prompt change is confounded with the model change, as stated above.
* River publishes no rate allowance; 10 rows hit transport failures and were re-run, which the
  cache records and `summarise` collapses.
* Same sample, same arms, same scoring rules as the baseline, which is what makes the comparison
  possible at all.
