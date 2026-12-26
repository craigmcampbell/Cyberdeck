"""Blackwall 0.2 slice 1b: Accepted exceptions, clone check, SCOPE_REPO_MISMATCH, --model (ADR-0012; V11–V16, V23, V28, V32)."""

from __future__ import annotations

import datetime as dt
import json

import pytest

from cyberdeck_tools import blackwall_exceptions as bx, cli, launcher

ORG = "acme-corp"
TODAY = dt.date(2026, 12, 9)
VALID = """
[[ledger]]
control = "code-scanning"
reason = "Analysis runs in the vendor pipeline."
added = 2026-12-08
review_by = 2027-06-01

[[ledger]]
control = "dependabot-alerts"
reason = "Mirror repo; upstream is scanned."
added = 2026-12-08
review_by = 2026-12-01

[["billing.api"]]
control = "branch-protection"
reason = "Archived."
added = 2026-11-01
"""


def write(tmp_path, text):
    path = tmp_path / "blackwall-exceptions.toml"
    path.write_text(text)
    return path


# --- loading -------------------------------------------------------------------------------


def test_missing_file_means_no_exceptions(tmp_path):
    assert bx.load(tmp_path / "absent.toml") == []


def test_valid_file_loads_every_entry(tmp_path):
    entries = bx.load(write(tmp_path, VALID))
    assert [(e.repo, e.control) for e in entries] == [
        ("ledger", "code-scanning"), ("ledger", "dependabot-alerts"), ("billing.api", "branch-protection")]
    assert entries[2].review_by is None


@pytest.mark.parametrize("text, message", [
    ("not = [valid", "not valid TOML"),
    ('[[ledger]]\ncontrol = "secret-scanning"\nreason = "x"\nadded = 2026-12-08\n', "control must be one of"),
    ('[[ledger]]\ncontrol = "code-scanning"\nadded = 2026-12-08\n', "reason is required"),
    ('[[ledger]]\ncontrol = "code-scanning"\nreason = "  "\nadded = 2026-12-08\n', "reason is required"),
    ('[[ledger]]\ncontrol = "code-scanning"\nreason = "x"\n', "added must be a date"),
    ('[[ledger]]\ncontrol = "code-scanning"\nreason = "x"\nadded = "2026-12-08"\n', "added must be a date"),
    ('[[ledger]]\ncontrol = "code-scanning"\nreason = "x"\nadded = 2026-12-08T10:00:00\n', "added must be a date"),
    ('[[ledger]]\ncontrol = "code-scanning"\nreason = "x"\nadded = 2026-12-08\nreview_by = "soon"\n', "review_by must be a date"),
    ('[[ledger]]\ncontrol = "code-scanning"\nreason = "x"\nadded = 2026-12-08\nscope = "all"\n', "unknown field"),
    ('[ledger]\ncontrol = "code-scanning"\n', "use [[ledger]] tables"),
    ('[["a/b"]]\ncontrol = "code-scanning"\nreason = "x"\nadded = 2026-12-08\n', "not a valid repository name"),
    ('[[ledger]]\ncontrol = "code-scanning"\nreason = "x"\nadded = 2026-12-08\n'
     '[[ledger]]\ncontrol = "code-scanning"\nreason = "y"\nadded = 2026-12-08\n', "declared twice"),
])
def test_invalid_entries_are_named(tmp_path, text, message):
    with pytest.raises(bx.ExceptionsInvalid, match=message.replace("[", r"\[")):
        bx.load(write(tmp_path, text))


def test_symlinked_file_refused(tmp_path):
    real = write(tmp_path, VALID)
    link = tmp_path / "link.toml"
    link.symlink_to(real)
    with pytest.raises(bx.ExceptionsInvalid, match="symlink"):
        bx.load(link)


def test_secret_scanning_is_not_a_control():
    assert "secret-scanning" not in bx.CONTROLS  # outside Blackwall's reach (ADR-0011, V11)


def test_eval_and_real_files_differ():
    assert bx.exceptions_path(True).name == "blackwall-eval-exceptions.toml"
    assert bx.exceptions_path(False).name == "blackwall-exceptions.toml"


# --- selection and prompt ------------------------------------------------------------------


