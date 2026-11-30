import click
from click.testing import CliRunner


def _help(cmd, args=("--help",)):
    result = CliRunner().invoke(cmd, list(args))
    assert result.exit_code == 0, result.output
    return result.output


def test_attribute_and_default():
    opt = click.Option(["--a"], help_group="Network")
    assert opt.help_group == "Network"
    assert click.Option(["--b"]).help_group is None


def test_decorator_forwards_and_basic_output():
    @click.command()
    @click.option("--name", help="Your name.")
    @click.option("--host", help_group="Network", help="Host.")
    @click.option("--port", help_group="Network", help="Port.")
    def cli(name, host, port):
        pass

    assert cli.params[1].help_group == "Network"
    assert _help(cli) == (
        "Usage: cli [OPTIONS]\n"
        "\n"
        "Options:\n"
        "  --name TEXT  Your name.\n"
        "  --help       Show this message and exit.\n"
        "\n"
        "Network:\n"
        "  --host TEXT  Host.\n"
        "  --port TEXT  Port.\n"
    )


def test_each_section_aligns_own_columns():
    @click.command()
    @click.option("--a", help="short")
    @click.option("--very-long-option-name", help_group="G", help="long")
    def cli(a, very_long_option_name):
        pass

    out = _help(cli)
    assert "  --a TEXT  short\n" in out
    assert "  --help    Show this message and exit.\n" in out
    assert "G:\n  --very-long-option-name TEXT  long\n" in out


def test_group_order_is_first_appearance_and_inner_order_kept():
    @click.command()
    @click.option("--b1", help_group="B", help="b1")
    @click.option("--a1", help_group="A", help="a1")
    @click.option("--b2", help_group="B", help="b2")
    @click.option("--u", help="u")
    @click.option("--a2", help_group="A", help="a2")
    def cli(b1, a1, b2, u, a2):
        pass

    out = _help(cli)
    assert out.index("Options:") < out.index("\nB:\n") < out.index("\nA:\n")
    assert out.index("--b1") < out.index("--b2")
    assert out.index("--a1") < out.index("--a2")
    assert out.index("--b2") < out.index("\nA:\n")
    assert out.index("--u ") < out.index("\nB:\n")


def test_empty_string_is_ungrouped_and_names_case_sensitive():
    @click.command()
    @click.option("--x", help_group="", help="x")
    @click.option("--y", help_group="net", help="y")
    @click.option("--z", help_group="Net", help="z")
    def cli(x, y, z):
        pass

    out = _help(cli)
    opts, rest = out.split("\nnet:\n")
    assert "--x TEXT" in opts
    assert "--y" not in opts
    assert "--y TEXT  y\n\nNet:\n  --z TEXT  z\n" in rest
    assert "\n:\n" not in out


def test_group_title_verbatim():
    @click.command()
    @click.option("--x", help_group="my group: Extra", help="x")
    def cli(x):
        pass

    assert "\nmy group: Extra:\n  --x TEXT  x\n" in _help(cli)


def test_hidden_options_excluded_and_empty_group_omitted():
    @click.command()
    @click.option("--secret", hidden=True, help_group="Hidden", help="s")
    @click.option("--shown", help_group="Mixed", help="v")
    @click.option("--secret2", hidden=True, help_group="Mixed", help="s2")
    def cli(secret, shown, secret2):
        pass

    out = _help(cli)
    assert "Hidden" not in out
    assert "secret" not in out
    assert "\nMixed:\n  --shown TEXT  v\n" in out


def test_options_section_omitted_when_no_ungrouped_records():
    @click.command(add_help_option=False)
    @click.option("--x", help_group="G", help="x")
    @click.option("--h", hidden=True)
    def cli(x, h):
        pass

    out = cli.get_help(click.Context(cli, info_name="cli"))
    assert out == "Usage: cli [OPTIONS]\n\nG:\n  --x TEXT  x"
    assert "Options:" not in out


def test_group_sections_before_commands_and_arguments_unchanged():
    @click.group()
    @click.option("--v", help_group="Verbosity", help="verbose")
    def cli(v):
        """Top help."""

    @cli.command()
    def sub():
        """Sub help."""

    out = _help(cli)
    assert out == (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
        "\n"
        "  Top help.\n"
        "\n"
        "Options:\n"
        "  --help  Show this message and exit.\n"
        "\n"
        "Verbosity:\n"
        "  --v TEXT  verbose\n"
        "\n"
        "Commands:\n"
        "  sub  Sub help.\n"
    )


def test_info_dict_and_parsing_unaffected():
    @click.command()
    @click.option("--n", type=int, default=1, help_group="G")
    def cli(n):
        click.echo(n)

    assert "help_group" not in cli.params[0].to_info_dict()
    assert CliRunner().invoke(cli, ["--n", "5"]).output == "5\n"
    assert cli.params[0].help_group == "G"
