"""Build the base Docker image and run the full click suite INSIDE it -> baseline_p2p.json."""

import json

from factory import config
from factory.util import run, write_json, write_text


def pinned_image() -> str:
    """`python:3.13-slim@sha256:...` from image.lock.json (falls back to the tag if not pinned yet)."""
    if config.IMAGE_LOCK.exists():
        return json.loads(config.IMAGE_LOCK.read_text(encoding="utf-8"))["ref"]
    return config.PYTHON_IMAGE


def pin_image() -> str:
    """Resolve the python tag to its manifest-list digest and store it in image.lock.json."""
    out = run(["docker", "buildx", "imagetools", "inspect", config.PYTHON_IMAGE], capture=True)
    digest = next(l.split()[1] for l in out.splitlines() if l.startswith("Digest:"))
    ref = f"{config.PYTHON_IMAGE}@{digest}"
    write_json(config.IMAGE_LOCK, {"image": config.PYTHON_IMAGE, "digest": digest, "ref": ref})
    print(f"pinned {ref}")
    return ref


def render_dockerfile(base_image: str | None = None) -> str:
    base_image = base_image or pinned_image()
    text = (config.ASSETS_DIR / "Dockerfile.template").read_text(encoding="utf-8")
    for key, val in {
        "BASE_IMAGE": base_image,
        "REPO_URL": config.REPO_URL,
        "BASE_COMMIT": config.BASE_COMMIT,
        "PYTEST_VERSION": config.PYTEST_VERSION,
    }.items():
        text = text.replace("{{" + key + "}}", val)
    return text.replace("\r\n", "\n")


def build_image() -> None:
    write_text(config.DOCKER_CTX_DIR / "Dockerfile", render_dockerfile())
    run(["docker", "build", "-t", config.BASE_IMAGE_TAG, config.DOCKER_CTX_DIR])


def run_baseline() -> dict:
    build_image()
    out = config.BASELINE_DIR
    out.mkdir(parents=True, exist_ok=True)
    outcomes_file = out / "outcomes.json"
    outcomes_file.unlink(missing_ok=True)

    cmd = [
        "docker", "run", "--rm",
        "-v", f"{config.ASSETS_DIR}:/factory:ro",
        "-v", f"{out}:/out",
        "-e", "PYTHONPATH=/factory",
        "-e", "OUTCOMES_PATH=/out/outcomes.json",
        "-w", "/app",
        config.BASE_IMAGE_TAG,
        "python", "-m", "pytest", "-p", "outcomes_plugin", "--continue-on-collection-errors",
        "-p", "no:cacheprovider", "-q", "tests/",
    ]
    # pytest exits non-zero on failures; we still want the outcomes, so don't raise.
    run(cmd, check=False, log_path=out / "pytest.log")

    if not outcomes_file.exists():
        raise RuntimeError(f"no outcomes written; see {out / 'pytest.log'}")
    outcomes = json.loads(outcomes_file.read_text(encoding="utf-8"))

    counts: dict = {}
    for o in outcomes.values():
        counts[o] = counts.get(o, 0) + 1
    passed = sorted(t for t, o in outcomes.items() if o == "passed")
    write_json(config.BASELINE_P2P_PATH, passed)
    write_json(out / "counts.json", counts)

    print("\n=== BASELINE (inside Docker) ===")
    for k in sorted(counts):
        print(f"  {k:8s} {counts[k]}")
    print(f"  total    {len(outcomes)}")
    print(f"saved {len(passed)} passing ids -> {config.BASELINE_P2P_PATH}")
    return counts