def test_select_by_repo_list(tmp_path):
    entries = bx.load(write(tmp_path, VALID))
    assert len(bx.select(entries, None)) == 3
    assert [e.repo for e in bx.select(entries, ["Ledger"])] == ["ledger", "ledger"]


def test_prompt_lines_mark_lapsed_and_scope(tmp_path):
    entries = bx.load(write(tmp_path, VALID))
    lines = bx.prompt_lines(ORG, entries, "ledger", "remote in .git/config", TODAY)
    text = "\n".join(lines)
    assert lines[0].startswith(f"The Assessment scope is a clone of {ORG}/ledger")
    assert f"{ORG}/ledger: code-scanning. Reason: Analysis runs in the vendor pipeline." in text
    assert "dependabot-alerts" in text and "LAPSED since 2026-12-01" in text
    assert "code-scanning" in text.split("LAPSED")[0]  # the unlapsed one is not marked
    assert "absence of the named control only" in text


def test_prompt_lines_when_scope_is_not_a_clone():
    lines = bx.prompt_lines(ORG, [], None, "the scope has no .git/config (not a clone, or a worktree)", TODAY)
    assert lines == ["No exception applies to local evidence: the scope has no .git/config (not a clone, or a worktree).",
                     "Accepted exceptions (owner): none."]


# --- clone check ---------------------------------------------------------------------------


def clone(tmp_path, *urls):
    scope = tmp_path / "scope"
    (scope / ".git").mkdir(parents=True)
    remotes = "".join(f'[remote "r{i}"]\n\turl = {u}\n\tfetch = +refs/heads/*:refs/remotes/r{i}/*\n' for i, u in enumerate(urls))
    (scope / ".git" / "config").write_text("[core]\n\tbare = false\n" + remotes)
    return scope


@pytest.mark.parametrize("url", [
    f"https://github.com/{ORG}/ledger.git",
    f"https://github.com/{ORG}/ledger",
    f"git@github.com:{ORG}/ledger.git",
    f"ssh://git@github.com/ACME-CORP/ledger.git",
])
def test_clone_of_recognises_github_remotes(tmp_path, url):
    assert bx.clone_of(clone(tmp_path, url), ORG)[0] == "ledger"


@pytest.mark.parametrize("urls, why", [
    ((f"https://github.com/octocat/ledger.git",), "no remote"),
    ((f"https://gitlab.com/{ORG}/ledger.git",), "no remote"),
    ((f"https://github.com/{ORG}/ledger.git", f"git@github.com:{ORG}/billing.git"), "several"),
])
def test_clone_of_refuses_other_cases(tmp_path, urls, why):
    repo, reason = bx.clone_of(clone(tmp_path, *urls), ORG)
    assert repo is None and why in reason


def test_clone_of_same_repo_twice_is_fine(tmp_path):
    scope = clone(tmp_path, f"https://github.com/{ORG}/ledger.git", f"git@github.com:{ORG}/Ledger.git")
    assert bx.clone_of(scope, ORG)[0] is not None


def test_clone_of_without_git(tmp_path):
    assert bx.clone_of(tmp_path, ORG) == (None, "the scope has no .git/config (not a clone, or a worktree)")


def test_clone_of_refuses_symlinked_git_config(tmp_path):
    scope = clone(tmp_path, f"https://github.com/{ORG}/ledger.git")
    elsewhere = tmp_path / "other-config"
    elsewhere.write_text((scope / ".git" / "config").read_text())
    (scope / ".git" / "config").unlink()
    (scope / ".git" / "config").symlink_to(elsewhere)
    assert bx.clone_of(scope, ORG)[0] is None


# --- launcher and CLI ----------------------------------------------------------------------


def test_released_version_reads_latest_manifest(tmp_path):
    assert launcher.released_version(tmp_path, "blackwall") == (0, 0, 0)
    (tmp_path / "blackwall-0.1.0.yaml").write_text("x")
    (tmp_path / "blackwall-0.10.0.yaml").write_text("x")
    assert launcher.released_version(tmp_path, "blackwall") == (0, 10, 0)


def test_released_version_unreadable_name_keeps_0_2_off(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "latest_manifest", lambda releases, agent: tmp_path / "manifest.yaml")
    assert launcher.released_version(tmp_path, "blackwall") == (0, 0, 0)


