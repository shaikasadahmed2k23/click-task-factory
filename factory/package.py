"""`package`: generations/<id> -> tasks/<id>/ in Harbor layout.

F2P is *computed*, not trusted: the feature tests are run in Docker with and without the solution.
  F2P = passes with the solution AND fails at base.  Tests that already pass at base are pruned
  (removed from the packaged test file) and logged to reports/<id>/prune.json.
"""

import ast
import json
import shutil
from pathlib import Path

from factory import config
from factory.baseline import render_dockerfile
from factory.dockerrun import assets_mount, build_task_image, docker_run
from factory.plan import TaskSpec, get_task
from factory.util import write_json, write_text

class PackageError(Exception):
    """The draft cannot be packaged (draft defect, not a harness crash)."""


PYTEST_FEATURE = ("python -m pytest -p outcomes_plugin --continue-on-collection-errors "
                  "-p no:cacheprovider -q tests/test_feature_*.py")


def render_task_toml(spec: TaskSpec, meta: dict, n_f2p: int, n_p2p: int) -> str:
    models = ", ".join(meta.get("models_used") or ["unknown"])
    gen = meta.get("generator", "unknown")
    lines = [
        f'schema_version = "{config.SCHEMA_VERSION}"',
        # The agent's source edits are carried into the separate (clean) verifier container.
        'artifacts = ["/app/src"]',
        "",
        "[task]",
        f'name = "{config.TASK_ORG}/{spec.id}"',
        f'description = "{spec.title} (click feature task)"',
        "",
        "[metadata]",
        f'repo_url = "{config.REPO_URL}"',
        f'base_tag = "{config.BASE_TAG}"',
        f'base_commit = "{config.BASE_COMMIT}"',
        f'license = "{config.LICENSE}"',
        f'category = "{spec.category}"',
        f'generator = "{gen}; models: {models}"',
        f"f2p_count = {n_f2p}",
        f"p2p_count = {n_p2p}",
        "",
        "[verifier]",
        "timeout_sec = 900.0",
        'environment_mode = "separate"',
        "",
        "[agent]",
        "timeout_sec = 1800.0",
        'user = "agent"',
        "",
        "[environment]",
        "build_timeout_sec = 900.0",
    ]
    return "\n".join(lines) + "\n"


def _feature_ids(outcomes: dict) -> dict:
    return {k: v for k, v in outcomes.items() if k.startswith("tests/test_feature_")}


def run_feature_tests(task_dir: Path, tag: str, out_dir: Path, *, with_solution: bool, name: str) -> dict:
    """Run only the feature tests in a fresh container; returns {nodeid: outcome}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    f = out_dir / f"{name}.json"
    f.unlink(missing_ok=True)
    apply = "git apply /solution/solution.patch && " if with_solution else ""
    script = f"{apply}cp /tests/test_feature_*.py tests/ && {PYTEST_FEATURE}"
    docker_run(tag, ["bash", "-c", script],
               mounts=[assets_mount(), (task_dir / "tests", "/tests", True),
                       (task_dir / "solution", "/solution", True), (out_dir, "/out", False)],
               env={"PYTHONPATH": "/factory", "OUTCOMES_PATH": f"/out/{name}.json"},
               log_path=out_dir / f"{name}.log")
    if not f.exists():
        raise RuntimeError(f"no outcomes for feature run {name}; see {out_dir / (name + '.log')}")
    return _feature_ids(json.loads(f.read_text(encoding="utf-8")))


def _remove_functions(source: str, names: set) -> str:
    """Delete top-level test functions (incl. decorators) by name."""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    spans = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            spans.append((start, node.end_lineno))
    for start, end in sorted(spans, reverse=True):
        del lines[start - 1:end]
    return "".join(lines).rstrip("\n") + "\n"


def package(task_id: str) -> Path:
    spec = get_task(task_id)
    draft = config.GEN_DIR / task_id
    if not draft.exists():
        raise SystemExit(f"no draft at {draft}; run `factory generate {task_id}` first")
    meta = json.loads((draft / "meta.json").read_text(encoding="utf-8"))
    p2p = json.loads(config.BASELINE_P2P_PATH.read_text(encoding="utf-8"))

    task_dir = config.TASKS_DIR / task_id
    if task_dir.exists():
        shutil.rmtree(task_dir)
    test_name = f"test_feature_{spec.slug}.py"

    write_text(task_dir / "instruction.md", (draft / "instruction.md").read_text(encoding="utf-8"))
    write_text(task_dir / "environment" / "Dockerfile", render_dockerfile())
    (task_dir / "solution").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(draft / "solution.patch", task_dir / "solution" / "solution.patch")
    for name in ("solve.sh",):
        write_text(task_dir / "solution" / name, (config.ASSETS_DIR / name).read_text(encoding="utf-8"))
    for name in ("test.sh", "grade.py", "outcomes_plugin.py"):
        write_text(task_dir / "tests" / name, (config.ASSETS_DIR / name).read_text(encoding="utf-8"))
    write_text(task_dir / "tests" / test_name, (draft / test_name).read_text(encoding="utf-8"))
    write_json(task_dir / "tests" / "pass_to_pass.json", p2p)

    tag = build_task_image(task_dir, task_id)
    work = config.WORK_DIR / "package" / task_id
    report_dir = config.REPORTS_DIR / task_id
    pruned_log = []
    for attempt in range(3):
        oracle = run_feature_tests(task_dir, tag, work, with_solution=True, name="feature_oracle")
        nop = run_feature_tests(task_dir, tag, work, with_solution=False, name="feature_nop")
        broken = sorted(k for k, v in oracle.items() if v != "passed")
        if broken:
            raise PackageError("feature tests that do NOT pass with the solution (draft defect):\n  "
                             + "\n  ".join(f"{k}: {oracle[k]}" for k in broken))
        passes_at_nop = sorted(k for k in oracle if nop.get(k) == "passed")
        if not passes_at_nop:
            break
        print(f"AUTO-PRUNE: {len(passes_at_nop)} feature test(s) pass at nop: {passes_at_nop}")
        pruned_log.append({"attempt": attempt, "pruned_node_ids": passes_at_nop})
        # drop a function entirely only when ALL of its parametrized variants pass at nop
        by_func: dict = {}
        for k in oracle:
            by_func.setdefault(k.split("::")[1].split("[")[0], []).append(k)
        gone = {fn for fn, ids in by_func.items() if all(i in passes_at_nop for i in ids)}
        path = task_dir / "tests" / test_name
        write_text(path, _remove_functions(path.read_text(encoding="utf-8"), gone))
    else:
        raise PackageError("pruning did not converge")

    f2p = sorted(oracle)
    if not f2p:
        raise PackageError("no fail-to-pass tests remain after pruning")
    if len(f2p) < 6:
        print(f"WARNING: only {len(f2p)} F2P tests (target 6-10)")
    write_json(task_dir / "tests" / "fail_to_pass.json", f2p)
    write_text(task_dir / "task.toml", render_task_toml(spec, meta, len(f2p), len(p2p)))
    write_json(report_dir / "prune.json", {"pruned": pruned_log, "f2p_count": len(f2p)})
    print(f"packaged {task_dir}: {len(f2p)} F2P, {len(p2p)} P2P, pruned {sum(len(p['pruned_node_ids']) for p in pruned_log)}")
    return task_dir
