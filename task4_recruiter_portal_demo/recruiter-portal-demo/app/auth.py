"""Token auth. Recruiter token comes from env RECRUITER_TOKEN (or is generated at start and printed, never stored in a file).
Each applicant gets a personal access_token at creation (only its SHA-256 hash is stored)."""
import hashlib, hmac, os, secrets
from typing import Optional
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from . import db

bearer = HTTPBearer(auto_error=False, description="Recruiter token, or an applicant's own access_token")

class Who:
    def __init__(self, role, cid=None): self.role, self.cid = role, cid

def hash_token(t): return hashlib.sha256(t.encode()).hexdigest()
def new_token(): return secrets.token_urlsafe(24)

def setup_recruiter_token():
    t = os.environ.get("RECRUITER_TOKEN")
    if t and len(t) < 8: raise RuntimeError("RECRUITER_TOKEN must be at least 8 characters")
    if not t:
        t = secrets.token_urlsafe(12)
        print(f"\n  RECRUITER TOKEN (generated for this run): {t}\n", flush=True)
    return t

def deny(code, msg):
    raise HTTPException(code, msg, headers={"WWW-Authenticate": "Bearer"} if code == 401 else None)

def identify(request: Request, cred: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> Optional[Who]:
    if cred is None: return None
    t = cred.credentials
    if hmac.compare_digest(t.encode(), request.app.state.recruiter_token.encode()): return Who("recruiter")
    cid = db.find_by_token_hash(hash_token(t))
    if cid is None: deny(401, "invalid token")
    return Who("candidate", cid)

def need_auth(who):
    if who is None: deny(401, "authentication required")

def need_recruiter(who: Optional[Who] = Depends(identify)) -> Who:
    need_auth(who)
    if who.role != "recruiter": deny(403, "recruiter access only")
    return who

def owner_or_recruiter(who, cid):
    need_auth(who)
    if who.role == "candidate" and who.cid != cid: deny(403, "you may only access your own record")
