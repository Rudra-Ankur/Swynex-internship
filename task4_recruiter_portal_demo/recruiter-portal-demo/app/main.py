"""Recruitment Portal API (SIMULATED) - synthetic data only.
Auth: recruiter token (env RECRUITER_TOKEN) + per-applicant access_token. Actor is derived from the token, never from the request body."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator
from . import auth, db, loader, workflow as wf
from .auth import deny, identify, need_recruiter, owner_or_recruiter

@asynccontextmanager
async def lifespan(app):
    app.state.recruiter_token = auth.setup_recruiter_token()
    db.init()
    if db.count() == 0: loader.seed()
    yield

app = FastAPI(title="Recruitment Portal API (simulated)", version="2.0", lifespan=lifespan,
              description="Synthetic data only. Use Authorize with the recruiter token, or an applicant's access_token.")
DASHBOARD = Path(__file__).resolve().parent.parent / "dashboard" / "index.html"
State = Literal["APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER", "HIRED", "REJECTED", "WITHDRAWN"]

@app.middleware("http")
async def security_headers(request, call_next):
    r = await call_next(request)
    r.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"})
    if request.url.path == "/dashboard":
        r.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    return r

class CandidateIn(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["Asha Synthetic"])
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200, examples=["asha@example.com"])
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

class CandidateCreated(CandidateOut):
    access_token: str = Field(description="Shown once. The applicant uses it to view/withdraw their own application.")

class StatusChange(BaseModel):
    to: State
    reason: str = Field("", max_length=500)
    screening_score: Optional[float] = Field(None, ge=0, le=100)
    interview_score: Optional[float] = Field(None, ge=0, le=100)

def _need(cid):
    r = db.get(cid)
    if not r: raise HTTPException(404, f"candidate {cid} not found")
    return r

def _payload(cid, r):
    return {"id": cid, "status": r["status"], "candidate_view": wf.CANDIDATE_VIEW[r["status"]], "recruiter_view": wf.RECRUITER_VIEW[r["status"]],
            "allowed_next": wf.allowed_next(r["status"]), "history": db.history(cid)}

@app.get("/", include_in_schema=False)
def root(): return RedirectResponse("/dashboard")

@app.get("/dashboard", include_in_schema=False)
def dashboard(): return FileResponse(DASHBOARD, media_type="text/html")

@app.get("/health")
def health(): return {"ok": True, "data": "synthetic"}

@app.post("/candidates", status_code=201, response_model=CandidateCreated)
def create_candidate(c: CandidateIn, who=Depends(identify)):
    if (c.screening_score is not None or c.interview_score is not None) and not (who and who.role == "recruiter"):
        deny(403, "only recruiters may set scores")
    tok = auth.new_token()
    try: cid = db.insert(c.name, c.email, c.screening_score, c.interview_score, "APPLIED", "api", token_hash=auth.hash_token(tok))
    except db.Duplicate: raise HTTPException(409, "a candidate with this email already exists")
    return {**db.get(cid), "access_token": tok}

@app.get("/candidates")
def list_candidates(status: Optional[State] = None, q: Optional[str] = Query(None, max_length=100, description="search name/email"),
                    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), who=Depends(need_recruiter)):
    total, items = db.list_(status, limit, offset, q.strip() if q else None)
    return {"total": total, "limit": limit, "offset": offset, "items": items}

@app.get("/stats")
def get_stats(who=Depends(need_recruiter)):
    by = db.stats(); by = {s: by.get(s, 0) for s in wf.STATES}
    return {"total": sum(by.values()), "by_status": by}

@app.get("/candidates/{cid}", response_model=CandidateOut)
def get_candidate(cid: int, who=Depends(need_recruiter)): return _need(cid)

@app.get("/candidates/{cid}/status")
def get_status(cid: int, who=Depends(identify)):
    owner_or_recruiter(who, cid); return _payload(cid, _need(cid))

@app.patch("/candidates/{cid}/status")
def change_status(cid: int, body: StatusChange, who=Depends(identify)):
    owner_or_recruiter(who, cid)
    if who.role != "recruiter" and (body.screening_score is not None or body.interview_score is not None): deny(403, "only recruiters may set scores")
    r = _need(cid)
    scores = {k: getattr(body, k) if getattr(body, k) is not None else r[k] for k in ("screening_score", "interview_score")}
    try: wf.check({**r, **scores}, body.to, who.role, body.reason)
    except wf.IllegalTransition as e: raise HTTPException(409, str(e))
    except wf.PermissionDenied as e: raise HTTPException(403, str(e))
    except wf.GuardFailed as e: raise HTTPException(422, str(e))
    db.change_status(cid, body.to, who.role, body.reason, scores)
    return _payload(cid, _need(cid))
