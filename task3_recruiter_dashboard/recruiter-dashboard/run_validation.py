#!/usr/bin/env python3
"""API-level validation of what the dashboard depends on. PASS/FAIL is computed from observed responses.
Writes evidence/validation_report.md, evidence/api_transcript.json, output/load_report.json (SYNTHETIC data)."""
import json, os, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent; os.chdir(ROOT)
os.environ.update(CANDIDATE_DB=os.path.join(tempfile.mkdtemp(), "v.db"), SEED_FILE=str(ROOT / "data/synthetic-sample.csv"), OUTPUT_DIR=str(ROOT / "output"))
from fastapi.testclient import TestClient
from app.main import app

log, rows = [], []
def call(c, m, url, **kw):
    r = c.request(m, url, **kw)
    try: body = r.json()
    except Exception: body = r.text[:200]
    log.append({"request": f"{m} {url}", "sent": kw.get("json") or kw.get("params"), "status": r.status_code, "response": body}); return r, body
short = lambda b: json.dumps(b)[:110].replace("|", "/")

with TestClient(app) as c:
    r, s = call(c, "GET", "/stats"); by = s["by_status"]
    mism = [k for k in by if call(c, "GET", "/candidates", params={"status": k})[1]["total"] != by[k]]
    rows.append(("A1", "Status filter counts (/stats) equal filtered list totals for all 8 states", "0 mismatches", f"{len(mism)} mismatches", f"/stats={by}"))
    _, b = call(c, "GET", "/candidates", params={"status": "SCREENING"})
    rows.append(("A2", "Filter status=SCREENING returns only SCREENING", "all SCREENING", "all SCREENING" if all(i["status"] == "SCREENING" for i in b["items"]) else "mixed", f"total={b['total']} statuses={sorted({i['status'] for i in b['items']})}"))
    _, b = call(c, "GET", "/candidates", params={"q": "asha"})
    rows.append(("A3", "Search 'asha' finds the matching candidate only", "1 result containing 'asha'", f"{b['total']} result containing 'asha'" if all('asha' in (i['name'] + i['email']).lower() for i in b['items']) else "wrong rows", f"-> {short([i['name'] for i in b['items']])}"))
    _, b = call(c, "GET", "/candidates", params={"q": "zzzz"})
    rows.append(("A4", "Search with no match", "total=0", f"total={b['total']}", "GET /candidates?q=zzzz"))
    r, b = call(c, "GET", "/candidates/1")
    rows.append(("A5", "Review screen data: GET /candidates/1", "200 + id 1", f"{r.status_code} + id {b.get('id')}", short(b)))
    r, b = call(c, "GET", "/candidates/9999")
    rows.append(("A6", "Review of unknown candidate", "404", str(r.status_code), short(b)))
    _, new = call(c, "POST", "/candidates", json={"name": "Dash Synthetic", "email": "dash@example.com"})
    _, before = call(c, "GET", "/stats")
    r, b = call(c, "PATCH", f"/candidates/{new['id']}/status", json={"to": "SCREENING"})
    _, after = call(c, "GET", "/stats"); d = lambda k: after["by_status"][k] - before["by_status"][k]
    rows.append(("A7", "Recruiter move updates dashboard counts", "200, APPLIED -1, SCREENING +1", f"{r.status_code}, APPLIED {d('APPLIED'):+d}, SCREENING {d('SCREENING'):+d}", f"stats before={before['by_status']['APPLIED']}/{before['by_status']['SCREENING']} after={after['by_status']['APPLIED']}/{after['by_status']['SCREENING']}"))
    r, b = call(c, "PATCH", f"/candidates/{new['id']}/status", json={"to": "HIRED", "actor": "recruiter"})
    rows.append(("A8", "Recruiter cannot hire (candidate-only move)", "409", str(r.status_code), short(b)))
    r, _ = call(c, "GET", "/dashboard")
    ok = r.status_code == 200 and "text/html" in r.headers["content-type"] and "Recruiter Dashboard" in r.text and "SYNTHETIC" in r.text
    rows.append(("A9", "/dashboard serves the page, labelled synthetic", "200 html + title + synthetic banner", "200 html + title + synthetic banner" if ok else f"{r.status_code} missing parts", f"content-type={r.headers['content-type']}, {len(r.text)} bytes"))
    r = c.get("/", follow_redirects=False)
    rows.append(("A10", "Root redirects to the dashboard", "redirect to /dashboard", f"redirect to {r.headers.get('location')}" if r.status_code in (302, 307) else str(r.status_code), f"status={r.status_code}"))
rep = json.load(open(ROOT / "output/load_report.json"))
rows.append(("A11", "Loader skips invalid CSV rows and reports why", "8 loaded, 2 skipped", f"{rep['loaded']} loaded, {rep['skipped']} skipped", f"reasons={[x['reason'] for x in rep['skipped_rows']]}"))

md = ["# API validation report (SYNTHETIC data)\n", "| ID | Case | Expected | Observed | Evidence | Result |", "|---|---|---|---|---|---|"]; ok_all = True
for i, dsc, e, o, ev in rows:
    res = "PASS" if e == o else "FAIL"; ok_all &= res == "PASS"
    md.append(f"| {i} | {dsc} | {e} | {o} | {ev.replace('|', '/')} | **{res}** |"); print(f"{i:<4}{res}  expected={e!r} observed={o!r}")
(ROOT / "evidence/validation_report.md").write_text("\n".join(md) + "\n")
(ROOT / "evidence/api_transcript.json").write_text(json.dumps(log, indent=2))
raise SystemExit(0 if ok_all else 1)
