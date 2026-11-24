# Ruchi / OrderOrder: Phase 1 Technical Audit (CBCA301 Milestone-2)

Audit of `ruchi-main` against `CBCA301_Milestone1_OrderOrder.pdf`. No source file has been modified.
Everything in this document was either run in the audit sandbox or read in the repository. Where I
could not run something, it says so.

---

## 0. What was and was not verified

| Done in the audit sandbox | Could not be done here (needs your machine) |
|---|---|
| Full test suite run: **863 passed, 2 skipped**, 32 s | The 3.06 GiB SQLite corpus is not in the zip, so **no eval was re-run** |
| Line coverage measured: **81.4%** (7,984 statements) | No model credentials (Bedrock/Gemini/Groq), so no live model behaviour was observed |
| `ruff check src tests`: clean | AWS Open Data is outside the sandbox network allow-list |
| Three evidence scripts written and executed (`audit_evidence/`) | Docker build, CI, and the live site `ruchi.vihar.in` were not exercised |
| Read: graph, scope, verdict, quotes, report, providers, auth, security, limits, API routes, jobs, evaluation generator, all committed eval reports, PRD-adjacent docs | Not read line-by-line: `cli.py` (1,640 lines), `contrary.py`, `citator.py`, `search.py`, `ingest/*`, the web JS/CSS |

Sandbox note: `sentence-transformers` and `chromadb` were not installed (the code imports both lazily; the
two skipped tests are exactly the ones that need them), so the dense-retrieval path was not exercised.

**Every accuracy figure in the README and ARCHITECTURE §11.4 is on the old 9,429-judgment (2013–2025)
corpus.** ARCHITECTURE.md says so explicitly, but the README does not. See W3.

---

## 1. Actual technology stack (versus Milestone-1)

| Layer | Milestone-1 said | Repository actually uses | Drift |
|---|---|---|---|
| Language / tooling | Python 3.12, uv | Python 3.12, uv, hatchling; 73 source files, 19.5k LOC; 50 test files, 11.6k LOC | none |
| Orchestration | LangGraph state graph | LangGraph `StateGraph`, 8 nodes, **fixed order, no checkpointer** | docstring claims a checkpointer (W7) |
| Agent layer | not in M1 | **Strands Agents SDK**, 8 `@tool` wrappers, Bedrock default or LiteLLM chain | new; WBS 4.4 added in the Design Addendum |
| Models | free-tier hosted + local probing | Bedrock default; fallback chain (Gemini, Groq, Cerebras, Ollama, OpenAI-compatible) via LangChain `init_chat_model`; `temperature=0`, timeout and retry set | **NFR3 (zero cost) and NFR4 (local) drift** (W9) |
| Storage | SQLite + FTS5 | SQLAlchemy 2 + **Alembic** migrations; SQLite default, Postgres path declared | dependencies for Postgres are declared but unused (W10) |
| Retrieval | BM25 | FTS5/BM25 + RRF; dense (model2vec / bge) implemented, **off by default**; Chroma optional extra | matches M1's "optional, off" |
| Corpus | 9,429 SC judgments, 2013–2025, ~409k paragraphs | **38,032 judgments (38,005 with text), 1950–2025, 707,647 paragraphs**, 79,508 aliases, 64,828 citation edges | M1 §12 exclusion withdrawn (Design Addendum records this) |
| Interface | CLI + localhost page | Typer CLI (20 commands), FastAPI, vanilla-JS single page, landing + login pages, **user accounts and sessions** | new surface area |
| Output | Markdown + .docx | Markdown, .docx (python-docx), annotated brief, opposing-counsel memo | none |
| Deployment | Docker, token off-loopback | Multi-stage Docker, non-root user, healthcheck, compose, GitHub Actions (ruff, pytest, image, chroma, audit, gitleaks), AWS runbook | exceeds M1 |

---

## 2. Module map

