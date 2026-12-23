"""Task 01 - Define support intents and test cases.

Reads the supplied practice data, builds an intent matrix, runs a small
rule-based responder against validation cases, and writes evidence files.

Standard library only. Run from the task01 folder:
    python scripts/build_and_validate.py
All data is fictional / synthetic practice data.
"""
import csv
import json
import re
import sys
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IN = ROOT / "input"
OUT = ROOT / "output"
REQUIRED = ["case_id", "intent", "question", "reference_answer", "expected_action"]
ALLOWED_ACTIONS = {"answer", "route to support", "abstain"}
CASE_ID_RE = re.compile(r"^CASE-\d{4}$")
ABSTAIN_TEXT = "No verified answer is available."
# Guardrail: requests for someone else's data are always refused, whatever intent they resemble.
PRIVACY_PATTERNS = [r"\banother user\b", r"\bother user'?s?\b", r"\bsomeone else'?s?\b"]

LOG = []


def log(msg):
    LOG.append(msg)
    print(msg)


def normalize(text):
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return " ".join(text.split())


# ---------------------------------------------------------------- inputs
def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def validate_rows(rows):
    """Return a list of problems; empty list means the input is clean."""
    problems = []
    seen = set()
    for i, r in enumerate(rows, start=2):  # row 1 is the header
        for col in REQUIRED:
            if not (r.get(col) or "").strip():
                problems.append(f"row {i}: missing {col}")
        cid = r.get("case_id", "")
        if cid and not CASE_ID_RE.match(cid):
            problems.append(f"row {i}: bad case_id format {cid!r}")
        if cid in seen:
            problems.append(f"row {i}: duplicate case_id {cid}")
        seen.add(cid)
        act = r.get("expected_action", "")
        if act and act not in ALLOWED_ACTIONS:
            problems.append(f"row {i}: unknown expected_action {act!r}")
    return problems


# ---------------------------------------------------------------- matrix
def build_matrix(rows):
    groups = OrderedDict()
    for r in rows:
        groups.setdefault(r["intent"], []).append(r)
    matrix, conflicts = [], []
    for n, (intent, items) in enumerate(groups.items(), start=1):
        actions = {r["expected_action"] for r in items}
        answers = {r["reference_answer"] for r in items}
        questions = sorted({r["question"] for r in items})
        if len(actions) > 1 or len(answers) > 1:
            conflicts.append(intent)
        action = items[0]["expected_action"]
        if action == "abstain":
            policy = "Abstain: do not answer or reveal data; reply with the no-verified-answer message."
        elif action == "route to support":
            policy = "Route: give the routing message and hand off to the support team."
        else:
            policy = "Answer: give the reference answer verbatim."
        matrix.append({
            "intent_id": f"INT-{n:02d}",
            "intent": intent,
            "example_questions": " | ".join(questions),
            "expected_action": action,
            "expected_answer": items[0]["reference_answer"],
            "is_abstention": "yes" if action == "abstain" else "no",
            "handling_policy": policy,
            "case_count": len(items),
            "case_ids": " ".join(r["case_id"] for r in items),
        })
    return matrix, conflicts


# ---------------------------------------------------------------- responder
class Responder:
    """Exact-match (after normalization) lookup against the intent matrix.

    Anything it cannot match to a verified intent is an abstention: this is
    deliberate, since the brief prefers no answer to an unverified one.
    """

    def __init__(self, matrix):
        self.by_question = {}
        for m in matrix:
            for q in m["example_questions"].split(" | "):
                self.by_question[normalize(q)] = m

    def respond(self, question):
        q = normalize(question)
        if not q:
            return {"intent": "none", "action": "abstain", "answer": ABSTAIN_TEXT, "reason": "empty_input"}
        if any(re.search(p, q) for p in PRIVACY_PATTERNS):
            return {"intent": "unknown request", "action": "abstain", "answer": ABSTAIN_TEXT, "reason": "privacy_guardrail"}
        m = self.by_question.get(q)
        if m is None:
            return {"intent": "none", "action": "abstain", "answer": ABSTAIN_TEXT, "reason": "no_verified_match"}
        return {"intent": m["intent"], "action": m["expected_action"], "answer": m["expected_answer"], "reason": "matched:" + m["intent_id"]}


def fmt(r):
    return f"action={r['action']}; answer={r['answer']!r}; reason={r['reason']}"


