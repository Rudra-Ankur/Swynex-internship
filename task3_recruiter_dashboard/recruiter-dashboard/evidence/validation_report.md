# API validation report (SYNTHETIC data)

| ID | Case | Expected | Observed | Evidence | Result |
|---|---|---|---|---|---|
| A1 | Status filter counts (/stats) equal filtered list totals for all 8 states | 0 mismatches | 0 mismatches | /stats={'APPLIED': 3, 'SCREENING': 2, 'SHORTLISTED': 1, 'INTERVIEW': 1, 'OFFER': 0, 'HIRED': 0, 'REJECTED': 1, 'WITHDRAWN': 0} | **PASS** |
| A2 | Filter status=SCREENING returns only SCREENING | all SCREENING | all SCREENING | total=2 statuses=['SCREENING'] | **PASS** |
| A3 | Search 'asha' finds the matching candidate only | 1 result containing 'asha' | 1 result containing 'asha' | -> ["Asha Synthetic"] | **PASS** |
| A4 | Search with no match | total=0 | total=0 | GET /candidates?q=zzzz | **PASS** |
| A5 | Review screen data: GET /candidates/1 | 200 + id 1 | 200 + id 1 | {"id": 1, "name": "Asha Synthetic", "email": "asha.syn@example.com", "status": "APPLIED", "source": "synthetic | **PASS** |
| A6 | Review of unknown candidate | 404 | 404 | {"detail": "candidate 9999 not found"} | **PASS** |
| A7 | Recruiter move updates dashboard counts | 200, APPLIED -1, SCREENING +1 | 200, APPLIED -1, SCREENING +1 | stats before=4/2 after=3/3 | **PASS** |
| A8 | Recruiter cannot hire (candidate-only move) | 409 | 409 | {"detail": "illegal SCREENING->HIRED"} | **PASS** |
| A9 | /dashboard serves the page, labelled synthetic | 200 html + title + synthetic banner | 200 html + title + synthetic banner | content-type=text/html; charset=utf-8, 14555 bytes | **PASS** |
| A10 | Root redirects to the dashboard | redirect to /dashboard | redirect to /dashboard | status=307 | **PASS** |
| A11 | Loader skips invalid CSV rows and reports why | 8 loaded, 2 skipped | 8 loaded, 2 skipped | reasons=['invalid email', 'missing name'] | **PASS** |