```
 AWS Open Data (CC-BY-4.0)
        │
  ingest/  corpus ─ metadata ─ aliases ─ pdf ─ segment ─ roles ─ repair ─ store ─ bulk
        │                                                     (no model anywhere)
        ▼
  SQLite + FTS5  (judgment, alias, text_version, opinion, paragraph, citation_edge, user, user_session)
        │
        ├────────────── engine/graph.py  (LangGraph, per citation, fixed order)
        │   resolve ► treatment ► load ► locate ► scope* ► attribute(voice, weight*) ► applicability* ► assemble
        │      │         │          │       │        │           │                        │
        │  resolver  citator     store   locator  scope+quotes  voice, weight      facts, verdict
        │  hierarchy                     truncation                                  (* = model-invoking, quote-checked)
        │
        ├── engine/search, lexical, contrary, authority, embeddings, chroma_store   (find / contrary)
        ├── drafting/  plan ► assemble ► render ► word, attack                       (bind-or-refuse, self-attack)
        ├── agent/     tools (8) · assistant (Strands) · model (Bedrock / LiteLLM)  (the only "agent" in the system)
        └── evaluation/ generate · run · gate · contrary · retrieval · gold
        ▼
  web/ api · auth · security · limits · jobs · static/      cli.py (Typer)
```

Fact worth carrying into the report: **the verification graph is not an agent.** Its own docstring says so
("deliberately not an agent"). Model-invoking nodes are `scope`, `weight`/`voice` (when configured) and
`applicability`. The tool-choosing behaviour lives only in the Strands layer.

---

## 3. Implementation status

Classification key: **A** fully implemented and verified · **B** implemented but insufficiently tested ·
**C** partially implemented · **D** not implemented · **E** planned future work. "Tested" means automated tests
plus any committed eval. Coverage is from the measured run.

