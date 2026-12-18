#!/usr/bin/env python3
"""QA suite (SYNTHETIC data). Expected results come from the SPEC below (written independently of app code);
observed results come from real API calls. Writes evidence/QA_REPORT.md, transition_matrix.csv, access_matrix.csv."""
import csv, itertools, json, os, platform, re, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parent; os.chdir(ROOT)
RT = "qa-recruiter-token-0001"   # QA-only value, not a real credential
os.environ.update(CANDIDATE_DB=os.path.join(tempfile.mkdtemp(), "qa.db"), RECRUITER_TOKEN=RT,
                  SEED_FILE=str(ROOT / "data/synthetic-sample.csv"), OUTPUT_DIR=tempfile.mkdtemp())
from fastapi.testclient import TestClient
from app.main import app

STATES = ["APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER", "HIRED", "REJECTED", "WITHDRAWN"]
# ---- SPEC: who may perform which transition (everything else is illegal)
SPEC = {("APPLIED", "SCREENING"): "recruiter", ("SCREENING", "SHORTLISTED"): "recruiter", ("SHORTLISTED", "INTERVIEW"): "recruiter",
        ("INTERVIEW", "OFFER"): "recruiter", ("OFFER", "HIRED"): "candidate"}
for s in STATES[:5]: SPEC[(s, "REJECTED")] = "recruiter"; SPEC[(s, "WITHDRAWN")] = "candidate"
def expected_code(frm, to, role): return 409 if (frm, to) not in SPEC else (200 if SPEC[(frm, to)] == role else 403)

H = lambda t: {"Authorization": f"Bearer {t}"}; R = H(RT); n = itertools.count(1)
def mk(c, **k):
    r = c.post("/candidates", json={"name": "QA Synthetic", "email": f"qa{next(n)}@example.com", **k}, headers=R); assert r.status_code == 201; return r.json()
def patch(c, cid, to, tok, **k): return c.patch(f"/candidates/{cid}/status", json={"to": to, "reason": "QA", **k}, headers=H(tok) if tok else {})
def at_state(c, state):
    x = mk(c, screening_score=80, interview_score=90); cid, ct = x["id"], x["access_token"]
    path = {"APPLIED": [], "SCREENING": ["SCREENING"], "SHORTLISTED": ["SCREENING", "SHORTLISTED"], "INTERVIEW": ["SCREENING", "SHORTLISTED", "INTERVIEW"],
            "OFFER": ["SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER"], "HIRED": ["SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER"], "REJECTED": ["REJECTED"], "WITHDRAWN": []}[state]
    for to in path: assert patch(c, cid, to, RT).status_code == 200
    if state == "HIRED": assert patch(c, cid, "HIRED", ct).status_code == 200
    if state == "WITHDRAWN": assert patch(c, cid, "WITHDRAWN", ct).status_code == 200
    return cid, ct
def state_of(c, cid): return c.get(f"/candidates/{cid}/status", headers=R).json()["status"]

