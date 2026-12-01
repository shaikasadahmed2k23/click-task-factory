import click
import pytest
from click.testing import CliRunner


def _cli(choices):
    @click.command()
    @click.argument("x", type=click.Choice(choices, allow_prefix=True))
    def cli(x):
        click.echo(x)

    return cli


@pytest.mark.parametrize(
    "choices,value",
    [
        (["start", "stop"], "sta"),
        (["start", "stop"], "sto"),
        (["alpha", "beta", "gamma"], "al"),
        (["alpha", "beta", "gamma"], "g"),
        (["red", "green", "blue"], "bl"),
        (["red", "green", "blue"], "r"),
        (["one", "two", "three"], "th"),
        (["one", "two", "three"], "tw"),
    ],
)
def test_prefix_accepted(choices, value):
    result = CliRunner().invoke(_cli(choices), [value])
    assert result.exit_code == 0
