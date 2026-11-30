"""Category taxonomy: one behaviour category per task, each mapped to click extension points.

`plan` turns this + .work/surface.json into plan.json (the ONLY source `generate` reads specs from).
Specs are derived from CLAUDE.md's task list, with every detail the CLAUDE.md summary leaves open
pinned down, so that an implementation is fully determined by the instruction.
"""

CATEGORIES = (
    "command_dispatch",
    "param_interaction",
    "type_behaviour_change",
    "new_param_type",
    "help_rendering",
)

ENTRIES = [
    # ------------------------------------------------------------------ 1
    dict(
        id="group-command-aliases", slug="command_aliases", category="command_dispatch",
        title="Group command aliases",
        anchors=[("src/click/core.py", s) for s in (
            "Command.__init__", "Group.add_command", "Group.get_command",
            "Group.resolve_command", "Group.format_commands")],
        identifiers=["aliases"],
        spec="""\
Add command aliases to click.

API
- `Command.__init__` gets a new keyword argument `aliases=None`. It is stored as the public
  attribute `Command.aliases`, always a `tuple` of `str` (`None` -> `()`). Any iterable of strings
  is accepted and stored in the order given; a single `str` is treated as a one-element sequence.
  Subclasses of Command (Group, ...) inherit it. `@click.command(...)` / `@click.group(...)` and
  `@group.command(...)` / `@group.group(...)` forward it, so `@group.command("list", aliases=["ls", "l"])`
  works with no extra code in the decorators.
- `Group.get_command(ctx, name)` returns the command registered under `name`, or, if no command is
  registered under that name, the command that lists `name` in its `aliases`. A real command name
  always wins over an alias.
- `Group.resolve_command` returns the CANONICAL name as its first tuple element: the name under
  which the command is registered in `Group.commands` (the key), not the alias the user typed. So
  `ctx.invoked_subcommand`, the sub-context's `info_name` and `command_path` use the canonical name.
  If the command is not found, behaviour is unchanged.
- `Group.list_commands` is unchanged (aliases are NOT listed, so shell completion and
  `to_info_dict()` are unchanged -- never add keys to any `to_info_dict`).
- Chain mode (`chain=True`): aliases resolve exactly like names; each token is resolved independently.

Help
- In a Group's "Commands" section a command with aliases is shown as `name (alias1, alias2)`, aliases
  in the order given, e.g. `list (ls, l)`. Aliases equal to the command's registered name are omitted
  from this display. Commands without aliases are rendered exactly as before. Hidden commands stay
  hidden (they are not shown, with or without aliases). Help text, ordering and column alignment
  logic are otherwise unchanged (the label is just longer).

Collisions
- `Group.add_command(cmd, name=None)` raises `ValueError` if the name it registers `cmd` under, or any of
  `cmd.aliases`, is already used as the registered NAME or as an ALIAS of a DIFFERENT registered
  command (different key in `Group.commands`). Aliases that equal the name being registered, and
  duplicates inside one command's own aliases, are not conflicts. Message format (exact):
  `"Command {new_name!r} conflicts with command {existing_name!r}: {token!r} is already in use."`
  where `new_name` is the name being registered, `existing_name` the registered name (key) of the other
  command and `token` the colliding string. Check the new command's name first, then its aliases in
  order; the first collision is reported. On error the group is left unchanged.
- Re-registering the SAME name (`add_command(other_cmd, "list")` when "list" exists) still simply
  overwrites, as before; the replaced command's aliases stop working. The conflict check ignores the
  entry being replaced.
- Registering `Group.command(...)`/`group(...)` goes through `add_command`, so it gets the same check.

Not in scope: aliases on CommandCollection sources need no special handling beyond what falls out of
calling each source's `get_command`; no changes to `Context`, parser, or `to_info_dict`.
""",
    ),
    # ------------------------------------------------------------------ 2
    dict(
        id="option-conflicts-with", slug="conflicts_with", category="param_interaction",
        title="Option conflicts_with (mutually exclusive parameters)",
        anchors=[("src/click/core.py", s) for s in (
            "Option.__init__", "Command.parse_args", "Option.get_error_hint",
            "Context.get_parameter_source")],
        identifiers=["conflicts_with"],
        spec="""\
Add mutually-exclusive parameter support to click options.

API
- `Option.__init__` gets a new keyword argument `conflicts_with=None`. It accepts a single parameter
  name (`str`) or an iterable of parameter names, and is stored as the public attribute
  `Option.conflicts_with`, always a `tuple` of `str` in the order given (`None` -> `()`; a single `str`
  becomes a one-element tuple). Names are PARAMETER NAMES as in `Parameter.name` / `ctx.params`
  (e.g. `"yaml"`, not `"--yaml"`). `@click.option(..., conflicts_with=...)` forwards it.

Behaviour
- A parameter counts as "explicitly given" if `ctx.get_parameter_source(name)` is
  `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`. Values coming from defaults
  (`DEFAULT`), `default_map` (`DEFAULT_MAP`) or prompts do NOT count.
- The check runs in `Command.parse_args` (so it also applies to groups and to subcommands), AFTER all
  parameters have been processed, i.e. after the existing loop calling `handle_parse_result`, and is
  skipped completely when `ctx.resilient_parsing` is true (also the unknown-name validation below).
- Procedure: iterate over `self.get_params(ctx)` in declaration order. For each `Option` that has a
  non-empty `conflicts_with`:
  1. Validate every name in its `conflicts_with` against the names of `self.get_params(ctx)`; the
     first unknown name raises `ValueError(f"Option {param.name!r} lists unknown parameter {name!r} in conflicts_with.")`
     (this happens even if the option was not given on the command line). A name equal to the
     option's own name is ignored.
  2. If the option itself is explicitly given, then for each remaining name in the order of the tuple:
     if that parameter is also explicitly given, raise `click.UsageError` (exit code 2, shown as
     the usual "Error: ..." with the command's usage) with message
     `"{a} cannot be used together with {b}."` where `a` is `option.get_error_hint(ctx)` of the
     declaring option and `b` is `get_error_hint(ctx)` of the named parameter, e.g.
     `'--json' cannot be used together with '--yaml'.` The first conflict found stops the check.
- It is enough to declare `conflicts_with` on ONE of the two options; declaring it on both is fine.
  (If both declare it, the option that comes first in declaration order is reported as `a`.)
- When no conflict applies, behaviour is unchanged. The error is raised once, after processing, so
  e.g. a missing required option error still takes precedence (it is raised earlier).
- `to_info_dict()` is NOT changed (never add keys to any to_info_dict) and the help output is unchanged.
""",
    ),
    # ------------------------------------------------------------------ 3
    dict(
        id="choice-allow-prefix", slug="choice_allow_prefix", category="type_behaviour_change",
        title="Choice allow_prefix (unique-prefix matching)",
        anchors=[("src/click/types.py", s) for s in (
            "Choice.__init__", "Choice.normalize_choice", "Choice.convert",
            "Choice.get_invalid_choice_message")],
        identifiers=["allow_prefix"],
        spec="""\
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
""",
    ),
    # ------------------------------------------------------------------ 4
    dict(
        id="duration-param-type", slug="duration_type", category="new_param_type",
        title="click.Duration parameter type",
        anchors=[("src/click/types.py", s) for s in (
            "DateTime", "IntParamType")],
        identifiers=["Duration"],
        spec="""\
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
  * A string consisting only of a non-negative decimal number (`\\d+` or `\\d+\\.\\d+`) is a number of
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
""",
    ),
    # ------------------------------------------------------------------ 5
    dict(
        id="option-help-groups", slug="help_groups", category="help_rendering",
        title="Option help_group (grouped option sections in --help)",
        anchors=[("src/click/core.py", s) for s in (
            "Option.__init__", "Command.format_options", "Command.format_arguments",
            "Group.format_options", "Command.format_help", "Option.get_help_record")],
        identifiers=["help_group"],
        spec="""\
Add grouped option sections to the generated `--help` output.

API
- `Option.__init__` gets a new keyword argument `help_group=None`, stored as the public attribute
  `Option.help_group` (`str | None`). `@click.option(..., help_group="Network")` forwards it.
  `Argument` is unchanged.

Behaviour (in `Command.format_options`)
- Options whose `help_group` is `None` or the empty string `""` are "ungrouped" and stay in the
  existing "Options" section exactly as before (including the `--help` option, which is always
  ungrouped; if there are no ungrouped options with help records the "Options" section is omitted as
  before).
- Every distinct non-empty `help_group` string gets its OWN section whose title is exactly the group
  name (verbatim: no title-casing, no trailing colon), rendered like the "Options" section
  (`formatter.section(name)` + `formatter.write_dl(rows)`; each section aligns its own columns).
- Sections for groups appear AFTER the "Options" section, in order of FIRST appearance of the
  group among `self.get_params(ctx)` (declaration order), and options inside a group keep their
  declaration order. Group names are compared exactly (case-sensitive).
- Hidden options (`hidden=True`, i.e. `get_help_record` returns `None`) are excluded everywhere; a
  group whose options are all hidden is not shown at all (no empty section).
- For a `Group`, `Group.format_options` still calls `Command.format_options` first and then writes the
  "Commands" section, so all option sections come BEFORE "Commands". The other parts of the help
  (usage, help text, "Positional arguments", epilog) are unchanged.
- No change to behaviour of the parser, `to_info_dict()` (never add keys to any to_info_dict), shell
  completion or anything else. Options without `help_group` render byte-for-byte as before.
""",
    ),
]
