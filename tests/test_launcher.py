"""Launcher (M6 slice 2): single source of the evaluated session rules; refuses to
start unless the workspace is Cyberdeck's and the installed copy is the release."""

import json

from cyberdeck_tools import cli, launcher
from cyberdeck_tools.installer import apply_install, plan_install
from cyberdeck_tools.spec_schema import Outcome
from test_installer import HARNESS, approve_deployment, release, target  # noqa: F401
from test_spec_schema import codes, repo  # noqa: F401


def test_settings_match_evaluated_rules(tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    real = str(ws.resolve())
    assert launcher.session_settings(ws) == {
        "syncClaudeAiPlugins": False,
        "permissions": {"allow": [f"Read(/{real}/**)", f"Edit(/{real}/**)", "Skill"]},
    }


def test_settings_resolve_symlinked_workspace(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real)
    rules = launcher.session_settings(tmp_path / "link")["permissions"]["allow"]
    assert rules[0] == f"Read(/{real.resolve()}/**)"


def test_latest_manifest_uses_numeric_versions(tmp_path):
    for v in ("0.1.0", "0.10.0", "0.9.1"):
        (tmp_path / f"demo-{v}.yaml").write_text("")
    (tmp_path / "demo-notes.yaml").write_text("")
    assert launcher.latest_manifest(tmp_path, "demo").name == "demo-0.10.0.yaml"
    assert launcher.latest_manifest(tmp_path, "other") is None


def installed_release(release, tmp_path):
    repo = release.parents[1]
    approve_deployment(repo)
    apply_install(plan_install(release, target(tmp_path), HARNESS), tmp_path / "b")
    (repo / "CYBERDECK-SPEC.md").write_text("# spec\n")
    return repo


def test_check_passes_for_installed_release_in_workspace(release, tmp_path):
    repo = installed_release(release, tmp_path)
    assert launcher.check_launch(repo, release, target(tmp_path)).outcome is Outcome.PASSED


def test_check_refuses_non_workspace(release, tmp_path):
    installed_release(release, tmp_path)
    other = tmp_path / "elsewhere"
    other.mkdir()
    assert "NOT_A_WORKSPACE" in codes(launcher.check_launch(other, release, target(tmp_path)))


def test_check_refuses_when_not_installed(release, tmp_path):
    repo = release.parents[1]
    (repo / "CYBERDECK-SPEC.md").write_text("# spec\n")
    assert "NOT_INSTALLED" in codes(launcher.check_launch(repo, release, target(tmp_path)))


def test_check_refuses_drifted_install(release, tmp_path):
    repo = installed_release(release, tmp_path)
    (target(tmp_path) / "demo.md").write_text("edited in place\n")
    assert "INSTALLED_DRIFT" in codes(launcher.check_launch(repo, release, target(tmp_path)))


def test_check_refuses_without_release(tmp_path):
    (tmp_path / "CYBERDECK-SPEC.md").write_text("# spec\n")
    assert "NO_RELEASE" in codes(launcher.check_launch(tmp_path, None, tmp_path / "agents"))


def test_cli_print_settings(tmp_path, capsys):
    assert cli.main(["launch", "--workspace", str(tmp_path), "--print-settings"]) == cli.EXIT_PASSED
    assert json.loads(capsys.readouterr().out) == launcher.session_settings(tmp_path)


def test_cli_dry_run_prints_command_without_starting(release, tmp_path, capsys, monkeypatch):
    repo = installed_release(release, tmp_path)
    monkeypatch.setattr(cli, "REPO_ROOT", repo)
    monkeypatch.setattr(cli.os, "execvpe", lambda *a: (_ for _ in ()).throw(AssertionError("must not exec")))
    code = cli.main(["launch", "--agent", "demo", "--workspace", str(repo), "--target-dir", str(target(tmp_path)), "--dry-run"])
    out = capsys.readouterr().out
    assert code == cli.EXIT_PASSED
    assert "CLAUDE_CODE_DISABLE_AUTO_MEMORY=1" in out and "--permission-mode default" in out and "--agent demo" in out


def test_cli_refuses_and_does_not_exec_when_not_installed(tmp_path, monkeypatch):
    (tmp_path / "CYBERDECK-SPEC.md").write_text("# spec\n")
    monkeypatch.setattr(cli.os, "execvpe", lambda *a: (_ for _ in ()).throw(AssertionError("must not exec")))
    code = cli.main(["launch", "--workspace", str(tmp_path), "--target-dir", str(tmp_path / "agents")])
    assert code == cli.EXIT_NOT_RUN
