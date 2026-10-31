# Mode-12 replay under the rule at HEAD

*Replay of the 2026-10-28 locate run. Applies the mode-12 decision from `engine/verdict.py` and `engine/scope.py` to the stored model answers in `responses-locate.jsonl`. No model call. Every other finding is held fixed; a fresh-cache re-run is the confirmation, not this table.*

* Rows: 1010; unique arm/item pairs: 1004; duplicates collapsed: 6
* Arms reconstructed: 664; not scored: 344
* Not scored by reason: {'no_pinpoint': 344}. A wrong-judgment citation has no pinpoint, so the rule cannot change its findings.

## The diagnostic, against the arm's own pinpoint

Of the mode-12 rows the old rule raised, where the content-word locator places the claim.

| arm | scope mode-12 rows | at the claimed paragraph | at the true source | elsewhere (other) | unlocated |
|---|---|---|---|---|---|
| `paraphrase_clean` | 20 | 1 | 0 | 3 | 16 |
| `paraphrase_wrong_paragraph` | 101 | 0 | 5 | 3 | 93 |
| `verbatim_clean` | 12 | 6 | 0 | 6 | 0 |
| `verbatim_wrong_paragraph` | 128 | 0 | 103 | 14 | 11 |

## Outcomes before and after, same model answers

False alarms are pointer findings on the clean arms, over decided clean rows. Decided catch is caught over caught plus not-caught, so an abstention is neither a catch nor a pass.

| arm | before | after | false alarms / catch |
|---|---|---|---|
| `paraphrase_clean` | pass 125, wrong_flag 30, abstain 13 | pass 141, wrong_flag 13, abstain 14 | false alarms 19% [14%-26%] -> 8% [5%-14%]; decided 155 -> 154 of 168; abstain 13 -> 14 |
| `paraphrase_wrong_paragraph` | caught 112, not_caught 13, abstain 30 | caught 19, not_caught 13, abstain 123 | all-in catch 72% [65%-79%] -> 12% [8%-18%]; decided catch 90% [83%-94%] -> 59% [42%-74%]; abstain 30 -> 123 |
| `verbatim_clean` | pass 161, wrong_flag 14, abstain 1 | pass 167, wrong_flag 8, abstain 1 | false alarms 8% [5%-13%] -> 5% [2%-9%]; decided 175 -> 175 of 176; abstain 1 -> 1 |
| `verbatim_wrong_paragraph` | caught 130, not_caught 8, abstain 23 | caught 129, not_caught 8, abstain 24 | all-in catch 81% [74%-86%] -> 80% [73%-86%]; decided catch 94% [89%-97%] -> 94% [89%-97%]; abstain 23 -> 24 |

The after column is a counterfactual on the stored answers, not a new measurement: the model was not asked again, and the rows that become reviews are counted as reviews.

## Reading

* On verbatim citations the rule is close to free: false alarms fall to the guardrail and the wrong-paragraph catch is unchanged, because `check_pinpoint` independently catches the corruption without the model.
* On paraphrases the rule buys false alarms with reviews: most wrong-paragraph catches become reviews rather than findings. That is the cost, and it is the precise target for a semantic locator - place a paraphrase's evidence, or say that it cannot be placed.
* Confirmed on a fresh cache under the same engine: see `perturbation-mode12-confirmed.md`.

