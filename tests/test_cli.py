import pytest

from cyberdeck_tools import cli


def test_validate_reports_not_run_never_pass(capsys):
    code = cli.main(["validate", "specs/ripperdoc.md"])
    assert code == cli.EXIT_NOT_RUN
    assert code != cli.EXIT_PASSED
    assert capsys.readouterr().out.startswith("NOT RUN:")


def test_subcommand_required():
    with pytest.raises(SystemExit) as exc:
        cli.main([])
    assert exc.value.code == cli.EXIT_USAGE


def test_version(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--version"])
    assert "0.1.0" in capsys.readouterr().out
