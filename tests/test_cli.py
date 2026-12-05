import pytest

from cyberdeck_tools import cli


def test_exit_codes_are_distinct():
    codes = [cli.EXIT_PASSED, cli.EXIT_FAILED, cli.EXIT_USAGE, cli.EXIT_NOT_RUN]
    assert len(set(codes)) == len(codes)


def test_subcommand_required():
    with pytest.raises(SystemExit) as exc:
        cli.main([])
    assert exc.value.code == cli.EXIT_USAGE


def test_version(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--version"])
    assert "0.1.0" in capsys.readouterr().out
