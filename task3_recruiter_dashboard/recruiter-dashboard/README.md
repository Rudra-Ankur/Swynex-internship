# Recruiter Dashboard (SIMULATED) – Task 3
Status filters + recruiter review screen, integrated with the Task 2 candidate API (same FastAPI app).
**All data is synthetic** (`example.com` emails, no real people, no credentials).

## Tools
Python 3.9+, FastAPI, Uvicorn, SQLite (stdlib), plain HTML/CSS/JS (no frameworks, no CDN), pytest.
Optional for UI checks: Node.js 18+ and jsdom.

## Run
```
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open **http://127.0.0.1:8000/** (redirects to `/dashboard`). API docs: `/docs`.

## Using the dashboard
- **Status filters:** chips for All + 8 statuses, each with a live count (from `GET /stats`). Click to filter.
- **Search:** name or email. **Clear filters** resets. Pagination: 10 per page.
- **Review screen:** click *Review* on a row → details, recruiter/candidate views, scores, full history, and the moves a recruiter is allowed to make. Rejecting requires a reason. API rule errors (403/409/422) are shown in the panel.
- **Export CSV:** downloads the current filtered view (formula-safe).

## Original-to-output workflow
```
practice-data.csv ─► loader (normalise + validate) ─► SQLite ─► API (/candidates, /stats, PATCH status) ─► Dashboard ─► Export CSV
                        └─► output/load_report.json (loaded/skipped + reasons)
```
Input: `data/practice-data.csv` if present, else `data/synthetic-sample.csv` (**SYNTHETIC**, 10 rows: 8 valid, 2 invalid on purpose).
Header mapping is in `app/loader.py` (`ALIASES`). Outputs: `output/load_report.json`, dashboard views, exported `candidates_*.csv`.

## API additions for Task 3
`GET /stats` (counts per status) · `GET /candidates?q=` (search) · `GET /candidates/{id}` (review data) · `GET /dashboard`.
Existing: `POST /candidates`, `GET /candidates?status=`, `GET|PATCH /candidates/{id}/status`.

## Validation (evidence/)
```
python -m pytest -v                          # 30 API tests          -> evidence/test_log.txt
python run_validation.py                     # 11 API cases          -> evidence/validation_report.md
npm install --prefix ui_validation           # once
python run_ui_validation.py                  # 12 headless UI cases  -> evidence/ui_validation_report.md
```
UI cases load the real page in jsdom against a live server and drive it (filter chips, search, review, move, reject-without-reason, rule error, XSS, CSV). Each report lists expected vs observed vs evidence; PASS/FAIL is computed, not typed.
The UI run uses the synthetic seed for repeatability. Screenshots of the real browser are taken manually (jsdom does not render pixels).

## Assumptions
Pass marks screening ≥ 60 / interview ≥ 70; one recruiter role; actor is self-declared (no login); scores 0–100; email unique.

## Limitations
No authentication/authorization (anyone can act as recruiter); local SQLite; no real-time updates (refresh on action); UI validation is headless DOM, not a real browser; practice-data.csv column mapping is assumed until checked against the real file; search is substring match on name/email only.
