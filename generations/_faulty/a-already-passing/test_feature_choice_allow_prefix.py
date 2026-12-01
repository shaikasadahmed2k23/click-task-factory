import enum

import click
import pytest
from click.testing import CliRunner


def make(choices, **kw):
    @click.command()
    @click.argument("x", type=click.Choice(choices, **kw))
    def cli(x):
        click.echo(repr(x))

    return cli


def run(cli, arg):
    return CliRunner().invoke(cli, [arg])


def test_attribute_and_default():
    assert click.Choice(["a"], allow_prefix=True).allow_prefix is True
    assert click.Choice(["a"]).allow_prefix is False


def test_unique_prefix_returns_original():
    cli = make(["start", "stop", "stage"], allow_prefix=True)
    r = run(cli, "sto")
    assert r.exit_code == 0
    assert r.output == "'stop'\n"


def test_exact_wins_over_prefix():
    cli = make(["start", "starting"], allow_prefix=True)
    assert run(cli, "start").output == "'start'\n"
    assert run(cli, "starti").output == "'starting'\n"


def test_ambiguous_message_exact():
    c = click.Choice(["stage", "start", "stop"], allow_prefix=True)
    with pytest.raises(click.BadParameter) as e:
        c.convert("st", None, None)
    assert e.value.message == "'st' is ambiguous, could be: 'stage', 'start', 'stop'."
    r = run(make(["stage", "start", "stop"], allow_prefix=True), "sta")
    assert r.exit_code == 2
    assert "'sta' is ambiguous, could be: 'stage', 'start'." in r.output


def test_no_match_and_empty():
    c = click.Choice(["a", "ab"], allow_prefix=True)
    for v in ("x", ""):
        with pytest.raises(click.BadParameter) as e:
            c.convert(v, None, None)
        assert e.value.message == f"{v!r} is not one of 'a', 'ab'."
    assert c.convert("a", None, None) == "a"
    assert c.convert("ab", None, None) == "ab"
    with pytest.raises(click.BadParameter):
        c.convert("abc", None, None)
    assert c.allow_prefix is True


def test_case_insensitive_prefix_and_ambiguity_uses_original_input():
    c = click.Choice(["Alpha", "Beta", "Alps"], case_sensitive=False, allow_prefix=True)
    assert c.convert("BE", None, None) == "Beta"
    with pytest.raises(click.BadParameter) as e:
        c.convert("AL", None, None)
    assert e.value.message == "'AL' is ambiguous, could be: 'alpha', 'alps'."


def test_case_sensitive_prefix():
    c = click.Choice(["Alpha"], allow_prefix=True)
    assert c.convert("Al", None, None) == "Alpha"
    with pytest.raises(click.BadParameter) as e:
        c.convert("al", None, None)
    assert e.value.message == "'al' is not 'Alpha'."


def test_enum_prefix():
    class Color(enum.Enum):
        RED = 1
        REST = 2
        BLUE = 3

    c = click.Choice(Color, allow_prefix=True)
    assert c.convert("BL", None, None) is Color.BLUE
    with pytest.raises(click.BadParameter) as e:
        c.convert("RE", None, None)
    assert e.value.message == "'RE' is ambiguous, could be: 'RED', 'REST'."


def test_token_normalize_func():
    @click.command(context_settings={"token_normalize_func": str.lower})
    @click.argument("x", type=click.Choice(["Alpha", "Beta"], allow_prefix=True))
    def cli(x):
        click.echo(x)

    r = CliRunner().invoke(cli, ["AL"])
    assert r.output == "Alpha\n"


def test_option_with_default():
    @click.command()
    @click.option(
        "--m", type=click.Choice(["json", "yaml"], allow_prefix=True), default="yaml"
    )
    def cli(m):
        click.echo(m)

    assert CliRunner().invoke(cli, []).output == "yaml\n"
    assert CliRunner().invoke(cli, ["--m", "j"]).output == "json\n"


# --- tests that exercise only pre-existing behaviour (they pass without the feature) ---

def test_exact_match_without_prefix_option():
    cli = make(["start", "stop"])
    r = run(cli, "stop")
    assert r.exit_code == 0
    assert r.output == "'stop'\n"


def test_invalid_choice_message_is_unchanged():
    c = click.Choice(["a", "b"])
    with pytest.raises(click.BadParameter) as e:
        c.convert("c", None, None)
    assert e.value.message == "'c' is not one of 'a', 'b'."


def test_case_insensitive_exact_match_without_prefix_option():
    cli = make(["Start", "Stop"], case_sensitive=False)
    assert run(cli, "START").output == "'Start'\n"
