"""`validate`: package (with auto-prune) -> nop -> oracle -> mutation -> novelty -> harbor lint.

Everything that runs code happens inside Docker. nop/oracle use the very same /tests/test.sh that
Harbor's verifier runs.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from factory import config
from factory.dockerrun import build_task_image, docker_run
from factory.mutation import run_mutation
from factory.package import PackageError, package
from factory.plan import get_task
from factory.util import run, write_json

NON_FAILURE = {"passed", "skipped", "xfailed", "xpassed"}
KILL_TARGET = 0.8
MIN_F2P = 6


def harbor_bin() -> str:
    """Locate the harbor executable: next to this interpreter, in ./.venv, or on PATH."""
    scripts = "Scripts" if sys.platform == "win32" else "bin"
    exe = "harbor.exe" if sys.platform == "win32" else "harbor"
    for d in (Path(sys.executable).parent, config.ROOT / ".venv" / scripts):
        if (d / exe).exists():
            return str(d / exe)
    found = shutil.which("harbor")
    if not found:
        raise SystemExit("harbor not found: python -m venv .venv && .venv/Scripts/pip install 'harbor==0.25.*' "
                         "and run factory with that interpreter")
    return found


def _read_reward(logs: Path):
    f = logs / "reward.txt"
    return float(f.read_text().strip()) if f.exists() else None


def run_verifier(task_dir: Path, tag: str, logs: Path, *, oracle: bool) -> dict:
    """Run tests/test.sh exactly like Harbor (optionally after solution/solve.sh) and evaluate."""
    if logs.exists():
        shutil.rmtree(logs)
    logs.mkdir(parents=True)
    script = ("bash /solution/solve.sh && " if oracle else "") + "bash /tests/test.sh"
    docker_run(tag, ["bash", "-c", script],
               mounts=[(task_dir / "tests", "/tests", True), (task_dir / "solution", "/solution", True),
                       (logs, "/logs/verifier", False)],
               log_path=logs.parent / f"{'oracle' if oracle else 'nop'}.log")
    f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text())
    p2p = json.loads((task_dir / "tests" / "pass_to_pass.json").read_text())
    oc_file = logs / "outcomes.json"
    outcomes = json.loads(oc_file.read_text()) if oc_file.exists() else {}
    p2p_bad = [t for t in p2p if outcomes.get(t, "missing") not in NON_FAILURE]
    f2p_passing = [t for t in f2p if outcomes.get(t) == "passed"]
    return {
        "reward": _read_reward(logs),
        "f2p_total": len(f2p), "f2p_passing": len(f2p_passing),
        "f2p_failing": len(f2p) - len(f2p_passing),
        "p2p_total": len(p2p), "p2p_bad": len(p2p_bad), "p2p_bad_sample": p2p_bad[:10],
    }


def novelty(meta: dict, patch_text: str, out_dir: Path) -> dict:
    """The feature's identifiers must be absent from upstream main (src/click)."""
    up = config.UPSTREAM_DIR
    up.mkdir(parents=True, exist_ok=True)
    if not (up / ".git").exists():
        run(["git", "init", "-q"], cwd=up)
        run(["git", "remote", "add", "origin", config.REPO_URL], cwd=up)
    run(["git", "fetch", "-q", "--depth", "1", "origin", "main"], cwd=up)
    run(["git", "checkout", "-q", "--force", "FETCH_HEAD"], cwd=up)
    sha = run(["git", "rev-parse", "HEAD"], cwd=up, capture=True)

    def grep(word: str) -> list:
        res = subprocess.run(["git", "grep", "-n", "-w", "-I", "--", word, "--", "src/click"],
                             cwd=up, capture_output=True, text=True, encoding="utf-8")
        return res.stdout.splitlines()

    gating = {i: grep(i) for i in meta.get("identifiers", [])}
    added_defs = sorted(set(re.findall(r"^\+[ \t]*(?:def|class)[ \t]+([A-Za-z_]\w*)", patch_text, re.M)))
    info = {i: grep(i) for i in added_defs if not (i.startswith("__") and i.endswith("__"))}
    return {"upstream_main_commit": sha, "identifiers": {k: len(v) for k, v in gating.items()},
            "matches": {k: v[:5] for k, v in gating.items() if v},
            "new_defs_in_upstream (info only)": {k: len(v) for k, v in info.items()},
            "passed": all(not v for v in gating.values())}


def lint(task_dir: Path, out_dir: Path) -> dict:
    cmd = [harbor_bin(), "lint", str(task_dir), "--select", "ALL"]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = res.stdout + res.stderr
    (out_dir / "lint.log").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return {"exit_code": res.returncode, "passed": res.returncode == 0, "output": text[-3000:]}


def validate(task_id: str, max_mutants: int = 40) -> dict:
    """Full validation of one task. Always writes reports/<id>/validation.json; returns the report."""
    spec = get_task(task_id)
    report_dir = config.REPORTS_DIR / task_id
    logs_root = report_dir / "logs"
    logs_root.mkdir(parents=True, exist_ok=True)
    meta = json.loads((config.GEN_DIR / task_id / "meta.json").read_text(encoding="utf-8"))
    base = {"task_id": task_id, "category": spec.category, "generator": meta.get("generator"),
            "models_used": meta.get("models_used")}

    try:
        task_dir = package(task_id)           # F2P discovery + auto-prune
    except PackageError as exc:
        report = {**base, "ok": False, "checks": {"packaged": False},
                  "failure_reasons": ["packaging failed (draft defect)"], "package_error": str(exc)}
        write_json(report_dir / "validation.json", report)
        print(f"PACKAGING FAILED: {exc}")
        return report

    patch_text = (task_dir / "solution" / "solution.patch").read_text(encoding="utf-8")
    tag = build_task_image(task_dir, task_id)
    nop = run_verifier(task_dir, tag, logs_root / "nop_verifier", oracle=False)
    oracle = run_verifier(task_dir, tag, logs_root / "oracle_verifier", oracle=True)
    mutation = run_mutation(task_dir, tag, report_dir / "mutation", max_mutants)
    nov = novelty(meta, patch_text, report_dir)
    lnt = lint(task_dir, report_dir)

    prune = json.loads((report_dir / "prune.json").read_text()) if (report_dir / "prune.json").exists() else {}
    checks = {
        "nop_reward_0": nop["reward"] == 0.0,
        "nop_all_f2p_fail": nop["f2p_passing"] == 0,
        "nop_all_p2p_pass": nop["p2p_bad"] == 0,
        "oracle_reward_1": oracle["reward"] == 1.0,
        "f2p_at_least_6": nop["f2p_total"] >= MIN_F2P,
        "mutation_kill_rate_ge_80": (mutation["kill_rate"] or 0) >= KILL_TARGET,
        "novelty": nov["passed"],
        "lint_clean": lnt["passed"],
    }
    reasons = [k for k, v in checks.items() if not v]
    ok = not reasons
    report = {**base, "ok": ok, "checks": checks, "failure_reasons": reasons,
              "nop": nop, "oracle": oracle,
              "mutation": {k: v for k, v in mutation.items() if k != "results"},
              "novelty": nov, "lint": lnt, "prune": prune}
    write_json(report_dir / "validation.json", report)
    print("=== VALIDATION " + task_id + " ===")
    for k, v in checks.items():
        print(f"  {'PASS' if v else 'FAIL'}  {k}")
    print(f"  nop reward={nop['reward']} oracle reward={oracle['reward']} "
          f"kill_rate={mutation['kill_rate']} ({mutation['killed']}/{mutation['run']}) f2p={nop['f2p_total']}")
    return report
