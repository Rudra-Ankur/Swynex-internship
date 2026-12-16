# Recruitment Portal – Candidate API (SIMULATED)
Create / list / status endpoints. **All data is synthetic** (`example.com` emails, no real people, no credentials).

## Tools
Python 3.9+, FastAPI, Uvicorn, SQLite (stdlib), pytest, httpx.

## Setup & run (Windows, VS Code terminal in this folder)
```
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000/docs to try every endpoint. Stop with `Ctrl+C`.
```
python -m pytest -v            # 19 tests
python run_validation.py       # 12 cases -> evidence/validation_report.md
```

## Input
`data/practice-data.csv` (supplied practice input) if present, otherwise `data/synthetic-sample.csv` (**SYNTHETIC**, 10 rows: 8 valid, 2 deliberately invalid).
Header names are mapped in `app/loader.py` (`ALIASES`); edit if the supplied file differs.

## Original-to-output workflow
```
practice-data.csv ──► loader (normalise + validate) ──► SQLite (candidates, status_history) ──► API ──► JSON
                          └─► output/load_report.json (loaded / skipped + reasons)
```
Outputs: `output/load_report.json`, `evidence/api_transcript.json` (real requests/responses), API JSON responses.

## Endpoints
| Method & path | Purpose | Codes |
|---|---|---|
| `POST /candidates` | create (starts APPLIED) | 201, 409 duplicate email, 422 invalid |
| `GET /candidates?status=&limit=&offset=` | list / filter / paginate | 200, 422 bad status |
| `GET /candidates/{id}/status` | status, candidate/recruiter view, allowed next moves, history | 200, 404 |
| `PATCH /candidates/{id}/status` | change status (rules from Task 1) | 200, 403 wrong actor, 404, 409 illegal move, 422 guard failed |
| `GET /health` | liveness + record count | 200 |

Status rules: APPLIED→SCREENING→SHORTLISTED→INTERVIEW→OFFER→HIRED; REJECTED (recruiter) / WITHDRAWN (candidate) from any active state; terminal states are final.

## Validation
`evidence/validation_report.md` (12 cases: expected vs observed vs evidence), `evidence/test_log.txt` (pytest), `evidence/validation_log.txt`, `evidence/api_transcript.json`.

## Assumptions
Pass marks screening ≥ 60, interview ≥ 70; email unique and case-insensitive; scores 0–100; actor is supplied in the request body; invalid CSV rows are skipped and reported, not loaded.

## Limitations
No authentication (actor is self-declared), local SQLite only, no migrations/rate limiting/deployment, single-process. Practice-data.csv column mapping is assumed until checked against the real file.
