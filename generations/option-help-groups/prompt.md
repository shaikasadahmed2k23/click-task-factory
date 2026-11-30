# Task: build a feature-development benchmark task for `pallets/click`

You are generating ONE benchmark task for evaluating coding agents. The repository (pallets/click,
release 8.5.1, Python >= 3.11) is checked out at the base commit. You must produce:

1. the reference **solution** (edits to files under `src/click/` only),
2. a **hidden test file** `test_feature_help_groups.py` that validates the feature,
3. an **instruction.md**: the only thing the evaluated agent will ever see.

## The feature: Option help_group (grouped option sections in --help)  (category: help_rendering)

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

## Relevant code at the base commit (for orientation; read the repo for more)

### src/click/core.py :: Option.__init__ (line 2983)
```python
    def __init__(
        self,
        param_decls: cabc.Sequence[str] | None = None,
        show_default: bool | str | None = None,
        prompt: bool | str = False,
        confirmation_prompt: bool | str = False,
        prompt_required: bool = True,
        hide_input: bool = False,
        is_flag: bool | None = None,
        flag_value: t.Any = UNSET,
        multiple: bool = False,
        count: bool = False,
        allow_from_autoenv: bool = True,
        type: types.ParamType[t.Any] | t.Any | None = None,
        help: str | None = None,
        hidden: bool = False,
        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        **attrs: t.Any,
    ) -> None:
        super().__init__(
            param_decls,
            type=type,
            multiple=multiple,
            deprecated=deprecated,
            help=help,
            **attrs,
        )

        # Phase 1: prompt-related attributes. ``_infer_flag_kind`` reads ``self.prompt``
        # and ``self.prompt_required`` so this must run first.
        if prompt is True:
            if not self.name:
                raise TypeError("'name' is required with 'prompt=True'.")

            prompt_text = self.name.replace("_", " ").capitalize()
        elif prompt is False:
            prompt_text = None
        else:
            prompt_text = prompt

        self.prompt = prompt_text
        self.confirmation_prompt = confirmation_prompt
        self.prompt_required = prompt_required
        self.hide_input = hide_input
        self.hidden = hidden

        # Phase 2: flag-kind inference.
        self.is_flag, self._flag_needs_value = self._infer_flag_kind(
            is_flag, flag_value
        )

        # Phase 3: type inference. Override the type set by :meth:`Parameter.__init__`
        # when this option is a flag or a count.
        self.type = self._pick_type(type, flag_value, count, self.is_flag)

        # Phase 4: store the raw ``flag_value`` and ``count`` settings.
        # ``self.flag_value`` and ``self.default`` deliberately keep the :data:`UNSET`
        # sentinel when the user didn't pass them. Auto-derived values are resolved
        # lazily in :meth:`_resolve_lazy_default` and :attr:`flag_activation_value`.
        # Keeping the raw values means ``is UNSET`` reliably answers "did the user pass
        # this?", and any future feature needing the same distinction can reuse it
        # without reintroducing parallel "was it explicit?" tracking.
        self.flag_value = flag_value
        self.count = count
        if count and self.default is UNSET:
            self.default = 0

        self.allow_from_autoenv = allow_from_autoenv
        self.show_default = show_default
        self.show_choices = show_choices
        self.show_envvar = show_envvar

        # Phase 5: validate. Raises on illegal kwarg combinations.
        self._validate(prompt, deprecated)
```

### src/click/core.py :: Command.format_options (line 1296)
```python
    def format_options(self, ctx: Context, formatter: HelpFormatter) -> None:
        """Writes all the options into the formatter if they exist."""
        opts = []
        for param in self.get_params(ctx):
            rv = param.get_help_record(ctx)
            if rv is not None and not isinstance(param, Argument):
                opts.append(rv)

        if opts:
            with formatter.section(_("Options")):
                formatter.write_dl(opts)
```

### src/click/core.py :: Command.format_arguments (line 1308)
```python
    def format_arguments(self, ctx: Context, formatter: HelpFormatter) -> None:
        """Writes all arguments into the formatter, if at least one is documented.

        An argument with no help gets an empty description, the same way an option
        with no help does. That keeps the section an exhaustive list of the
        positional arguments, matching the usage line.
        """
        args = [param for param in self.get_params(ctx) if isinstance(param, Argument)]

        if any(arg.help is not None for arg in args):
            with formatter.section(_("Positional arguments")):
                formatter.write_dl([arg.get_help_record(ctx) for arg in args])
```

### src/click/core.py :: Group.format_options (line 1974)
```python
    def format_options(self, ctx: Context, formatter: HelpFormatter) -> None:
        super().format_options(ctx, formatter)
        self.format_commands(ctx, formatter)
```

### src/click/core.py :: Command.format_help (line 1259)
```python
    def format_help(self, ctx: Context, formatter: HelpFormatter) -> None:
        """Writes the help into the formatter if it exists.

        This is a low-level method called by :meth:`get_help`.

        This calls the following methods:

        -   :meth:`format_usage`
        -   :meth:`format_help_text`
        -   :meth:`format_arguments`
        -   :meth:`format_options`
        -   :meth:`format_epilog`
        """
        self.format_usage(ctx, formatter)
        self.format_help_text(ctx, formatter)
        self.format_arguments(ctx, formatter)
        self.format_options(ctx, formatter)
        self.format_epilog(ctx, formatter)
```

### src/click/core.py :: Option.get_help_record (line 3398)
```python
    def get_help_record(self, ctx: Context) -> tuple[str, str] | None:
        if self.hidden:
            return None

        help = self.help or ""

        extra = self.get_help_extra(ctx)
        extra_items = []
        if "envvars" in extra:
            extra_items.append(
                _("env var: {var}").format(var=", ".join(extra["envvars"]))
            )
        if "default" in extra:
            extra_items.append(_("default: {default}").format(default=extra["default"]))
        if "range" in extra:
            extra_items.append(extra["range"])
        if "required" in extra:
            extra_items.append(_(extra["required"]))

        if extra_items:
            extra_str = "; ".join(extra_items)
            help = f"{help}  [{extra_str}]" if help else f"[{extra_str}]"

        return self.get_help_spec(ctx), help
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
- Write `_draft/instruction.md` and `_draft/test_feature_help_groups.py` (create the `_draft/` directory;
  it is not part of the repo and is collected by the pipeline).
- You can smoke-check ideas with `PYTHONPATH=src python -c "..."`, but do not try to run the whole
  suite; the pipeline validates everything in Docker afterwards.
- Do not touch git state (no commits, no stash). When finished, reply with one short sentence.

