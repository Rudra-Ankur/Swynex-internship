# UI validation report (SYNTHETIC data)

Headless DOM run (jsdom) of the real page served by the API.

| ID | Case | Expected | Observed | Evidence | Result |
|---|---|---|---|---|---|
| U0a | Without signing in, no candidate data is shown | app hidden, 0 rows, sign-in visible | app hidden, 0 rows, sign-in visible | page text contains emails: false | **PASS** |
| U0b | Wrong token is rejected with a message | app hidden, 'Invalid token.' | app hidden, 'Invalid token.' | rows=0 | **PASS** |
| U0c | An applicant's token cannot open the recruiter dashboard | app hidden, 'That token is not a recruiter token.' | app hidden, 'That token is not a recruiter token.' | rows=0 | **PASS** |
| U0d | Sign out hides data again | app hidden, 0 rows | app hidden, 0 rows | after clicking Sign out | **PASS** |
| U1 | Dashboard loads candidates from the API (first page) | 9 rows | 9 rows | GET /stats total=9; table rows rendered=9; banner="SYNTHETIC DATA — simul" | **PASS** |
| U2 | Status chips show the same counts as /stats | all 9 chips match | all 9 chips match | chips: All9 / APPLIED4 / SCREENING2 / SHORTLISTED1 / INTERVIEW1 / OFFER0 / HIRED0 / REJECTED1 / WITHDRAWN0 | **PASS** |
| U3 | Filter chip SCREENING shows only SCREENING | 2 rows, all SCREENING | 2 rows, all SCREENING | statuses shown=["SCREENING"]; pager="Showing 1–2 of 2" | **PASS** |
| U4 | Search "asha" narrows rows | ≥1 row, all contain term | ≥1 row, all contain term | rows=1 | **PASS** |
| U5 | Search with no match shows empty state | empty message, 0 rows | empty message, 0 rows | state text="No candidates match the current filters." | **PASS** |
| U6 | Review screen opens with details + history | name, status, ≥1 history entry | name, status, ≥1 history entry | id=1; recruiter view="New"; candidate view="Submitted" | **PASS** |
| U7 | Recruiter moves APPLIED→SCREENING in the UI | badge SCREENING, history 2, APPLIED-1, SCREENING+1 | badge SCREENING, history 2, APPLIED-1, SCREENING+1 | API after: APPLIED 5→4, SCREENING 2→3; chip SCREENING=3 | **PASS** |
| U8 | Reject without a reason is blocked | error shown, status APPLIED | error shown, status APPLIED | message="A reason is required to reject a candidate." | **PASS** |
| U9 | Reject with reason succeeds and closes the record | REJECTED, no further actions | REJECTED, no further actions | history top="APPLIED → REJECTED by recruiter · 2026-12-17T05:32:49+00:00S" | **PASS** |
| U10 | Score 40 cannot be shortlisted; API rule shown in UI | error 422 shown, status SCREENING | error 422 shown, status SCREENING | message="Not allowed (422): screening_score < 60" | **PASS** |
| U11 | Markup in a candidate name is shown as text, not executed | 0 <img> elements, name shown as text | 0 <img> elements, name shown as text | cell text="<img src=x onerror=alert(1)>" | **PASS** |
| U12 | CSV export neutralises formulas and quotes commas | cell starts with '=, email quoted | cell starts with '=, email quoted | csv line="1","'=HYPERLINK(""x"")","a,b@example.com","","","APPLIED","","" | **PASS** |
