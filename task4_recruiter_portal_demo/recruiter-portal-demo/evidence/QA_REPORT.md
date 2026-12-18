# QA Report – Recruitment Portal demo (SIMULATED, synthetic data)

- Run: 2026-12-18 04:35 UTC · Python 3.14.2 · Windows
- Scope: invalid status transitions and unauthorized access, tested before demo deployment.
- Input: `data/synthetic-sample.csv` (SYNTHETIC). QA credentials are throw-away test values.
- Method: expected results come from a written SPEC (`run_qa.py`, independent of app code); observed results are real API responses; PASS/FAIL is computed.

## Verdict: READY FOR DEMO

| Suite | Checks | Pass | Fail |
|---|---|---|---|
| A. Transition matrix (8 states × 8 targets × 2 actors) | 128 | 128 | 0 |
| B. Access-control matrix (9 endpoints × 5 identities) | 45 | 45 | 0 |
| C. Targeted security cases | 13 | 13 | 0 |
| D. Automated tests (pytest) | – | 44 passed, 0 failed | |

## A. Invalid transitions
Of 128 attempts: 15 legal (expected 200), 15 right move but wrong actor (expected 403), 98 illegal move (expected 409). After every attempt the record's state was re-read: it changed only on 200. Full list: `evidence/transition_matrix.csv`.

Examples (expected → observed):

| From → To | Actor | Expected | Observed | Result |
|---|---|---|---|---|
| APPLIED → OFFER | recruiter | 409, state=APPLIED | 409, state=APPLIED | **PASS** |
| APPLIED → HIRED | candidate | 409, state=APPLIED | 409, state=APPLIED | **PASS** |
| SCREENING → SHORTLISTED | candidate | 403, state=SCREENING | 403, state=SCREENING | **PASS** |
| OFFER → HIRED | recruiter | 403, state=OFFER | 403, state=OFFER | **PASS** |
| REJECTED → SCREENING | recruiter | 409, state=REJECTED | 409, state=REJECTED | **PASS** |
| HIRED → WITHDRAWN | candidate | 409, state=HIRED | 409, state=HIRED | **PASS** |
| APPLIED → SCREENING | recruiter | 200, state=SCREENING | 200, state=SCREENING | **PASS** |

## B. Unauthorized access
Full list: `evidence/access_matrix.csv`.

