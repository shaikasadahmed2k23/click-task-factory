# Task: build a feature-development benchmark task for `pallets/click`

You are generating ONE benchmark task for evaluating coding agents. The repository (pallets/click,
release 8.5.1, Python >= 3.11) is checked out at the base commit. You must produce:

1. the reference **solution** (edits to files under `src/click/` only),
2. a **hidden test file** `test_feature_command_aliases.py` that validates the feature,
3. an **instruction.md**: the only thing the evaluated agent will ever see.

## The feature: Group command aliases  (category: command_dispatch)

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

## Relevant code at the base commit (for orientation; read the repo for more)

### src/click/core.py :: Command.__init__ (line 1036)
```python
    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:
        #: the name the command thinks it has.  Upon registering a command
        #: on a :class:`Group` the group will default the command name
        #: with this information.  You should instead use the
        #: :class:`Context`\'s :attr:`~Context.info_name` attribute.
        self.name = name

        if context_settings is None:
            context_settings = {}

        #: an optional dictionary with defaults passed to the context.
        self.context_settings = context_settings

        #: the callback to execute when the command fires.  This might be
        #: `None` in which case nothing happens.
        self.callback = callback
        #: the list of parameters for this command in the order they
        #: should show up in the help page and execute.  Eager parameters
        #: will automatically be handled before non eager ones.
        self.params = params or []
        self.help = help
        self.epilog = epilog
        self.options_metavar = options_metavar
        self.short_help = short_help
        self.add_help_option = add_help_option
        self._help_option = None
        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated
```

### src/click/core.py :: Group.add_command (line 1803)
```python
    def add_command(self, cmd: Command, name: str | None = None) -> None:
        """Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        """
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd
```

### src/click/core.py :: Group.get_command (line 1959)
```python
    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        """Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        """
        return self.commands.get(cmd_name)
```

### src/click/core.py :: Group.resolve_command (line 2088)
```python
    def resolve_command(
        self, ctx: Context, args: list[str]
    ) -> tuple[str | None, Command | None, list[str]]:
        cmd_name = make_str(args[0])

        # Get the command
        cmd = self.get_command(ctx, cmd_name)

        # If we can't find the command but there is a normalization
        # function available, we try with that one.
        if cmd is None and ctx.token_normalize_func is not None:
            cmd_name = ctx.token_normalize_func(cmd_name)
            cmd = self.get_command(ctx, cmd_name)

        # If we don't find the command we want to show an error message
        # to the user that it was not provided.  However, there is
        # something else we should do: if the first argument looks like
        # an option we want to kick off parsing again for arguments to
        # resolve things like --help which now should go to the main
        # place.
        if cmd is None and not ctx.resilient_parsing:
            if _split_opt(cmd_name)[0]:
                self.parse_args(ctx, args)
            raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)
        return cmd_name if cmd else None, cmd, args[1:]
```

### src/click/core.py :: Group.format_commands (line 1978)
```python
    def format_commands(self, ctx: Context, formatter: HelpFormatter) -> None:
        """Extra format methods for multi methods that adds all the commands
        after the options.
        """
        commands = []
        for subcommand in self.list_commands(ctx):
            cmd = self.get_command(ctx, subcommand)
            # What is this, the tool lied about a command.  Ignore it
            if cmd is None:
                continue
            if cmd.hidden:
                continue

            commands.append((subcommand, cmd))

        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((subcommand, help))

            if rows:
                with formatter.section(_("Commands")):
                    formatter.write_dl(rows)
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
- Write `_draft/instruction.md` and `_draft/test_feature_command_aliases.py` (create the `_draft/` directory;
  it is not part of the repo and is collected by the pipeline).
- You can smoke-check ideas with `PYTHONPATH=src python -c "..."`, but do not try to run the whole
  suite; the pipeline validates everything in Docker afterwards.
- Do not touch git state (no commits, no stash). When finished, reply with one short sentence.

