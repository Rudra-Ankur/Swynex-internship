"""Original-to-output step 1: read the practice CSV, normalise, validate, load into SQLite, write a load report."""
import csv, json, os
from pathlib import Path
from . import db
from .workflow import EMAIL, STATES

BASE = Path(__file__).resolve().parent.parent
ALIASES = {  # assumed header names -> edit if practice-data.csv differs
    "source_id": ("candidate_id", "id"), "name": ("full_name", "name", "candidate_name"),
    "email": ("email", "email_address"), "screening_score": ("screening_score", "resume_score", "score"),
    "interview_score": ("interview_score",), "status": ("status", "stage"),
}
def input_file():
    p = os.environ.get("SEED_FILE")
    if p: return Path(p)
    real = BASE / "data" / "practice-data.csv"
    return real if real.exists() else BASE / "data" / "synthetic-sample.csv"

def norm(row):
    low = {str(k).strip().lower(): (v or "").strip() for k, v in row.items() if k}
    out = {k: next((low[n] for n in names if low.get(n)), None) for k, names in ALIASES.items()}
    for k in ("screening_score", "interview_score"):
        try: out[k] = float(out[k]) if out[k] is not None else None
        except ValueError: out[k] = "BAD"
    out["status"] = (out["status"] or "APPLIED").upper()
    return out

def problem(r):
    if not r["name"]: return "missing name"
    if not r["email"] or not EMAIL.match(r["email"]): return "invalid email"
    for k in ("screening_score", "interview_score"):
        if r[k] == "BAD" or (r[k] is not None and not 0 <= r[k] <= 100): return f"{k} invalid/out of range"
    if r["status"] not in STATES: return f"unknown status {r['status']}"

def seed():
    f = input_file(); loaded, skipped = 0, []
    with open(f, encoding="utf-8-sig", newline="") as fh:
        for line, row in enumerate(csv.DictReader(fh), start=2):
            r = norm(row); err = problem(r)
            if not err:
                try: db.insert(r["name"], r["email"], r["screening_score"], r["interview_score"], r["status"], f.name, r["source_id"]); loaded += 1; continue
                except db.Duplicate: err = "duplicate email"
            skipped.append({"line": line, "id": r["source_id"], "reason": err})
    report = {"input_file": f.name, "loaded": loaded, "skipped": len(skipped), "skipped_rows": skipped}
    out = Path(os.environ.get("OUTPUT_DIR", BASE / "output")); out.mkdir(parents=True, exist_ok=True)
    (out / "load_report.json").write_text(json.dumps(report, indent=2))
    return report