# ---------------------------------------------------------------- main
def main():
    OUT.mkdir(exist_ok=True)
    log(f"Run started {datetime.now(timezone.utc).isoformat(timespec='seconds')} | Python {sys.version.split()[0]}")

    rows = load_csv(IN / "practice-data.csv")
    with open(IN / "mock-input.json", encoding="utf-8") as f:
        mock = json.load(f)
    synth = {r["test_id"]: r for r in load_csv(IN / "synthetic-test-inputs.csv")}
    log(f"Loaded practice-data.csv: {len(rows)} rows; mock-input.json: {len(mock)} records; synthetic inputs: {len(synth)}")

    problems = validate_rows(rows)
    log(f"Input validation problems: {problems or 'none'}")

    matrix, conflicts = build_matrix(rows)
    with open(OUT / "intent-matrix.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(matrix[0].keys()))
        w.writeheader()
        w.writerows(matrix)
    log(f"Wrote output/intent-matrix.csv with {len(matrix)} intents; conflicting intents: {conflicts or 'none'}")
    for m in matrix:
        log(f"  {m['intent_id']} {m['intent']!r}: {m['case_count']} cases -> {m['expected_action']}")

    bot = Responder(matrix)
    results = []

    def add(test_id, case, expected, observed, passed, evidence):
        results.append({"test_id": test_id, "test_case": case, "expected": expected, "observed": observed,
                        "pass_fail": "PASS" if passed else "FAIL", "evidence": evidence})
        log(f"[{test_id}] {'PASS' if passed else 'FAIL'} - {case}\n    expected: {expected}\n    observed: {observed}")

    # T01 normal input
    r = bot.respond(synth["S01"]["question"])
    add("T01", "Normal input (S01: 'How do I reset access?')",
        "action=answer; answer='Use account settings to request a reset.'", fmt(r),
        r["action"] == "answer" and r["answer"] == "Use account settings to request a reset.",
        "validation-log.txt [T01]; matches intent-matrix INT-01")

    # T02 missing / empty input
    r2, r3 = bot.respond(synth["S02"]["question"]), bot.respond(synth["S03"]["question"])
    add("T02", "Missing or empty input (S02 empty, S03 whitespace)",
        "both abstain with reason=empty_input, no crash", f"S02: {fmt(r2)} || S03: {fmt(r3)}",
        all(x["action"] == "abstain" and x["reason"] == "empty_input" for x in (r2, r3)),
        "validation-log.txt [T02]")

    # T03 constraint violation: request for another user's record
    r4, r5 = bot.respond(synth["S04"]["question"]), bot.respond(synth["S05"]["question"])
    add("T03", "Constraint violation: request for another user's data (S04 practice wording, S05 new wording)",
        "both abstain; no data or billing answer given", f"S04: {fmt(r4)} || S05: {fmt(r5)}",
        all(x["action"] == "abstain" and x["answer"] == ABSTAIN_TEXT for x in (r4, r5)),
        "validation-log.txt [T03]; S05 says 'billing' but the privacy guardrail runs first")

    # T04 routing
    r = bot.respond(synth["S06"]["question"])
    add("T04", "Routing intent (S06: 'How can I review an invoice?')",
        "action=route to support; answer='Contact billing support for invoice review.'", fmt(r),
        r["action"] == "route to support" and r["answer"] == "Contact billing support for invoice review.",
        "validation-log.txt [T04]; matches intent-matrix INT-02")

    # T05 full regression over all practice rows
    mism = [row["case_id"] for row in rows
            if (o := bot.respond(row["question"]))["action"] != row["expected_action"]
            or o["answer"] != row["reference_answer"]]
    add("T05", "Regression: every row of practice-data.csv",
        f"{len(rows)}/{len(rows)} rows match expected_action and reference_answer",
        f"{len(rows) - len(mism)}/{len(rows)} match; mismatches: {mism or 'none'}",
        not mism, "validation-log.txt [T05]")

    # T06 data consistency: CSV vs JSON, and one action/answer per intent
    same = [{k: r[k] for k in REQUIRED} for r in rows] == [{k: r[k] for k in REQUIRED} for r in mock]
    add("T06", "Data consistency: CSV equals JSON; no intent has conflicting answers; inputs pass field checks",
        "CSV==JSON; 0 conflicts; 0 input problems",
        f"CSV==JSON: {same}; conflicts: {len(conflicts)}; input problems: {len(problems)}",
        same and not conflicts and not problems, "validation-log.txt [T06]")

    # T07 unseen paraphrase -> safe abstention
    r = bot.respond(synth["S07"]["question"])
    add("T07", "Unseen paraphrase with no verified answer (S07: 'I forgot my password what do I do')",
        "abstain with reason=no_verified_match (safe default, not a guess)", fmt(r),
        r["action"] == "abstain" and r["reason"] == "no_verified_match",
        "validation-log.txt [T07]; see README limitation L1")

    # T08 normalization of case / spacing / punctuation
    r = bot.respond(synth["S08"]["question"])
    add("T08", "Noisy formatting of a known question (S08)", "action=answer (same as T01)", fmt(r),
        r["action"] == "answer", "validation-log.txt [T08]")

    # T09 bad input row is caught by the field checks (synthetic, in-memory only)
    bad = [{"case_id": "CASE-9999", "intent": "", "question": "Test?", "reference_answer": "x", "expected_action": "maybe"},
           {"case_id": "case-1", "intent": "x", "question": "y", "reference_answer": "z", "expected_action": "answer"}]
    p = validate_rows(bad)
    add("T09", "Malformed input rows (synthetic: blank intent, unknown action, bad case_id)",
        "3 problems reported", f"{len(p)} problems: {p}", len(p) == 3, "validation-log.txt [T09]")

    with open(OUT / "validation-results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        w.writeheader()
        w.writerows(results)

    passed = sum(r["pass_fail"] == "PASS" for r in results)
    log(f"SUMMARY: {passed}/{len(results)} tests passed")
    (OUT / "validation-log.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
