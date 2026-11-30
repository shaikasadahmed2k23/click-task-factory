"""Diversity check: unique category per task + pairwise Jaccard of touched (file, function) sets <= 0.5."""

import ast
import itertools
import re
import subprocess
from pathlib import Path

from factory import config
from factory.plan import all_task_ids, get_task
from factory.util import write_json
from factory.worktree import make_worktree

MAX_JACCARD = 0.5


def _changed_lines(patch: str) -> dict:
    """{path: (removed old-line numbers, added new-line numbers)}."""
    result: dict = {}
    cur = None
    old = new = 0
    for line in patch.splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else None
            if cur:
                result.setdefault(cur, (set(), set()))
        elif line.startswith("@@"):
            m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", line)
            old, new = int(m.group(1)), int(m.group(2))
        elif cur and line.startswith("+"):
            result[cur][1].add(new)
            new += 1
        elif cur and line.startswith("-") and not line.startswith("---"):
            result[cur][0].add(old)
            old += 1
        elif cur and line.startswith(" "):
            old += 1
            new += 1
    return result


def _enclosing(tree: ast.AST) -> list:
    """[(start, end, qualified name)] for every class/function, outermost first."""
    spans = []

    def visit(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}{child.name}"
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                spans.append((start, child.end_lineno, name))
                visit(child, name + ".")
            else:
                visit(child, prefix)

    visit(tree, "")
    return spans


def _name_for(spans: list, line: int) -> str:
    best = None
    for start, end, name in spans:
        if start <= line <= end and (best is None or end - start < best[1] - best[0]):
            best = (start, end, name)
    return best[2] if best else "<module>"


def touched_set(task_id: str) -> set:
    patch_path = config.TASKS_DIR / task_id / "solution" / "solution.patch"
    patch = patch_path.read_text(encoding="utf-8")
    wt = make_worktree(f"div-{task_id}")
    base_spans = {}
    out = set()
    changed = _changed_lines(patch)
    for rel, (removed, _added) in changed.items():          # removed lines: names from the BASE tree
        spans = _enclosing(ast.parse((wt / rel).read_text(encoding="utf-8")))
        base_spans[rel] = spans
        out |= {(rel, _name_for(spans, ln)) for ln in removed}
    subprocess.run(["git", "apply", str(patch_path)], cwd=wt, check=True)
    for rel, (_removed, added) in changed.items():          # added lines: names from the SOLVED tree
        spans = _enclosing(ast.parse((wt / rel).read_text(encoding="utf-8")))
        out |= {(rel, _name_for(spans, ln)) for ln in added}
    return out


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if (a | b) else 0.0


def check_diversity(task_ids: list | None = None) -> dict:
    ids = task_ids or all_task_ids()
    cats = {t: get_task(t).category for t in ids}
    touched = {t: touched_set(t) for t in ids}
    pairs = []
    for a, b in itertools.combinations(ids, 2):
        shared = sorted(touched[a] & touched[b])
        pairs.append({"a": a, "b": b, "jaccard": round(jaccard(touched[a], touched[b]), 3),
                      "shared": [list(s) for s in shared]})
    unique_cats = len(set(cats.values())) == len(ids)
    max_j = max((p["jaccard"] for p in pairs), default=0.0)
    report = {
        "ok": unique_cats and max_j <= MAX_JACCARD,
        "unique_categories": unique_cats, "categories": cats,
        "max_jaccard": max_j, "threshold": MAX_JACCARD, "pairs": pairs,
        "touched": {t: sorted(list(s) for s in v) for t, v in touched.items()},
    }
    write_json(config.REPORTS_DIR / "diversity.json", report)
    print(f"diversity: unique_categories={unique_cats} max_jaccard={max_j} ok={report['ok']}")
    return report
