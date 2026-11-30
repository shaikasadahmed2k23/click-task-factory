import click
import pytest
from click.testing import CliRunner


def make_cli(**kw):
    @click.group(**kw)
    def cli():
        pass

    @cli.command("list", aliases=["ls", "l"])
    def list_cmd():
        """List things."""
        click.echo("listing")

    @cli.command("show")
    def show():
        """Show a thing."""
        click.echo("showing")

    return cli


def test_aliases_attribute_normalisation():
    assert click.Command("x").aliases == ()
    assert click.Command("x", aliases=None).aliases == ()
    assert click.Command("x", aliases=["a", "b"]).aliases == ("a", "b")
    assert click.Command("x", aliases=iter(["b", "a"])).aliases == ("b", "a")
    assert click.Command("x", aliases="ls").aliases == ("ls",)
    assert isinstance(click.Group("g", aliases=["q"]).aliases, tuple)
    assert click.Group("g", aliases=["q"]).aliases == ("q",)


def test_invoke_via_alias_and_name():
    cli = make_cli()
    r = CliRunner()
    for tok in ("list", "ls", "l"):
        res = r.invoke(cli, [tok])
        assert res.exit_code == 0, res.output
        assert res.output == "listing\n"
    res = r.invoke(cli, ["nope"])
    assert res.exit_code == 2
    assert "No such command 'nope'." in res.output


def test_get_command_and_name_wins_over_alias():
    cli = make_cli()
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "ls") is cli.commands["list"]
    assert cli.get_command(ctx, "zzz") is None

    # A registered name takes precedence over an alias of another command.
    g = click.Group("g")
    a = click.Command("a", aliases=["b"])
    g.commands["a"] = a
    b = click.Command("b")
    g.commands["b"] = b
    assert g.get_command(click.Context(g), "b") is b


def test_decorators_forward_aliases():
    @click.group()
    def cli():
        pass

    @cli.group("sub", aliases=("s",))
    def sub():
        pass

    @sub.command(aliases=["x"])
    def run():
        click.echo("ran")

    @click.command(aliases=["c"])
    def solo():
        pass

    assert sub.aliases == ("s",)
    assert run.aliases == ("x",)
    assert solo.aliases == ("c",)
    res = CliRunner().invoke(cli, ["s", "x"])
    assert res.exit_code == 0, res.output
    assert res.output == "ran\n"


def test_canonical_name_in_context_and_resolve():
    seen = {}

    @click.group()
    def cli():
        pass

    @cli.command("list", aliases=["ls"])
    @click.pass_context
    def list_cmd(ctx):
        seen["info_name"] = ctx.info_name
        seen["path"] = ctx.command_path
        seen["invoked"] = ctx.parent.invoked_subcommand

    res = CliRunner().invoke(cli, ["ls"], prog_name="prog")
    assert res.exit_code == 0, res.output
    assert seen == {"info_name": "list", "path": "prog list", "invoked": "list"}

    ctx = click.Context(cli)
    name, cmd, rest = cli.resolve_command(ctx, ["ls", "extra"])
    assert name == "list"
    assert cmd is cli.commands["list"]
    assert rest == ["extra"]


def test_chain_mode_aliases():
    @click.group(chain=True)
    def cli():
        pass

    @cli.command("first", aliases=["f"])
    def first():
        click.echo("first")

    @cli.command("second", aliases=["s"])
    def second():
        click.echo("second")

    res = CliRunner().invoke(cli, ["s", "first", "f", "second"])
    assert res.exit_code == 0, res.output
    assert res.output == "second\nfirst\nfirst\nsecond\n"


def test_help_shows_aliases():
    cli = make_cli()
    res = CliRunner().invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "  list (ls, l)  List things.\n" in res.output
    assert "  show          Show a thing.\n" in res.output

    @click.group()
    def g():
        pass

    g.add_command(click.Command("same", aliases=["same", "z"], help="Hi."))
    g.add_command(click.Command("secret", aliases=["sec"], hidden=True))
    out = CliRunner().invoke(g, ["--help"]).output
    assert "  same (z)  Hi.\n" in out
    assert "secret" not in out
    assert "sec" not in out
    assert g.list_commands(click.Context(g)) == ["same", "secret"]
    info = g.to_info_dict(click.Context(g))
    assert "aliases" not in info["commands"]["same"]


def test_add_command_conflicts_and_messages():
    g = click.Group("g")
    g.add_command(click.Command("list", aliases=["ls"]))
    g.add_command(click.Command("show"))

    with pytest.raises(ValueError) as e:
        g.add_command(click.Command("ls"))
    assert str(e.value) == (
        "Command 'ls' conflicts with command 'list': 'ls' is already in use."
    )
    with pytest.raises(ValueError) as e:
        g.add_command(click.Command("other", aliases=["ok", "show"]))
    assert str(e.value) == (
        "Command 'other' conflicts with command 'show': 'show' is already in use."
    )
    with pytest.raises(ValueError) as e:
        g.add_command(click.Command("zzz", aliases=["ls"]), "renamed")
    assert str(e.value) == (
        "Command 'renamed' conflicts with command 'list': 'ls' is already in use."
    )
    # the name is checked before the aliases
    with pytest.raises(ValueError) as e:
        g.add_command(click.Command("n", aliases=["ls"]), "show")
    assert "'show' is already in use" not in str(e.value)  # same key: overwrite ok
    g2 = click.Group("g2")
    g2.add_command(click.Command("list", aliases=["ls"]))
    g2.add_command(click.Command("show"))
    with pytest.raises(ValueError) as e:
        g2.add_command(click.Command("n", aliases=["ls", "show"]), "n")
    assert str(e.value).endswith("'ls' is already in use.")
    assert sorted(g2.commands) == ["list", "show"]


def test_add_command_allowed_cases():
    g = click.Group("g")
    g.add_command(click.Command("a", aliases=["a", "x", "x"]))
    assert g.commands["a"].aliases == ("a", "x", "x")

    new = click.Command("a2", aliases=["x", "y"])
    g.add_command(new, "a")
    assert g.commands["a"] is new
    ctx = click.Context(g)
    assert g.get_command(ctx, "y") is new
    g.add_command(click.Command("a3"), "a")
    assert g.get_command(ctx, "x") is None
    assert g.get_command(ctx, "y") is None


def test_group_command_decorator_checks_conflicts():
    @click.group()
    def cli():
        pass

    @cli.command("list", aliases=["ls"])
    def a():
        pass

    with pytest.raises(ValueError) as e:

        @cli.command("other", aliases=["ls"])
        def b():
            pass

    assert str(e.value) == (
        "Command 'other' conflicts with command 'list': 'ls' is already in use."
    )
    assert list(cli.commands) == ["list"]
