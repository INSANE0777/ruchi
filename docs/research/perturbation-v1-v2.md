# v1 against v2 paraphrases, under the same engine

* v1 rows: 494, unique arm/item pairs: 491
* v2 rows: 298, unique arm/item pairs: 295
* items: v1 168, v2 102, shared 99 (v2 only 3, v1 only 69)
* model ids: openai:deepseek-ai/DeepSeek-V4.1-Flash#RIVER_API_KEY

The paired table uses the shared item ids only. The v2 all-item table is conditional on the
guards having accepted the rewrite, so it is not a general estimate for v2 generation.

## v1, all items

| arm | outcomes | rate |
|---|---|---|
| `paraphrase_clean` | pass 141, wrong_flag 13, abstain 14 | false alarms 8% [5%-14%] (decided 154/168, abstain 14) |
| `paraphrase_wrong_paragraph` | caught 19, not_caught 13, abstain 123 | all-in catch 12% [8%-18%], decided catch 59% [42%-74%], abstain 123 |
| `paraphrase_wrong_judgment` | caught 129, not_caught 21, abstain 18 | all-in catch 77% [70%-83%], decided catch 86% [80%-91%], abstain 18 |

## v2, all items (guard-selected)

| arm | outcomes | rate |
|---|---|---|
| `paraphrase_clean` | pass 80, wrong_flag 9, abstain 13 | false alarms 10% [5%-18%] (decided 89/102, abstain 13) |
| `paraphrase_wrong_paragraph` | caught 16, not_caught 6, abstain 69 | all-in catch 18% [11%-27%], decided catch 73% [52%-87%], abstain 69 |
| `paraphrase_wrong_judgment` | caught 76, not_caught 18, abstain 8 | all-in catch 75% [65%-82%], decided catch 81% [72%-88%], abstain 8 |

## Paired, shared items only

| arm | pairs | v1 outcome | v2 outcome | transitions |
|---|---|---|---|---|
| `paraphrase_clean` | 99 | wrong flags 5, abstain 8 | wrong flags 9, abstain 12 | pass->abstain 6; pass->wrong_flag 6; wrong_flag->pass 3; abstain->wrong_flag 1; abstain->pass 1 |
| `paraphrase_wrong_paragraph` | 89 | caught 8, abstain 73 | caught 15, abstain 69 | abstain->caught 11; not_caught->abstain 6; caught->abstain 4; abstain->not_caught 3 |
| `paraphrase_wrong_judgment` | 99 | caught 78, abstain 10 | caught 76, abstain 7 | caught->not_caught 8; not_caught->caught 4; abstain->not_caught 3; abstain->caught 2; not_caught->abstain 2 |

