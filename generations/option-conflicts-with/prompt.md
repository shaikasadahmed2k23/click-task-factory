# Task: build a feature-development benchmark task for `pallets/click`

You are generating ONE benchmark task for evaluating coding agents. The repository (pallets/click,
release 8.5.1, Python >= 3.11) is checked out at the base commit. You must produce:

1. the reference **solution** (edits to files under `src/click/` only),
2. a **hidden test file** `test_feature_conflicts_with.py` that validates the feature,
3. an **instruction.md**: the only thing the evaluated agent will ever see.

## The feature: Option conflicts_with (mutually exclusive parameters)  (category: param_interaction)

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

### src/click/core.py :: Command.parse_args (line 1367)
```python
    def parse_args(self, ctx: Context, args: list[str]) -> list[str]:
        if not args and self.no_args_is_help and not ctx.resilient_parsing:
            raise NoArgsIsHelpError(ctx)

        parser = self.make_parser(ctx)
        opts, args, param_order = parser.parse_args(args=args)

        for param in iter_params_for_processing(param_order, self.get_params(ctx)):
            _, args = param.handle_parse_result(ctx, opts, args)

        # We now have all parameters' values into `ctx.params`, but the data may contain
        # the `UNSET` sentinel.
        # Convert `UNSET` to `None` to ensure that the user doesn't see `UNSET`.
        #
        # Waiting until after the initial parse to convert allows us to treat `UNSET`
        # more like a missing value when multiple params use the same name.
        for name, value in ctx.params.items():
            if value is UNSET:
                ctx.params[name] = None

        if args and not ctx.allow_extra_args and not ctx.resilient_parsing:
            ctx.fail(
                ngettext(
                    "Got unexpected extra argument ({args})",
                    "Got unexpected extra arguments ({args})",
                    len(args),
                ).format(args=" ".join(map(str, args)))
            )

        ctx.args = args
        ctx._opt_prefixes.update(parser._opt_prefixes)
        return args
```

### src/click/core.py :: Option.get_error_hint (line 3254)
```python
    def get_error_hint(self, ctx: Context | None) -> str:
        result = super().get_error_hint(ctx)
        if self.show_envvar and self.envvar:
            envvars = [self.envvar] if isinstance(self.envvar, str) else self.envvar
            # An environment variable is allowed to feature a space or a comma on all
            # platforms, hence the quotes around each.
            var_str = ", ".join(f"'{var}'" for var in envvars)
            result += f" (env var: {var_str})"
        return result
```

### src/click/core.py :: Context.get_parameter_source (line 941)
```python
    def get_parameter_source(self, name: str) -> ParameterSource | None:
        """Get the source of a parameter. This indicates the location
        from which the value of the parameter was obtained.

        This can be useful for determining when a user specified a value
        on the command line that is the same as the default value. It
        will be :attr:`~click.core.ParameterSource.DEFAULT` only if the
        value was actually taken from the default.

        :param name: The name of the parameter.
        :rtype: ParameterSource

        .. versionchanged:: 8.0
            Returns ``None`` if the parameter was not provided from any
            source.
        """
        return self._parameter_source.get(name)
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
- Write `_draft/instruction.md` and `_draft/test_feature_conflicts_with.py` (create the `_draft/` directory;
  it is not part of the repo and is collected by the pipeline).
- You can smoke-check ideas with `PYTHONPATH=src python -c "..."`, but do not try to run the whole
  suite; the pipeline validates everything in Docker afterwards.
- Do not touch git state (no commits, no stash). When finished, reply with one short sentence.

