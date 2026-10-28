# Labelling extent of support

The engine's loudest claim is that it can say how far a cited paragraph supports the sentence citing
it. The gold set does not test that claim: at the time of writing, `support` is blank on all 70 items,
and on 274 of the 313 in the holdout. The perturbation study (`perturbation-results.md`) shows the
tool catches citations pointing at the wrong paragraph or judgment; it says almost nothing about
whether the words at the right paragraph actually carry the proposition. This sheet is how that
question gets an answer a person stands behind.

## The four values

- **full** — the paragraph says what the sentence says, no wider and no narrower.
- **partial** — the paragraph supports part of the sentence, or states it more narrowly than the sentence does, for example by attaching a condition the sentence leaves out.
- **none** — the paragraph does not address the sentence's proposition at all.
- **contradicted** — the paragraph says the opposite of the sentence.

Label the paragraph shown on the row, not the judgment as a whole and not what you know the case
stands for. If the paragraph text is blank, the corpus had no text at that pinpoint; leave the row
alone.

## Two rules

- **A blank means "not yet judged", never "not supported".** If you have not read the row, leave it
  blank. Nothing downstream treats a blank as a finding.
- **Fill in `support` only.** Put any doubt, ambiguity or question in `note`, and leave `support`
  blank until you can decide. The note is a record for the next reader, not a label.

## Running it

```
orderorder eval label --gold evals/gold.jsonl --out support-sheet.csv
orderorder eval label-apply --gold evals/gold.jsonl --sheet support-sheet.csv
orderorder eval label-apply --gold evals/gold.jsonl --sheet support-sheet.csv --write
```

The second command is a dry run: it prints how many labels would change and writes nothing. Add
`--write` when the count looks right. Running it again with the same sheet changes nothing.
