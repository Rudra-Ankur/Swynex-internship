#!/usr/bin/env python3
"""Candidate workflow engine - Recruitment portal (SIMULATED, synthetic data only).
Usage: python workflow.py [--input FILE.json|csv] [--expected FILE.csv] [--out out]"""
import argparse, csv, json, os, re
from datetime import datetime, timezone

RECRUITER, CANDIDATE = "recruiter", "candidate"
ACTIVE = ["APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER"]
FLOW = {"APPLIED": "SCREENING", "SCREENING": "SHORTLISTED", "SHORTLISTED": "INTERVIEW", "INTERVIEW": "OFFER"}

# (from, to) -> actors allowed to perform it   <-- transition permissions
TRANSITIONS = {(a, b): {RECRUITER} for a, b in FLOW.items()}
TRANSITIONS[("OFFER", "HIRED")] = {CANDIDATE}              # candidate accepts offer
for s in ACTIVE:
    TRANSITIONS[(s, "REJECTED")] = {RECRUITER}             # recruiter rejects / rescinds
    TRANSITIONS[(s, "WITHDRAWN")] = {CANDIDATE}            # candidate withdraws / declines

CANDIDATE_VIEW = {"APPLIED": "Submitted", "SCREENING": "Under review", "SHORTLISTED": "Under review",
                  "INTERVIEW": "Interview stage", "OFFER": "Offer received", "HIRED": "Hired",
                  "REJECTED": "Not selected", "WITHDRAWN": "Withdrawn"}
RECRUITER_VIEW = {"APPLIED": "New", "SCREENING": "Screening queue", "SHORTLISTED": "Awaiting interview",
                  "INTERVIEW": "Feedback due", "OFFER": "Offer pending response", "HIRED": "Closed-hired",
                  "REJECTED": "Closed-rejected", "WITHDRAWN": "Closed-withdrawn"}

SCREEN_MIN, INTERVIEW_MIN = 60, 70   # assumed thresholds
ALIASES = {   # assumed field names -> edit if supplied files differ
    "id": ("candidate_id", "id"), "name": ("full_name", "name", "candidate_name"),
    "email": ("email", "email_address"),
    "screening_score": ("screening_score", "resume_score", "score"),
    "interview_score": ("interview_score",), "offer_accepted": ("offer_accepted",),
}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

class WorkflowError(Exception): pass
class IllegalTransition(WorkflowError): pass
class PermissionDenied(WorkflowError): pass
class GuardFailed(WorkflowError): pass

def _num(c, k): return isinstance(c.d.get(k), (int, float))
def g_screen(c): return None if c.d.get("name") and EMAIL.match(str(c.d.get("email", ""))) else "invalid name/email"
def g_short(c): return None if _num(c, "screening_score") and c.d["screening_score"] >= SCREEN_MIN else f"screening_score < {SCREEN_MIN}"
def g_interview(c): return None if _num(c, "interview_score") else "no interview_score"
def g_offer(c): return None if _num(c, "interview_score") and c.d["interview_score"] >= INTERVIEW_MIN else f"interview_score < {INTERVIEW_MIN}"
GUARDS = {"SCREENING": g_screen, "SHORTLISTED": g_short, "INTERVIEW": g_interview, "OFFER": g_offer}

class Candidate:
    def __init__(self, **d):
        self.d, self.status, self.audit, self.pending = d, "APPLIED", [], None
        self._log(None, "APPLIED", CANDIDATE, "application submitted")
    @property
    def id(self): return str(self.d["id"])
    def _log(self, frm, to, actor, note):
        self.audit.append({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "id": self.id, "from": frm, "to": to, "actor": actor, "note": note})
    def move(self, to, reason="", actor=RECRUITER):
        key = (self.status, to)
        if key not in TRANSITIONS:
            raise IllegalTransition(f"{self.id}: illegal {self.status}->{to}")
        if actor not in TRANSITIONS[key]:
            raise PermissionDenied(f"{self.id}: {actor} may not do {self.status}->{to} (allowed: {sorted(TRANSITIONS[key])})")
        if to in ("REJECTED", "WITHDRAWN") and not reason:
            raise GuardFailed(f"{self.id}: reason required for {to}")
        err = GUARDS.get(to, lambda c: None)(self)
        if err: raise GuardFailed(f"{self.id}: {err}")
        self._log(self.status, to, actor, reason); self.status = to

