"""Pytest plugin: write ``{nodeid: outcome}`` JSON at session end.

Outcomes: passed | failed | error | skipped | xfailed | xpassed.
Output path comes from ``OUTCOMES_PATH`` (default ``/logs/verifier/outcomes.json``).
Load with ``PYTHONPATH=<dir of this file> pytest -p outcomes_plugin``.
"""

import json
import os
from pathlib import Path

_outcomes: dict = {}


def pytest_runtest_logreport(report):
    nodeid = report.nodeid
    wasxfail = hasattr(report, "wasxfail")

    if report.when == "setup":
        if report.failed:
            _outcomes[nodeid] = "error"
        elif report.skipped:
            _outcomes[nodeid] = "xfailed" if wasxfail else "skipped"
    elif report.when == "call":
        if report.passed:
            _outcomes[nodeid] = "xpassed" if wasxfail else "passed"
        elif report.failed:
            _outcomes[nodeid] = "failed"
        elif report.skipped:
            _outcomes[nodeid] = "xfailed" if wasxfail else "skipped"
    elif report.when == "teardown" and report.failed:
        # A teardown error turns an otherwise-passing test into an error.
        _outcomes[nodeid] = "error"


def pytest_collectreport(report):
    if report.failed:
        _outcomes[report.nodeid] = "error"


def pytest_sessionfinish(session, exitstatus):
    path = Path(os.environ.get("OUTCOMES_PATH", "/logs/verifier/outcomes.json"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(_outcomes, f, indent=1, sort_keys=True)
        f.write("\n")
