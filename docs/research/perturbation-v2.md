# v2 paraphrases, measured against v1 under the same engine

* Run date: 2026-11-01 · model `openai:deepseek-ai/DeepSeek-V4.1-Flash` via River, no fallbacks
* Engine: HEAD with the mode-12 rule (`a7cf43d`); same prompts and scoring as the locate run
* v2 paraphrases: 103 generated, 102 unique items, 74 rejected (commit `9ad5f40`)
* Drift check: 30 pairs sampled before the run. The assistant's pre-screen was 0/30; an independent
  blind Codex read marked 8/30, and a re-read accepts 5/30. **Contested**; the protocol's human check
  is decisive (`paraphrase-check-v2-second-read.md`).
* Errors: 0 in both caches

> **Amendment, 2026-11-01.** The "0/30 drift" this report was first written with is the assistant's
> own pre-screen and is superseded by the independent read and the adjudication in
> `paraphrase-check-v2-second-read.md`: 8/30 on a strict blind read, 5/30 after re-reading — two
> mandatory-to-advisory weakenings (`must` → `should`), one dropped "or its counsel", one legal
> exclusion turned into indifference, one "inquiry" crossed into "investigation". Whether the family
> is exploratory depends on a human's reading of the three pairs the re-read rejected: if two of them
> are accepted as drift, the count reaches 7 and the family is exploratory. Until that happens, every
> v2 rate below is provisional and the paraphrase family is not claimed as the primary endpoint.

## The replay was right

The v1 paraphrases were run again under HEAD with a fresh cache
(`evals/perturb/responses-v1-head.jsonl`), not compared with the old locate rows:

| arm | fresh v1 under HEAD | replay counterfactual |
|---|---|---|
| `paraphrase_clean` false alarms | 13/154 (8% [5–14]) | 13/154 (8% [5–14]) |
| `paraphrase_wrong_paragraph` | caught 19, not caught 13, abstain 123 | caught 19, not caught 13, abstain 123 |
| `paraphrase_wrong_judgment` | caught 129, not caught 21, abstain 18 | not scored (no pinpoint) |

The two independent numbers that matter — the clean-arm false alarms and the wrong-paragraph
decisions — match the replay exactly. The mode-12 correction is confirmed end to end on paraphrases,
not just in a counterfactual. The verbatim arms were confirmed the same way a few hours later
(`perturbation-mode12-confirmed.md`). On the wrong-judgment arm the rule moved 6 rows from not-caught
to abstain against the old locate run (27 → 21 not caught, 12 → 18 abstain), with the same 129 catches.

## v2, all accepted items

| arm | n | outcomes | rate |
|---|---|---|---|
| `paraphrase_clean` | 102 | pass 80, wrong flag 9, abstain 13 | false alarms **10% [5–18]** (89 decided) |
| `paraphrase_wrong_paragraph` | 91 | caught 16, not caught 6, abstain 69 | all-in **18% [11–27]**, decided 73% [52–87] (22 decided) |
| `paraphrase_wrong_judgment` | 102 | caught 76, not caught 18, abstain 8 | all-in **75% [65–82]**, decided 81% [72–88] |

Eleven v2 items have no wrong-paragraph neighbour, so that arm has 91 rows, not 102. The v2 set is
guard-selected: it is the 102 rewrites the guards accepted, not a random sample of generated text.

## Paired, the 99 items both variants cover

| arm | pairs | v1 | v2 | transitions |
|---|---|---|---|---|
| `paraphrase_clean` | 99 | 5 wrong flags, 8 abstain | 9 wrong flags, 12 abstain | pass→wrong_flag 6; wrong_flag→pass 3; pass→abstain 6; abstain→wrong_flag 1; abstain→pass 1 |
| `paraphrase_wrong_paragraph` | 89 | 8 caught, 73 abstain | 15 caught, 69 abstain | abstain→caught 11; caught→abstain 4; not_caught→abstain 6; abstain→not_caught 3 |
| `paraphrase_wrong_judgment` | 99 | 78 caught, 10 abstain | 76 caught, 7 abstain | caught→not_caught 8; not_caught→caught 4; abstain→not_caught 3; abstain→caught 2; not_caught→abstain 2 |

With this many discordant pairs, none of the differences is statistically meaningful:

* clean: 6 new false alarms against 3 fixed, exact McNemar p = 0.51
* wrong paragraph: 11 new catches against 4 lost, p = 0.12
* wrong judgment: 8 lost catches against 4 gained, p = 0.39 (ignoring the abstain moves)

## What the rerun shows

* **The paraphrase rewrite is not the bottleneck.** Cleaner v2 text did not lower clean-arm false
  alarms: they rose from 5 to 9 in the paired set and sit at 10% [5–18] all-item. It did not move the
  wrong-judgment arm. The one movement in v2's favour, +7 wrong-paragraph catches on the paired 89,
  still leaves 69 of 89 at review.
* **The guard-selected sample flatters v2.** The 69 v1 items the guards rejected are the drift-prone
  ones; v2 is measured on the easier remainder. The paired comparison controls for item identity but
  not for that selection.
* **The review pile is the problem, not the paraphrase text.** Both variants put most wrong-paragraph
  paraphrases in review. That is the 69–123-row queue the next experiment has to price, not the
  wording of the restatement.
* **The mode-12 rule stands confirmed on paraphrases.** The fresh run reproduces the replay, so the
  8% clean rate and the 19/13/123 split are measured facts under HEAD, not a counterfactual.

## Limitations

* The 30-item drift check is contested: 0/30 on the assistant's pre-screen, 8/30 on a blind Codex
  read, 5/30 after re-reading. The protocol's hand check is still owed, and until it is done the v2
  rates are provisional and the family's endpoint status is undecided.
* v2 is guard-selected; the paired comparison is conditional on acceptance and the unmatched 69 v1
  items are excluded by construction.
* One model, one frozen synthetic sample, one engine revision. The wrong-paragraph arms have 91 v2
  and 89 paired rows, so their decided rates rest on 22 and 13 decisions and are wide.
* The frozen sample carries one duplicated item id; every table collapses to one row per arm/item.
