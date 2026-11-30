"""Small shared helpers: LF-only writes and subprocess wrapper."""

import json
import subprocess
import sys
from pathlib import Path


def write_text(path: Path, text: str) -> None:
    """Write UTF-8 text with LF line endings regardless of platform."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_json(path: Path, data) -> None:
    write_text(path, json.dumps(data, indent=2, sort_keys=True) + "\n")


def run(cmd, *, cwd=None, check=True, capture=False, log_path: Path | None = None):
    """Run a command (list form, no shell). Optionally tee combined output to a log file."""
    cmd = [str(c) for c in cmd]
    print("$ " + " ".join(cmd), flush=True)
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w", encoding="utf-8", newline="\n") as log:
            proc = subprocess.Popen(
                cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
            )
            for line in proc.stdout:
                log.write(line)
                sys.stdout.write(line)
            proc.wait()
        if check and proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, cmd)
        return proc.returncode
    res = subprocess.run(
        cmd, cwd=cwd, check=check, text=True, encoding="utf-8", errors="replace",
        capture_output=capture,
    )
    return res.stdout.strip() if capture else res.returncode
