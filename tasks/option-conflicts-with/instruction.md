# Mutually exclusive options: `conflicts_with`

Add support for declaring that options cannot be used together.

## API

`click.Option.__init__` (and therefore `@click.option(...)`) accepts a new keyword argument `conflicts_with=None`. It takes either a single parameter name (`str`) or an iterable of parameter names. It is stored as the public attribute `Option.conflicts_with`, which is always a `tuple` of `str` in the order given: `None` becomes `()`, and a single `str` becomes a one-element tuple.

Names are *parameter names* (as in `Parameter.name` / `ctx.params`, e.g. `"yaml"`), not option flags like `"--yaml"`.

`to_info_dict()` and the help output must not change.

## Behaviour

A parameter counts as "explicitly given" if `ctx.get_parameter_source(name)` is `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`. Values from defaults, `default_map` or prompts do not count.

The check is done in `Command.parse_args` (so it applies to groups and subcommands too), after all parameters have been processed. It is skipped entirely when `ctx.resilient_parsing` is true, including the unknown-name validation below. Errors raised earlier (e.g. a missing required option) take precedence.

Iterate over `self.get_params(ctx)` in declaration order. For each `Option` with a non-empty `conflicts_with`:

1. Validate every name in its `conflicts_with` against the names of the command's parameters. The first unknown name raises `ValueError(f"Option {param.name!r} lists unknown parameter {name!r} in conflicts_with.")`. This happens even if the option was not given. A name equal to the option's own name is ignored.
2. If the option itself is explicitly given, then for each remaining name, in tuple order: if that parameter is also explicitly given, raise `click.UsageError` (exit code 2, shown as the usual `Error: ...` with usage) with the message `"{a} cannot be used together with {b}."`, where `a` is the declaring option's `get_error_hint(ctx)` and `b` is the named parameter's `get_error_hint(ctx)`. The first conflict found stops the check.

Declaring `conflicts_with` on only one of two options is enough; declaring it on both is fine (the one declared first is reported as `a`). With no conflict, behaviour is unchanged.

## Example

```python
@click.command()
@click.option("--json", "json_", is_flag=True, conflicts_with="yaml")
@click.option("--yaml", is_flag=True)
def cli(json_, yaml): ...
```

`cli --json --yaml` exits with code 2 and prints `Error: '--json' cannot be used together with '--yaml'.` (`"yaml"` is the parameter name of `--yaml`). `cli --json` and `cli --yaml` work normally.
