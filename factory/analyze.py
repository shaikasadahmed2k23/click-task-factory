"""`analyze`: check out click at the base commit and AST-scan src/click -> surface.json."""

import ast
from pathlib import Path

from factory import config
from factory.util import run, write_json

# Hook-style methods that subclasses/features are expected to override or extend.
EXTENSION_METHODS = {
    "get_command", "list_commands", "resolve_command", "add_command", "command", "group",
    "make_context", "parse_args", "invoke", "main", "get_params", "get_usage", "get_help",
    "get_help_record", "get_error_hint", "handle_parse_result", "process_value",
    "type_cast_value", "value_is_missing", "consume_value", "get_default", "resolve_envvar_value",
    "convert", "fail", "shell_complete", "get_metavar", "get_missing_message", "to_info_dict",
    "make_parser", "add_to_parser", "format_help", "format_usage", "format_options",
    "format_commands", "format_epilog", "format_help_text",
}
KEY_CLASSES = ("Parameter", "Option", "Argument", "Command", "Group", "Context", "ParamType", "Choice")


def checkout() -> Path:
    """Fetch exactly BASE_COMMIT into .work/click (idempotent)."""
    d = config.CLICK_DIR
    if not (d / ".git").exists():
        d.mkdir(parents=True, exist_ok=True)
        run(["git", "init", "-q"], cwd=d)
        run(["git", "remote", "add", "origin", config.REPO_URL], cwd=d)
    head = run(["git", "rev-parse", "HEAD"], cwd=d, check=False, capture=True)
    if head != config.BASE_COMMIT:
        run(["git", "fetch", "-q", "--depth", "1", "origin", config.BASE_COMMIT], cwd=d)
        run(["git", "checkout", "-q", "--force", config.BASE_COMMIT], cwd=d)
    head = run(["git", "rev-parse", "HEAD"], cwd=d, capture=True)
    if head != config.BASE_COMMIT:
        raise RuntimeError(f"checkout mismatch: {head} != {config.BASE_COMMIT}")
    return d


def _name(node) -> str:
    return ast.unparse(node)


def _base_name(base: str) -> str:
    """'t.Generic[X]' / 'ParamType[str]' / 'click.Foo' -> bare class name."""
    return base.split("[")[0].split(".")[-1]


def _args(fn: ast.FunctionDef) -> list[dict]:
    a = fn.args
    out = []
    pos = a.posonlyargs + a.args
    defaults = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    for arg, dflt in zip(pos, defaults):
        out.append({"name": arg.arg, "default": _name(dflt) if dflt is not None else None,
                    "annotation": _name(arg.annotation) if arg.annotation else None})
    if a.vararg:
        out.append({"name": "*" + a.vararg.arg, "default": None, "annotation": None})
    for arg, dflt in zip(a.kwonlyargs, a.kw_defaults):
        out.append({"name": arg.arg, "default": _name(dflt) if dflt is not None else None,
                    "annotation": _name(arg.annotation) if arg.annotation else None, "kwonly": True})
    if a.kwarg:
        out.append({"name": "**" + a.kwarg.arg, "default": None, "annotation": None})
    return out


