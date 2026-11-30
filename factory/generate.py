"""`generate`: produce a draft in generations/<id>/ with one of three backends.

Draft format: meta.json, instruction.md, solution.patch, test_feature_<slug>.py, prompt.md
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from factory import config
from factory.specs import TaskSpec, get_task
from factory.util import write_json, write_text
from factory.worktree import diff_src, make_worktree, remove_worktree

BACKENDS = ("claude-code", "anthropic", "replay")
DRAFT_FILES = ("meta.json", "instruction.md", "solution.patch", "prompt.md")


# --------------------------------------------------------------------------- prompt

def _anchor_source(click_dir: Path, spec: TaskSpec) -> str:
    out = []
    for rel, sym in spec.anchors:
        src = (click_dir / rel).read_text(encoding="utf-8")
        tree = ast.parse(src)
        lines = src.splitlines()
        cls_name, _, meth = sym.partition(".")
        node = next((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name), None)
        if node is not None and meth:
            node = next((n for n in node.body
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == meth), None)
        if node is None:
            continue
        start = (node.decorator_list[0].lineno if node.decorator_list else node.lineno)
        out.append(f"### {rel} :: {sym} (line {start})\n```python\n" +
                   "\n".join(lines[start - 1:node.end_lineno]) + "\n```")
    return "\n\n".join(out)


def build_prompt(spec: TaskSpec, backend: str, click_dir: Path) -> str:
    template = (config.PROMPTS_DIR / "generate.md").read_text(encoding="utf-8")
    fmt_file = "output_anthropic.md" if backend == "anthropic" else "output_claude_code.md"
    fmt = (config.PROMPTS_DIR / fmt_file).read_text(encoding="utf-8")
    text = template.replace("{{OUTPUT_FORMAT}}", fmt)
    for key, val in {
        "SLUG": spec.slug, "TITLE": spec.title, "CATEGORY": spec.category,
        "SPEC": spec.spec.strip(), "ANCHORS": _anchor_source(click_dir, spec),
    }.items():
        text = text.replace("{{" + key + "}}", val)
    return text.replace("\r\n", "\n")


# --------------------------------------------------------------------------- backends

def _claude_code(spec: TaskSpec, prompt: str, out: Path, model: str) -> dict:
    wt = make_worktree(f"gen-{spec.id}")
    cmd = ["claude", "-p", "--output-format", "json", "--model", model,
           "--permission-mode", "acceptEdits",
           "--allowedTools", "Read,Edit,Write,Glob,Grep,Bash(python:*)"]
    print(f"$ {' '.join(cmd)}   (cwd={wt})", flush=True)
    proc = subprocess.run(cmd, cwd=wt, input=prompt, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=3600)
    write_text(out / "claude_stdout.json", proc.stdout)
    if proc.returncode:
        raise RuntimeError(f"claude -p failed ({proc.returncode}): {proc.stderr[-2000:]}")
    try:
        result = json.loads(proc.stdout)
    except ValueError:
        result = {}
    draft = wt / "_draft"
    for name in ("instruction.md", f"test_feature_{spec.slug}.py"):
        if not (draft / name).exists():
            raise RuntimeError(f"model did not write _draft/{name}")
        write_text(out / name, (draft / name).read_bytes().decode("utf-8").replace("\r\n", "\n"))
    patch = diff_src(wt)
    if not patch.strip():
        raise RuntimeError("model produced an empty solution patch")
    (out / "solution.patch").write_bytes(patch)
    remove_worktree(wt)
    models = sorted((result.get("modelUsage") or {}).keys())
    return {"generator": "claude-code (headless `claude -p`)", "models_used": models,
            "cost_usd": result.get("total_cost_usd"), "num_turns": result.get("num_turns")}


_EDIT_RE = re.compile(r"### EDIT (src/click/\S+)\n<<<<<<< SEARCH\n(.*?)\n=======\n(.*?)\n>>>>>>> REPLACE", re.S)
_FILE_RE = re.compile(r"### FILE (\S+)\n```\w*\n(.*?)\n```", re.S)


def _anthropic(spec: TaskSpec, prompt: str, out: Path, model: str) -> dict:
    try:
        import anthropic
    except ImportError:
        raise SystemExit("pip install anthropic (needed for the 'anthropic' backend)") from None
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set")
    msg = anthropic.Anthropic().messages.create(
        model=model, max_tokens=32000, messages=[{"role": "user", "content": prompt}])
    text = "".join(b.text for b in msg.content if b.type == "text")
    write_text(out / "anthropic_response.md", text)

    wt = make_worktree(f"gen-{spec.id}")
    for rel, search, repl in _EDIT_RE.findall(text):
        path = wt / rel
        src = path.read_text(encoding="utf-8")
        if src.count(search) != 1:
            raise RuntimeError(f"SEARCH block for {rel} matched {src.count(search)} times")
        write_text(path, src.replace(search, repl))
    files = dict(_FILE_RE.findall(text))
    for name in ("instruction.md", f"test_feature_{spec.slug}.py"):
        if name not in files:
            raise RuntimeError(f"response is missing FILE {name}")
        write_text(out / name, files[name] + "\n")
    patch = diff_src(wt)
    if not patch.strip():
        raise RuntimeError("response produced an empty solution patch")
    (out / "solution.patch").write_bytes(patch)
    remove_worktree(wt)
    return {"generator": "anthropic API", "models_used": [msg.model],
            "usage": {"input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens}}


def _replay(spec: TaskSpec, out: Path) -> dict:
    missing = [f for f in (*DRAFT_FILES, f"test_feature_{spec.slug}.py") if not (out / f).exists()]
    if missing:
        raise SystemExit(f"replay: {out} is missing {missing}")
    return json.loads((out / "meta.json").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- entry

def generate(task_id: str, backend: str = "claude-code", model: str | None = None) -> Path:
    spec = get_task(task_id)
    out = config.GEN_DIR / task_id
    from factory.analyze import checkout
    click_dir = checkout()

    if backend == "replay":
        _replay(spec, out)
        print(f"replay: using cached draft {out}")
        return out

    out.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(spec, backend, click_dir)
    write_text(out / "prompt.md", prompt)
    if backend == "claude-code":
        info = _claude_code(spec, prompt, out, model or "sonnet")
    elif backend == "anthropic":
        info = _anthropic(spec, prompt, out, model or "claude-sonnet-5-5")
    else:
        raise SystemExit(f"unknown backend {backend}")

    meta = {"task_id": spec.id, "slug": spec.slug, "category": spec.category, "title": spec.title,
            "identifiers": list(spec.identifiers), "backend": backend, **info}
    write_json(out / "meta.json", meta)
    print(f"draft written to {out}")
    return out
