# Task: build a feature-development benchmark task for `pallets/click`

You are generating ONE benchmark task for evaluating coding agents. The repository (pallets/click,
release 8.5.1, Python >= 3.11) is checked out at the base commit. You must produce:

1. the reference **solution** (edits to files under `src/click/` only),
2. a **hidden test file** `test_feature_{{SLUG}}.py` that validates the feature,
3. an **instruction.md**: the only thing the evaluated agent will ever see.

## The feature: {{TITLE}}  (category: {{CATEGORY}})

{{SPEC}}

## Relevant code at the base commit (for orientation; read the repo for more)

{{ANCHORS}}

## Hard rules (all are checked automatically; violating any makes the task invalid)

1. This is a FEATURE task. Do not fix unrelated bugs. Existing behaviour and output must NOT change.
2. Never add keys to any `to_info_dict()` (it would break `tests/test_info_dict.py`).
3. New keyword arguments default to the old behaviour. If a new name is public, export it from
   `src/click/__init__.py`.
4. The full existing test-suite (2434 passing tests) must still pass. `pyproject.toml` has
   `filterwarnings = ["error"]`: any warning raised in any test is a failure. Never emit warnings.
5. Only edit files under `src/click/`. Do NOT edit or add anything under `tests/`, docs, or CHANGES.
   Keep the diff minimal and idiomatic (match surrounding style and type annotations).
6. Feature tests:
   - 8-10 test functions in one file, all using `click.testing.CliRunner` (or direct API calls).
     No network, no real credentials, no sleeping, no dependence on test order or on the host.
   - Import only the standard library, `pytest` and `click` at module level. Access every NEW API
     (e.g. `click.Foo`) inside the test functions, never via `from click import NewName` at module
     level (a failed import at base would hide every other test).
   - EVERY test must FAIL on the unmodified base commit and PASS with your solution. A test that
     passes without the feature is useless and will be deleted. In particular, "unchanged behaviour"
     checks belong to the existing suite, not here. Make failures real assertion/TypeError failures.
   - Cover: the main behaviour, each rule and each documented edge case / error message in the
     instruction, plus interactions (e.g. chain mode, hidden items, default behaviour). Assert exact
     strings where the instruction defines exact strings. Prefer several specific tests over one
     giant test, and make assertions strict enough that a subtly wrong implementation would fail.
7. instruction.md:
   - Written for a software engineer who has only the repo, not the solution. It must state the exact
     API names, parameter names, defaults, types, exact error-message formats, ordering rules and
     edge cases, so that a correct implementation is fully determined by the instruction alone.
   - It must NOT mention tests, graders, hidden tests, this benchmark, or the reference solution, and
     must not paste solution code. Describe behaviour, not implementation. Include 1-2 short usage
     examples with their expected output. Plain Markdown, no front matter.
   - Every behaviour that the tests assert must be derivable from it, and vice versa.
8. Keep the spec above authoritative; where it is silent, choose the most natural behaviour and
   then state it in the instruction.

{{OUTPUT_FORMAT}}
