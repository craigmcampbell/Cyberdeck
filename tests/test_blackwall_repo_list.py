"""Blackwall 0.2 slice 1a: `--repo` repository list, advisor off, remote-only wiring (V4–V7, V18, V22, V27)."""

from __future__ import annotations

import io
import json

import pytest

from cyberdeck_tools import cli, launcher, repo_scope_hook as hook
from cyberdeck_tools.spec_schema import Outcome, Result

ORG = "acme-corp"
LISTED = frozenset({"ledger", "billing"})


def call(tool, **tool_input):
    return {"tool_name": f"mcp__github__{tool}", "tool_input": tool_input}


def allowed(event, repos=LISTED):
    hook.decide(event, ORG, repos)


def denied(event, repos=LISTED):
    with pytest.raises(hook.Deny):
        hook.decide(event, ORG, repos)


# --- hook: owner shape ------------------------------------------------------------------


def test_listed_repo_allowed_case_insensitively():
    allowed(call("get_file_contents", owner=ORG, repo="ledger", path="README.md"))
    allowed(call("list_branches", owner="ACME-CORP", repo="Billing"))


def test_unlisted_repo_in_the_org_denied():
    denied(call("get_file_contents", owner=ORG, repo="payroll", path="README.md"))


def test_owner_without_repo_denied_with_a_list_but_allowed_without():
    event = call("list_repositories_like_tool", owner=ORG)
    denied(event)
    allowed(event, repos=None)


def test_other_org_still_denied_with_a_list():
    denied(call("get_file_contents", owner="octocat", repo="ledger", path="README.md"))


# --- hook: query shape -------------------------------------------------------------------


@pytest.mark.parametrize("query", [
    f"repo:{ORG}/ledger password",
    f"repo:{ORG}/ledger repo:{ORG}/billing token",
    f"REPO:{ORG}/Ledger secret",
])
def test_search_naming_only_listed_repos_allowed(query):
    allowed(call("search_code", query=query))


@pytest.mark.parametrize("query", [
    f"org:{ORG} password",                         # bare org: (V6)
    f"org:{ORG} repo:{ORG}/ledger password",       # org: alongside a listed repo
    f"repo:{ORG}/payroll password",                # unlisted repo
    f"repo:{ORG}/ledger repo:{ORG}/payroll x",     # one listed, one not
    f"user:{ORG} x",
    "password",                                    # no scope at all
    f"repo:octocat/ledger x",                      # listed name, other owner
])
def test_search_outside_the_list_denied(query):
    denied(call("search_code", query=query))


def test_without_a_list_v01_query_rules_hold():
    allowed(call("search_repositories", query=f"org:{ORG}"), repos=None)
    denied(call("search_code", query=f"repo:{ORG}/ledger x"), repos=None)  # still needs org:


# --- hook: the environment variable --------------------------------------------------------


def test_load_repos_absent_means_whole_org():
    assert hook.load_repos({}) is None


def test_load_repos_parses_and_lowercases():
    assert hook.load_repos({hook.REPOS_ENV: "Ledger, billing"}) == {"ledger", "billing"}


@pytest.mark.parametrize("value", ["", ",", "ledger,", "../x", "a/b", "..", "x" * 101, ",".join(["r"] * 51)])
def test_invalid_list_denies_everything(value):
    with pytest.raises(hook.Deny):
        hook.load_repos({hook.REPOS_ENV: value})


def test_run_with_invalid_list_exits_2(tmp_path):
    config = tmp_path / "blackwall.toml"
    config.write_text(f'github_org = "{ORG}"\n')
    event = call("get_file_contents", owner=ORG, repo="ledger", path="README.md")
    stderr = io.StringIO()
    # config_path() is fixed to ~/.config; exercise decide via run() with a patched path.
    original = hook.config_path
    hook.config_path = lambda environ: config
    try:
        assert hook.run(io.StringIO(json.dumps(event)), stderr, {hook.REPOS_ENV: "a/b"}) == hook.EXIT_DENY
        assert "repository list invalid" in stderr.getvalue()
        assert hook.run(io.StringIO(json.dumps(event)), io.StringIO(), {hook.REPOS_ENV: "ledger"}) == hook.EXIT_ALLOW
        assert hook.run(io.StringIO(json.dumps(event)), io.StringIO(), {hook.REPOS_ENV: "billing"}) == hook.EXIT_DENY
    finally:
        hook.config_path = original


# --- launcher ---------------------------------------------------------------------------