def run(c):
    """Auto-advance as far as data allows (recruiter rules); candidate decisions use the candidate actor."""
    c.pending = None
    if c.status == "APPLIED":
        e = g_screen(c)
        if e: return c.move("REJECTED", e)
        c.move("SCREENING", "profile valid")
    if c.status == "SCREENING":
        if not _num(c, "screening_score"): c.pending = "screening_score"; return
        e = g_short(c)
        c.move("REJECTED", e) if e else c.move("SHORTLISTED", f"score>={SCREEN_MIN}")
    if c.status == "SHORTLISTED":
        if not _num(c, "interview_score"): c.pending = "interview_score"; return
        c.move("INTERVIEW", "interview done")
    if c.status == "INTERVIEW":
        e = g_offer(c)
        c.move("REJECTED", e) if e else c.move("OFFER", f"score>={INTERVIEW_MIN}")
    if c.status == "OFFER":
        a = c.d.get("offer_accepted")
        if a is None: c.pending = "offer_accepted"; return
        c.move("HIRED", "offer accepted", CANDIDATE) if a else c.move("WITHDRAWN", "offer declined", CANDIDATE)

def norm(row, i):
    low = {str(k).strip().lower(): v for k, v in row.items()}
    out = {}
    for canon, names in ALIASES.items():
        for n in names:
            if low.get(n) not in (None, ""): out[canon] = low[n]; break
    for k in ("screening_score", "interview_score"):
        if k in out:
            try: out[k] = float(out[k])
            except (TypeError, ValueError): out.pop(k)
    if "offer_accepted" in out:
        out["offer_accepted"] = str(out["offer_accepted"]).strip().lower() in ("true", "yes", "y", "1", "accepted")
    out.setdefault("id", f"ROW{i+1}")
    return out

def load(path):
    if path.endswith(".json"):
        data = json.load(open(path, encoding="utf-8"))
        if isinstance(data, dict): data = next((v for v in data.values() if isinstance(v, list)), [data])
    else:
        data = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    return [norm(r, i) for i, r in enumerate(data)]

def process(recs):
    cands = [Candidate(**r) for r in recs]
    for c in cands:
        try: run(c)
        except WorkflowError as e: c.pending = f"ERROR {e}"
    return cands

def write_outputs(cands, out):
    os.makedirs(out, exist_ok=True)
    with open(f"{out}/results.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["id", "status", "candidate_view", "recruiter_view", "pending", "last_note"])
        for c in cands:
            w.writerow([c.id, c.status, CANDIDATE_VIEW[c.status], RECRUITER_VIEW[c.status], c.pending or "", c.audit[-1]["note"]])
    with open(f"{out}/audit.jsonl", "w") as f:
        for c in cands:
            for e in c.audit: f.write(json.dumps(e) + "\n")

def export_workflow(path="workflow.json"):
    json.dump({"states": ACTIVE + ["HIRED", "REJECTED", "WITHDRAWN"], "terminal": ["HIRED", "REJECTED", "WITHDRAWN"],
               "transitions": [{"from": a, "to": b, "actors": sorted(x)} for (a, b), x in TRANSITIONS.items()],
               "candidate_view": CANDIDATE_VIEW, "recruiter_view": RECRUITER_VIEW,
               "thresholds": {"screening_min": SCREEN_MIN, "interview_min": INTERVIEW_MIN}}, open(path, "w"), indent=2)

def compare(results, path):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    low = lambda r: {k.strip().lower(): v for k, v in r.items()}
    idk = next(k for k in low(rows[0]) if k in ("candidate_id", "id"))
    stk = next(k for k in low(rows[0]) if k in ("expected_status", "final_status", "status", "expected"))
    exp = {low(r)[idk]: low(r)[stk].strip().upper() for r in rows}
    bad = [(i, exp[i], results.get(i)) for i in exp if exp[i] != results.get(i)]
    print(f"\nVALIDATION vs {path}: {len(exp)-len(bad)}/{len(exp)} match")
    for b in bad: print("  MISMATCH id=%s expected=%s got=%s" % b)
    return not bad

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/sample_input.json"); ap.add_argument("--expected"); ap.add_argument("--out", default="out")
    a = ap.parse_args()
    cands = process(load(a.input)); write_outputs(cands, a.out); export_workflow()
    print(f"INPUT: {a.input}  ->  OUTPUT: {a.out}/results.csv, {a.out}/audit.jsonl")
    print(f"{'ID':<6}{'STATUS':<13}{'PENDING':<18}PATH")
    for c in cands: print(f"{c.id:<6}{c.status:<13}{(c.pending or '-'):<18}" + " > ".join(e['to'] for e in c.audit))
    if a.expected: compare({c.id: c.status for c in cands}, a.expected)

if __name__ == "__main__": main()
