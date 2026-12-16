# Validation report (SYNTHETIC data)

| ID | Case | Expected | Observed | Evidence | Result |
|---|---|---|---|---|---|
| V1 | Create valid candidate | 201 + APPLIED | 201 + APPLIED | POST /candidates -> {"id": 9, "name": "Val Synthetic", "email": "val@example.com", "status": "APPLIED", "source": "api", "created_ | **PASS** |
| V2 | Create with invalid email | 422 | 422 | POST /candidates (email=bad) -> 422 | **PASS** |
| V3 | Create with duplicate email | 409 | 409 | -> 409 {"detail": "a candidate with this email already exists"} | **PASS** |
| V4 | List all (8 seeded + 1 created) | total=9 | total=9 | GET /candidates -> total 9, 9 items | **PASS** |
| V5 | Filter list by status=APPLIED | only APPLIED rows | only APPLIED rows | 4 rows, statuses=['APPLIED'] | **PASS** |
| V6 | Get status of existing candidate | 200 + APPLIED | 200 + APPLIED | GET /candidates/9/status -> {"status": "APPLIED", "candidate_view": "Submitted", "recruiter_view": "New"} | **PASS** |
| V7 | Status of unknown id | 404 | 404 | -> 404 {"detail": "candidate 9999 not found"} | **PASS** |
| V8 | Recruiter moves APPLIED->SCREENING | 200 + SCREENING | 200 + SCREENING | history entries=2 | **PASS** |
| V9 | Illegal jump SCREENING->OFFER | 409 | 409 | -> 409 {"detail": "illegal SCREENING->OFFER"} | **PASS** |
| V10 | Candidate tries recruiter-only move | 403 | 403 | -> 403 {"detail": "candidate may not do SCREENING->SHORTLISTED (allowed: ['recruiter'])"} | **PASS** |
| V11 | Shortlist with score 40 (<60) | 422 | 422 | -> 422 {"detail": "screening_score < 60"} | **PASS** |
| V12 | Loader skips invalid CSV rows | 8 loaded, 2 skipped | 8 loaded, 2 skipped | output/load_report.json reasons=['invalid email', 'missing name'] | **PASS** |
