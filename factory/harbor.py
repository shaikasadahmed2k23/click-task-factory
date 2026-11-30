"""`harbor`: run the official `harbor run` nop + oracle checks and collect rewards."""

import json
import shutil
import subprocess

from factory import config
from factory.util import write_json
from factory.validate import harbor_bin


def _rewards(out_dir) -> list:
    """Collect every reward.txt / reward.json under a Harbor job directory."""
    found = []
    for p in sorted(out_dir.rglob("reward.txt")):
        found.append({"file": str(p.relative_to(out_dir)), "reward": float(p.read_text().strip())})
    for p in sorted(out_dir.rglob("reward.json")):
        found.append({"file": str(p.relative_to(out_dir)), "reward": json.loads(p.read_text())})
    return found


def run_harbor(task_id: str) -> bool:
    task_dir = config.TASKS_DIR / task_id
    summary = {}
    for agent, expected in (("nop", 0.0), ("oracle", 1.0)):
        out = config.HARBOR_DIR / task_id / agent
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        log = config.REPORTS_DIR / task_id / "logs" / f"harbor_{agent}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        cmd = [harbor_bin(), "run", "-p", str(task_dir), "-a", agent, "-k", "1",
               "-o", str(out), "--no-delete", "-y"]
        print("$ " + " ".join(cmd), flush=True)
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        log.write_text(res.stdout + res.stderr, encoding="utf-8", newline="\n")
        print((res.stdout + res.stderr)[-3000:])
        rewards = _rewards(out)
        got = [r["reward"] for r in rewards if r["file"].endswith("reward.txt")]
        summary[agent] = {"exit_code": res.returncode, "expected": expected, "rewards": rewards,
                          "ok": res.returncode == 0 and bool(got) and all(g == expected for g in got)}
    write_json(config.REPORTS_DIR / task_id / "harbor.json", summary)
    for a, s in summary.items():
        print(f"harbor {a}: rewards={[r['reward'] for r in s['rewards']]} expected={s['expected']} ok={s['ok']}")
    return all(s["ok"] for s in summary.values())
