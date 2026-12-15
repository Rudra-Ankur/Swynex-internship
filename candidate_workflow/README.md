# Candidate Workflow – Recruitment Portal (SIMULATED)
All data here is **synthetic** (`example.com` emails, no real people). No credentials or confidential files.

## Tools & setup
Python 3.9+ (stdlib only). Optional: `pip install jsonschema` (enables schema case V10).
```
python workflow.py --expected data/expected_results.csv   # demo -> out/
python test_workflow.py                                   # 15 unit tests
python validate.py                                        # 11 cases -> evidence/validation_report.md
# with supplied files:
python workflow.py --input <Mock Input.json | Practice Data.csv> --expected <Validation File.csv>
```

## Files
| Path | Role |
|---|---|
| `workflow.py` | engine: states, permissions, guards, audit |
| `workflow.json` | exported state map + permissions (generated) |
| `schema.json` | JSON Schema: input candidate, audit event, result row |
| `data/sample_input.json` | **INPUT** (synthetic) |
| `data/expected_results.csv` | hand-written expected statuses (synthetic) |
| `out/results.csv`, `out/audit.jsonl` | **OUTPUT** |
| `evidence/` | `validation_report.md`, `validation_log.txt`, `test_log.txt`, `demo_log.txt` |

## Workflow
```mermaid
stateDiagram-v2
  [*] --> APPLIED
  APPLIED --> SCREENING: recruiter
  SCREENING --> SHORTLISTED: recruiter (score>=60)
  SHORTLISTED --> INTERVIEW: recruiter (interview done)
  INTERVIEW --> OFFER: recruiter (score>=70)
  OFFER --> HIRED: candidate accepts
  APPLIED --> REJECTED: recruiter
  SCREENING --> REJECTED: recruiter
  SHORTLISTED --> REJECTED: recruiter
  INTERVIEW --> REJECTED: recruiter
  OFFER --> REJECTED: recruiter rescinds
  APPLIED --> WITHDRAWN: candidate
  SCREENING --> WITHDRAWN: candidate
  SHORTLISTED --> WITHDRAWN: candidate
  INTERVIEW --> WITHDRAWN: candidate
  OFFER --> WITHDRAWN: candidate declines
```

## State map & permissions
| State | Candidate sees | Recruiter sees | Recruiter may | Candidate may |
|---|---|---|---|---|
| APPLIED | Submitted | New | →SCREENING, →REJECTED | →WITHDRAWN |
| SCREENING | Under review | Screening queue | →SHORTLISTED, →REJECTED | →WITHDRAWN |
| SHORTLISTED | Under review | Awaiting interview | →INTERVIEW, →REJECTED | →WITHDRAWN |
| INTERVIEW | Interview stage | Feedback due | →OFFER, →REJECTED | →WITHDRAWN |
| OFFER | Offer received | Offer pending response | →REJECTED (rescind) | →HIRED (accept), →WITHDRAWN (decline) |
| HIRED / REJECTED / WITHDRAWN | Hired / Not selected / Withdrawn | Closed-* | none (terminal) | none |

## Assumptions
- Pass marks: screening ≥ 60, interview ≥ 70 (assumed; constants in `workflow.py`).
- Valid profile = non-empty name + well-formed email.
- Input field names mapped via `ALIASES`; scores 0–100.
- Missing data ⇒ candidate waits (`pending`), never auto-rejected.
- Only two actors (candidate, recruiter); “system” automation acts as recruiter.

## Decisions
Explicit permission table (not if-chains); every move audited with actor + reason; rejection/withdrawal require a reason; terminal states immutable; re-run is idempotent.

## Validation
11 cases in `evidence/validation_report.md` (expected vs observed vs evidence), computed by `validate.py`; unit-test log in `evidence/test_log.txt`.
**Not yet verified:** the official Validation File / Mock Input / Practice Data from the portal — run the command above and record the result.

## Limitations
In-memory, single-process; no UI/DB/auth/notifications; no recruiter roles beyond one “recruiter”; no interview scheduling or re-opening of closed applications; thresholds assumed; Validation File column detection is heuristic.
