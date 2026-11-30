"""Runs INSIDE the container: apply each mutant, run the feature tests, record killed/survived.

Mounts: /mut (manifest.json + m*.py mutated files), /tests (fail_to_pass.json, test files),
/out (results), /factory (outcomes_plugin). /app already has the solution patch applied.
A mutant is KILLED if any fail_to_pass test is not 'passed' (or the run times out / crashes).
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

APP = Path("/app")
manifest = json.loads(Path("/mut/manifest.json").read_text(encoding="utf-8"))
f2p = json.loads(Path("/tests/fail_to_pass.json").read_text(encoding="utf-8"))
test_files = sorted({t.split("::")[0] for t in f2p})
results = []

for m in manifest:
    target = APP / m["file"]
    original = target.read_bytes()
    target.write_bytes(Path("/mut", m["id"] + ".py").read_bytes())
    for d in (APP / "src").rglob("__pycache__"):
        shutil.rmtree(d, ignore_errors=True)
    out = Path("/out", m["id"] + ".json")
    out.unlink(missing_ok=True)
    env = dict(os.environ, PYTHONPATH="/factory", OUTCOMES_PATH=str(out), PYTHONDONTWRITEBYTECODE="1")
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-p", "outcomes_plugin", "-p", "no:cacheprovider",
             "--continue-on-collection-errors", "-q", "-x", *test_files],
            cwd=APP, env=env, capture_output=True, text=True, timeout=180)
        outcomes = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
        failing = [t for t in f2p if outcomes.get(t) != "passed"]
        killed = bool(failing) or not outcomes
        by = failing[0] if failing else None
    except subprocess.TimeoutExpired:
        killed, by = True, "timeout"
    finally:
        target.write_bytes(original)
    results.append({**m, "killed": killed, "killed_by": by})
    print(f"{m['id']} {'KILLED  ' if killed else 'SURVIVED'} {m['file']}:{m['line']} {m['desc']}", flush=True)

Path("/out/mutation_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
