#!/usr/bin/env python3
"""QA gate -> demo deployment. The demo only starts if every gate passes.
  python deploy_demo.py              gate, start demo server, smoke test, keep serving (Ctrl+C to stop)
  python deploy_demo.py --no-serve   gate + smoke test, then stop (used for evidence)
Optional: set RECRUITER_TOKEN yourself; otherwise one is generated and printed."""
import os, secrets, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent; os.chdir(ROOT); PORT = int(os.environ.get("PORT", "8000")); serve = "--no-serve" not in sys.argv
def step(name, cmd, env=None):
    print(f"\n=== GATE: {name}", flush=True); rc = subprocess.call(cmd, env=env)
    print(f"--- {name}: {'PASSED' if rc == 0 else 'FAILED'}", flush=True)
    if rc: sys.exit(f"\nDEPLOY BLOCKED: '{name}' failed. Fix it and run again.")
py = sys.executable
step("pytest (44 automated tests)", [py, "-m", "pytest", "-q", "-p", "no:cacheprovider"])
step("QA suite (transitions + unauthorized access)", [py, "run_qa.py"])
if shutil.which("node") and (ROOT / "ui_validation/node_modules/jsdom").exists(): step("UI validation (headless)", [py, "run_ui_validation.py"])
else: print("\n=== GATE: UI validation SKIPPED (needs Node + 'npm install --prefix ui_validation')")
print("\n=== DEPLOY: starting demo server", flush=True)
token = os.environ.get("RECRUITER_TOKEN") or secrets.token_urlsafe(12)
db = ROOT / "demo.db"; db.unlink(missing_ok=True)
env = {**os.environ, "RECRUITER_TOKEN": token, "CANDIDATE_DB": str(db), "SEED_FILE": os.environ.get("SEED_FILE", ""), "OUTPUT_DIR": str(ROOT / "output")}
if not env["SEED_FILE"]: env.pop("SEED_FILE")
srv = subprocess.Popen([py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)], env=env)
try:
    for _ in range(80):
        try: urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health"); break
        except Exception: time.sleep(0.25)
    else: sys.exit("server did not start")
    rc = subprocess.call([py, "smoke_check.py", f"http://127.0.0.1:{PORT}", token])
    print(f"--- smoke test: {'PASSED' if rc == 0 else 'FAILED'}", flush=True)
    if rc: sys.exit("DEPLOY FAILED smoke test")
    print(f"\nDEMO LIVE: http://127.0.0.1:{PORT}/   (docs: /docs)\nRECRUITER TOKEN: {token if serve else '(hidden in --no-serve mode)'}\n", flush=True)
    if serve: srv.wait()
finally:
    srv.terminate(); db.unlink(missing_ok=True)
