"""`generate` entry point with the self-repair loop.

attempt 0: generate -> package -> validate. On failure (nop != 0, oracle != 1, mutation < 80%,
lint findings, < 6 F2P after pruning, packaging defects) the failure summary + log excerpts are fed
back to the backend, up to `max_retries` times. Every attempt is recorded in attempts.json.
"""

import json
import shutil
import traceback
from pathlib import Path

from factory import config
from factory.generate import check_replay, generate_once
from factory.plan import get_task
from factory.util import write_json


def _tail(path: Path, n: int = 2500) -> str:
    return path.read_text(encoding="utf-8", errors="replace")[-n:] if path.exists() else "(missing)"


def build_feedback_summary(task_id: str, report: dict) -> str:
    rd = config.REPORTS_DIR / task_id
    lines = [f"Failed checks: {', '.join(report['failure_reasons'])}", ""]
    ch = report.get("checks", {})
    if "nop" in report:
        n, o = report["nop"], report["oracle"]
        lines.append(f"- nop: reward={n['reward']} f2p_passing={n['f2p_passing']}/{n['f2p_total']} p2p_bad={n['p2p_bad']}")
        lines.append(f"- oracle: reward={o['reward']} f2p_passing={o['f2p_passing']}/{o['f2p_total']} p2p_bad={o['p2p_bad']}")
        if n["p2p_bad_sample"] or o["p2p_bad_sample"]:
            lines.append(f"- P2P failures (existing tests broken): {(o['p2p_bad_sample'] or n['p2p_bad_sample'])[:10]}")
    m = report.get("mutation")
    if m:
        lines.append(f"- mutation: killed {m['killed']}/{m['run']} (target >= 80%). SURVIVING mutants "
                     "(a test must fail for each of these; lines are in the solved tree, `file:line`):")
        for s in m["survivors"]:
            lines.append(f"    * {s['file']}:{s['line']}  {s['desc']}")
    if report.get("prune", {}).get("pruned"):
        lines.append(f"- pruned tests (passed without the feature): {report['prune']['pruned']}")
    if not ch.get("lint_clean", True):
        lines.append("- harbor lint output:\n" + report["lint"]["output"][-1500:])
    if not ch.get("novelty", True):
        lines.append(f"- novelty: identifiers present upstream: {report['novelty'].get('matches')}")
    if report.get("package_error"):
        lines.append("- packaging error:\n" + report["package_error"][-2500:])
    for name in ("oracle_verifier", "nop_verifier"):
        pl = rd / "logs" / name / "pytest.log"
        if pl.exists() and not ch.get("oracle_reward_1", True) and name == "oracle_verifier":
            lines.append(f"- tail of oracle pytest.log:\n{_tail(pl)}")
    return "\n".join(lines)


def produce(task_id: str, backend: str, model: str | None = None, max_retries: int = 2,
            do_validate: bool = True, seed: bool = False) -> dict:
    spec = get_task(task_id)
    out = config.GEN_DIR / task_id

    if backend == "replay":
        check_replay(spec, out)
        print(f"replay: using cached draft {out}")
        return {"ok": None}

    from factory.validate import validate
    attempts, feedback, models = [], None, set()
    for n in range(max_retries + 1):
        print(f"\n##### {task_id}: attempt {n + 1}/{max_retries + 1}"
              f"{' (repair)' if feedback else ''} #####", flush=True)
        rec = {"attempt": n + 1, "backend": backend, "repair": bool(feedback)}
        try:
            if seed and n == 0:   # failure-case runs: attempt 1 is the pre-built (faulty) draft
                info = {"generator": "seeded draft (generations/_faulty)", "models_used": [],
                        "cost_usd": 0, "num_turns": 0}
            else:
                info = generate_once(spec, backend, model, out, feedback)
        except Exception as exc:  # generation itself failed (e.g. empty patch)
            rec.update(ok=False, error=f"generation: {exc}")
            attempts.append(rec)
            continue
        models |= set(info.get("models_used") or [])
        meta = {"task_id": spec.id, "slug": spec.slug, "category": spec.category, "title": spec.title,
                "identifiers": list(spec.identifiers), "backend": backend, **info,
                "models_used": sorted(models), "attempts_so_far": n + 1}
        write_json(out / "meta.json", meta)
        rec.update(models_used=info.get("models_used"), cost_usd=info.get("cost_usd"),
                   num_turns=info.get("num_turns"))

        if not do_validate:
            attempts.append(rec)
            break
        try:
            report = validate(task_id)
        except Exception:
            report = {"ok": False, "failure_reasons": ["validation crashed"],
                      "package_error": traceback.format_exc()}
        rec.update(ok=report["ok"], failure_reasons=report.get("failure_reasons", []),
                   checks=report.get("checks"),
                   kill_rate=(report.get("mutation") or {}).get("kill_rate"),
                   f2p_count=(report.get("nop") or {}).get("f2p_total"))
        attempts.append(rec)
        if report["ok"]:
            break
        # keep the failed attempt's files; they seed the repair prompt
        keep = out / "attempts" / f"attempt_{n + 1}"
        if keep.exists():
            shutil.rmtree(keep)
        keep.mkdir(parents=True)
        for f in out.iterdir():
            if f.is_file() and (f.name in ("solution.patch", "instruction.md") or f.name.startswith("test_feature_")):
                shutil.copyfile(f, keep / f.name)
        feedback = {"summary": build_feedback_summary(task_id, report), "previous_dir": keep}
        rec["feedback"] = feedback["summary"]

    totals = {"attempts": len(attempts),
              "total_cost_usd": round(sum(a.get("cost_usd") or 0 for a in attempts), 4),
              "total_turns": sum(a.get("num_turns") or 0 for a in attempts),
              "final_ok": bool(attempts and attempts[-1].get("ok"))}
    write_json(out / "attempts.json", {"task_id": task_id, **totals, "attempts_detail": attempts})
    meta_path = out / "meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta.update(total_cost_usd=totals["total_cost_usd"], total_turns=totals["total_turns"],
                    attempts=totals["attempts"])
        write_json(meta_path, meta)
    return totals
