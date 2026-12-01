"""Thin Docker helpers shared by package/validate."""

from pathlib import Path

from factory import config
from factory.util import run

FACTORY_MOUNT = "/factory"


def task_image_tag(task_id: str) -> str:
    return "click-task-env:" + task_id.replace("/", "-").lstrip("_")


def build_task_image(task_dir: Path, task_id: str) -> str:
    """Build exactly the image Harbor would build: tasks/<id>/environment/Dockerfile."""
    tag = task_image_tag(task_id)
    run(["docker", "build", "-q", "-t", tag, task_dir / "environment"])
    return tag


def docker_run(tag: str, cmd: list, *, mounts=(), env=None, log_path: Path | None = None) -> int:
    """Run `cmd` in a throw-away container. mounts: (host_path, container_path, read_only)."""
    args = ["docker", "run", "--rm", "-w", "/app"]
    for host, cont, ro in mounts:
        args += ["-v", f"{host}:{cont}" + (":ro" if ro else "")]
    for k, v in (env or {}).items():
        args += ["-e", f"{k}={v}"]
    return run([*args, tag, *cmd], check=False, log_path=log_path)


def assets_mount():
    return (config.ASSETS_DIR, FACTORY_MOUNT, True)
