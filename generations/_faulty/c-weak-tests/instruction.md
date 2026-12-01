# `click.Choice`: optional unique-prefix matching

Add a keyword argument `allow_prefix` (bool, default `False`) to `click.Choice`:
`Choice(choices, case_sensitive=True, allow_prefix=False)`. It is stored as the public
attribute `Choice.allow_prefix`. With the default, behaviour is unchanged. `to_info_dict()`
must not change (no new keys).

When `allow_prefix=True`, `Choice.convert` works on *normalized* values (the same
normalization as the existing exact match: `token_normalize_func`, casefolding when
`case_sensitive=False`, enum member names for enum choices):

1. If the normalized input equals a normalized choice, that choice is returned, even if the
   input is also a prefix of other choices (`"start"` with choices `start`, `starting` gives `start`).
2. Otherwise, if the normalized input is non-empty and is a prefix (`str.startswith`) of exactly
   one normalized choice, that choice's original value (the object passed in `choices`, e.g. the
   enum member) is returned.
3. If it is a prefix of two or more normalized choices, conversion fails (a normal usage error)
   with the message `{value!r} is ambiguous, could be: {candidates}.` where `value` is the
   original input as given and `candidates` are the matching normalized choices, each `repr()`ed,
   joined with `", "`, in the order of `choices`.
   Example: `'st' is ambiguous, could be: 'stage', 'start'.`
4. If it is a prefix of no choice, or the input is the empty string (never a prefix match), the
   existing "is not one of ..." error is raised unchanged.

With `case_sensitive=False`, comparison is casefolded on both sides; with `case_sensitive=True`,
prefix matching is case sensitive.

`shell_complete`, `get_metavar`, `get_missing_message` and `get_invalid_choice_message` are unchanged.

Example:

```python
@click.command()
@click.argument("action", type=click.Choice(["start", "stop", "stage"], allow_prefix=True))
def cli(action):
    click.echo(action)
```

`cli sto` prints `stop`; `cli st` fails with `Error: Invalid value for 'ACTION': 'st' is ambiguous, could be: 'start', 'stop', 'stage'.`
