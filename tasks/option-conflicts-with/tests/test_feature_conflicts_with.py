import click
import pytest
from click.testing import CliRunner


def make():
    @click.command()
    @click.option("--json", "json_", is_flag=True, conflicts_with="yaml")
    @click.option("--yaml", is_flag=True)
    def cli(json_, yaml):
        click.echo("ok")

    return cli


def test_attribute_normalization():
    assert click.Option(["--a"]).conflicts_with == ()
    assert click.Option(["--a"], conflicts_with="b").conflicts_with == ("b",)
    assert click.Option(["--a"], conflicts_with=iter(["c", "b"])).conflicts_with == (
        "c",
        "b",
    )
    assert click.Option(["--a"], conflicts_with=["x"]).conflicts_with == ("x",)


def test_decorator_and_conflict_message():
    r = CliRunner().invoke(make(), ["--json", "--yaml"])
    assert r.exit_code == 2
    assert "Usage:" in r.output
    assert "Error: '--json' cannot be used together with '--yaml'." in r.output


def test_no_conflict_single_use():
    cli = make()
    for args in (["--json"], ["--yaml"], []):
        r = CliRunner().invoke(cli, args)
        assert r.exit_code == 0, r.output
        assert "ok" in r.output
    assert click.Option(["--a"], conflicts_with="b").conflicts_with == ("b",)


def test_declared_on_other_side_and_both():
    @click.command()
    @click.option("--a", is_flag=True)
    @click.option("--b", is_flag=True, conflicts_with="a")
    def one(a, b):
        pass

    r = CliRunner().invoke(one, ["--a", "--b"])
    assert "Error: '--b' cannot be used together with '--a'." in r.output

    @click.command()
    @click.option("--a", is_flag=True, conflicts_with="b")
    @click.option("--b", is_flag=True, conflicts_with="a")
    def both(a, b):
        pass

    r = CliRunner().invoke(both, ["--b", "--a"])
    assert r.exit_code == 2
    assert "Error: '--a' cannot be used together with '--b'." in r.output


def test_order_of_names_first_conflict_wins():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=("c", "b"))
    @click.option("--b", is_flag=True)
    @click.option("--c", is_flag=True)
    def cli(a, b, c):
        pass

    r = CliRunner().invoke(cli, ["--a", "--b", "--c"])
    assert "Error: '--a' cannot be used together with '--c'." in r.output
    r = CliRunner().invoke(cli, ["--a", "--b"])
    assert "'--a' cannot be used together with '--b'." in r.output


def test_defaults_default_map_not_explicit_env_is():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with="b")
    @click.option("--b", default="x", envvar="BEE")
    def cli(a, b):
        click.echo("ok")

    runner = CliRunner()
    assert runner.invoke(cli, ["--a"]).exit_code == 0
    assert runner.invoke(cli, ["--a"], default_map={"b": "y"}).exit_code == 0
    r = runner.invoke(cli, ["--a"], env={"BEE": "z"})
    assert r.exit_code == 2
    assert "'--a' cannot be used together with '--b'." in r.output


def test_unknown_name_raises_even_if_not_given():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["a", "nope"])
    def cli(a):
        pass

    r = CliRunner().invoke(cli, [])
    assert isinstance(r.exception, ValueError)
    assert (
        str(r.exception)
        == "Option 'a' lists unknown parameter 'nope' in conflicts_with."
    )


def test_self_name_ignored():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with="a")
    def cli(a):
        click.echo("ok")

    r = CliRunner().invoke(cli, ["--a"])
    assert r.exit_code == 0
    assert click.Option(["--a"], conflicts_with="a").conflicts_with == ("a",)


def test_resilient_parsing_skips_checks():
    cli = make()
    with cli.make_context("cli", ["--json", "--yaml"], resilient_parsing=True):
        pass

    @click.command()
    @click.option("--a", is_flag=True, conflicts_with="zzz")
    def bad(a):
        pass

    with bad.make_context("bad", [], resilient_parsing=True):
        pass
    with pytest.raises(ValueError):
        bad.make_context("bad", [])


def test_subcommand_and_required_precedence():
    @click.group()
    def grp():
        pass

    @grp.command()
    @click.option("--a", is_flag=True, conflicts_with="b")
    @click.option("--b", is_flag=True)
    @click.option("--req", required=True)
    def sub(a, b, req):
        pass

    r = CliRunner().invoke(grp, ["sub", "--a", "--b"])
    assert r.exit_code == 2
    assert "Missing option '--req'" in r.output
    r = CliRunner().invoke(grp, ["sub", "--a", "--b", "--req", "1"])
    assert "Error: '--a' cannot be used together with '--b'." in r.output