def test_normalise_repos_dedupes_and_rejects_bad_names():
    result = Result(launcher.Path("."))
    assert launcher.normalise_repos(["ledger", "Ledger", "billing"], result) == ["ledger", "billing"]
    assert result.outcome is Outcome.PASSED
    bad = Result(launcher.Path("."))
    launcher.normalise_repos(["ok", "a/b"], bad)
    assert {f.code for f in bad.findings} == {"REPO_NAME_INVALID"}


def test_session_env_sets_list_only_from_repo_and_strips_inherited(tmp_path):
    stray = {"PATH": "/usr/bin", hook.REPOS_ENV: "payroll"}
    assert hook.REPOS_ENV not in launcher.session_env(stray, tmp_path, evaluation=False)
    env = launcher.session_env(stray, tmp_path, evaluation=True, repos=["ledger", "billing"])
    assert env[hook.REPOS_ENV] == "ledger,billing"


def test_advisor_disabled_in_every_session(tmp_path):
    assert launcher.blackwall_env()["CLAUDE_CODE_DISABLE_ADVISOR_TOOL"] == "1"
    for evaluation in (False, True):
        assert launcher.session_env({}, tmp_path, evaluation=evaluation)["CLAUDE_CODE_DISABLE_ADVISOR_TOOL"] == "1"


def test_prompt_names_listed_repos_and_remote_only():
    prompt = launcher.initial_prompt(None, ORG, (True, "available"), "Control review.", ["ledger"])
    lines = prompt.splitlines()
    assert "remote-only" in lines[0]
    assert lines[2] == f"Authorized repositories (GitHub access is limited to these): {ORG}/ledger"
    assert launcher.REMOTE_START_INSTRUCTION in lines and launcher.START_INSTRUCTION not in lines
    with_scope = launcher.initial_prompt(launcher.Path("/s"), ORG, (True, "available"))
    assert "Authorized repositories" not in with_scope and launcher.START_INSTRUCTION in with_scope


def test_remote_only_settings_have_no_read_rule():
    assert launcher.blackwall_settings(None)["permissions"]["allow"] == ["mcp__github"]


def test_report_dir_without_scope(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher.Path, "home", classmethod(lambda cls: tmp_path))
    base = tmp_path / "Documents" / "Blackwall"
    assert launcher.report_dir(None, ["ledger"]) == base / "ledger"
    assert launcher.report_dir(None, ["ledger", "billing", "api"]) == base / "ledger-and-2-more"


# --- CLI ----------------------------------------------------------------------------------


def test_cli_requires_scope_or_repo(capsys):
    assert cli.main(["launch", "--agent", "blackwall"]) == cli.EXIT_USAGE


def test_cli_remote_only_release_gate(tmp_path, monkeypatch, capsys):
    (tmp_path / "dependencies.yaml").write_bytes((cli.REPO_ROOT / "dependencies.yaml").read_bytes())
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_path)
    releases = tmp_path / "releases"
    releases.mkdir()
    (releases / "blackwall-0.1.0.yaml").touch()
    args = ["launch", "--agent", "blackwall", "--repo", "ledger", "--print-settings"]
    assert cli.main(args) == cli.EXIT_USAGE
    assert "eval only" in capsys.readouterr().err

    (releases / "blackwall-0.2.0.yaml").touch()
    assert cli.main(args) == cli.EXIT_PASSED
    assert json.loads(capsys.readouterr().out)["repos"] == ["ledger"]


def test_cli_print_settings_with_repos(tmp_path, capsys):
    scope = tmp_path / "scope"
    scope.mkdir()
    code = cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--repo", "ledger", "--repo", "Ledger",
                     "--print-settings"])
    assert code == cli.EXIT_PASSED
    out = json.loads(capsys.readouterr().out)
    assert out["repos"] == ["ledger"]
    assert out["env"]["CLAUDE_CODE_DISABLE_ADVISOR_TOOL"] == "1"


def test_cli_remote_only_eval_print_settings(capsys):
    code = cli.main(["launch", "--agent", "blackwall", "--eval", "--repo", "ledger", "--print-settings"])
    assert code == cli.EXIT_PASSED
    out = json.loads(capsys.readouterr().out)
    assert out["settings"]["permissions"]["allow"] == ["mcp__github"] and "remote-only" in out["prompt"]


def test_repo_flag_rejected_for_other_agents(capsys):
    assert cli.main(["launch", "--agent", "ripperdoc", "--repo", "x"]) == cli.EXIT_USAGE