| ID | Feature (M1) | Implemented | Tested / evidence | Class | Improvement required |
|---|---|---|---|---|---|
| FR1 | Citation grammar (SCC, SCC OnLine, AIR, SCR, SCALE, JT, INSC, HC neutral, IK) | Yes | `grammar.py` 96% cov; my probe: 21/27 formats OK | **A** for the stated list, with gaps | `Supp` SCC, dotted `A.I.R.`, volume-less `[1950] SCR 88` not parsed (W2) |
| FR2 | Resolve to a judgment; detect phantom | Yes | `resolver.py` 99%; gold 10/10; README holdout 40/40 *(old corpus)* | **A** | Re-run on 38k corpus. Phantoms are built by altering a real string, which is the easy case |
| FR3 | Locate paragraph, check pinpoint | Yes | `locator.py` 95%; gold 10/10; README 40/40 | **A** | Wrong pinpoints are planted by shifting the label by 7, so detection is partly by construction |
| FR4 | Exact quote check, truncated-quote detection | Yes | `quotes.py` 98%, `truncation.py` 95%; mode 9: gold 2/2, README 20/20, model-run 7/8 | **A** (mechanism), **B** (n) | Mode 9 gold n=2. Quote matching breaks on OCR/margin noise (W4) |
| FR5 | Extent of support + narrower proposition | Yes | `scope.py` 99% unit-level; **support labelled on 2 gold items** | **B** | Headline feature, near-zero empirical evidence (W3); **grounding-failure → F defect (W1)** |
| FR6 | Voice attribution (court / counsel / below / precedent / headnote / dissent) | Yes | `voice.py` 94%; gold 10/10 no-model, 8/10 with model; README 34/34 | **B** | Ground truth is not independent of the detector (generator uses `attribute_voice` to choose paragraphs); mode 6 dissent has 0 holdout items |
| FR7 | Ratio vs obiter, abstain when unsure | Yes | `weight.py` 97%; 3/3 with model; holdout n=3 | **B** | n=3 supports nothing; needs a labelled set |
| FR8 | Later treatment, bench-strength rule | Yes | `citator.py` 94%; README 14/14, holdout n=17 | **A** (mechanism), **B** (n) | Corpus now 1950–2025, so the M1 "older cases not found" limitation is largely lifted; re-measure |
| FR9 | Court and bench check | Yes | `hierarchy.py` 99%; 39/39 | **A** | Re-run |
| FR10 | Search by proposition; contrary search | Yes | Verbatim case@5 99–100%; **paraphrase case@5 44% (lexical), 53% (dense)**; contrary: 12/40 (weighted) to 24/40 (unweighted) unchanged holdings still attract a "contrary" lead; negated-claim detection ≈55–57% | **C** | M1 target "right case in top 5 ≥95%" is met for verbatim only. State this plainly |
| FR11 | Draft with verified authorities only; .md/.docx | Yes | `drafting/*` 95–100%; gate eval: **0 bound with no model**, with-model result absent | **B** | Run the gate eval with a working model |
| FR12 | CLI + localhost web UI showing paragraph and sentence | Yes | `web/api.py` 91%; **`cli.py` 22% (883 stmts, 687 uncovered)**; 10 demo screenshots | **B** | CLI coverage (W11) |
| FR13 | Three states kept distinct; say what was not checked | Mostly | verdict tests 96% | **C** | **Violated by W1 (F for an unverifiable model answer) and W2 (unparsed citation silently dropped)** |
| FR14 | Eval harness: planted failures, held-out scoring | Yes | `evaluation/run.py` 66%, `generate.py` 67%; seeded (20260904) | **B** | Stale reports; `0/14` mode-4 line is an outage, not a miss (W5); no CIs |
| NFR1 | 100% quote grounding | Yes | 100% on 70- and 28-item runs | **A** as an invariant | It proves the quote *exists*, not that it *supports* the claim; do not present it as accuracy |
| NFR2 | Core checks run with no model | Yes | model-free report 60/60 planted, 0/10 FP; tests | **A** | |
| NFR3 | Zero licence cost, free-tier models | **Drifted** | Bedrock default; free gateway run: 8/67 calls failed (12%) | **C** | Reword; document the fallback chain honestly |
| NFR4 | Local only; briefs stay on the machine; token off-loopback | **Partly** | Token rule: A (tested, `test_hardening`, `test_auth`). Hosted site + Bedrock + accounts: new | **C** | Reword NFR4 as "local by default; hosted deployment optional"; add a data-handling note |
| NFR5 | Reproducible, seeded | Partly | Seeded generator; **no committed report for the README's 270-item table**; no corpus hash recorded | **C** | Commit reports with corpus hash and seed |
| NFR6 | ≈10 s/citation hosted; ingestion <1 s/judgment | Partly | 6.0–6.1 s/item with Bedrock; ingestion rate not evidenced | **B** | Measure ingestion on the real corpus |
| NFR7 | Tests: in-memory DB, no network | Yes | Ran offline here: 863 pass | **A** | |
| NFR8 | Every report states judgments searched and what was not checked | **Partly** | Contrary/citator reports state counts. The **verification report does not**; it says "N citations checked" only | **C** | Add a coverage line (W6) |
| (new) | Strands agent, 8 tools | Yes | 30 tests, **with the agent or model stubbed**; no tool-selection evaluation | **B** | The T3 claim rests on this layer (W8) |
| (new) | Accounts, sessions, rate limits, security headers | Yes | `test_auth`, `test_auth_flow`, `test_hardening`; `auth.py` 100%, `security.py` 88% | **A/B** | Findings in §5 |
| (new) | Alembic migrations, AWS runbook, CI | Yes | `test_migrations`; CI workflow present (not run here) | **A** | |
| M1 §15 | Stakeholder feedback (≥3 users + 1 faculty) | **No** | WBS 7.2 "in progress"; no feedback log in repo | **D** | Human task; start now |
| M1 §15 | GPU retrieval experiment | Dense bge/boost reports exist | CPU runs in `evals/` | **E** | Optional |

**Twelve failure modes, honestly.** Implemented: all twelve. Measured with a valid result: 1, 2, 3, 5, 9, 10, 12.
Mode 7: n=3. Modes 4, 6, 8, 11: no valid measurement. The README says it "detects all twelve failure
modes", which is true of the code and not yet true of the evidence.

---

## 4. Weaknesses found (evidence-backed)

Severity: **H** misleads a user or an examiner · **M** real but bounded · **L** hygiene.

### W1. An ungroundable model answer becomes "grade F, not supported by this judgment" (H, reproduced)

`assess_scope` sets `support="none"` when the model said `full`/`partial` but its quote was missing,
under 6 words, or not found verbatim. `build_verdict` only treats `model_support ∈ {not_assessed, error,
malformed}` as "not checked", so these cases fall through to **grade F plus finding [4] "not supported"**,
indistinguishable from the model genuinely answering `none`.

Reproduction: `audit_evidence/repro_ungrounded_answer_becomes_F.py`

```
A exact copy of stored text           grade=A  model_said='full'
B same sentence, margin letters gone  grade=F  model_said='full'  match=not_found
C right paragraph, 5-word quote       grade=F  model_said='full'  match=too_short
D model says full, gives no quote     grade=F  model_said='full'  match=missing
E model genuinely says 'none'         grade=F  model_said='none'  match=not_required
```