| Endpoint | Identity | Expected | Observed | Result |
|---|---|---|---|---|
| GET /health | anonymous | 200 | 200 | **PASS** |
| GET /health | invalid token | 200 | 200 | **PASS** |
| GET /health | applicant (own record) | 200 | 200 | **PASS** |
| GET /health | applicant (other's record) | 200 | 200 | **PASS** |
| GET /health | recruiter | 200 | 200 | **PASS** |
| GET /dashboard (page only) | anonymous | 200 | 200 | **PASS** |
| GET /dashboard (page only) | invalid token | 200 | 200 | **PASS** |
| GET /dashboard (page only) | applicant (own record) | 200 | 200 | **PASS** |
| GET /dashboard (page only) | applicant (other's record) | 200 | 200 | **PASS** |
| GET /dashboard (page only) | recruiter | 200 | 200 | **PASS** |
| POST /candidates (apply) | anonymous | 201 | 201 | **PASS** |
| POST /candidates (apply) | invalid token | 401 | 401 | **PASS** |
| POST /candidates (apply) | applicant (own record) | 201 | 201 | **PASS** |
| POST /candidates (apply) | applicant (other's record) | 201 | 201 | **PASS** |
| POST /candidates (apply) | recruiter | 201 | 201 | **PASS** |
| GET /candidates (list) | anonymous | 401 | 401 | **PASS** |
| GET /candidates (list) | invalid token | 401 | 401 | **PASS** |
| GET /candidates (list) | applicant (own record) | 403 | 403 | **PASS** |
| GET /candidates (list) | applicant (other's record) | 403 | 403 | **PASS** |
| GET /candidates (list) | recruiter | 200 | 200 | **PASS** |
| GET /stats | anonymous | 401 | 401 | **PASS** |
| GET /stats | invalid token | 401 | 401 | **PASS** |
| GET /stats | applicant (own record) | 403 | 403 | **PASS** |
| GET /stats | applicant (other's record) | 403 | 403 | **PASS** |
| GET /stats | recruiter | 200 | 200 | **PASS** |
| GET /candidates/{id} | anonymous | 401 | 401 | **PASS** |
| GET /candidates/{id} | invalid token | 401 | 401 | **PASS** |
| GET /candidates/{id} | applicant (own record) | 403 | 403 | **PASS** |
| GET /candidates/{id} | applicant (other's record) | 403 | 403 | **PASS** |
| GET /candidates/{id} | recruiter | 200 | 200 | **PASS** |
| GET /candidates/{id}/status | anonymous | 401 | 401 | **PASS** |
| GET /candidates/{id}/status | invalid token | 401 | 401 | **PASS** |
| GET /candidates/{id}/status | applicant (own record) | 200 | 200 | **PASS** |
| GET /candidates/{id}/status | applicant (other's record) | 403 | 403 | **PASS** |
| GET /candidates/{id}/status | recruiter | 200 | 200 | **PASS** |
| PATCH status -> REJECTED | anonymous | 401 | 401 | **PASS** |
| PATCH status -> REJECTED | invalid token | 401 | 401 | **PASS** |
| PATCH status -> REJECTED | applicant (own record) | 403 | 403 | **PASS** |
| PATCH status -> REJECTED | applicant (other's record) | 403 | 403 | **PASS** |
| PATCH status -> REJECTED | recruiter | 200 | 200 | **PASS** |
| PATCH status -> WITHDRAWN | anonymous | 401 | 401 | **PASS** |
| PATCH status -> WITHDRAWN | invalid token | 401 | 401 | **PASS** |
| PATCH status -> WITHDRAWN | applicant (own record) | 200 | 200 | **PASS** |
| PATCH status -> WITHDRAWN | applicant (other's record) | 403 | 403 | **PASS** |
| PATCH status -> WITHDRAWN | recruiter | 403 | 403 | **PASS** |

## C. Targeted security cases
| ID | Case | Expected | Observed | Evidence | Result |
|---|---|---|---|---|---|
| S1 | Applicant claims actor=recruiter in request body | 403, state SCREENING | 403, state SCREENING | PATCH {to:SHORTLISTED, actor:recruiter} with applicant token -> candidate may not do SCREENING->SHORTLISTED (allowed: ['recruiter']) | **PASS** |
| S2 | Anonymous applicant sets own screening_score=100 | 403, no record created | 403, no record created | {'detail': 'only recruiters may set scores'} | **PASS** |
| S3 | Applicant sends scores in a status change | 403 | 403 | {'detail': 'only recruiters may set scores'} | **PASS** |
| S4 | No token or token_hash in any read response | none found | none found | scanned 10645 chars of list/get/status responses | **PASS** |
| S5 | SQL-injection style search string | 0 rows, data intact | 0 rows, data intact | q=' OR '1'='1 | **PASS** |
| S6 | Security headers on dashboard | nosniff, DENY, no-referrer, CSP | nosniff, DENY, no-referrer, CSP | {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer", "content-security-policy": "default-src ' | **PASS** |
| S7 | Dashboard HTML contains no candidate data before sign-in | no candidate emails | no candidate emails | 16880 bytes of static HTML | **PASS** |
| S8 | Malformed candidate id | 422 | 422 | GET /candidates/abc | **PASS** |
| S9 | Oversized name (1000 chars) | 422 | 422 | POST name=1000 chars | **PASS** |
| S10 | Right secret, wrong auth scheme (Basic) | 401 | 401 | authentication required | **PASS** |
| S11 | Recruiter token with last character removed | 401 | 401 | invalid token | **PASS** |
| S12 | Unknown status filter value | 422 | 422 | GET /candidates?status=NOPE | **PASS** |
| S13 | Move out of a closed (REJECTED) record | 409, state REJECTED | 409, state REJECTED | illegal REJECTED->OFFER | **PASS** |

## Findings fixed before deployment (from review of the Task 2/3 build)
| Finding | Risk | Fix | Covered by |
|---|---|---|---|
| Actor (recruiter/candidate) was chosen by the caller in the request body | Anyone could act as recruiter | Actor now derived from the bearer token; body field ignored | S1, A, B |
| No authentication on any endpoint | Anyone could read/modify candidate data | Recruiter token + per-applicant access token; 401/403 enforced | B |
| Applicants could submit their own scores | Self-approval past screening | Scores accepted from recruiters only | S2, S3 |
| `SELECT *` would have returned stored token hashes | Credential material in API responses | Explicit column list | S4 |
| Candidate could probe other IDs | Record enumeration | Applicants get 403 for any id but their own | B, pytest |

## Not tested / limitations
- No rate limiting or lockout: token guessing is not throttled.
- Recruiter is one shared token (no per-user accounts, expiry or revocation).
- Dashboard keeps the token in sessionStorage (cleared on tab close/sign-out); acceptable for a local demo, not production.
- Plain HTTP on localhost; a real deployment would need HTTPS.
- SQLite, single process; no load/performance testing.
- UI behaviour is checked headless (jsdom), not in real browsers.
- Docker file and optional cloud deploy are provided but were not run in this QA.
