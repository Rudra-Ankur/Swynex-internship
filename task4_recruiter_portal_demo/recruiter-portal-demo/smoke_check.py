#!/usr/bin/env python3
"""Post-deploy smoke test against a RUNNING server.  Usage: python smoke_check.py http://127.0.0.1:8000 <recruiter-token>"""
import json, sys, urllib.error, urllib.request
BASE, TOKEN = sys.argv[1].rstrip("/"), sys.argv[2]
def call(method, path, body=None, token=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read() or "null") if "json" in r.headers.get("content-type", "") else None
    except urllib.error.HTTPError as e: return e.code, None
results = []
def check(name, got, want): results.append((name, want, got, got == want)); print(f"{'PASS' if got == want else 'FAIL'}  {name}: expected {want}, observed {got}")
check("GET /health", call("GET", "/health")[0], 200)
check("GET /dashboard", call("GET", "/dashboard")[0], 200)
check("GET /candidates without token", call("GET", "/candidates")[0], 401)
s, j = call("GET", "/candidates", token=TOKEN); check("GET /candidates with recruiter token", s, 200); check("seeded records present", bool(j and j["total"] > 0), True)
s, c = call("POST", "/candidates", {"name": "Smoke Synthetic", "email": "smoke@example.com"}); check("POST /candidates (apply)", s, 201)
cid, ctok = (c or {}).get("id"), (c or {}).get("access_token")
check("applicant reads own status", call("GET", f"/candidates/{cid}/status", token=ctok)[0], 200)
check("applicant blocked from recruiter list", call("GET", "/candidates", token=ctok)[0], 403)
check("recruiter moves APPLIED->SCREENING", call("PATCH", f"/candidates/{cid}/status", {"to": "SCREENING"}, TOKEN)[0], 200)
check("illegal jump SCREENING->OFFER", call("PATCH", f"/candidates/{cid}/status", {"to": "OFFER"}, TOKEN)[0], 409)
sys.exit(0 if all(r[3] for r in results) else 1)
