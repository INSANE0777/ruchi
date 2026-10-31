# The cheap semantic locator, measured

* Date: 2026-11-01
* Model: `sentence-transformers/all-MiniLM-L6-v2`, CPU
* Samples: the v1 paraphrases (168 items, 6,699 paragraphs) and the regenerated v2 paraphrases
  (102 items, 3,592 paragraphs)
* Script: `scripts/perturb-semantic-locate.py`
* Commands: `python scripts/perturb-semantic-locate.py`, and the same with
  `--paraphrases evals/perturb/paraphrases-v2.jsonl`

## Result

| sample | true source is top-1 | true source is top-3 | mean cosine right | mean cosine wrong |
|---|---|---|---|---|
| v1, 168 items | **98/168 (58%)** | 133/168 (79%) | 0.61 | 0.59 |
| v2, 102 items | **64/102 (63%)** | 86/102 (84%) | 0.62 | 0.61 |

## What this answers

The mode-12 replay turns 93 paraphrase wrong-paragraph catches into reviews because the content-word
locator cannot place the claim. A semantic locator would need to put the claim's source paragraph
ahead of the cited one. MiniLM does that top-1 in 58% of v1 paraphrases and 63% of v2, and the cosine
it assigns to a right and a wrong top-1 differs by 0.01 to 0.02. Neither a top-1 rule nor a threshold
is defensible, and the cleaner v2 restatements do not materially change that. It cannot decide the 93
reviews.

Top-3 at 79-84% says the right paragraph is usually in a shortlist. A larger encoder or a
cross-encoder reranking that shortlist remains the open question; the cheap CPU encoder is not the
answer, and a semantic path should not be built on this number.

## Limitations

* One encoder. Top-1 at the true source is an upper bound for a locator, not the mode-12 decision
  itself.
* The cosine margin is not calibrated; no threshold was fitted.
* The v2 sample is smaller (102 items) and selected by the corrected guards, so its 63% is not a
  like-for-like improvement over v1.
* The model is downloaded from Hugging Face on first use; no language model or API is called.
