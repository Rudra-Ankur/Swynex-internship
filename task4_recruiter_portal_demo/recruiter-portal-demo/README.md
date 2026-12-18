# Recruitment Portal – Test & Demo Deployment (Task 4, SIMULATED)
QA of invalid transitions and unauthorized access, then a gated demo deployment. **All data is synthetic** (`example.com`, no real people, no real credentials).

## Run the demo (VS Code terminal, inside this folder)
```
pip install -r requirements.txt
python deploy_demo.py
```
`deploy_demo.py` runs the QA gate first (pytest → QA suite → UI checks if Node is set up). **If any gate fails, nothing is deployed.** If all pass it starts the demo, smoke-tests it, and prints the URL and a recruiter token.
Open the URL → sign in with the token. Optional: pick your own token (≥ 8 chars): PowerShell `$env:RECRUITER_TOKEN="my-demo-token"; python deploy_demo.py`.
Stop with `Ctrl+C`. Manual start: `python -m uvicorn app.main:app --reload`.

## Access model
| Identity | How | Can |
|---|---|---|
| Anonymous | – | apply (`POST /candidates`), see static dashboard page, `/health` |
| Applicant | personal `access_token` returned once at apply | read/withdraw (or accept offer on) **own** record only |
| Recruiter | `RECRUITER_TOKEN` env var (or generated + printed at start; never in a file) | list/filter/search, review, recruiter moves, set scores |
Actor is taken from the token, never from the request body.

## Original-to-output workflow
```
practice-data.csv ─► loader (validate) ─► SQLite ─► API (token auth + transition rules) ─► Dashboard
                                                          └─► QA suite ─► evidence/QA_REPORT.md + CSV matrices ─► deploy gate ─► demo
```
Input: `data/practice-data.csv` if present, else `data/synthetic-sample.csv` (**SYNTHETIC**). QA always uses the synthetic file for repeatable results.
Outputs: `evidence/QA_REPORT.md`, `evidence/transition_matrix.csv`, `evidence/access_matrix.csv`, `output/load_report.json`, logs.

## QA evidence (`evidence/`)
| File | Content |
|---|---|
| `QA_REPORT.md` | verdict, expected vs observed vs evidence, findings fixed, limitations |
| `transition_matrix.csv` | 128 checks: every state → every state × recruiter/applicant |
| `access_matrix.csv` | 45 checks: 9 endpoints × 5 identities |
| `test_log.txt`, `qa_log.txt`, `ui_validation_report.md/_log.txt`, `deploy_log.txt` | raw logs |

Reproduce:
```
python -m pytest -v                      # 44 tests
python run_qa.py                         # QA suite -> evidence/
npm install --prefix ui_validation       # once (needs Node.js)
python run_ui_validation.py              # 16 headless UI cases
python deploy_demo.py --no-serve         # full gate + smoke test, then stop
```
PASS/FAIL is computed by comparing a written spec to real responses; nothing is typed by hand. The suite was also checked to fail when auth is removed from an endpoint.

## Optional deployment targets (not run in QA)
- **Docker:** `docker build -t portal-demo .` then `docker run -p 8000:8000 -e RECRUITER_TOKEN=choose-a-token portal-demo`.
- **Public sandbox (e.g. Render free tier):** build `pip install fastapi uvicorn`, start `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`, set `RECRUITER_TOKEN` in the host's env settings. Synthetic data only; SQLite resets on restart.

## Assumptions
Pass marks 60/70; one shared recruiter token; email unique; scores 0–100; practice-data.csv headers mapped in `app/loader.py` (`ALIASES`).

## Limitations
No rate limiting; one shared recruiter token (no accounts/expiry/revocation); token kept in browser sessionStorage; HTTP on localhost only; SQLite single process; no load tests; UI tested headless, not in real browsers; Docker/cloud paths untested; the dashboard screenshots are taken manually.
