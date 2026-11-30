# Add a `click.Duration` parameter type

Add a new parameter type `click.Duration(min=None, max=None)` that converts command-line text into `datetime.timedelta` objects. Define the class `Duration` (a `ParamType`) in `click/types.py` and export it as `click.Duration` from `click/__init__.py`.

## API

- `Duration.name == "duration"`, so an option's metavar in help output is `DURATION`.
- `__init__(self, min=None, max=None)` stores `self.min` and `self.max`; each is a `datetime.timedelta` or `None`.
- It works anywhere a type works. A string default is converted like any other value.
- `to_info_dict()` is the inherited default (nothing extra). Do not change any other type or `convert_type`.

```python
@click.command()
@click.option("--timeout", type=click.Duration(), default="30s")
def cli(timeout):
    click.echo(repr(timeout))
# (no args)            -> datetime.timedelta(seconds=30)
# --timeout "1h 30m"   -> datetime.timedelta(seconds=5400)
```

## Conversion

`convert(value, param, ctx)`:

- A `datetime.timedelta` instance is used as is (and returned unchanged), but the bounds below still apply to it.
- Otherwise the value is converted with `str(value)` and stripped of surrounding whitespace, then parsed case-insensitively:
  - A string made only of a non-negative decimal number (`\d+` or `\d+\.\d+`) is a number of **seconds**: `"90"` is 90 s, `"1.5"` is 1.5 s, `"0"` is zero.
  - Otherwise it must be one or more `<number><unit>` components, where `<number>` is as above. Optional whitespace is allowed between number and unit and between components: `"1h30m"`, `"1h 30m"`, `"1 h 30 m"`, `"1.5h"`, `"2W"`.
  - Units: `w` weeks, `d` days, `h` hours, `m` minutes, `s` seconds, `ms` milliseconds (`"5ms"` is 5 milliseconds, not minutes).
  - Components may appear in any order, but each unit may occur at most once (`"1h 2h"` is invalid). The result is the sum of all components, each computed as `datetime.timedelta(<unit keyword>=float(number))`.
- Everything else is invalid: empty or whitespace-only strings, negative numbers or any sign (`"-5s"`), a bare number mixed with units (`"1h30"`), unknown units (`"5x"`), a missing number (`"h"`), leading or trailing dots (`".5h"`, `"1.h"`), commas, and so on.

## Errors

Failures use `self.fail(...)`, so they are the usual `BadParameter` errors (on the command line: exit code 2 and `Invalid value for '--timeout': ...`).

- Invalid input: `"{value!r} is not a valid duration."`
- Bounds are inclusive and are checked after parsing, `min` first:
  - `"{value!r} is shorter than the minimum duration {min}."` if the result is less than `min`
  - `"{value!r} is longer than the maximum duration {max}."` if the result is greater than `max`

  `{min}` / `{max}` is `str()` of the bound timedelta (for example `0:01:00` or `1 day, 0:00:00`). `{value!r}` is the repr of the original input value, not the parsed result. A value equal to a bound is accepted.

For example, `click.Duration(max=timedelta(days=1)).convert("1d 1s", None, None)` fails with `'1d 1s' is longer than the maximum duration 1 day, 0:00:00.`

Existing behaviour of all other types must stay unchanged, and no warnings may be emitted.
