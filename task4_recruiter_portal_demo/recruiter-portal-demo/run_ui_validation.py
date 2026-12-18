#!/usr/bin/env python3
"""Starts the API on a temp DB (synthetic seed), runs the headless UI cases, stops the server.
Needs Node.js and:  npm install --prefix ui_validation"""
import os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent; PORT = 8766
node = shutil.which("node")
if not node or not (ROOT / "ui_validation/node_modules/jsdom").exists():
    sys.exit("Need Node.js and jsdom first:  npm install --prefix ui_validation")
env = {**os.environ, "CANDIDATE_DB": os.path.join(tempfile.mkdtemp(), "ui.db"), "SEED_FILE": str(ROOT / "data/synthetic-sample.csv"), "OUTPUT_DIR": tempfile.mkdtemp(), "RECRUITER_TOKEN": "ui-test-recruiter-token", "UI_TOKEN": "ui-test-recruiter-token"}
srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(60):
        try: urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health"); break
        except Exception: time.sleep(0.25)
    else: sys.exit("server did not start")
    rc = subprocess.call([node, "ui_validation/ui_cases.js", f"http://127.0.0.1:{PORT}"], cwd=ROOT, env=env)
finally:
    srv.terminate()
sys.exit(rc)
