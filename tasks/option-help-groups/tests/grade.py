"""Grader (same file used natively and inside Docker).

Rules:
  * any pass_to_pass test that failed, errored, or is missing -> 0.0
    (skipped / xfailed P2P tests are not failures)
  * otherwise reward = (# fail_to_pass passed) / (# fail_to_pass)

Usage: python grade.py --outcomes O.json --f2p F.json --p2p P.json --out reward.txt
"""

import argparse
import json
import sys
from pathlib import Path

NON_FAILURE = {"passed", "skipped", "xfailed", "xpassed"}


def grade(outcomes: dict, f2p: list, p2p: list) -> tuple[float, dict]:
    p2p_bad = {t: outcomes.get(t, "missing") for t in p2p if outcomes.get(t, "missing") not in NON_FAILURE}
    f2p_passed = [t for t in f2p if outcomes.get(t) == "passed"]
    details = {
        "p2p_total": len(p2p),
        "p2p_bad": len(p2p_bad),
        "f2p_total": len(f2p),
        "f2p_passed": len(f2p_passed),
        "f2p_failed": [t for t in f2p if outcomes.get(t) != "passed"],
        "p2p_bad_sample": dict(list(p2p_bad.items())[:20]),
    }
    if p2p_bad:
        return 0.0, details
    if not f2p:
        return 0.0, details
    return len(f2p_passed) / len(f2p), details


def _load(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outcomes", required=True)
    ap.add_argument("--f2p", required=True)
    ap.add_argument("--p2p", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    try:
        outcomes = _load(args.outcomes)
    except (OSError, ValueError) as exc:
        # Missing/corrupt outcomes = environment crash, not a model failure:
        # write NO reward file (null reward) and exit non-zero.
        print(f"ERROR: cannot read outcomes file {args.outcomes}: {exc}", file=sys.stderr)
        Path(args.out).unlink(missing_ok=True)
        return 2
    reward, details = grade(outcomes, _load(args.f2p), _load(args.p2p))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(f"{reward}\n")
    with out.with_name("grade_details.json").open("w", encoding="utf-8", newline="\n") as f:
        json.dump(details, f, indent=1)
        f.write("\n")
    print(f"reward={reward} {json.dumps({k: v for k, v in details.items() if k != 'p2p_bad_sample'})}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
