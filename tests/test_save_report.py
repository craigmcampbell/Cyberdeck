"""cyberdeck save-report, the Blackwall Stop hook (owner decisions 2026-12-08)."""

from __future__ import annotations

import datetime as dt
import io
import json
import stat
import sys

import pytest

from cyberdeck_tools import cli, launcher, save_report

NOW = dt.datetime(2026, 12, 8, 17, 0, 0, tzinfo=dt.timezone.utc)
REPORT = "# Security assessment\n\n## Findings\n\n### F1: Thing (High)\n- **Severity:** High.\n"


def hook_input(message=REPORT, **extra):
    return json.dumps({"hook_event_name": "Stop", "session_id": "s", "transcript_path": "/t.jsonl",
                       "stop_hook_active": False, "last_assistant_message": message, **extra})


@pytest.fixture
def target(tmp_path):
    return tmp_path / "Blackwall" / "my-repo"


def run(target, stdin):
    return save_report.run(stdin, {save_report.REPORT_DIR_ENV: str(target)}, NOW)


def shown(out):
    data = json.loads(out)
    assert set(data) == {"systemMessage"}  # never a decision or continue field
    return data["systemMessage"]


# --- saving ---------------------------------------------------------------------------


def test_saves_md_and_html(target):
    msg = shown(run(target, hook_input()))
    md, html = target / "20261208T170000Z.md", target / "20261208T170000Z.html"
    assert md.read_text() == REPORT
    assert "<h1>Security assessment</h1>" in html.read_text() and 'class="sev sev-high"' in html.read_text()
    assert msg == f"Blackwall report saved: {md} (and .html)"


def test_report_with_a_lead_in_sentence_is_saved_whole(target):
    message = "I couldn't read the README; the call was blocked.\n\n" + REPORT
    run(target, hook_input(message))
    assert (target / "20261208T170000Z.md").read_text() == message


@pytest.mark.parametrize("message", [
    "Sure, which repository should I look at?",
    "The heading `# Security assessment` is what I use.",
    "## Security assessment\n",
    "#Security assessment\n",
])
def test_non_reports_are_not_saved(target, message):
    assert run(target, hook_input(message)) is None
    assert not target.exists()


def test_files_are_private(target):
    run(target, hook_input())
    assert stat.S_IMODE(target.stat().st_mode) == 0o700
    assert stat.S_IMODE(target.parent.stat().st_mode) == 0o700
    for path in target.iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_second_report_in_the_same_second_gets_a_new_name(target):
    run(target, hook_input())
    run(target, hook_input(REPORT + "\nsecond"))
    assert (target / "20261208T170000Z-2.md").read_text().endswith("second")
    assert (target / "20261208T170000Z.md").read_text() == REPORT


def test_existing_folders_are_reused(target):
    target.mkdir(parents=True)
    run(target, hook_input())
    assert (target / "20261208T170000Z.md").exists()


def test_html_uses_render_report_safety_rules(target):
    run(target, hook_input(REPORT + "\n<script>alert(1)</script>\n[x](javascript:alert(1))\n"))
    html = (target / "20261208T170000Z.html").read_text()
    assert "<script>alert" not in html and "href" not in html and "Content-Security-Policy" in html


# --- refusals and failures: never blocking --------------------------------------------


def test_symlinked_report_folder_is_refused(target, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    target.parent.mkdir(parents=True)
    target.symlink_to(elsewhere)
    assert "not saved" in shown(run(target, hook_input()))
    assert list(elsewhere.iterdir()) == []


def test_symlinked_parent_folder_is_refused(target, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    target.parent.symlink_to(elsewhere)
    assert "not saved" in shown(run(target, hook_input()))
    assert list(elsewhere.iterdir()) == []


def test_not_a_real_launch_is_silent(tmp_path):
    assert save_report.run(hook_input(), {}, NOW) is None


@pytest.mark.parametrize("stdin, reason", [
    ("not json", "not JSON"),
    ("[1, 2]", "not a JSON object"),
    (json.dumps({"hook_event_name": "Stop"}), "no last_assistant_message"),
])
def test_bad_input_is_reported_not_raised(target, stdin, reason):
    assert reason in shown(run(target, stdin))


def test_html_failure_still_keeps_the_markdown(target, monkeypatch):
    from cyberdeck_tools import render_report

    def broken(*args, **kwargs):
        raise render_report.RenderError("parser missing")

    monkeypatch.setattr(render_report, "render", broken)
    msg = shown(run(target, hook_input()))
    assert (target / "20261208T170000Z.md").exists() and not (target / "20261208T170000Z.html").exists()
    assert "HTML not written: parser missing" in msg


def test_main_always_exits_zero_even_on_unexpected_errors(monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise RuntimeError("anything")

    monkeypatch.setattr(save_report, "run", boom)
    monkeypatch.setattr(sys, "stdin", io.StringIO(hook_input()))
    assert save_report.main() == 0
    assert "not saved: RuntimeError" in shown(capsys.readouterr().out)


def test_cli_entry_exits_zero(monkeypatch, target, capsys):
    monkeypatch.setenv(save_report.REPORT_DIR_ENV, str(target))
    monkeypatch.setattr(sys, "stdin", io.StringIO(hook_input("just chat")))
    assert cli.main(["save-report"]) == 0
    assert capsys.readouterr().out == ""


# --- launcher wiring (real launches only) ---------------------------------------------


def test_stop_hook_registered_only_when_saving_and_never_blocks(tmp_path):
    assert "Stop" not in launcher.blackwall_settings(tmp_path)["hooks"]
    (entry,) = launcher.blackwall_settings(tmp_path, save_reports=True)["hooks"]["Stop"]
    (hook,) = entry["hooks"]
    assert hook["command"] == "cyberdeck save-report" and "onFailure" not in hook and "matcher" not in entry


def test_session_env_sets_report_dir_for_real_launches_only(tmp_path):
    real = launcher.session_env({"PATH": "/usr/bin"}, tmp_path, evaluation=False, report_dir=tmp_path / "r")
    assert real[save_report.REPORT_DIR_ENV] == str(tmp_path / "r")
    stray = {"PATH": "/usr/bin", save_report.REPORT_DIR_ENV: "/somewhere/else"}
    assert save_report.REPORT_DIR_ENV not in launcher.session_env(stray, tmp_path, evaluation=True)
    assert save_report.REPORT_DIR_ENV not in launcher.session_env(stray, tmp_path, evaluation=False)
    with pytest.raises(ValueError):
        launcher.session_env({}, tmp_path, evaluation=True, report_dir=tmp_path / "r")


def test_report_dir_is_documents_blackwall_scope_name(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher.Path, "home", classmethod(lambda cls: tmp_path))
    scope = tmp_path / "work" / "my-repo"
    scope.mkdir(parents=True)
    assert launcher.report_dir(scope) == tmp_path / "Documents" / "Blackwall" / "my-repo"


def test_print_settings_real_vs_eval(tmp_path, capsys):
    scope = tmp_path / "scope"
    scope.mkdir()
    assert cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--print-settings"]) == cli.EXIT_PASSED
    real = json.loads(capsys.readouterr().out)
    assert "Stop" in real["settings"]["hooks"] and real["report_dir"].endswith("/Blackwall/scope")
    assert cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--eval", "--print-settings"]) == cli.EXIT_PASSED
    ev = json.loads(capsys.readouterr().out)
    assert "Stop" not in ev["settings"]["hooks"] and ev["report_dir"] is None
