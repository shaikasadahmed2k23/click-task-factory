"""Task registry (the 'plan' for Phase 2: only task 1 is defined so far).

Each spec is the single source of truth handed to the generator. `identifiers` are the feature
names checked against upstream main by the novelty step.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class TaskSpec:
    id: str
    slug: str
    category: str
    title: str
    spec: str
    anchors: tuple = ()          # (file, "Class.method" | "Class") whose source is shown to the model
    identifiers: tuple = ()      # new public identifiers, checked for absence from upstream main
    extra: dict = field(default_factory=dict)


COMMAND_ALIASES = TaskSpec(
    id="group-command-aliases",
    slug="command_aliases",
    category="command_dispatch",
    title="Group command aliases",
    anchors=(
        ("src/click/core.py", "Command.__init__"),
        ("src/click/core.py", "Group.add_command"),
        ("src/click/core.py", "Group.get_command"),
        ("src/click/core.py", "Group.resolve_command"),
        ("src/click/core.py", "Group.format_commands"),
    ),
    identifiers=("aliases",),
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
)

TASKS = {t.id: t for t in (COMMAND_ALIASES,)}


def get_task(task_id: str) -> TaskSpec:
    try:
        return TASKS[task_id]
    except KeyError:
        raise SystemExit(f"unknown task id {task_id!r}; known: {', '.join(TASKS)}") from None
