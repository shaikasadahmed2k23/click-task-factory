# Grouped option sections in `--help`

Add support for splitting a command's options into named sections in the generated help page.

## API

`click.Option.__init__` gets a new keyword argument `help_group` (default `None`, type `str | None`). The value is stored as the public attribute `Option.help_group`. `@click.option(..., help_group="Network")` forwards it like any other option keyword. `Argument` is unchanged.

## Behaviour (help rendering in `Command.format_options`)

- An option whose `help_group` is `None` or `""` is *ungrouped*. Ungrouped options are rendered in the existing "Options" section exactly as before (this includes the automatic `--help` option, which is always ungrouped). As before, the "Options" section is omitted when there are no ungrouped options with a help record.
- Every distinct non-empty `help_group` string gets its own section whose title is exactly the group name (verbatim: no title-casing, no trailing colon is added beyond the usual `Title:` heading format). Group names are compared exactly (case-sensitive: `"net"` and `"Net"` are different groups).
- A group section is rendered like the "Options" section (a section titled with the group name containing the definition list of its options), and each section aligns its own columns independently.
- Group sections appear after the "Options" section, ordered by the first appearance of the group among the command's parameters in declaration order (`get_params` order). Options inside a group keep their declaration order.
- Hidden options (`hidden=True`) are excluded everywhere. A group whose options are all hidden is not shown at all (no empty section).
- For a `Group`, all option sections (including group sections) come before the "Commands" section. Usage, help text, "Positional arguments" and the epilog are unchanged.
- Nothing else changes: parsing, `to_info_dict()` (no new keys), shell completion, and the output of options without `help_group` are exactly as before.

## Example

```python
@click.command()
@click.option("--name", help="Your name.")
@click.option("--host", help_group="Network", help="Host.")
@click.option("--port", help_group="Network", help="Port.")
def cli(name, host, port): ...
```

`cli --help` prints:

```
Usage: cli [OPTIONS]

Options:
  --name TEXT  Your name.
  --help       Show this message and exit.

Network:
  --host TEXT  Host.
  --port TEXT  Port.
```
