# Command aliases for groups

Add alias support to click so a command can be invoked under alternative names.

## API

- `click.Command.__init__` gets a new keyword argument `aliases` (default `None`). It is stored as the public attribute `Command.aliases`, which is always a `tuple` of `str`, in the order given. `None` becomes `()`. Any iterable of strings is accepted. A single `str` is treated as a one-element sequence (`aliases="ls"` gives `("ls",)`). Subclasses such as `Group` inherit it.
- `@click.command(...)`, `@click.group(...)`, `@group.command(...)` and `@group.group(...)` forward `aliases` like any other keyword argument.

```python
@click.group()
def cli(): ...

@cli.command("list", aliases=["ls", "l"])
def list_cmd():
    click.echo("listing")
```

`cli ls`, `cli l` and `cli list` all run the command.

## Lookup and resolution

- `Group.get_command(ctx, name)` returns the command registered under `name`; if none is registered under that name, it returns the command that lists `name` in its `aliases`; otherwise `None`. A registered command name always wins over an alias.
- `Group.resolve_command` returns the canonical name as the first element of its result: the name under which the command is registered in `Group.commands` (the key), not the alias that was typed. Consequently `ctx.invoked_subcommand`, the sub-context's `info_name` and its `command_path` use the canonical name. If the command is not found, behaviour is unchanged.
- `Group.list_commands` is unchanged: aliases are not listed (so shell completion is unaffected). `to_info_dict()` output is unchanged.
- In chain mode (`chain=True`) every token is resolved independently, so aliases and names can be mixed freely.

## Help

In a group's "Commands" section, a command with aliases is shown as `name (alias1, alias2)`, with the aliases in the order given, e.g. `list (ls, l)`. Aliases equal to the command's registered name are omitted from that label. Commands without aliases are rendered as before. Hidden commands remain hidden, with or without aliases. Help text, ordering and alignment rules are otherwise unchanged (the label is simply longer, and alignment/width is computed from the longer label).

Example:

```
Commands:
  list (ls, l)  List things.
  show          Show a thing.
```

## Collisions

`Group.add_command(cmd, name=None)` raises `ValueError` if the name it registers `cmd` under, or any of `cmd.aliases`, is already used, as the registered name or as an alias, by a *different* registered command (a different key in `Group.commands`). The following are not conflicts: an alias equal to the name being registered, and duplicates within one command's own aliases.

The message is exactly:

```
Command {new_name!r} conflicts with command {existing_name!r}: {token!r} is already in use.
```

`new_name` is the name being registered, `existing_name` is the registered name (key) of the other command, and `token` is the colliding string. The new command's name is checked first, then its aliases in order; the first collision is reported. When an error is raised the group is left unchanged.

Registering again under a name that already exists (`add_command(other_cmd, "list")` when `"list"` exists) still just overwrites the entry, as before; the replaced command's aliases stop working. The conflict check ignores the entry being replaced.

`@group.command(...)` and `@group.group(...)` register through `add_command`, so they perform the same check.

Aliases on `CommandCollection` sources need no special handling beyond calling each source's `get_command`.
