"""Central constants and paths. All paths are pathlib-based (Windows-safe)."""

from pathlib import Path

REPO_URL = "https://github.com/pallets/click"
BASE_TAG = "8.5.1"
BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
LICENSE = "BSD-3-Clause"

PYTHON_IMAGE = "python:3.13-slim"  # digest-pinned later by `factory pin-image`
PYTEST_VERSION = "9.2.0"

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = ROOT / "factory"
ASSETS_DIR = PACKAGE_DIR / "assets"
WORK_DIR = ROOT / ".work"
CLICK_DIR = WORK_DIR / "click"
SURFACE_PATH = WORK_DIR / "surface.json"
PLAN_PATH = ROOT / "plan.json"
DOCKER_CTX_DIR = WORK_DIR / "docker"
BASELINE_DIR = WORK_DIR / "baseline"
BASELINE_P2P_PATH = WORK_DIR / "baseline_p2p.json"

BASE_IMAGE_TAG = f"click-task-base:{BASE_TAG}"

import tempfile  # noqa: E402

PROMPTS_DIR = PACKAGE_DIR / "prompts"
GEN_DIR = ROOT / "generations"
TASKS_DIR = ROOT / "tasks"
REPORTS_DIR = ROOT / "reports"
UPSTREAM_DIR = WORK_DIR / "upstream"
HARBOR_DIR = WORK_DIR / "harbor"
IMAGE_LOCK = ASSETS_DIR / "image.lock.json"
# Worktrees live OUTSIDE the repo so the headless model does not discover this repo's CLAUDE.md.
WT_DIR = Path(tempfile.gettempdir()) / "click-task-factory" / "wt"
SCHEMA_VERSION = "1.4"
TASK_ORG = "falcon"
