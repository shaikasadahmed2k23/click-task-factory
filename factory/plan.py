"""`plan`: taxonomy + surface.json -> plan.json (one task per category).

plan.json is the single source `generate` reads from. Anchors are resolved against the AST surface
(line ranges at the base commit) so a stale/misspelled anchor fails loudly here, not in the prompt.
"""

import json
from dataclasses import dataclass, field

from factory import config
from factory.taxonomy import CATEGORIES, ENTRIES
from factory.util import write_json


@dataclass(frozen=True)
class TaskSpec:
    id: str
    slug: str
    category: str
    title: str
    spec: str
    anchors: tuple = ()        # ({"file", "symbol", "lineno", "end_lineno"}, ...)
    identifiers: tuple = ()    # new public names, checked for absence from upstream main
    extra: dict = field(default_factory=dict)


def _resolve_anchor(surface: dict, file: str, symbol: str) -> dict:
    module = file.rsplit("/", 1)[-1]
    cls_name, _, meth = symbol.partition(".")
    cls = surface["classes"].get(cls_name)
    if cls is None or cls["module"] != module:
        raise SystemExit(f"plan: anchor {file}::{symbol}: class {cls_name!r} not found in {module}")
    if not meth:
        return {"file": file, "symbol": symbol, "lineno": cls["lineno"], "end_lineno": cls["end_lineno"]}
    if meth not in cls["methods"]:
        raise SystemExit(f"plan: anchor {file}::{symbol}: method not found")
    return {"file": file, "symbol": symbol}  # line range resolved from source at prompt time


def make_plan() -> list:
    if not config.SURFACE_PATH.exists():
        from factory.analyze import analyze
        analyze()
    surface = json.loads(config.SURFACE_PATH.read_text(encoding="utf-8"))

    cats = [e["category"] for e in ENTRIES]
    if sorted(cats) != sorted(CATEGORIES) or len(set(cats)) != len(cats):
        raise SystemExit(f"plan: need exactly one task per category {CATEGORIES}, got {cats}")

    plan = []
    for e in ENTRIES:
        plan.append({
            "task_id": e["id"], "slug": e["slug"], "category": e["category"], "title": e["title"],
            "anchors": [_resolve_anchor(surface, f, s) for f, s in e["anchors"]],
            "identifiers": list(e["identifiers"]),
            "spec": e["spec"].strip() + "\n",
            "base_commit": config.BASE_COMMIT,
        })
    write_json(config.PLAN_PATH, plan)
    print(f"wrote {config.PLAN_PATH}: " + ", ".join(f"{p['task_id']} [{p['category']}]" for p in plan))
    return plan


def load_plan() -> list:
    if not config.PLAN_PATH.exists():
        return make_plan()
    return json.loads(config.PLAN_PATH.read_text(encoding="utf-8"))


def all_task_ids() -> list:
    return [p["task_id"] for p in load_plan()]


def safe_id(task_id: str) -> str:
    """Id usable in docker tags / task names: `_faulty/x` -> `faulty-x`."""
    return task_id.replace("/", "-").lstrip("_")


def get_task(task_id: str) -> TaskSpec:
    if task_id.startswith("_faulty/"):   # failure-case drafts reuse the spec of a real task
        base = json.loads((config.GEN_DIR / task_id / "faulty.json").read_text(encoding="utf-8"))["base_task"]
        real = get_task(base)
        return TaskSpec(id=safe_id(task_id), slug=real.slug, category=real.category, title=real.title,
                        spec=real.spec, anchors=real.anchors, identifiers=real.identifiers)
    for p in load_plan():
        if p["task_id"] == task_id:
            return TaskSpec(id=p["task_id"], slug=p["slug"], category=p["category"], title=p["title"],
                            spec=p["spec"], anchors=tuple(p["anchors"]),
                            identifiers=tuple(p["identifiers"]))
    raise SystemExit(f"unknown task id {task_id!r}; known: {', '.join(all_task_ids())}")
