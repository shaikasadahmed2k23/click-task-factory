"""Mutation testing restricted to the lines a solution patch ADDS.

Mutants are generated on the host from the solved tree (AST-level, re-emitted with ast.unparse and
compile-checked); all of them are then executed inside ONE container by assets/mutation_runner.py.
"""

import ast
import copy
import json
import re
import subprocess
from pathlib import Path

from factory import config
from factory.dockerrun import assets_mount, docker_run
from factory.util import write_json
from factory.worktree import make_worktree

CMP_SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.LtE: ast.Gt, ast.Gt: ast.LtE,
            ast.GtE: ast.Lt, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}
STMT_TO_PASS = (ast.Return, ast.Raise, ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr, ast.Assert)


def added_lines(patch: str) -> dict:
    """{path: {new-file line numbers}} for lines starting with '+' in a unified diff."""
    result: dict = {}
    cur, n = None, 0
    for line in patch.splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else None
            if cur:
                result.setdefault(cur, set())
        elif line.startswith("@@"):
            n = int(re.search(r"\+(\d+)", line).group(1))
        elif cur and line.startswith("+"):
            result[cur].add(n)
            n += 1
        elif cur and line.startswith(" "):
            n += 1
    return result


def _parents(tree) -> dict:
    return {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}


def _replace(parent, old, new) -> None:
    for field, value in ast.iter_fields(parent):
        if value is old:
            setattr(parent, field, new)
            return
        if isinstance(value, list) and old in value:
            value[value.index(old)] = new
            return


def _candidates(tree, lines: set):
    """Yield (lineno, description, apply() -> undo())."""
    parents = _parents(tree)
    for node in ast.walk(tree):
        ln = getattr(node, "lineno", None)
        if ln not in lines:
            continue
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                if type(op) in CMP_SWAP:
                    def apply(node=node, i=i, op=op):
                        node.ops[i] = CMP_SWAP[type(op)]()
                        return lambda: node.ops.__setitem__(i, op)
                    yield ln, f"cmp {type(op).__name__}->{CMP_SWAP[type(op)].__name__}", apply
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            def apply(node=node):
                node.value = not node.value
                return lambda: setattr(node, "value", not node.value)
            yield ln, f"bool {node.value}->{not node.value}", apply
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            def apply(node=node):
                node.value += 1
                return lambda: setattr(node, "value", node.value - 1)
            yield ln, f"int {node.value}->{node.value + 1}", apply
        elif isinstance(node, ast.BoolOp):
            new = ast.Or if isinstance(node.op, ast.And) else ast.And
            def apply(node=node, new=new):
                old = node.op
                node.op = new()
                return lambda: setattr(node, "op", old)
            yield ln, f"boolop {type(node.op).__name__}->{new.__name__}", apply
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            def apply(node=node):
                parent = parents[node]
                _replace(parent, node, node.operand)
                return lambda: _replace(parent, node.operand, node)
            yield ln, "drop `not`", apply
        elif isinstance(node, STMT_TO_PASS) and not (
                isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            def apply(node=node):
                parent, p = parents[node], ast.Pass()
                _replace(parent, node, p)
                return lambda: _replace(parent, p, node)
            yield ln, f"stmt {type(node).__name__} -> pass", apply


def generate_mutants(solved: Path, added: dict, cap: int) -> list:
    mutants = []
    for rel in sorted(added):
        if not rel.endswith(".py"):
            continue
        text = (solved / rel).read_text(encoding="utf-8")
        tree = ast.parse(text)
        baseline_src = ast.unparse(tree)
        seen = set()
        for ln, desc, apply in _candidates(tree, added[rel]):
            undo = apply()
            try:
                src = ast.unparse(tree)
                compile(src, rel, "exec")
            except Exception:
                src = None  # does not compile -> skipped
            finally:
                undo()
            if src is not None and src != baseline_src and src not in seen:
                seen.add(src)
                mutants.append({"file": rel, "line": ln, "desc": desc, "source": src})
    mutants.sort(key=lambda m: (m["file"], m["line"], m["desc"]))
    total = len(mutants)
    if total > cap:  # deterministic, evenly spread sample
        mutants = [mutants[int(i * total / cap)] for i in range(cap)]
    for i, m in enumerate(mutants, 1):
        m["id"] = f"m{i:03d}"
    return mutants, total


def run_mutation(task_dir: Path, tag: str, out_dir: Path, cap: int = 40) -> dict:
    patch = (task_dir / "solution" / "solution.patch").read_text(encoding="utf-8")
    wt = make_worktree(f"mut-{task_dir.name}")
    subprocess.run(["git", "apply", str(task_dir / "solution" / "solution.patch")], cwd=wt, check=True)
    mutants, total = generate_mutants(wt, added_lines(patch), cap)

    mut_dir = out_dir / "mutants"
    if mut_dir.exists():
        import shutil
        shutil.rmtree(mut_dir)
    mut_dir.mkdir(parents=True)
    manifest = []
    for m in mutants:
        (mut_dir / f"{m['id']}.py").write_bytes((m["source"] + "\n").encode("utf-8"))
        manifest.append({k: m[k] for k in ("id", "file", "line", "desc")})
    write_json(mut_dir / "manifest.json", manifest)
    res_file = out_dir / "mutation_results.json"
    res_file.unlink(missing_ok=True)

    script = "git apply /solution/solution.patch && cp /tests/test_feature_*.py tests/ && python /factory/mutation_runner.py"
    docker_run(tag, ["bash", "-c", script],
               mounts=[assets_mount(), (mut_dir, "/mut", True), (task_dir / "tests", "/tests", True),
                       (task_dir / "solution", "/solution", True), (out_dir, "/out", False)],
               log_path=out_dir / "mutation.log")
    if not res_file.exists():
        raise RuntimeError(f"mutation run produced no results; see {out_dir / 'mutation.log'}")
    results = json.loads(res_file.read_text(encoding="utf-8"))
    killed = sum(r["killed"] for r in results)
    summary = {
        "candidates": total, "run": len(results), "killed": killed,
        "kill_rate": round(killed / len(results), 3) if results else None,
        "survivors": [r for r in results if not r["killed"]],
        "results": results,
    }
    return summary
