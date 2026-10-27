# Interview protocol: what an advocate actually wants from a citation check

* **Version:** 1.0
* **Date:** 2026-10-28
* **Owner:** ROADMAP WBS 7.2 (three users and one faculty member)
* **Status of this evidence:** formative. Three people are anecdotes, not validation.

## Purpose

The repository can now measure whether the engine catches a broken citation. It cannot tell us
which of the twelve checks a practitioner wants to see first, whether an A–F grade is useful, or
how much review-flagging is tolerable before the tool is abandoned. Only a session with a real
brief answers those.

## Who

Four sessions, 20 minutes each:

1. A student preparing a moot memorial (uses citations to build an argument).
2. An advocate in practice (files briefs; may have been sanctioned or corrected for a citation).
3. A legal researcher or law-clinic volunteer (checks other people's drafts).
4. One faculty member (teaches citation practice; judges student work).

Record: role, years of experience, court level, and whether they have used an AI research tool.
Names are removed from the transcript; consent is recorded in one line at the top.

## The session

1. **Before the tool (3 minutes).** "Show me the last brief or memorial you wrote. How did you
   check the citations in it?" Write down the actual method — a citator, a senior's review, memory,
   nothing.
2. **Run it on their own document (7 minutes).** `orderorder verify --file <their brief>` on a
   redacted copy, or `orderorder web` if they prefer. Ask them to narrate what they expect to see
   before the output appears. Record the first thing they say.
3. **The four questions (8 minutes).**
   * Which of these findings would you act on first, and which would you ignore?
   * Is a grade (A–F) what you want, or would you rather be told what to fix?
   * This tool declined to judge 6 of your 10 citations ("needs review"). What would make that
     acceptable, and what would make you stop using it?
   * If it told you a citation is wrong, what would you need to see to believe it?
4. **Close (2 minutes).** "Would you use this tomorrow? What would have to be true?"

Do not defend the tool. Do not explain a finding the participant finds confusing — write the
confusion down instead; it is the data.

## Coding sheet

Read the four transcripts, then mark each one against these four themes. One line per theme per
participant; a theme with no evidence is written as "none".

| theme | question the evidence answers | example of a datum |
|---|---|---|
| **Expected** | what did they think the tool would do before seeing it? | "I thought it would tell me if the case is still good law" |
| **Surprising** | which finding did they not expect? | "I did not know a quote could be in the wrong paragraph" |
| **First action** | which finding would they fix first? | "the one where the court didn't say it at all" |
| **Abandonment** | what would make them stop using it? | "if it flags everything, I'll stop reading the flags" |

Then one summary line per theme across all four sessions, and one sentence on what the tool
should change as a result.

## What this cannot support

Three practitioners and one teacher do not establish demand, do not measure accuracy, and do not
generalise beyond the four people in the room. The report says "formative" wherever these findings
appear, and never converts them into a percentage.
