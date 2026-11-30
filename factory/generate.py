"""Draft generation with three backends (single attempt; the repair loop lives in pipeline.py).

Draft format in generations/<id>/: meta.json, instruction.md, solution.patch,
test_feature_<slug>.py, prompt.md   (+ attempts.json / attempts/ written by the loop)
"""

import ast
import json
import os
import re
import subprocess
from pathlib import Path

from factory import config
from factory.plan import TaskSpec
from factory.util import write_text
from factory.worktree import diff_src, make_worktree, remove_worktree

BACKENDS = ("claude-code", "anthropic", "replay")
DRAFT_FILES = ("meta.json", "instruction.md", "solution.patch", "prompt.md")


# --------------------------------------------------------------------------- prompt

def _anchor_source(click_dir: Path, spec: TaskSpec) -> str:
    out = []
    for a in spec.anchors:
        rel, sym = a["file"], a["symbol"]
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
        start = node.decorator_list[0].lineno if node.decorator_list else node.lineno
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


def repair_section(feedback: dict, backend: str, spec: TaskSpec) -> str:
    prev: Path = feedback["previous_dir"]
    head = ("\n\n---\n\n## REPAIR MODE: your previous attempt FAILED automated validation\n\n")
    if backend == "anthropic":
        body = ("Below are your previous solution patch, test file and instruction. Produce a complete, "
                "corrected set of EDIT/FILE blocks relative to the ORIGINAL base commit (not relative to the "
                "previous patch).\n\n### previous solution.patch\n```diff\n"
                + (prev / "solution.patch").read_text(encoding="utf-8")
                + f"\n```\n\n### previous test_feature_{spec.slug}.py\n```python\n"
                + (prev / f"test_feature_{spec.slug}.py").read_text(encoding="utf-8")
                + "\n```\n\n### previous instruction.md\n```markdown\n"
                + (prev / "instruction.md").read_text(encoding="utf-8") + "\n```\n")
    else:
        body = ("The worktree already contains your previous solution applied to `src/`, and `_draft/` "
                "holds your previous `instruction.md` and test file. Fix the problems below by editing these "
                "files IN PLACE (the final state of `src/` and `_draft/` is collected). Keep what works.\n")
    return (head + body + "\n### Validation failure summary\n\n" + feedback["summary"] +
            "\n\nFix the root causes. Do not weaken the feature spec; do not delete tests just to pass; "
            "if tests are too weak (surviving mutants), ADD specific tests that fail for those mutations.\n")


# --------------------------------------------------------------------------- backends

def _prepare_repair(wt: Path, spec: TaskSpec, feedback: dict) -> None:
    prev: Path = feedback["previous_dir"]
    subprocess.run(["git", "apply", str(prev / "solution.patch")], cwd=wt, check=True)
    draft = wt / "_draft"
    draft.mkdir(exist_ok=True)
    for name in ("instruction.md", f"test_feature_{spec.slug}.py"):
        write_text(draft / name, (prev / name).read_text(encoding="utf-8"))


def _claude_code(spec: TaskSpec, prompt: str, out: Path, model: str, feedback: dict | None) -> dict:
    wt = make_worktree(f"gen-{spec.id}")
    if feedback:
        _prepare_repair(wt, spec, feedback)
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
    return {"generator": "claude-code (headless `claude -p`)",
            "models_used": sorted((result.get("modelUsage") or {}).keys()),
            "cost_usd": result.get("total_cost_usd"), "num_turns": result.get("num_turns")}


_EDIT_RE = re.compile(r"### EDIT (src/click/\S+)\n<<<<<<< SEARCH\n(.*?)\n=======\n(.*?)\n>>>>>>> REPLACE", re.S)
_FILE_RE = re.compile(r"### FILE (\S+)\n```\w*\n(.*?)\n```", re.S)


def _anthropic(spec: TaskSpec, prompt: str, out: Path, model: str, feedback: dict | None) -> dict:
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
            "cost_usd": None, "num_turns": 1,
            "usage": {"input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens}}


def check_replay(spec: TaskSpec, out: Path) -> dict:
    missing = [f for f in (*DRAFT_FILES, f"test_feature_{spec.slug}.py") if not (out / f).exists()]
    if missing:
        raise SystemExit(f"replay: {out} is missing {missing}")
    return json.loads((out / "meta.json").read_text(encoding="utf-8"))


def generate_once(spec: TaskSpec, backend: str, model: str | None, out: Path,
                  feedback: dict | None = None) -> dict:
    """One generation attempt into `out`. Returns {generator, models_used, cost_usd, num_turns, ...}."""
    from factory.analyze import checkout
    out.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(spec, backend, checkout())
    if feedback:
        prompt += repair_section(feedback, backend, spec)
    write_text(out / "prompt.md", prompt)
    if backend == "claude-code":
        return _claude_code(spec, prompt, out, model or "sonnet", feedback)
    if backend == "anthropic":
        return _anthropic(spec, prompt, out, model or "claude-sonnet-5-5", feedback)
    raise SystemExit(f"backend {backend!r} cannot generate")
