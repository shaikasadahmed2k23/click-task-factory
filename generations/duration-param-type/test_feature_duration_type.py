from datetime import timedelta

import pytest

import click
from click.testing import CliRunner


def conv(value, **kw):
    return click.Duration(**kw).convert(value, None, None)


def make_cli(**kw):
    @click.command()
    @click.option("--timeout", type=click.Duration(**kw), default="30s")
    def cli(timeout):
        click.echo(repr(timeout))

    return cli


def test_basic_attributes_and_info():
    d = click.Duration()
    assert isinstance(d, click.ParamType)
    assert d.name == "duration"
    assert d.min is None and d.max is None
    lo, hi = timedelta(seconds=1), timedelta(days=1)
    d = click.Duration(min=lo, max=hi)
    assert d.min == lo and d.max == hi
    assert click.Duration().to_info_dict() == {
        "param_type": "Duration",
        "name": "duration",
    }


def test_bare_numbers_are_seconds():
    assert conv("90") == timedelta(seconds=90)
    assert conv("1.5") == timedelta(seconds=1.5)
    assert conv("0") == timedelta(0)
    assert conv("  42  ") == timedelta(seconds=42)
    assert conv(7) == timedelta(seconds=7)


def test_units_and_sums():
    assert conv("2w") == timedelta(weeks=2)
    assert conv("3d") == timedelta(days=3)
    assert conv("4h") == timedelta(hours=4)
    assert conv("5m") == timedelta(minutes=5)
    assert conv("6s") == timedelta(seconds=6)
    assert conv("5ms") == timedelta(milliseconds=5)
    assert conv("1h30m") == timedelta(hours=1, minutes=30)
    assert conv("1.5h") == timedelta(minutes=90)
    assert conv("1m500ms") == timedelta(minutes=1, milliseconds=500)
    assert conv("30s1h") == timedelta(hours=1, seconds=30)
    assert conv("1w2d3h4m5s6ms") == timedelta(
        weeks=1, days=2, hours=3, minutes=4, seconds=5, milliseconds=6
    )


def test_case_and_whitespace():
    assert conv("2W") == timedelta(weeks=2)
    assert conv("1H 30M") == timedelta(hours=1, minutes=30)
    assert conv("1h 30m") == timedelta(hours=1, minutes=30)
    assert conv("1 h 30 m") == timedelta(hours=1, minutes=30)
    assert conv("  1h  30m  ") == timedelta(hours=1, minutes=30)
    assert conv("5 MS") == timedelta(milliseconds=5)


def test_timedelta_passthrough():
    td = timedelta(hours=2)
    assert conv(td) is td
    with pytest.raises(click.BadParameter) as e:
        conv(td, max=timedelta(hours=1))
    assert e.value.message == (
        f"{td!r} is longer than the maximum duration 1:00:00."
    )


@pytest.mark.parametrize(
    "bad",
    ["", "   ", "-5s", "+5s", "-1", "1h30", "5x", "h", ".5h", "1.h", "1,5s",
     "1h 2h", "1m 1m", "1h,30m", "abc", "1.5.5s", "5 5s", "1h and 30m"],
)
def test_invalid_values(bad):
    with pytest.raises(click.BadParameter) as e:
        conv(bad)
    assert e.value.message == f"{bad!r} is not a valid duration."


def test_bounds_messages_and_inclusive():
    lo, hi = timedelta(minutes=1), timedelta(days=1)
    assert conv("1m", min=lo, max=hi) == lo
    assert conv("1d", min=lo, max=hi) == hi
    with pytest.raises(click.BadParameter) as e:
        conv("59s", min=lo, max=hi)
    assert e.value.message == "'59s' is shorter than the minimum duration 0:01:00."
    with pytest.raises(click.BadParameter) as e:
        conv("1d 1s", min=lo, max=hi)
    assert e.value.message == (
        "'1d 1s' is longer than the maximum duration 1 day, 0:00:00."
    )
    with pytest.raises(click.BadParameter) as e:
        conv("0", max=timedelta(0), min=timedelta(seconds=1))
    assert "shorter than the minimum" in e.value.message


def test_option_default_and_value():
    runner = CliRunner()
    r = runner.invoke(make_cli(), [])
    assert r.exit_code == 0
    assert r.output == "datetime.timedelta(seconds=30)\n"
    r = runner.invoke(make_cli(), ["--timeout", "1h 30m"])
    assert r.output == "datetime.timedelta(seconds=5400)\n"
    r = runner.invoke(make_cli(), ["--help"])
    assert "--timeout DURATION" in r.output


def test_option_errors_exit_code():
    runner = CliRunner()
    r = runner.invoke(make_cli(), ["--timeout", "5x"])
    assert r.exit_code == 2
    assert "Invalid value for '--timeout': '5x' is not a valid duration." in r.output
    r = runner.invoke(make_cli(max=timedelta(minutes=1)), ["--timeout", "2m"])
    assert r.exit_code == 2
    assert (
        "Invalid value for '--timeout': '2m' is longer than the maximum "
        "duration 0:01:00." in r.output
    )
    r = runner.invoke(make_cli(min=timedelta(minutes=1)), [])
    assert r.exit_code == 2
    assert (
        "Invalid value for '--timeout': '30s' is shorter than the minimum "
        "duration 0:01:00." in r.output
    )
