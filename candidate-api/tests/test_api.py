import json, os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CANDIDATE_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("SEED_FILE", str(ROOT / "data" / "synthetic-sample.csv"))
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    from app.main import app
    with TestClient(app) as c: yield c

def new(client, email="t@example.com", **k):
    r = client.post("/candidates", json={"name": "Test Synthetic", "email": email, **k}); assert r.status_code == 201; return r.json()["id"]

def test_create_valid(client):
    r = client.post("/candidates", json={"name": "Zed Synthetic", "email": "zed@example.com", "screening_score": 70})
    assert r.status_code == 201 and r.json()["status"] == "APPLIED" and r.json()["source"] == "api"
def test_create_invalid_email(client): assert client.post("/candidates", json={"name": "A", "email": "bad"}).status_code == 422
def test_create_blank_name(client): assert client.post("/candidates", json={"name": "  ", "email": "a@b.co"}).status_code == 422
def test_create_score_out_of_range(client): assert client.post("/candidates", json={"name": "A", "email": "a@b.co", "screening_score": 150}).status_code == 422
def test_create_duplicate_email(client):
    new(client, "dup@example.com"); assert client.post("/candidates", json={"name": "B", "email": "DUP@example.com"}).status_code == 409
def test_seed_report(client):
    r = client.get("/health").json(); assert r["records"] == 8
def test_list_all(client):
    j = client.get("/candidates").json(); assert j["total"] == 8 and len(j["items"]) == 8
def test_list_filter(client):
    j = client.get("/candidates", params={"status": "APPLIED"}).json()
    assert j["total"] == 3 and all(i["status"] == "APPLIED" for i in j["items"])
def test_list_pagination(client):
    j = client.get("/candidates", params={"limit": 2, "offset": 2}).json(); assert len(j["items"]) == 2 and j["total"] == 8
def test_list_invalid_status(client): assert client.get("/candidates", params={"status": "NOPE"}).status_code == 422
def test_status_ok(client):
    cid = new(client); j = client.get(f"/candidates/{cid}/status").json()
    assert j["status"] == "APPLIED" and j["candidate_view"] == "Submitted" and "SCREENING" in j["allowed_next"]["recruiter"]
def test_status_unknown_id(client): assert client.get("/candidates/9999/status").status_code == 404
def test_patch_legal_and_history(client):
    cid = new(client); r = client.patch(f"/candidates/{cid}/status", json={"to": "SCREENING"})
    assert r.status_code == 200 and r.json()["status"] == "SCREENING" and len(r.json()["history"]) == 2
def test_patch_illegal_skip(client):
    cid = new(client); assert client.patch(f"/candidates/{cid}/status", json={"to": "OFFER"}).status_code == 409
def test_patch_wrong_actor(client):
    cid = new(client, screening_score=80); client.patch(f"/candidates/{cid}/status", json={"to": "SCREENING"})
    assert client.patch(f"/candidates/{cid}/status", json={"to": "SHORTLISTED", "actor": "candidate"}).status_code == 403
def test_patch_guard_low_score(client):
    cid = new(client, screening_score=40); client.patch(f"/candidates/{cid}/status", json={"to": "SCREENING"})
    assert client.patch(f"/candidates/{cid}/status", json={"to": "SHORTLISTED"}).status_code == 422
def test_patch_reject_needs_reason(client):
    cid = new(client); assert client.patch(f"/candidates/{cid}/status", json={"to": "REJECTED"}).status_code == 422
def test_terminal_state(client):
    cid = new(client); client.patch(f"/candidates/{cid}/status", json={"to": "REJECTED", "reason": "x"})
    assert client.patch(f"/candidates/{cid}/status", json={"to": "SCREENING"}).status_code == 409
def test_loader_report(client, tmp_path):
    rep = json.load(open(tmp_path / "load_report.json"))
    assert rep["loaded"] == 8 and rep["skipped"] == 2 and {s["reason"] for s in rep["skipped_rows"]} == {"invalid email", "missing name"}
