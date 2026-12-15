# Validation report (SYNTHETIC data)

| ID | Case | Expected | Observed | Evidence | Result |
|---|---|---|---|---|---|
| V1 | Full happy path ends HIRED | HIRED | HIRED | APPLIED>SCREENING>SHORTLISTED>INTERVIEW>OFFER>HIRED | **PASS** |
| V2 | Screening score 45 (<60) is rejected with reason | REJECTED | REJECTED | APPLIED>SCREENING>REJECTED; reason=screening_score < 60 | **PASS** |
| V3 | Candidate tries to shortlist (recruiter-only) | PermissionDenied | PermissionDenied | V: candidate may not do SCREENING->SHORTLISTED (allowed: ['recruiter']) | **PASS** |
| V4 | Recruiter tries to mark HIRED (candidate-only) | PermissionDenied | PermissionDenied | V: recruiter may not do OFFER->HIRED (allowed: ['candidate']) | **PASS** |
| V5 | Skip stages APPLIED->OFFER | IllegalTransition | IllegalTransition | V: illegal APPLIED->OFFER | **PASS** |
| V6 | Move out of terminal state REJECTED | IllegalTransition | IllegalTransition | V: illegal REJECTED->SCREENING | **PASS** |
| V7 | Missing interview score: wait, don't reject | SHORTLISTED/interview_score | SHORTLISTED/interview_score | APPLIED>SCREENING>SHORTLISTED | **PASS** |
| V8 | Candidate withdraws while SHORTLISTED | WITHDRAWN/candidate | WITHDRAWN/candidate | APPLIED>SCREENING>SHORTLISTED>WITHDRAWN | **PASS** |
| V9 | Candidate declines offer | WITHDRAWN | WITHDRAWN | APPLIED>SCREENING>SHORTLISTED>INTERVIEW>OFFER>WITHDRAWN; offer declined | **PASS** |
| V10 | Input + audit data conform to schema.json | VALID | VALID | 8 input records, 32 audit events validated | **PASS** |
| V11 | End-to-end: 8 synthetic candidates vs hand-written expected file | 8/8 match | 8/8 match | data/sample_input.json vs data/expected_results.csv; mismatches=none | **PASS** |
