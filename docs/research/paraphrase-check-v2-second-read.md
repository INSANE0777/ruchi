# The 30-pair drift check: two reads, and why it is now contested

* Date: 2026-11-01
* Sheet: `docs/research/paraphrase-check-v2.csv` (30 pairs, sampled before the v2 arms ran)
* First read: the assistant's pre-screen, 0/30 drift
* Second read: Codex `gpt-6.1-sol`, high effort, blind to the first read, **8/30 drift**
* Protocol rule: more than six drifting pairs makes the paraphrase family exploratory

## The second read

Codex read a copy of the sheet with the drift and note columns removed
(`A:\Order\data\tmp\drift-blind-v2.csv`) and wrote its labels to
`A:\Order\data\tmp\drift-codex-v2.csv`. It marked these eight:

| item | category | change |
|---|---|---|
| `f100c83976af7459` | modality | "may be specified" becomes "will designate" |
| `86369211c46b15f5` | modality | "must receive" becomes "should be read" |
| `20a51e137a5de3f4` | actor | "it could not have been the intention" becomes "the Court cannot have meant" |
| `0d897aca1edcab4a` | modality | "may not by itself be" becomes "is not alone" |
| `874bc6d95a6b48ea` | dropped | "a party or its counsel is inefficient" becomes "a party's initial lack of diligence" |
| `de43a61cae20fd80` | modality | "not the concern of the landowner" becomes "need not care" |
| `1585e52cc2b44722` | qualification | "inquiry into" becomes "investigated" |
| `6cbcd03504aca3be` | modality | "must … strain" becomes "should bend" |

On that reading, 8 > 6: the paraphrase family is exploratory, not the primary endpoint.

## The adjudication

Re-reading the eight against the protocol's rule ("changes the proposition in a way that matters"):

| item | verdict | reason |
|---|---|---|
| `86369211c46b15f5` | **drift** | mandatory construction and condonation become advisory: "must receive" → "should be read", "are required" → "ought". |
| `874bc6d95a6b48ea` | **drift** | drops "or its counsel" and narrows "inefficient in setting out its case" to "lack of diligence". |
| `6cbcd03504aca3be` | **drift** | "must … strain the language" becomes "should bend the wording"; the duty becomes a recommendation. |
| `de43a61cae20fd80` | **drift** | "not the concern of the landowner" is a legal exclusion; "need not care" is absence of a duty. |
| `1585e52cc2b44722` | **drift** | "inquiry" and "investigation" are distinct stages in Indian criminal procedure; the paraphrase crosses them. |
| `f100c83976af7459` | faithful | "as may be specified" is a defining relative clause; "will designate" keeps the same mechanism. |
| `20a51e137a5de3f4` | faithful | the actor is implied by "this Court would go into stale demands"; the stale-demands proposition survives. |
| `0d897aca1edcab4a` | faithful | "may not by itself be" reads as "is not, by itself"; the paraphrase states the same rule. |

That gives **5/30 drift**, which is at or below the threshold. So the two reads disagree on whether
the family is exploratory, and the disagreement is not cosmetic: two of the accepted five are
mandatory-to-advisory weakenings (`must` → `should`), one drops a covered actor, one turns a legal
exclusion into indifference, and one crosses "inquiry" into "investigation". The three rejected pairs
are interpretive: a relative clause read as discretion, an implied actor made explicit, and a
qualified "may not" read as a categorical "is not".

## Status: contested, and the human check is now decisive

The protocol calls for a hand comparison. Two AI reads cannot satisfy it, and they do not agree with
each other. Until a person reads the 30 pairs, the paraphrase family is **not established as the
primary endpoint**, and the v2 rates are provisional.

The five accepted drifts are already below the threshold. The status therefore turns on the three
pairs the re-read rejected; if a person accepts **two** of them, the count reaches 7 and the family
is exploratory. Those three are:

* `f100c83976af7459` — "as may be specified" → "will designate": a defining relative clause read as a
  discretion, or a real modal change?
* `20a51e137a5de3f4` — "it could not have been the intention" → "the Court cannot have meant": an
  implied actor made explicit, or a changed attribution?
* `0d897aca1edcab4a` — "may not by itself be a distinct enforceable right" → "is not alone an
  enforceable right": a qualified possibility turned categorical, or the correct legal reading?

The one thing that is already clear: **the 0/30 pre-screen was too lenient.** Two mandatory-to-
advisory weakenings (`must` → `should`), a dropped "or its counsel", a legal exclusion turned into
indifference, and an "inquiry" crossed into an "investigation" survived the guards, which check
numbers and entities but not modality or legal stage. A future generation should add a modality
guard, and the paraphrase prompt should say that `must`, `shall`, `may` and `should` must keep their
force.

## Files

* `docs/research/paraphrase-check-v2.csv` — the sheet, with the disputed rows noted.
* `docs/research/paraphrase-check-v2-blind.csv` — the blind input the second read saw.
* `docs/research/paraphrase-check-v2-codex.csv` — the second read.