def _scan_module(path: Path, rel: str) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
    classes, functions = {}, {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = {}
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    methods[item.name] = {
                        "lineno": item.lineno, "end_lineno": item.end_lineno,
                        "args": _args(item),
                        "decorators": [_name(d) for d in item.decorator_list],
                    }
            classes[node.name] = {
                "lineno": node.lineno, "end_lineno": node.end_lineno,
                "bases": [_name(b) for b in node.bases],
                "methods": methods,
            }
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions[node.name] = {"lineno": node.lineno, "end_lineno": node.end_lineno,
                                    "args": _args(node)}
    return {"path": rel, "classes": classes, "functions": functions}


def _public_api(init_path: Path) -> list[dict]:
    """Names exported by click/__init__.py via `from .x import a as a`."""
    tree = ast.parse(init_path.read_text(encoding="utf-8"))
    api = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.level == 1:
            for alias in node.names:
                api.append({"name": alias.asname or alias.name, "module": node.module})
    return sorted(api, key=lambda e: e["name"])


def build_surface(src: Path) -> dict:
    modules = {}
    for p in sorted(src.glob("*.py")):
        modules[p.name] = _scan_module(p, f"src/click/{p.name}")

    # Class index: name -> (module, info)
    index = {c: (m, info) for m, mod in modules.items() for c, info in mod["classes"].items()}

    def subclasses_of(root: str) -> list[str]:
        found, changed = {root}, True
        while changed:
            changed = False
            for name, (_, info) in index.items():
                if name not in found and any(_base_name(b) in found for b in info["bases"]):
                    found.add(name)
                    changed = True
        return sorted(found - {root})

    def kwargs_of(cls: str) -> list[dict]:
        m, info = index[cls]
        return info["methods"].get("__init__", {}).get("args", [])

    def kwargs_with_inherited(cls: str) -> dict:
        """__init__ kwargs for cls, plus the ones inherited via the first base that defines it."""
        chain, cur = [], cls
        while cur in index:
            chain.append(cur)
            bases = [_base_name(b) for b in index[cur][1]["bases"]]
            cur = next((b for b in bases if b in index), None)
        return {c: [a["name"] for a in kwargs_of(c)] for c in chain if "__init__" in index[c][1]["methods"]}

    format_methods = {
        f"{c}.{m}": {"module": mod, "lineno": mi["lineno"]}
        for c, (mod, info) in index.items() for m, mi in info["methods"].items()
        if m.startswith("format_")
    }
    # Module-level formatting helpers (formatting.py etc.)
    format_functions = {
        f"{mn}:{fn}": {"lineno": fi["lineno"]}
        for mn, mod in modules.items() for fn, fi in mod["functions"].items() if fn.startswith("format_")
    }

    extension_points = {}
    for c, (mod, info) in index.items():
        hits = {m: {"lineno": mi["lineno"], "args": [a["name"] for a in mi["args"]]}
                for m, mi in info["methods"].items() if m in EXTENSION_METHODS}
        if hits and (c in KEY_CLASSES or c in subclasses_of("ParamType") or c in subclasses_of("Parameter")):
            extension_points[c] = {"module": mod, "methods": hits}

    return {
        "repo": config.REPO_URL,
        "base_tag": config.BASE_TAG,
        "base_commit": config.BASE_COMMIT,
        "public_api": _public_api(src / "__init__.py"),
        "param_type_subclasses": {
            c: {"module": index[c][0], "lineno": index[c][1]["lineno"],
                "init_args": [a["name"] for a in kwargs_of(c)]}
            for c in subclasses_of("ParamType")
        },
        "parameter_subclasses": subclasses_of("Parameter"),
        "command_subclasses": subclasses_of("Command"),
        "init_kwargs": {c: kwargs_with_inherited(c) for c in
                        ("Parameter", "Option", "Argument", "Command", "Group", "Context") if c in index},
        "format_methods": format_methods,
        "format_functions": format_functions,
        "extension_points": extension_points,
        "modules": {
            mn: {"path": m["path"], "classes": sorted(m["classes"]), "functions": sorted(m["functions"])}
            for mn, m in modules.items()
        },
        "classes": {c: {"module": m, "lineno": i["lineno"], "end_lineno": i["end_lineno"],
                        "bases": i["bases"], "methods": sorted(i["methods"])}
                    for c, (m, i) in sorted(index.items())},
    }


def analyze() -> dict:
    root = checkout()
    surface = build_surface(root / "src" / "click")
    write_json(config.SURFACE_PATH, surface)
    print(f"wrote {config.SURFACE_PATH}: {len(surface['public_api'])} public names, "
          f"{len(surface['param_type_subclasses'])} ParamType subclasses, "
          f"{len(surface['format_methods'])} format_* methods, "
          f"{len(surface['extension_points'])} classes with extension points")
    return surface
