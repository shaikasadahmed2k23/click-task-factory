# Task: build a feature-development benchmark task for `pallets/click`

You are generating ONE benchmark task for evaluating coding agents. The repository (pallets/click,
release 8.5.1, Python >= 3.11) is checked out at the base commit. You must produce:

1. the reference **solution** (edits to files under `src/click/` only),
2. a **hidden test file** `test_feature_duration_type.py` that validates the feature,
3. an **instruction.md**: the only thing the evaluated agent will ever see.

## The feature: click.Duration parameter type  (category: new_param_type)

Add a new parameter type `click.Duration(min=None, max=None)` that converts to `datetime.timedelta`.

API
- New class `Duration(ParamType)` in `click/types.py`, exported as `click.Duration` (add it to
  `click/__init__.py`). `Duration.name == "duration"` (so an option's metavar is `DURATION`).
  `__init__(self, min=None, max=None)` stores `self.min` / `self.max` (each a `datetime.timedelta` or `None`).
- Works anywhere a type works, e.g. `@click.option("--timeout", type=click.Duration(), default="30s")`
  (a string default is converted like any other value).

Conversion (`convert(value, param, ctx)`)
- A `datetime.timedelta` instance is returned unchanged (but the bounds below still apply to it).
- Otherwise `value` is converted with `str(value)` and `.strip()`; grammar (case-insensitive):
  * A string consisting only of a non-negative decimal number (`\d+` or `\d+\.\d+`) is a number of
    SECONDS: `"90"` -> 90 s, `"1.5"` -> 1.5 s, `"0"` -> 0.
  * Otherwise it is one or more `<number><unit>` components, `<number>` as above, optionally separated by
    whitespace both between number and unit and between components: `"1h30m"`, `"1h 30m"`, `"1 h 30 m"`,
    `"1.5h"`, `"2W"`. Units: `w` weeks, `d` days, `h` hours, `m` minutes, `s` seconds, `ms` milliseconds.
    (`m` is minutes, `ms` milliseconds; `"5ms"` is 5 milliseconds.) Components may be in any order but
    each unit may occur AT MOST once (`"1h 2h"` is invalid). The result is the sum of all components,
    each converted with `datetime.timedelta(**{unit_keyword: float(number)})`.
  * Everything else is invalid: the empty / whitespace-only string, negative numbers (`"-5s"`), signs,
    a bare number mixed with units (`"1h30"`), unknown units (`"5x"`), missing number (`"h"`),
    leading or trailing dots (`".5h"`, `"1.h"`), commas, etc.
- Invalid input fails via `self.fail(...)` with the exact message `"{value!r} is not a valid duration."`
  where `value` is the original input value.
- Bounds (inclusive) are checked after parsing, `min` first:
  `"{value!r} is shorter than the minimum duration {min}."` if `result < min`, and
  `"{value!r} is longer than the maximum duration {max}."` if `result > max`, where `{min}`/`{max}` is
  `str()` of the bound timedelta (e.g. `0:01:00`, `1 day, 0:00:00`) and `value` is the original input.
  A value equal to a bound is accepted.
- Failures are the usual `BadParameter` errors (exit code 2 with "Invalid value for '--timeout': ...").
- `to_info_dict()` of the type is the inherited default (do not add anything else); no changes to
  other types or to `convert_type`.

## Relevant code at the base commit (for orientation; read the repo for more)

### src/click/types.py :: DateTime (line 522)
```python
class DateTime(ParamType[datetime]):
    """The DateTime type converts date strings into `datetime` objects.

    The format strings which are checked are configurable, but default to some
    common (non-timezone aware) ISO 8601 formats.

    When specifying *DateTime* formats, you should only pass a list or a tuple.
    Other iterables, like generators, may lead to surprising results.

    The format strings are processed using ``datetime.strptime``, and this
    consequently defines the format strings which are allowed.

    Parsing is tried using each format, in order, and the first format which
    parses successfully is used.

    :param formats: A list or tuple of date format strings, in the order in
                    which they should be tried. Defaults to
                    ``'%Y-%m-%d'``, ``'%Y-%m-%dT%H:%M:%S'``,
                    ``'%Y-%m-%d %H:%M:%S'``.
    """

    name = "datetime"

    formats: cabc.Sequence[str]

    def __init__(self, formats: cabc.Sequence[str] | None = None):
        self.formats = formats or [
            "%Y-%m-%d",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
        ]

    def to_info_dict(self) -> DateTimeInfoDict:
        return {"formats": self.formats, **super().to_info_dict()}

    def get_metavar(self, param: Parameter, ctx: Context) -> str:
        return f"[{'|'.join(self.formats)}]"

    def _try_to_convert_date(self, value: t.Any, format: str) -> datetime | None:
        try:
            return datetime.strptime(value, format)
        except ValueError:
            return None

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> datetime:
        if isinstance(value, datetime):
            return value

        for format in self.formats:
            converted = self._try_to_convert_date(value, format)

            if converted is not None:
                return converted

        formats_str = ", ".join(map(repr, self.formats))
        self.fail(
            ngettext(
                "{value!r} does not match the format {format}.",
                "{value!r} does not match the formats {formats}.",
                len(self.formats),
            ).format(value=value, format=formats_str, formats=formats_str),
            param,
            ctx,
        )

    def __repr__(self) -> str:
        return "DateTime"
```

### src/click/types.py :: IntParamType (line 736)
```python
class IntParamType(_NumberParamTypeBase[t.SupportsInt | t.SupportsIndex, int]):
    name = "integer"
    _number_class = int

    def __repr__(self) -> str:
        return "INT"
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
- Write `_draft/instruction.md` and `_draft/test_feature_duration_type.py` (create the `_draft/` directory;
  it is not part of the repo and is collected by the pipeline).
- You can smoke-check ideas with `PYTHONPATH=src python -c "..."`, but do not try to run the whole
  suite; the pipeline validates everything in Docker afterwards.
- Do not touch git state (no commits, no stash). When finished, reply with one short sentence.

