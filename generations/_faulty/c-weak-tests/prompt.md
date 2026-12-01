# Task: build a feature-development benchmark task for `pallets/click`

You are generating ONE benchmark task for evaluating coding agents. The repository (pallets/click,
release 8.5.1, Python >= 3.11) is checked out at the base commit. You must produce:

1. the reference **solution** (edits to files under `src/click/` only),
2. a **hidden test file** `test_feature_choice_allow_prefix.py` that validates the feature,
3. an **instruction.md**: the only thing the evaluated agent will ever see.

## The feature: Choice allow_prefix (unique-prefix matching)  (category: type_behaviour_change)

Add optional unique-prefix matching to `click.Choice`.

API
- `Choice.__init__(choices, case_sensitive=True, allow_prefix=False)`; the new keyword is stored as
  the public attribute `Choice.allow_prefix` (a `bool`).
- Default `False` leaves everything unchanged.

Behaviour when `allow_prefix=True` (in `Choice.convert`)
- Matching works on NORMALIZED values (`normalize_choice`: token_normalize_func, casefolding when
  `case_sensitive=False`, enum member NAMES for enum choices), exactly as the existing exact match.
- An exact match of the normalized input against a normalized choice ALWAYS wins, even if it is
  also a prefix of other choices (`"start"` with choices `start`, `starting` -> `start`).
- Otherwise, if the normalized input is non-empty and is a prefix (`str.startswith`) of exactly one
  normalized choice, that choice's ORIGINAL value (the object passed in `choices`, e.g. the enum
  member) is returned.
- If it is a prefix of two or more normalized choices, conversion fails via `self.fail(...)`
  with the message (exact)
  `"{value!r} is ambiguous, could be: {candidates}."` where `value` is the ORIGINAL input value as
  given, and `candidates` is the matching NORMALIZED choice values, each `repr()`ed, joined with
  `", "`, in the order of `choices`. Example: `'st' is ambiguous, could be: 'stage', 'start'.`
- If it is a prefix of none (or the input is the empty string, which never matches by prefix) the
  existing "is not one of ..." failure is raised unchanged.
- Case handling: with `case_sensitive=False` the comparison is casefolded on both sides; with
  `case_sensitive=True` prefix matching is case sensitive.
- Do NOT change `to_info_dict()` (never add keys to any to_info_dict), `shell_complete`, `get_metavar`,
  `get_missing_message` or `get_invalid_choice_message`.

## Relevant code at the base commit (for orientation; read the repo for more)

### src/click/types.py :: Choice.__init__ (line 375)
```python
    def __init__(
        self, choices: cabc.Iterable[_ValueT_co], case_sensitive: bool = True
    ) -> None:
        self.choices = tuple(choices)
        self.case_sensitive = case_sensitive
```

### src/click/types.py :: Choice.normalize_choice (line 406)
```python
    def normalize_choice(self, choice: object, ctx: Context | None) -> str:
        """
        Normalize a choice value, used to map a passed string to a choice.
        Each choice must have a unique normalized value.

        By default uses :meth:`Context.token_normalize_func` and if not case
        sensitive, convert it to a casefolded value.

        .. versionadded:: 8.2.0
        """
        normed_value = choice.name if isinstance(choice, enum.Enum) else str(choice)

        if ctx is not None and ctx.token_normalize_func is not None:
            normed_value = ctx.token_normalize_func(normed_value)

        if not self.case_sensitive:
            normed_value = normed_value.casefold()

        return normed_value
```

### src/click/types.py :: Choice.convert (line 454)
```python
    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> _ValueT_co:
        """
        For a given value from the parser, normalize it and find its
        matching normalized value in the list of choices. Then return the
        matched "original" choice.
        """
        normed_value = self.normalize_choice(choice=value, ctx=ctx)
        normalized_mapping = self._normalized_mapping(ctx=ctx)

        try:
            return next(
                original
                for original, normalized in normalized_mapping.items()
                if normalized == normed_value
            )
        except StopIteration:
            self.fail(
                self.get_invalid_choice_message(value=value, ctx=ctx),
                param=param,
                ctx=ctx,
            )
```

### src/click/types.py :: Choice.get_invalid_choice_message (line 478)
```python
    def get_invalid_choice_message(self, value: t.Any, ctx: Context | None) -> str:
        """Get the error message when the given choice is invalid.

        :param value: The invalid value.

        .. versionadded:: 8.2
        """
        choices_str = ", ".join(map(repr, self._normalized_mapping(ctx=ctx).values()))
        return ngettext(
            "{value!r} is not {choice}.",
            "{value!r} is not one of {choices}.",
            len(self.choices),
        ).format(value=value, choice=choices_str, choices=choices_str)
```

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

## How to deliver (you are running headless in a git worktree of the base commit)

- Edit the solution directly in `src/click/`.
- Write `_draft/instruction.md` and `_draft/test_feature_choice_allow_prefix.py` (create the `_draft/` directory;
  it is not part of the repo and is collected by the pipeline).
- You can smoke-check ideas with `PYTHONPATH=src python -c "..."`, but do not try to run the whole
  suite; the pipeline validates everything in Docker afterwards.
- Do not touch git state (no commits, no stash). When finished, reply with one short sentence.



---

## REPAIR MODE: your previous attempt FAILED automated validation

The worktree already contains your previous solution applied to `src/`, and `_draft/` holds your previous `instruction.md` and test file. Fix the problems below by editing these files IN PLACE (the final state of `src/` and `_draft/` is collected). Keep what works.

### Validation failure summary

Failed checks: mutation_kill_rate_ge_80

- nop: reward=0.0 f2p_passing=0/8 p2p_bad=0
- oracle: reward=1.0 f2p_passing=8/8 p2p_bad=0
- mutation: killed 6/16 (target >= 80%). SURVIVING mutants (a test must fail for each of these; lines are in the solved tree, `file:line`):
    * src/click/types.py:376  stmt AnnAssign -> pass
    * src/click/types.py:381  bool True->False
    * src/click/types.py:382  bool False->True
    * src/click/types.py:481  boolop And->Or
    * src/click/types.py:489  int 0->1
    * src/click/types.py:491  cmp Gt->LtE
    * src/click/types.py:491  int 1->2
    * src/click/types.py:492  stmt Assign -> pass
    * src/click/types.py:493  stmt Expr -> pass
    * src/click/types.py:501  stmt Expr -> pass

Fix the root causes. Do not weaken the feature spec; do not delete tests just to pass; if tests are too weak (surviving mutants), ADD specific tests that fail for those mutations.
