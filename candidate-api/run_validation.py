#!/usr/bin/env python3
"""Runs validation cases against the API; PASS/FAIL is computed from observed responses.
Writes evidence/validation_report.md, evidence/api_transcript.json, output/load_report.json (SYNTHETIC data)."""
import json, os, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent; os.chdir(ROOT)
tmp = tempfile.mkdtemp()
os.environ.update(CANDIDATE_DB=f"{tmp}/v.db", SEED_FILE=str(ROOT / "data/synthetic-sample.csv"), OUTPUT_DIR=str(ROOT / "output"))
from fastapi.testclient import TestClient
from app.main import app

log, rows = [], []
def call(c, method, url, **kw):
    r = c.request(method, url, **kw); body = r.json()
    log.append({"request": f"{method} {url}", "body_sent": kw.get("json") or kw.get("params"), "status": r.status_code, "response": body})
    return r.status_code, body
def short(b): return json.dumps(b)[:110].replace("|", "/")

with TestClient(app) as c:
    s, b = call(c, "POST", "/candidates", json={"name": "Val Synthetic", "email": "val@example.com", "screening_score": 80})
    cid = b.get("id"); rows.append(("V1", "Create valid candidate", "201 + APPLIED", f"{s} + {b.get('status')}", f"POST /candidates -> {short(b)}"))
    s, b = call(c, "POST", "/candidates", json={"name": "X", "email": "bad"})
    rows.append(("V2", "Create with invalid email", "422", str(s), f"POST /candidates (email=bad) -> {s}"))
    s, b = call(c, "POST", "/candidates", json={"name": "Dup", "email": "VAL@example.com"})
    rows.append(("V3", "Create with duplicate email", "409", str(s), f"-> {s} {short(b)}"))
    s, b = call(c, "GET", "/candidates")
    rows.append(("V4", "List all (8 seeded + 1 created)", "total=9", f"total={b['total']}", f"GET /candidates -> total {b['total']}, {len(b['items'])} items"))
    s, b = call(c, "GET", "/candidates", params={"status": "APPLIED"})
    ok = all(i["status"] == "APPLIED" for i in b["items"])
    rows.append(("V5", "Filter list by status=APPLIED", "only APPLIED rows", "only APPLIED rows" if ok else "mixed rows", f"{b['total']} rows, statuses={sorted({i['status'] for i in b['items']})}"))
    s, b = call(c, "GET", f"/candidates/{cid}/status")
    rows.append(("V6", "Get status of existing candidate", "200 + APPLIED", f"{s} + {b.get('status')}", f"GET /candidates/{cid}/status -> {short({k: b[k] for k in ('status','candidate_view','recruiter_view')})}"))
    s, b = call(c, "GET", "/candidates/9999/status")
    rows.append(("V7", "Status of unknown id", "404", str(s), f"-> {s} {short(b)}"))
    s, b = call(c, "PATCH", f"/candidates/{cid}/status", json={"to": "SCREENING"})
    rows.append(("V8", "Recruiter moves APPLIED->SCREENING", "200 + SCREENING", f"{s} + {b.get('status')}", f"history entries={len(b.get('history', []))}"))
    s, b = call(c, "PATCH", f"/candidates/{cid}/status", json={"to": "OFFER"})
    rows.append(("V9", "Illegal jump SCREENING->OFFER", "409", str(s), f"-> {s} {short(b)}"))
    s, b = call(c, "PATCH", f"/candidates/{cid}/status", json={"to": "SHORTLISTED", "actor": "candidate"})
    rows.append(("V10", "Candidate tries recruiter-only move", "403", str(s), f"-> {s} {short(b)}"))
    _, nb = call(c, "POST", "/candidates", json={"name": "Low Synthetic", "email": "low@example.com", "screening_score": 40})
    call(c, "PATCH", f"/candidates/{nb['id']}/status", json={"to": "SCREENING"})
    s, b = call(c, "PATCH", f"/candidates/{nb['id']}/status", json={"to": "SHORTLISTED"})
    rows.append(("V11", "Shortlist with score 40 (<60)", "422", str(s), f"-> {s} {short(b)}"))
rep = json.load(open(ROOT / "output/load_report.json"))
rows.append(("V12", "Loader skips invalid CSV rows", "8 loaded, 2 skipped", f"{rep['loaded']} loaded, {rep['skipped']} skipped", f"output/load_report.json reasons={[x['reason'] for x in rep['skipped_rows']]}"))

md = ["# Validation report (SYNTHETIC data)\n", "| ID | Case | Expected | Observed | Evidence | Result |", "|---|---|---|---|---|---|"]
allok = True
for i, d, e, o, ev in rows:
    res = "PASS" if e == o else "FAIL"; allok &= res == "PASS"
    md.append(f"| {i} | {d} | {e} | {o} | {ev} | **{res}** |"); print(f"{i:<4}{res}  expected={e!r} observed={o!r}")
(ROOT / "evidence/validation_report.md").write_text("\n".join(md) + "\n")
(ROOT / "evidence/api_transcript.json").write_text(json.dumps(log, indent=2))
raise SystemExit(0 if allok else 1)
