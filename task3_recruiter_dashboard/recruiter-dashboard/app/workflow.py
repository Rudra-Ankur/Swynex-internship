"""Status rules (reused from Task 1): legal moves, who may perform them, guards."""
import re
RECRUITER, CANDIDATE = "recruiter", "candidate"
ACTIVE = ["APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER"]
STATES = ACTIVE + ["HIRED", "REJECTED", "WITHDRAWN"]
FLOW = {"APPLIED": "SCREENING", "SCREENING": "SHORTLISTED", "SHORTLISTED": "INTERVIEW", "INTERVIEW": "OFFER"}
TRANSITIONS = {(a, b): {RECRUITER} for a, b in FLOW.items()}
TRANSITIONS[("OFFER", "HIRED")] = {CANDIDATE}
for s in ACTIVE:
    TRANSITIONS[(s, "REJECTED")] = {RECRUITER}
    TRANSITIONS[(s, "WITHDRAWN")] = {CANDIDATE}
CANDIDATE_VIEW = {"APPLIED": "Submitted", "SCREENING": "Under review", "SHORTLISTED": "Under review",
                  "INTERVIEW": "Interview stage", "OFFER": "Offer received", "HIRED": "Hired",
                  "REJECTED": "Not selected", "WITHDRAWN": "Withdrawn"}
RECRUITER_VIEW = {"APPLIED": "New", "SCREENING": "Screening queue", "SHORTLISTED": "Awaiting interview",
                  "INTERVIEW": "Feedback due", "OFFER": "Offer pending response", "HIRED": "Closed-hired",
                  "REJECTED": "Closed-rejected", "WITHDRAWN": "Closed-withdrawn"}
SCREEN_MIN, INTERVIEW_MIN = 60, 70   # assumed thresholds
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

class WorkflowError(Exception): pass
class IllegalTransition(WorkflowError): pass
class PermissionDenied(WorkflowError): pass
class GuardFailed(WorkflowError): pass

def _ok(v, lo): return isinstance(v, (int, float)) and v >= lo
def guard(row, to):
    if to == "SCREENING" and not (row["name"] and EMAIL.match(row["email"])): return "invalid name/email"
    if to == "SHORTLISTED" and not _ok(row["screening_score"], SCREEN_MIN): return f"screening_score < {SCREEN_MIN}"
    if to == "INTERVIEW" and not isinstance(row["interview_score"], (int, float)): return "no interview_score"
    if to == "OFFER" and not _ok(row["interview_score"], INTERVIEW_MIN): return f"interview_score < {INTERVIEW_MIN}"

def check(row, to, actor, reason):
    key = (row["status"], to)
    if key not in TRANSITIONS: raise IllegalTransition(f"illegal {row['status']}->{to}")
    if actor not in TRANSITIONS[key]:
        raise PermissionDenied(f"{actor} may not do {row['status']}->{to} (allowed: {sorted(TRANSITIONS[key])})")
    if to in ("REJECTED", "WITHDRAWN") and not reason.strip(): raise GuardFailed(f"reason required for {to}")
    err = guard(row, to)
    if err: raise GuardFailed(err)

def allowed_next(status):
    out = {RECRUITER: [], CANDIDATE: []}
    for (a, b), actors in TRANSITIONS.items():
        if a == status:
            for x in actors: out[x].append(b)
    return out