It has been observed in your own data: the only false positive in `evals/report-bedrock.txt`
(`INSC:2015:719-clean`) carries exactly this reason ("the quote the model gave does not appear in the
judgment text"). It contradicts M1's own risk table (row 1: ungrounded answers "become unclear or not-checked")
and M1 §8.2.

### W2. Citations the grammar cannot parse disappear silently (H, reproduced)

Probe: `audit_evidence/probe_citation_grammar.py`. 21 of 27 realistic formats parse. Misses that matter:
`1992 Supp (3) SCC 217` (e.g. *Indra Sawhney*), `A.I.R. 1978 S.C. 597` (while `S.C.C.` dotted does parse),
and volume-less `[1950] SCR 88` / `[1973] Supp. 1 SCR 1`. ILR and Cri LJ are outside the M1 list. For any of
these `verify_text` returns **no verdict and no "not checked" line**, so a brief with one unparsed phantom
reports as clean. This is the exact "silence mistaken for approval" case U10 exists to prevent. (Ingest counts
`unparsed_citations`; the brief path does not.)

### W3. The evidence cannot support the stated success criteria (H, computed)

`audit_evidence/wilson_intervals.py`, 95% Wilson bounds on the README table:

| Result | Lower bound | M1 target |
|---|---|---|
| phantom, mis-cite, pinpoint 40/40 | 91.2% | ≥95% |
| wrong court 39/39 | 91.0% | ≥95% |
| wrong voice 34/34 | 89.8% | ≥95% |
| selective quote 20/20 | 83.9% | ≥95% |
| dead law 14/14 | 78.5% | ≥95% |
| false positives 0/40 | **upper 8.8%** | ≤2% |

To show ≥95% recall you need ≥73 all-correct items per mode; to show ≤2% false positives you need ≥189
clean items with none wrong. Also: (a) the table is from the **2013–2025 corpus** (ARCHITECTURE §11.4 says
re-running on 1950–2025 is "the first outstanding evaluation task"); (b) README says 270 planted items over
40 judgments but `holdout.jsonl` holds 313 items over 57 seed judgments; (c) support/weight/applicability
labels are null on 70/70 gold and 274/313 (support) or 313/313 (weight, applicability) holdout items, so
"extent of support", the distinguishing check, is evidenced on 2 items; (d) the voice and mode-12 ground truth
are partly produced by the detectors being scored; (e) the perturbation study designed to fix this
(`docs/designs/perturbation-study.md` v2, after the Goldfish review) has **no implementation**: nothing in
`src/`, `tests/` or `evals/` references it.

### W4. Quote matching is fragile on the corpus's own text noise (M, partly reproduced)

Stored text still contains margin letters and footnote marks (`"we H A have no hesitation"`, `"F order"`,
`"Constitution3"`, `"in'the earlieroccurrence"`; these appear in the committed reports). `find_quote` is an
exact normalised match unless `ocr_derived=True`, and **`ocr_derived` is never set True anywhere**
(ingest writes `False`; `graph.scope_node` does not pass it). So the `fuzzy_ocr` path is dead in
production, `_FOOTNOTE_MARK` is defined but unused, and a model that correctly copies the clean sentence (case
B above) is marked wrong. Combined with W1, this converts corpus noise into F grades. Fix by tolerant
normalisation of known noise, not by enabling fuzzy matching, so NFR1 stays intact.

### W5. An outage is reported as a miss (M, from the committed report)

`evals/report-holdout-model.txt`: "model configured: True", abstention **100%**, **0.9 s/item**, mode 4
"not there" **0/14 (0%)**. A real model call costs ~6 s; this run never reached a model. The harness printed a
recall of 0% instead of "unassessed", and the file sits next to the good runs. `report-gateway-auto-smart.txt`
shows why: 8/67 calls failed (HTTP 499), `auto/smart` failed 4/4.

### W6. Reports omit what the engine knows (M)

The verification report says "N citations checked" but not how many judgments were searched or which citations
were not parsed (NFR8). Stale strings contradict the corpus: `contrary.py:375` tells the user "The corpus begins in
2013"; `drafting/attack.py:85` says "It searched 2013 onwards"; `api.py:523` cites 409,499 paragraphs;
`DESIGN.md:205` shows "9,424 judgments". The corpus is 1950–2025.

### W7. Documentation claims that the code does not meet (M)

`graph.py` header: "Compiled with a checkpointer, a run survives a restart…": `graph.compile()` takes no
checkpointer and nothing in `src/` uses one. `challenge_model` (the second, independent reading in
`engine/challenge.py`) is wired only into the drafting path (`cli.py:1335`, `engine/authority.py`); `verify` never passes it, so the safeguard that can
catch "real quote, wrong support" does not run on the main path. README says "tests/ 48 modules" (there are 50
`test_*.py` files).

### W8. The "agentic" claim is the least evidenced part of the system (H for the T3 rubric)

M1 §8.2 says the system "plans" and "finds its way through the available modules on its own". The graph is a fixed
pipeline by design. The Strands agent is the only tool-selecting component, its tests stub the agent, and there
is no evaluation of tool-selection correctness. Reframe honestly and measure it (§6, item 8).

### W9. Scope drift from "free, local, private" (M)

README advertises a live site, defaults to Bedrock, and ships accounts. M1 NFR3/NFR4 and the M1 §11.4
confidentiality text promise local, free-tier operation. Both can be true (local by default, hosted optional) but the
report must say which is the supported configuration and what happens to a brief on the hosted path. If user
emails are stored, check Indian data-protection obligations with your mentor before claiming compliance.

### W10. Unused dependencies and weak CI evidence (L)

`psycopg`, `pgvector`, `langgraph-checkpoint-postgres`, `langgraph-checkpoint-sqlite` have no import in `src/`
(pgvector appears only in docstrings). They enlarge the supply-chain surface; the `pyproject` comment shows the
team already audits this. Move them to an optional extra or remove.

### W11. Thin coverage where users start (M)

Overall 81.4%, but `cli.py` 22%, `evaluation/run.py` 66%, `evaluation/generate.py` 67%, `ingest/corpus.py` 38%,
`ingest/repair.py` 54%, `ingest/brief.py` 67%, `agent/assistant.py` 55%, `chroma_store.py` 29%
(optional extra).

### Security review (web layer)

Strong: scrypt (N=2^14, r=8) with 16-byte random salts and constant-time compare; opaque 256-bit session
tokens with expiry; `HttpOnly`, `SameSite=lax`, `Secure` on HTTPS; refuse-to-start off-loopback without a token;
bearer token compared with `hmac.compare_digest`; body-size cap; per-IP rate limits with pruning; no X-Forwarded-For
trust; non-root container; gitleaks in CI; no secrets found by my scan (the two hits are test fixtures).

| # | Finding | Severity |
|---|---|---|
| S1 | **Session tokens are stored in plaintext** (`session_token=token`). A database leak is an account-takeover list. Store a SHA-256 of the token | M |
| S2 | **Jobs are not scoped to a user.** `GET /api/jobs/{id}` calls `_find(jobs, id)` with no ownership check, although accounts exist; the draft and agent-run routes appear to follow the same pattern (not individually checked). IDs are unguessable, so this is a confidentiality-in-depth gap for briefs, not an open door | M |
| S3 | Failed **password** logins are not counted in the failed-auth bucket (only bearer-token failures are); a login is bounded only by the generic 20 writes/min/IP. No per-account backoff | L–M |
| S4 | Password policy is length only (8–128) | L |
| S5 | Registration reveals whether an email exists (`"an account with that email already exists"`); acceptable but note it | L |
| S6 | `except Exception: pass` around the per-request session lookup hides a database fault as "logged out" | L |

I did not test the web layer with a live server, only read it and ran its tests.

---

## 5. Prioritised improvement list

Scored on **impact** on correctness and rubric (H/M/L) against **feasibility** before 23 Nov, with
risk to the working prototype. "Corpus" means it needs your local database.

| # | Improvement | Fixes | Impact | Effort | Risk | Needs corpus / model |
|---|---|---|---|---|---|---|
| **1** | Treat an ungroundable model answer as **not checked** (state `unverified_model_answer`, `needs_review`, no F, no finding), keep a genuine `none`/`contradicted` as F. Add tests for cases B–D | W1 | **H** | S | Low | No |
| **2** | Report **unparsed citation-like strings** as "not checked" in every output; extend grammar (`Supp`, dotted AIR, volume-less SCR) with tests | W2, FR13 | **H** | S–M | Low | No |
| **3** | Tolerant quote normalisation (strip margin letters and footnote digits on both sides, labelled `exact_denoised`); no fuzzy matching on born-digital text | W4 | **H** | M | Med | No (unit); corpus to measure |
| **4** | Fix stale user-facing strings by deriving year range and counts from the database; add a coverage line to the verification report | W6, NFR8 | M | S | Low | No |
| **5** | Evaluation honesty: mark a run with a configured model but ≥95% abstention and sub-2 s/item as **"model unavailable / unassessed"**, never as 0% recall; print Wilson CIs and corpus hash in every report; refuse to label a mode "measured" under n=30 | W3, W5 | **H** | S | Low | No |
| **6** | **Re-run the model-free detector suite on the 38,032 corpus** with a fresh seed, at n ≥ 75 per mode and ≥ 190 clean items; commit the reports | W3 | **H** | S (compute) | None | **Corpus** |
| **7** | **Implement the perturbation study v2** (verbatim and paraphrase families × clean / wrong-paragraph / wrong-judgment), with stub-model tests in-sandbox; you run it with a real model | W3 | **H** | M–L | Low (new command, no change to defaults) | **Corpus + model** |
| **8** | **Evaluate the agent:** 25–30 questions with expected tool sets, scored on "right tool called, no tool skipped, verdict not overruled"; plus a frank §8.2 reframing | W8 | **H** for T3 | M | Low | Model (or recorded transcripts) |
| **9** | Security: hash session tokens at rest, scope jobs to the owning user, count failed logins, short per-account backoff | S1–S3 | M | M | Med (sessions invalidated on deploy) | No |
| **10** | Wire `challenge_model` into `verify` behind a flag, so the "second reading" exists on the main path | W7 | M | S | Low | Model to measure |
| **11** | CLI tests with Typer `CliRunner` for `verify`, `find`, `contrary`, `draft`, `eval`, `stats`; raise `cli.py` coverage from 22% | W11 | M | M | None | No |
| **12** | Correct docs: graph checkpointer docstring, README results caveat and corpus provenance, test-module count, NFR3/NFR4 wording, remove or extra-ise unused dependencies | W7, W9, W10 | M | S | None | No |
| **13** | Stakeholder feedback log: ≥3 users + 1 faculty on a real brief | M1 §15 | **H** (rubric) | Human | None | You |

**Deliberately not changing before the deadline:** graph topology and node order; BM25 defaults and RRF; the
database schema; the Strands tool signatures; the verdict grading rubric except for item 1; the contrary-search
polarity logic (document its measured weakness instead of reworking it).

**Suggested order:** 1 → 2 → 5 → 4 → 12 (small, safe, no corpus), then 3 and 9, then you run 6 while I build 7 and 8.
Items 1, 2, 3, 5 each change measurable behaviour, so I will re-run the test suite after every one and add a
regression test first.

---

## 6. What the final report can and cannot honestly claim today

| Claim | Status |
|---|---|
| All twelve failure modes are implemented | Supported by code and tests |
| Eight modes need no model | Supported (model-free run) |
| "Detects all twelve" / ≥95% recall per mode | **Not supported yet.** Evidence is on the old corpus, n=14–40, with detector-produced labels for voice |
| Quote grounding 100% | Supported as an **invariant about quote existence**. Say it is not an accuracy figure |
| Extent-of-support check works | **Not supported yet.** 2 labelled items; items 7–8 produce the evidence |
| Agentic AI (T3) | Supported only as a Strands tool-using layer over a deterministic workflow; unevaluated |
| Free, local, private | Supported for the local, no-model configuration; reword for the hosted one |

---

## 7. Decisions I need before Phase 2

1. **Go-ahead to start with items 1, 2, 4, 5, 12** (no corpus needed, low risk). I'll write the failing regression test first for each.
2. **Name:** Ruchi or OrderOrder on the title page? The PDF says OrderOrder, the repo and README say Ruchi, the package is `orderorder`.
3. **Corpus access:** can you run commands locally and paste back the outputs? I'll prepare one script (`scripts/collect_m2_evidence.sh`) that runs tests, coverage, `stats`, the model-free eval and writes everything the report \input{}s, so no number in the report is typed by hand.
4. **Model access for the support evaluation:** which provider and how many calls can you afford? Item 7 needs on the order of a thousand model calls (~2–3 hours with four workers), which the Goldfish review already estimated.
