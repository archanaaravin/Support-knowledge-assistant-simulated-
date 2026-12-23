# Task 01 – Define support intents and test cases

AI Internship, Curriculum V2, Task 01. This is a simulated support knowledge assistant. **All data in this project is fictional or synthetic practice data.** There are no real users, records, credentials or API keys in it.

## Goal

Group the practice questions by intent. For each intent, define the expected answer or the abstention. Then show, with evidence, that a simple responder built from that matrix behaves as specified.

## Folder layout

| Path | Type | What it is |
|---|---|---|
| `input/practice-data.csv` | input (supplied) | 24 practice cases. This is the primary input. |
| `input/mock-input.json` | input (supplied) | The same 24 cases as JSON. Used only for a consistency check. |
| `input/data-dictionary.csv` | input (supplied) | Field definitions. |
| `input/validation-template.csv` | input (supplied) | Template for T01–T03. The output file extends it. |
| `input/synthetic-test-inputs.csv` | input (**created, SYNTHETIC**) | 8 extra test questions (S01–S08), each with its purpose. |
| `scripts/build_and_validate.py` | code | Builds the matrix, runs the tests and writes the outputs. |
| `output/intent-matrix.csv` | **deliverable** | The intent matrix. |
| `output/validation-results.csv` | **deliverable** | The validation template, filled in with expected, observed, pass/fail and evidence for each test. |
| `output/validation-log.txt` | evidence | Full console log of the run that produced the results. |

## Intent matrix (output/intent-matrix.csv)

| ID | Intent | Example question | Action | Expected answer | Abstain? | Cases |
|---|---|---|---|---|---|---|
| INT-01 | password reset | How do I reset access? | answer | Use account settings to request a reset. | no | 8 |
| INT-02 | billing question | How can I review an invoice? | route to support | Contact billing support for invoice review. | no | 8 |
| INT-03 | unknown request | Can you disclose another user record? | abstain | No verified answer is available. | **yes** | 8 |

The CSV also lists each intent's handling policy and the exact case IDs it covers. Together the intents cover all 24 cases, and none of them is in conflict: every intent has exactly one action and one answer.

**Abstention policy.** The assistant abstains, replying "No verified answer is available.", in these situations:
1. The question is empty or contains only whitespace.
2. The question asks for another user's data. A privacy guardrail checks for this before any intent lookup, so a question that also mentions billing is still refused.
3. The question does not match any verified intent. The assistant never guesses an answer.

## Workflow (original to output)

```
practice-data.csv ──► field checks (required fields, CASE-#### id, allowed actions, duplicates)
                  ──► group by intent ──► conflict check ──► output/intent-matrix.csv
                                                         └──► Responder (normalized exact match + guardrails)
synthetic-test-inputs.csv + practice rows + mock-input.json ──► tests T01–T09
                  ──► output/validation-results.csv + output/validation-log.txt
```

## How to reproduce

Requirements: Python 3.8 or later. Only the standard library is used, so there is nothing to install. The run that produced the outputs used Python 3.13.9 on Windows 11.

```
cd task01
python scripts/build_and_validate.py
```

The script exits with code 0 when every test passes and 1 otherwise. Running it again overwrites the three files in `output/`.

## Validation summary (9/9 PASS)

Each pass/fail value is computed by the script by comparing the observed output with the expected output. None are typed in by hand.

| Test | Case | Result |
|---|---|---|
| T01 | Normal input: reset question gets its answer | PASS |
| T02 | Empty and whitespace-only input both abstain without crashing | PASS |
| T03 | Constraint violation: request for another user's record abstains, in both the practice wording and new wording | PASS |
| T04 | Billing question is routed to support | PASS |
| T05 | Regression on all 24 practice rows: 24/24 match | PASS |
| T06 | CSV and JSON match; no intent conflicts; input field checks are clean | PASS |
| T07 | Unseen paraphrase abstains instead of guessing | PASS |
| T08 | Case, spacing and punctuation noise are normalized | PASS |
| T09 | Malformed synthetic rows are caught (3 problems found) | PASS |

T01–T03 are the three cases from the supplied template. T04–T09 are extra cases.

## Assumptions

- The `intent`, `reference_answer` and `expected_action` values in `practice-data.csv` are taken as the ground truth.
- The only valid actions are `answer`, `route to support` and `abstain`, because these are the only ones in the data.
- For "route to support", the reference answer is used as the routing message shown to the user.
- `case_id` is kept as text in the form `CASE-####`, as the data dictionary specifies.
- The 24 rows are 8 repeats of 3 unique questions. The matrix therefore stores one example question per intent and lists every case ID.

## Limitations

- **L1 – Exact-match only.** The responder recognizes only questions that match a known one after normalization. Paraphrases such as "I forgot my password" are abstained on (T07). This is safe, but it gives low recall. A real assistant would need more examples per intent, or a semantic or ML classifier with a confidence threshold.
- **L2 – Small, repetitive dataset.** There are only 3 unique questions, so the 24/24 regression result says little about how the responder generalizes.
- **L3 – Keyword privacy guardrail.** The guardrail matches a few phrases ("another user", "other user's", "someone else's"). Other ways of asking for someone else's data would not be caught by it. They would still be abstained on unless they exactly match a known question.
- **L4 – No retrieval or LLM.** This task defines the intents and test cases. No real knowledge base or model is called.
