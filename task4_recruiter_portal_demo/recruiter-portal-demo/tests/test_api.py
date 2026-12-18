import json, sqlite3
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
RT = "test-recruiter-token-1234"          # test-only value, not a real credential
H = lambda t: {"Authorization": f"Bearer {t}"}
R = H(RT)

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CANDIDATE_DB", str(tmp_path / "t.db")); monkeypatch.setenv("RECRUITER_TOKEN", RT)
    monkeypatch.setenv("SEED_FILE", str(ROOT / "data" / "synthetic-sample.csv")); monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    from app.main import app
    with TestClient(app) as c: yield c

def new(client, email="t@example.com", **k):
    r = client.post("/candidates", json={"name": "Test Synthetic", "email": email, **k}, headers=R); assert r.status_code == 201, r.text; return r.json()
def move(client, cid, to, token=RT, **k): return client.patch(f"/candidates/{cid}/status", json={"to": to, **k}, headers=H(token))

# ---------- create / validation
def test_create_valid_returns_token_once(client):
    r = client.post("/candidates", json={"name": "Zed Synthetic", "email": "zed@example.com"})
    assert r.status_code == 201 and r.json()["status"] == "APPLIED" and len(r.json()["access_token"]) >= 20
def test_create_invalid_email(client): assert client.post("/candidates", json={"name": "A", "email": "bad"}).status_code == 422
def test_create_blank_name(client): assert client.post("/candidates", json={"name": "  ", "email": "a@b.co"}).status_code == 422
def test_create_name_too_long(client): assert client.post("/candidates", json={"name": "x" * 1000, "email": "a@b.co"}).status_code == 422
def test_create_score_out_of_range(client): assert client.post("/candidates", json={"name": "A", "email": "a@b.co", "screening_score": 150}, headers=R).status_code == 422
def test_create_duplicate_email(client):
    new(client, "dup@example.com"); assert client.post("/candidates", json={"name": "B", "email": "DUP@example.com"}).status_code == 409

# ---------- list / stats / search (recruiter)
def test_seed_and_list(client):
    j = client.get("/candidates", headers=R).json(); assert j["total"] == 8 and len(j["items"]) == 8
def test_filter(client):
    j = client.get("/candidates", params={"status": "APPLIED"}, headers=R).json(); assert j["total"] == 3 and all(i["status"] == "APPLIED" for i in j["items"])
def test_pagination(client): assert len(client.get("/candidates", params={"limit": 2, "offset": 2}, headers=R).json()["items"]) == 2
def test_invalid_status_filter(client): assert client.get("/candidates", params={"status": "NOPE"}, headers=R).status_code == 422
def test_stats(client):
    s = client.get("/stats", headers=R).json(); assert s["total"] == 8 and len(s["by_status"]) == 8 and sum(s["by_status"].values()) == 8
def test_search(client):
    assert client.get("/candidates", params={"q": "ASHA"}, headers=R).json()["total"] == 1
    assert client.get("/candidates", params={"q": "zzzz"}, headers=R).json()["total"] == 0
def test_search_wildcard_literal(client): assert client.get("/candidates", params={"q": "%"}, headers=R).json()["total"] == 0
def test_search_sql_injection_is_inert(client):
    assert client.get("/candidates", params={"q": "' OR '1'='1"}, headers=R).json()["total"] == 0
    assert client.get("/stats", headers=R).json()["total"] == 8
def test_get_one_and_404(client):
    assert client.get("/candidates/1", headers=R).status_code == 200 and client.get("/candidates/9999", headers=R).status_code == 404
def test_malformed_id(client): assert client.get("/candidates/abc", headers=R).status_code == 422

# ---------- status endpoints (recruiter)
def test_status_ok(client):
    c = new(client); j = client.get(f"/candidates/{c['id']}/status", headers=R).json()
    assert j["status"] == "APPLIED" and j["candidate_view"] == "Submitted" and "SCREENING" in j["allowed_next"]["recruiter"]
def test_status_unknown_recruiter_404(client): assert client.get("/candidates/9999/status", headers=R).status_code == 404
def test_patch_legal_and_history(client):
    c = new(client); r = move(client, c["id"], "SCREENING"); assert r.status_code == 200 and len(r.json()["history"]) == 2 and r.json()["history"][-1]["actor"] == "recruiter"
def test_patch_illegal_skip(client): assert move(client, new(client)["id"], "OFFER").status_code == 409
def test_patch_recruiter_cannot_hire(client):
    c = new(client, screening_score=80, interview_score=90)
    for to in ("SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER"): assert move(client, c["id"], to).status_code == 200
    assert move(client, c["id"], "HIRED").status_code == 403
def test_patch_guard_low_score(client):
    c = new(client, screening_score=40); move(client, c["id"], "SCREENING"); assert move(client, c["id"], "SHORTLISTED").status_code == 422
def test_reject_needs_reason(client): assert move(client, new(client)["id"], "REJECTED").status_code == 422
def test_terminal_state(client):
    c = new(client); move(client, c["id"], "REJECTED", reason="x"); assert move(client, c["id"], "SCREENING").status_code == 409

# ---------- unauthorized access
def test_anonymous_blocked_everywhere(client):
    c = new(client)
    for m, u in [("get", "/candidates"), ("get", "/stats"), ("get", "/candidates/1"), ("get", f"/candidates/{c['id']}/status")]:
        r = getattr(client, m)(u); assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer", u
    assert client.patch(f"/candidates/{c['id']}/status", json={"to": "SCREENING"}).status_code == 401
