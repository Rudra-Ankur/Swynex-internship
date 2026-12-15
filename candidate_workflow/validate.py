#!/usr/bin/env python3
"""Runs validation cases, computes PASS/FAIL from observed behaviour, writes evidence/validation_report.md"""
import csv, json
from workflow import *

def mk(**k): return Candidate(**{"id": "V", "name": "Syn", "email": "v@example.com", **k})
path = lambda c: ">".join(e["to"] for e in c.audit)
def raises(fn):
    try: fn(); return "NO_ERROR", ""
    except WorkflowError as e: return type(e).__name__, str(e)

def v1():
    c = mk(screening_score=82, interview_score=88, offer_accepted=True); run(c); return c.status, path(c)
def v2():
    c = mk(screening_score=45); run(c); return c.status, f"{path(c)}; reason={c.audit[-1]['note']}"
def v3():
    c = mk(screening_score=80); c.move("SCREENING", "ok"); return raises(lambda: c.move("SHORTLISTED", actor="candidate"))
def v4():
    c = mk(screening_score=80, interview_score=90); run(c); return raises(lambda: c.move("HIRED", actor="recruiter"))
def v5(): return raises(lambda: mk().move("OFFER"))
def v6():
    c = mk(screening_score=1); run(c); return raises(lambda: c.move("SCREENING"))
def v7():
    c = mk(screening_score=80); run(c); return f"{c.status}/{c.pending}", path(c)
def v8():
    c = mk(screening_score=80); run(c); c.move("WITHDRAWN", "changed mind", actor="candidate")
    return f"{c.status}/{c.audit[-1]['actor']}", path(c)
def v9():
    c = mk(screening_score=80, interview_score=90, offer_accepted=False); run(c); return c.status, path(c) + f"; {c.audit[-1]['note']}"
def v10():
    try: import jsonschema
    except ImportError: return "SKIPPED", "pip install jsonschema"
    s = json.load(open("schema.json")); recs = json.load(open("data/sample_input.json"))["candidates"]
    ref = lambda n: {"$ref": f"#/definitions/{n}", "definitions": s["definitions"]}
    for r in recs: jsonschema.validate(r, ref("candidate"))
    ev = [json.loads(l) for l in open("out/audit.jsonl")]
    for e in ev: jsonschema.validate(e, ref("audit_event"))
    return "VALID", f"{len(recs)} input records, {len(ev)} audit events validated"
def v11():
    cands = process(load("data/sample_input.json")); got = {c.id: c.status for c in cands}
    exp = {r["candidate_id"]: r["expected_status"] for r in csv.DictReader(open("data/expected_results.csv"))}
    bad = [k for k in exp if exp[k] != got.get(k)]
    return f"{len(exp)-len(bad)}/{len(exp)} match", "data/sample_input.json vs data/expected_results.csv; mismatches=" + (",".join(bad) or "none")

CASES = [
 ("V1", "Full happy path ends HIRED", "HIRED", v1),
 ("V2", "Screening score 45 (<60) is rejected with reason", "REJECTED", v2),
 ("V3", "Candidate tries to shortlist (recruiter-only)", "PermissionDenied", v3),
 ("V4", "Recruiter tries to mark HIRED (candidate-only)", "PermissionDenied", v4),
 ("V5", "Skip stages APPLIED->OFFER", "IllegalTransition", v5),
 ("V6", "Move out of terminal state REJECTED", "IllegalTransition", v6),
 ("V7", "Missing interview score: wait, don't reject", "SHORTLISTED/interview_score", v7),
 ("V8", "Candidate withdraws while SHORTLISTED", "WITHDRAWN/candidate", v8),
 ("V9", "Candidate declines offer", "WITHDRAWN", v9),
 ("V10", "Input + audit data conform to schema.json", "VALID", v10),
 ("V11", "End-to-end: 8 synthetic candidates vs hand-written expected file", "8/8 match", v11),
]
if __name__ == "__main__":
    write_outputs(process(load("data/sample_input.json")), "out")   # ensure audit exists for V10
    rows, ok = [], True
    for cid, desc, exp, fn in CASES:
        obs, ev = fn(); res = "PASS" if obs == exp else ("SKIPPED" if obs == "SKIPPED" else "FAIL")
        ok &= res != "FAIL"; rows.append((cid, desc, exp, obs, ev, res))
    md = ["# Validation report (SYNTHETIC data)\n", "| ID | Case | Expected | Observed | Evidence | Result |", "|---|---|---|---|---|---|"]
    md += [f"| {a} | {b} | {c} | {d} | {e.replace('|','/')} | **{f}** |" for a, b, c, d, e, f in rows]
    open("evidence/validation_report.md", "w").write("\n".join(md) + "\n")
    for r in rows: print(f"{r[0]:<4}{r[5]:<8}expected={r[2]!r} observed={r[3]!r}\n        evidence: {r[4]}")
    raise SystemExit(0 if ok else 1)
