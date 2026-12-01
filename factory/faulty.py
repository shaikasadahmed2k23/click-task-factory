"""`faulty`: build three deliberately defective drafts under generations/_faulty/ (failure-case evidence).

All three derive from the real `choice-allow-prefix` draft and are excluded from the 5 real tasks.
They are run through the REAL pipeline (`generate _faulty/<name> --seed-draft`) to show what each
check catches. Deterministic: rebuilt from the real draft every time.
"""

import shutil
import subprocess

from factory import config
from factory.util import write_json, write_text
from factory.worktree import diff_src, make_worktree, remove_worktree

BASE_TASK = "choice-allow-prefix"
SLUG = "choice_allow_prefix"
TEST = f"test_feature_{SLUG}.py"

ALREADY_PASSING = '''

# --- tests that exercise only pre-existing behaviour (they pass without the feature) ---

def test_exact_match_without_prefix_option():
    cli = make(["start", "stop"])
    r = run(cli, "stop")
    assert r.exit_code == 0
    assert r.output == "'stop'\\n"


def test_invalid_choice_message_is_unchanged():
    c = click.Choice(["a", "b"])
    with pytest.raises(click.BadParameter) as e:
        c.convert("c", None, None)
    assert e.value.message == "'c' is not one of 'a', 'b'."


def test_case_insensitive_exact_match_without_prefix_option():
    cli = make(["Start", "Stop"], case_sensitive=False)
    assert run(cli, "START").output == "'Start'\\n"
'''

WEAK_TESTS = '''import click
import pytest
from click.testing import CliRunner


def _cli(choices):
    @click.command()
    @click.argument("x", type=click.Choice(choices, allow_prefix=True))
    def cli(x):
        click.echo(x)

    return cli


@pytest.mark.parametrize(
    "choices,value",
    [
        (["start", "stop"], "sta"),
        (["start", "stop"], "sto"),
        (["alpha", "beta", "gamma"], "al"),
        (["alpha", "beta", "gamma"], "g"),
        (["red", "green", "blue"], "bl"),
        (["red", "green", "blue"], "r"),
        (["one", "two", "three"], "th"),
        (["one", "two", "three"], "tw"),
    ],
)
def test_prefix_accepted(choices, value):
    result = CliRunner().invoke(_cli(choices), [value])
    assert result.exit_code == 0
'''


def _write_draft(name: str, defect: str, expected: str, patch: bytes, tests: str) -> None:
    src = config.GEN_DIR / BASE_TASK
    out = config.GEN_DIR / "_faulty" / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    write_text(out / "instruction.md", (src / "instruction.md").read_text(encoding="utf-8"))
    (out / "solution.patch").write_bytes(patch)
    write_text(out / TEST, tests)
    write_json(out / "faulty.json", {"base_task": BASE_TASK, "defect": defect, "expected_catch": expected})
    print(f"built {out}")


def build() -> None:
    src = config.GEN_DIR / BASE_TASK
    good_patch = (src / "solution.patch").read_bytes()
    good_tests = (src / TEST).read_text(encoding="utf-8")

    # (a) extra tests that already pass at base
    _write_draft("a-already-passing",
                 "3 extra tests exercise only pre-existing behaviour (pass without the feature)",
                 "package auto-prune removes them; task still validates",
                 good_patch, good_tests.rstrip("\n") + "\n" + ALREADY_PASSING)

    # (b) solution patch without the ambiguous-prefix error
    wt = make_worktree("faulty-b")
    subprocess.run(["git", "apply", str(src / "solution.patch")], cwd=wt, check=True)
    path = wt / "src" / "click" / "types.py"
    text = path.read_text(encoding="utf-8")
    start = text.index("            if len(matches) > 1:\n")
    end = text.index("        self.fail(\n            self.get_invalid_choice_message", start)
    path.write_text(text[:start].rstrip("\n") + "\n\n" + text[end:], encoding="utf-8", newline="\n")
    bad_patch = diff_src(wt)
    remove_worktree(wt)
    _write_draft("b-missing-behaviour",
                 "solution omits the ambiguous-prefix error (falls through to the generic invalid-choice message)",
                 "feature tests fail WITH the solution (oracle != 1.0); repair loop must fix the patch",
                 bad_patch, good_tests)

    # (c) weak tests: only exit_code == 0 on happy-path prefixes
    _write_draft("c-weak-tests",
                 "8 parametrized tests assert only exit_code == 0 on unique prefixes",
                 "mutation kill rate < 80% -> rejected; repair loop must add specific tests",
                 good_patch, WEAK_TESTS)
