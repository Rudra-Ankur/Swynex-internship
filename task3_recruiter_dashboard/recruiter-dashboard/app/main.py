"""Recruitment portal (SIMULATED) - candidate API. Synthetic data only."""
from contextlib import asynccontextmanager
from typing import Literal, Optional
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator
from . import db, loader, workflow as wf

@asynccontextmanager
async def lifespan(app):
    db.init()
    if db.count() == 0: loader.seed()
    yield

app = FastAPI(title="Recruitment Portal API (simulated)", version="1.0", lifespan=lifespan,
              description="Create / list / status endpoints + recruiter dashboard. All records are synthetic.")
DASHBOARD = Path(__file__).resolve().parent.parent / "dashboard" / "index.html"
State = Literal["APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER", "HIRED", "REJECTED", "WITHDRAWN"]

class CandidateIn(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["Asha Synthetic"])
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", examples=["asha@example.com"])
    screening_score: Optional[float] = Field(None, ge=0, le=100)
    interview_score: Optional[float] = Field(None, ge=0, le=100)
    @field_validator("name")
    @classmethod
    def not_blank(cls, v):
        if not v.strip(): raise ValueError("name must not be blank")
        return v.strip()

class CandidateOut(BaseModel):
    id: int; name: str; email: str; status: State; source: str; created_at: str
    screening_score: Optional[float] = None; interview_score: Optional[float] = None

class StatusChange(BaseModel):
    to: State
    actor: Literal["candidate", "recruiter"] = "recruiter"
    reason: str = ""
    screening_score: Optional[float] = Field(None, ge=0, le=100)
    interview_score: Optional[float] = Field(None, ge=0, le=100)

def _need(cid):
    r = db.get(cid)
    if not r: raise HTTPException(404, f"candidate {cid} not found")
    return r

@app.get("/", include_in_schema=False)
def root(): return RedirectResponse("/dashboard")

@app.get("/dashboard", include_in_schema=False)
def dashboard(): return FileResponse(DASHBOARD, media_type="text/html")

@app.get("/health")
def health(): return {"ok": True, "records": db.count(), "data": "synthetic"}

@app.post("/candidates", status_code=201, response_model=CandidateOut)
def create_candidate(c: CandidateIn):
    try:
        cid = db.insert(c.name, c.email, c.screening_score, c.interview_score, "APPLIED", "api")
    except db.Duplicate:
        raise HTTPException(409, "a candidate with this email already exists")
    return db.get(cid)

@app.get("/candidates")
def list_candidates(status: Optional[State] = None, q: Optional[str] = Query(None, max_length=100, description="search name/email"),
                    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    total, items = db.list_(status, limit, offset, q.strip() if q else None)
    return {"total": total, "limit": limit, "offset": offset, "items": items}

@app.get("/stats")
def get_stats():
    by = db.stats(); by = {s: by.get(s, 0) for s in wf.STATES}
    return {"total": sum(by.values()), "by_status": by}

@app.get("/candidates/{cid}", response_model=CandidateOut)
def get_candidate(cid: int): return _need(cid)

@app.get("/candidates/{cid}/status")
def get_status(cid: int):
    r = _need(cid)
    return {"id": cid, "status": r["status"], "candidate_view": wf.CANDIDATE_VIEW[r["status"]],
            "recruiter_view": wf.RECRUITER_VIEW[r["status"]], "allowed_next": wf.allowed_next(r["status"]),
            "history": db.history(cid)}

@app.patch("/candidates/{cid}/status")
def change_status(cid: int, body: StatusChange):
    r = _need(cid)
    scores = {k: getattr(body, k) if getattr(body, k) is not None else r[k] for k in ("screening_score", "interview_score")}
    try: wf.check({**r, **scores}, body.to, body.actor, body.reason)
    except wf.IllegalTransition as e: raise HTTPException(409, str(e))
    except wf.PermissionDenied as e: raise HTTPException(403, str(e))
    except wf.GuardFailed as e: raise HTTPException(422, str(e))
    db.change_status(cid, body.to, body.actor, body.reason, scores)
    return get_status(cid)