def test_prompt_includes_exception_lines():
    prompt = launcher.initial_prompt(launcher.Path("/s"), ORG, (True, "available"), exception_lines=["X-LINE"])
    lines = prompt.splitlines()
    assert lines.index("X-LINE") < lines.index(launcher.START_INSTRUCTION)


@pytest.fixture
def eval_env(tmp_path, monkeypatch):
    """Point the hook config and exceptions at tmp files (eval names)."""
    monkeypatch.setattr(bx, "CONFIG_DIR", tmp_path)
    from cyberdeck_tools import repo_scope_hook
    monkeypatch.setattr(repo_scope_hook, "CONFIG_DIR", tmp_path)
    (tmp_path / "blackwall-eval.toml").write_text(f'github_org = "{ORG}"\n')
    return tmp_path


def print_settings(*extra):
    return ["launch", "--agent", "blackwall", "--eval", "--print-settings", *extra]


def test_cli_eval_lists_exceptions_in_prompt(eval_env, tmp_path, capsys):
    (eval_env / "blackwall-eval-exceptions.toml").write_text(VALID)
    scope = clone(tmp_path, f"https://github.com/{ORG}/ledger.git")
    assert cli.main(print_settings("--scope", str(scope), "--repo", "ledger")) == cli.EXIT_PASSED
    out = json.loads(capsys.readouterr().out)
    assert f"clone of {ORG}/ledger" in out["prompt"] and "code-scanning" in out["prompt"]
    assert "billing.api" not in out["prompt"]  # not in the --repo list
    assert out["findings"] == []


def test_cli_invalid_exceptions_is_a_finding(eval_env, tmp_path, capsys):
    (eval_env / "blackwall-eval-exceptions.toml").write_text('[[ledger]]\ncontrol = "nope"\n')
    scope = tmp_path / "plain"
    scope.mkdir()
    assert cli.main(print_settings("--scope", str(scope))) == cli.EXIT_PASSED
    assert any(f.startswith("EXCEPTIONS_INVALID") for f in json.loads(capsys.readouterr().out)["findings"])


def test_cli_scope_repo_mismatch_is_a_finding(eval_env, tmp_path, capsys):
    scope = clone(tmp_path, f"https://github.com/{ORG}/ledger.git")
    assert cli.main(print_settings("--scope", str(scope), "--repo", "billing")) == cli.EXIT_PASSED
    assert any(f.startswith("SCOPE_REPO_MISMATCH") for f in json.loads(capsys.readouterr().out)["findings"])


def test_cli_real_launch_ignores_exceptions_before_0_2(eval_env, tmp_path, monkeypatch, capsys):
    (eval_env / "blackwall.toml").write_text(f'github_org = "{ORG}"\n')
    (eval_env / "blackwall-exceptions.toml").write_text(VALID)
    scope = tmp_path / "plain"
    scope.mkdir()
    monkeypatch.setattr(launcher, "released_version", lambda *a: (0, 1, 0))
    assert cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--print-settings"]) == cli.EXIT_PASSED
    captured = capsys.readouterr()
    assert "Accepted exceptions" not in json.loads(captured.out)["prompt"]
    assert "ignored until Blackwall 0.2.0" in captured.err


@pytest.mark.parametrize("argv", [
    ["launch", "--agent", "blackwall", "--scope", ".", "--model", "claude-sonnet-5-5"],        # not eval
    ["launch", "--agent", "blackwall", "--scope", ".", "--eval", "--model", "sonnet"],          # alias, not a full ID
    ["launch", "--agent", "ripperdoc", "--model", "claude-sonnet-5-5"],                         # other agent
])
def test_cli_model_override_rules(argv):
    assert cli.main(argv) == cli.EXIT_USAGE


def test_cli_model_override_recorded_in_print_settings(eval_env, tmp_path, capsys):
    scope = tmp_path / "plain"
    scope.mkdir()
    assert cli.main(print_settings("--scope", str(scope), "--model", "claude-sonnet-5-5")) == cli.EXIT_PASSED
    assert json.loads(capsys.readouterr().out)["model"] == "claude-sonnet-5-5"
