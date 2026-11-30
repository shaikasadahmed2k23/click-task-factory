"""`all`: analyze -> baseline -> plan -> (generate+repair | replay) -> validate -> diversity -> harbor -> summary."""

import json

from factory import config
from factory.util import write_json, write_text


def _load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def summarize(task_ids: list) -> dict:
    rows = []
    for t in task_ids:
        rd = config.REPORTS_DIR / t
        v, h, a = _load(rd / "validation.json") or {}, _load(rd / "harbor.json") or {}, _load(config.GEN_DIR / t / "attempts.json") or {}
        hr = lambda k: (h.get(k, {}).get("rewards") or [{}])[0].get("reward")  # noqa: E731
        m = v.get("mutation") or {}
        rows.append({
            "task_id": t, "category": v.get("category"),
            "f2p": (v.get("nop") or {}).get("f2p_total"),
            "native_nop": (v.get("nop") or {}).get("reward"), "native_oracle": (v.get("oracle") or {}).get("reward"),
            "harbor_nop": hr("nop"), "harbor_oracle": hr("oracle"),
            "mutation": f"{m.get('killed')}/{m.get('run')} ({round(100 * (m.get('kill_rate') or 0))}%)" if m else None,
            "lint_clean": (v.get("checks") or {}).get("lint_clean"),
            "novelty": (v.get("checks") or {}).get("novelty"),
            "attempts": a.get("attempts"), "cost_usd": a.get("total_cost_usd"), "turns": a.get("total_turns"),
            "ok": bool(v.get("ok")) and h.get("nop", {}).get("ok") is True and h.get("oracle", {}).get("ok") is True,
        })
    div = _load(config.REPORTS_DIR / "diversity.json") or {}
    summary = {"tasks": rows, "diversity": {k: div.get(k) for k in ("ok", "unique_categories", "max_jaccard", "threshold")},
               "all_ok": all(r["ok"] for r in rows) and bool(div.get("ok"))}
    write_json(config.REPORTS_DIR / "summary.json", summary)

    head = ("| task | category | F2P | native nop/oracle | harbor nop/oracle | mutation kill | lint | novelty | attempts | cost $ | turns |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|\n")
    body = "".join(
        f"| {r['task_id']} | {r['category']} | {r['f2p']} | {r['native_nop']}/{r['native_oracle']} | "
        f"{r['harbor_nop']}/{r['harbor_oracle']} | {r['mutation']} | {'clean' if r['lint_clean'] else 'FINDINGS'} | "
        f"{'ok' if r['novelty'] else 'FAIL'} | {r['attempts'] or '-'} | {r['cost_usd'] if r['cost_usd'] is not None else '-'} | {r['turns'] or '-'} |\n"
        for r in rows)
    d = summary["diversity"]
    tail = (f"\nDiversity: unique categories = {d['unique_categories']}, max pairwise Jaccard = {d['max_jaccard']} "
            f"(threshold {d['threshold']}) -> {'OK' if d['ok'] else 'FAIL'}\n"
            f"ALL OK: {summary['all_ok']}\n")
    write_text(config.REPORTS_DIR / "summary.md", "# Validation summary\n\n" + head + body + tail)
    print(head + body + tail)
    return summary


def run_all(backend: str = "replay", tasks: list | None = None, model: str | None = None,
            max_retries: int = 2, rebaseline: bool = False) -> bool:
    from factory.analyze import analyze
    from factory.baseline import run_baseline
    from factory.diversity import check_diversity
    from factory.harbor import run_harbor
    from factory.pipeline import produce
    from factory.plan import all_task_ids, make_plan
    from factory.validate import validate

    analyze()
    if rebaseline or not config.BASELINE_P2P_PATH.exists():
        run_baseline()
    make_plan()
    ids = tasks or all_task_ids()

    for t in ids:
        if backend == "replay":
            produce(t, "replay")
            validate(t)
        else:
            produce(t, backend, model, max_retries)
    check_diversity(ids)
    for t in ids:
        run_harbor(t)
    return summarize(ids)["all_ok"]