def test_invalid_token_401(client):
    assert client.get("/candidates", headers=H("wrong-token-value")).status_code == 401
    assert client.get("/candidates", headers=H(RT[:-1])).status_code == 401       # near-miss
    assert client.post("/candidates", json={"name": "A", "email": "a@b.co"}, headers=H("wrong")).status_code == 401
def test_non_bearer_scheme_401(client): assert client.get("/candidates", headers={"Authorization": f"Basic {RT}"}).status_code == 401
def test_candidate_token_cannot_use_recruiter_endpoints(client):
    tok = new(client)["access_token"]
    for u in ("/candidates", "/stats", "/candidates/1"): assert client.get(u, headers=H(tok)).status_code == 403, u
def test_candidate_sees_only_own_status(client):
    a, b = new(client, "a@example.com"), new(client, "b@example.com")
    assert client.get(f"/candidates/{a['id']}/status", headers=H(a["access_token"])).status_code == 200
    assert client.get(f"/candidates/{b['id']}/status", headers=H(a["access_token"])).status_code == 403
def test_no_enumeration_for_candidates(client):
    tok = new(client)["access_token"]; assert client.get("/candidates/9999/status", headers=H(tok)).status_code == 403
def test_candidate_cannot_touch_other_record(client):
    a, b = new(client, "a@example.com"), new(client, "b@example.com")
    assert move(client, b["id"], "WITHDRAWN", token=a["access_token"], reason="x").status_code == 403
    assert client.get(f"/candidates/{b['id']}/status", headers=R).json()["status"] == "APPLIED"
def test_candidate_can_withdraw_own(client):
    a = new(client); r = move(client, a["id"], "WITHDRAWN", token=a["access_token"], reason="changed mind")
    assert r.status_code == 200 and r.json()["status"] == "WITHDRAWN" and r.json()["history"][-1]["actor"] == "candidate"
def test_candidate_cannot_do_recruiter_moves(client):
    a = new(client, screening_score=80); move(client, a["id"], "SCREENING")
    assert move(client, a["id"], "SHORTLISTED", token=a["access_token"]).status_code == 403
def test_actor_spoof_in_body_ignored(client):
    a = new(client, screening_score=80); move(client, a["id"], "SCREENING")
    r = client.patch(f"/candidates/{a['id']}/status", json={"to": "SHORTLISTED", "actor": "recruiter"}, headers=H(a["access_token"]))
    assert r.status_code == 403
def test_applicant_cannot_set_own_scores(client):
    assert client.post("/candidates", json={"name": "A", "email": "s@example.com", "screening_score": 99}).status_code == 403
    a = new(client); assert move(client, a["id"], "WITHDRAWN", token=a["access_token"], reason="x", screening_score=99).status_code == 403
def test_tokens_never_leak(client):
    a = new(client); blobs = [client.get(u, headers=R).text for u in ("/candidates", "/candidates/1", f"/candidates/{a['id']}", f"/candidates/{a['id']}/status")]
    assert all("token" not in b.lower() for b in blobs)
def test_security_headers(client):
    r = client.get("/dashboard"); h = r.headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY" and "default-src 'self'" in h["content-security-policy"]
def test_dashboard_page_has_no_data(client):
    r = client.get("/dashboard"); assert r.status_code == 200 and "Recruiter Dashboard" in r.text and "SYNTHETIC" in r.text and "syn@example.com" not in r.text
def test_root_redirects(client): assert client.get("/", follow_redirects=False).headers["location"] == "/dashboard"
def test_health_public(client): assert client.get("/health").json() == {"ok": True, "data": "synthetic"}

# ---------- startup / data
def test_short_recruiter_token_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("CANDIDATE_DB", str(tmp_path / "x.db")); monkeypatch.setenv("RECRUITER_TOKEN", "short")
    from app.main import app
    with pytest.raises(RuntimeError):
        with TestClient(app): pass
def test_generated_token_when_unset(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CANDIDATE_DB", str(tmp_path / "g.db")); monkeypatch.delenv("RECRUITER_TOKEN", raising=False)
    monkeypatch.setenv("SEED_FILE", str(ROOT / "data" / "synthetic-sample.csv")); monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    from app.main import app
    with TestClient(app) as c:
        tok = c.app.state.recruiter_token; assert len(tok) >= 12 and tok in capsys.readouterr().out
        assert c.get("/stats", headers=H(tok)).status_code == 200
def test_old_database_is_migrated(tmp_path, monkeypatch):
    p = tmp_path / "old.db"; con = sqlite3.connect(p)
    con.executescript("CREATE TABLE candidates(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, screening_score REAL, interview_score REAL, status TEXT NOT NULL DEFAULT 'APPLIED', source TEXT NOT NULL, created_at TEXT NOT NULL);"); con.close()
    monkeypatch.setenv("CANDIDATE_DB", str(p)); from app import db; db.init()
    assert "token_hash" in [r[1] for r in sqlite3.connect(p).execute("PRAGMA table_info(candidates)")]
def test_loader_report(client, tmp_path):
    rep = json.load(open(tmp_path / "load_report.json")); assert rep["loaded"] == 8 and rep["skipped"] == 2