with TestClient(app) as c:
    # ===== A. exhaustive transition matrix: 8 x 8 states x 2 roles = 128 checks
    tm = []
    for frm in STATES:
        for to in STATES:
            for role in ("recruiter", "candidate"):
                cid, ct = at_state(c, frm); tok = RT if role == "recruiter" else ct
                code = patch(c, cid, to, tok).status_code; final = state_of(c, cid)
                exp = expected_code(frm, to, role); expf = to if exp == 200 else frm
                tm.append((frm, to, role, f"{exp}, state={expf}", f"{code}, state={final}"))
    with open("evidence/transition_matrix.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["from", "to", "actor", "expected", "observed", "result"])
        for r in tm: w.writerow([*r, "PASS" if r[3] == r[4] else "FAIL"])

    # ===== B. access-control matrix (endpoint x identity)
    am = []; IDS = ["anonymous", "invalid token", "applicant (own record)", "applicant (other's record)", "recruiter"]
    def tokens():
        a, b = mk(c), mk(c); return {"anonymous": None, "invalid token": "not-a-real-token", "applicant (own record)": a["access_token"],
                                      "applicant (other's record)": b["access_token"], "recruiter": RT}, a["id"]
    def run(label, call, exp):
        for ident, e in zip(IDS, exp):
            toks, aid = tokens(); code = call(toks[ident], aid).status_code
            am.append((label, ident, str(e), str(code)))
    hd = lambda t: H(t) if t else {}
    run("GET /health", lambda t, a: c.get("/health", headers=hd(t)) if t != "not-a-real-token" else c.get("/health"), [200] * 5)
    run("GET /dashboard (page only)", lambda t, a: c.get("/dashboard", headers=hd(t)), [200] * 5)
    run("POST /candidates (apply)", lambda t, a: c.post("/candidates", json={"name": "Q", "email": f"qa{next(n)}@example.com"}, headers=hd(t)), [201, 401, 201, 201, 201])
    run("GET /candidates (list)", lambda t, a: c.get("/candidates", headers=hd(t)), [401, 401, 403, 403, 200])
    run("GET /stats", lambda t, a: c.get("/stats", headers=hd(t)), [401, 401, 403, 403, 200])
    run("GET /candidates/{id}", lambda t, a: c.get(f"/candidates/{a}", headers=hd(t)), [401, 401, 403, 403, 200])
    run("GET /candidates/{id}/status", lambda t, a: c.get(f"/candidates/{a}/status", headers=hd(t)), [401, 401, 200, 403, 200])
    run("PATCH status -> REJECTED", lambda t, a: patch(c, a, "REJECTED", t), [401, 401, 403, 403, 200])
    run("PATCH status -> WITHDRAWN", lambda t, a: patch(c, a, "WITHDRAWN", t), [401, 401, 200, 403, 403])
    with open("evidence/access_matrix.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["endpoint", "identity", "expected", "observed", "result"])
        for r in am: w.writerow([*r, "PASS" if r[2] == r[3] else "FAIL"])

    # ===== C. targeted security / robustness cases
    sc = []; total0 = c.get("/stats", headers=R).json()["total"]
    def add(i, desc, exp, obs, ev): sc.append((i, desc, exp, obs, ev))
    a = mk(c, screening_score=80); move = patch(c, a["id"], "SCREENING", RT)
    r = c.patch(f"/candidates/{a['id']}/status", json={"to": "SHORTLISTED", "actor": "recruiter"}, headers=H(a["access_token"]))
    add("S1", "Applicant claims actor=recruiter in request body", "403, state SCREENING", f"{r.status_code}, state {state_of(c, a['id'])}", f"PATCH {{to:SHORTLISTED, actor:recruiter}} with applicant token -> {r.json()['detail']}")
    r = c.post("/candidates", json={"name": "Cheat", "email": "cheat@example.com", "screening_score": 100})
    add("S2", "Anonymous applicant sets own screening_score=100", "403, no record created", f"{r.status_code}, {'no record created' if c.get('/candidates', params={'q': 'cheat@'}, headers=R).json()['total'] == 0 else 'RECORD CREATED'}", str(r.json()))
    b = mk(c); r = patch(c, b["id"], "WITHDRAWN", b["access_token"], screening_score=100)
    add("S3", "Applicant sends scores in a status change", "403", str(r.status_code), str(r.json()))
    blob = " ".join(c.get(u, headers=R).text for u in ("/candidates", f"/candidates/{b['id']}", f"/candidates/{b['id']}/status")).lower()
    add("S4", "No token or token_hash in any read response", "none found", "none found" if "token" not in blob else "TOKEN FIELD LEAKED", f"scanned {len(blob)} chars of list/get/status responses")
    r = c.get("/candidates", params={"q": "' OR '1'='1"}, headers=R)
    add("S5", "SQL-injection style search string", "0 rows, data intact", f"{r.json()['total']} rows, {'data intact' if c.get('/stats', headers=R).json()['total'] >= total0 else 'DATA CHANGED'}", "q=' OR '1'='1")
    h = c.get("/dashboard").headers; need = {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer"}
    add("S6", "Security headers on dashboard", "nosniff, DENY, no-referrer, CSP", "nosniff, DENY, no-referrer, CSP" if all(h.get(k) == v for k, v in need.items()) and "default-src 'self'" in h.get("content-security-policy", "") else "missing", json.dumps({k: h.get(k) for k in [*need, "content-security-policy"]})[:140])
    page = c.get("/dashboard").text
    add("S7", "Dashboard HTML contains no candidate data before sign-in", "no candidate emails", "no candidate emails" if not re.search(r"[\w.]+@example\.com", page) else "DATA IN PAGE", f"{len(page)} bytes of static HTML")
    r = c.get("/candidates/abc", headers=R); add("S8", "Malformed candidate id", "422", str(r.status_code), "GET /candidates/abc")
    r = c.post("/candidates", json={"name": "x" * 1000, "email": "long@example.com"}); add("S9", "Oversized name (1000 chars)", "422", str(r.status_code), "POST name=1000 chars")
    r = c.get("/candidates", headers={"Authorization": f"Basic {RT}"}); add("S10", "Right secret, wrong auth scheme (Basic)", "401", str(r.status_code), r.json()["detail"])
    r = c.get("/candidates", headers=H(RT[:-1])); add("S11", "Recruiter token with last character removed", "401", str(r.status_code), r.json()["detail"])
    r = c.get("/candidates", params={"status": "NOPE"}, headers=R); add("S12", "Unknown status filter value", "422", str(r.status_code), "GET /candidates?status=NOPE")
    d = mk(c); patch(c, d["id"], "REJECTED", RT); r = patch(c, d["id"], "OFFER", RT)
    add("S13", "Move out of a closed (REJECTED) record", "409, state REJECTED", f"{r.status_code}, state {state_of(c, d['id'])}", r.json()["detail"])

# ===== pytest run
py = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], capture_output=True, text=True)
m = re.search(r"(\d+) passed", py.stdout); pf = re.search(r"(\d+) failed", py.stdout)
pytest_line = f"{m.group(1) if m else 0} passed, {pf.group(1) if pf else 0} failed"

tm_fail = [r for r in tm if r[3] != r[4]]; am_fail = [r for r in am if r[2] != r[3]]; sc_fail = [r for r in sc if r[2] != r[3]]
ok = not (tm_fail or am_fail or sc_fail) and py.returncode == 0
tm_ill = [r for r in tm if r[3].startswith("409")]; tm_perm = [r for r in tm if r[3].startswith("403")]; tm_ok = [r for r in tm if r[3].startswith("200")]
L = ["# QA Report – Recruitment Portal demo (SIMULATED, synthetic data)\n",
     f"- Run: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} · Python {platform.python_version()} · {platform.system()}",
     "- Scope: invalid status transitions and unauthorized access, tested before demo deployment.",
     "- Input: `data/synthetic-sample.csv` (SYNTHETIC). QA credentials are throw-away test values.",
     "- Method: expected results come from a written SPEC (`run_qa.py`, independent of app code); observed results are real API responses; PASS/FAIL is computed.\n",
     f"## Verdict: {'READY FOR DEMO' if ok else 'NOT READY – failures below'}\n",
     "| Suite | Checks | Pass | Fail |", "|---|---|---|---|",
     f"| A. Transition matrix (8 states × 8 targets × 2 actors) | {len(tm)} | {len(tm)-len(tm_fail)} | {len(tm_fail)} |",
     f"| B. Access-control matrix (9 endpoints × 5 identities) | {len(am)} | {len(am)-len(am_fail)} | {len(am_fail)} |",
     f"| C. Targeted security cases | {len(sc)} | {len(sc)-len(sc_fail)} | {len(sc_fail)} |",
     f"| D. Automated tests (pytest) | – | {pytest_line} | |\n",
     "## A. Invalid transitions",
     f"Of {len(tm)} attempts: {len(tm_ok)} legal (expected 200), {len(tm_perm)} right move but wrong actor (expected 403), {len(tm_ill)} illegal move (expected 409). "
     "After every attempt the record's state was re-read: it changed only on 200. Full list: `evidence/transition_matrix.csv`.\n",
     "Examples (expected → observed):", "", "| From → To | Actor | Expected | Observed | Result |", "|---|---|---|---|---|"]
for pick in [("APPLIED", "OFFER", "recruiter"), ("APPLIED", "HIRED", "candidate"), ("SCREENING", "SHORTLISTED", "candidate"), ("OFFER", "HIRED", "recruiter"), ("REJECTED", "SCREENING", "recruiter"), ("HIRED", "WITHDRAWN", "candidate"), ("APPLIED", "SCREENING", "recruiter")]:
    r = next(x for x in tm if x[:3] == pick); L.append(f"| {r[0]} → {r[1]} | {r[2]} | {r[3]} | {r[4]} | **{'PASS' if r[3]==r[4] else 'FAIL'}** |")
L += ["", "## B. Unauthorized access", "Full list: `evidence/access_matrix.csv`.\n", "| Endpoint | Identity | Expected | Observed | Result |", "|---|---|---|---|---|"]
L += [f"| {a_} | {b_} | {e} | {o} | **{'PASS' if e==o else 'FAIL'}** |" for a_, b_, e, o in am]
L += ["", "## C. Targeted security cases", "| ID | Case | Expected | Observed | Evidence | Result |", "|---|---|---|---|---|---|"]
L += [f"| {i} | {d_} | {e} | {o} | {str(ev).replace('|','/')[:150]} | **{'PASS' if e==o else 'FAIL'}** |" for i, d_, e, o, ev in sc]
L += ["", "## Findings fixed before deployment (from review of the Task 2/3 build)",
      "| Finding | Risk | Fix | Covered by |", "|---|---|---|---|",
      "| Actor (recruiter/candidate) was chosen by the caller in the request body | Anyone could act as recruiter | Actor now derived from the bearer token; body field ignored | S1, A, B |",
      "| No authentication on any endpoint | Anyone could read/modify candidate data | Recruiter token + per-applicant access token; 401/403 enforced | B |",
      "| Applicants could submit their own scores | Self-approval past screening | Scores accepted from recruiters only | S2, S3 |",
      "| `SELECT *` would have returned stored token hashes | Credential material in API responses | Explicit column list | S4 |",
      "| Candidate could probe other IDs | Record enumeration | Applicants get 403 for any id but their own | B, pytest |", "",
      "## Not tested / limitations",
      "- No rate limiting or lockout: token guessing is not throttled.", "- Recruiter is one shared token (no per-user accounts, expiry or revocation).",
      "- Dashboard keeps the token in sessionStorage (cleared on tab close/sign-out); acceptable for a local demo, not production.",
      "- Plain HTTP on localhost; a real deployment would need HTTPS.", "- SQLite, single process; no load/performance testing.",
      "- UI behaviour is checked headless (jsdom), not in real browsers.", "- Docker file and optional cloud deploy are provided but were not run in this QA."]
Path("evidence/QA_REPORT.md").write_text("\n".join(L) + "\n")
print(f"A transitions {len(tm)-len(tm_fail)}/{len(tm)} | B access {len(am)-len(am_fail)}/{len(am)} | C security {len(sc)-len(sc_fail)}/{len(sc)} | pytest {pytest_line}")
for r in tm_fail[:5]: print("  FAIL A", r)
for r in am_fail[:5]: print("  FAIL B", r)
for r in sc_fail: print("  FAIL C", r)
print("VERDICT:", "READY FOR DEMO" if ok else "NOT READY"); sys.exit(0 if ok else 1)
