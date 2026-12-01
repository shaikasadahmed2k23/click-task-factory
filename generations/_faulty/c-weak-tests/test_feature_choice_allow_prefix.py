import enum

import click
import pytest
from click.testing import CliRunner


def _cli(choices, **kw):
    @click.command()
    @click.argument("x", type=click.Choice(choices, allow_prefix=True, **kw))
    def cli(x):
        click.echo(repr(x))

    return cli


@pytest.mark.parametrize(
    "choices,value,expected",
    [
        (["start", "stop"], "sta", "start"),
        (["start", "stop"], "sto", "stop"),
        (["alpha", "beta", "gamma"], "g", "gamma"),
        (["red", "green", "blue"], "bl", "blue"),
        (["one", "two", "three"], "th", "three"),
    ],
)
def test_unique_prefix_accepted(choices, value, expected):
    result = CliRunner().invoke(_cli(choices), [value])
    assert result.exit_code == 0
    assert result.output == repr(expected) + "\n"


def test_attribute_and_default():
    assert click.Choice(["a"]).allow_prefix is False
    assert click.Choice(["a"], allow_prefix=True).allow_prefix is True
    assert click.Choice(["a"], False, True).allow_prefix is True


def test_prefix_disabled_explicitly():
    t = click.Choice(["start", "stop"], allow_prefix=False)
    assert t.allow_prefix is False
    with pytest.raises(click.BadParameter) as e:
        t.convert("sta", None, None)
    assert e.value.message == "'sta' is not one of 'start', 'stop'."
    with pytest.raises(click.BadParameter) as e:
        t.convert("", None, None)
    assert e.value.message == "'' is not one of 'start', 'stop'."


def test_exact_match_wins():
    t = click.Choice(["starting", "start"], allow_prefix=True)
    assert t.convert("start", None, None) == "start"
    assert t.convert("starti", None, None) == "starting"


def test_ambiguous_message_and_order():
    t = click.Choice(["start", "stage", "stop"], allow_prefix=True)
    with pytest.raises(click.BadParameter) as e:
        t.convert("st", None, None)
    assert e.value.message == "'st' is ambiguous, could be: 'start', 'stage', 'stop'."
    with pytest.raises(click.BadParameter) as e:
        t.convert("sta", None, None)
    assert e.value.message == "'sta' is ambiguous, could be: 'start', 'stage'."


def test_ambiguous_via_cli():
    result = CliRunner().invoke(_cli(["stage", "start"]), ["st"])
    assert result.exit_code == 2
    assert "'st' is ambiguous, could be: 'stage', 'start'." in result.output


def test_no_match_and_empty_string():
    t = click.Choice(["start", "stop"], allow_prefix=True)
    for v in ("x", "starts", ""):
        with pytest.raises(click.BadParameter) as e:
            t.convert(v, None, None)
        assert e.value.message == f"{v!r} is not one of 'start', 'stop'."


def test_case_insensitive_and_ambiguous_original_value():
    t = click.Choice(
        ["Start", "Stage", "Other"], case_sensitive=False, allow_prefix=True
    )
    assert t.convert("OT", None, None) == "Other"
    with pytest.raises(click.BadParameter) as e:
        t.convert("ST", None, None)
    assert e.value.message == "'ST' is ambiguous, could be: 'start', 'stage'."


def test_case_sensitive_prefix():
    t = click.Choice(["Start", "other"], allow_prefix=True)
    assert t.convert("St", None, None) == "Start"
    with pytest.raises(click.BadParameter) as e:
        t.convert("st", None, None)
    assert e.value.message == "'st' is not one of 'Start', 'other'."


def test_enum_and_token_normalize():
    class Color(enum.Enum):
        RED = 1
        GREEN = 2

    t = click.Choice(Color, case_sensitive=False, allow_prefix=True)
    assert t.convert("gr", None, None) is Color.GREEN

    ctx = click.Context(
        click.Command("c"), token_normalize_func=lambda s: s.lstrip("-")
    )
    t2 = click.Choice(["start", "stop"], allow_prefix=True)
    assert t2.convert("-sta", None, ctx) == "start"


def test_to_info_dict_unchanged():
    info = click.Choice(["a"], allow_prefix=True).to_info_dict()
    assert "allow_prefix" not in info
