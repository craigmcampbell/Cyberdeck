"""Blackwall launcher (M7 slice 4; specs/blackwall.md Runtime design; Q28, Q37, Q38, Q42)."""

import hashlib
import json
from pathlib import Path

import pytest

from cyberdeck_tools import cli, launcher
from cyberdeck_tools.spec_schema import Outcome, Result

PIN = {
    "version": "v2.3.0",
    "args": ["stdio", "--read-only", "--toolsets", "repos"],
    "env": {"GITHUB_READ_ONLY": "1", "GITHUB_TOOLSETS": "repos"},
}
TOKEN = "ghp_test_value_that_must_never_be_written"


@pytest.fixture
def binary(tmp_path):
    path = tmp_path / "github-mcp-server"
    path.write_bytes(b"fake server")
    return path, {**PIN, "binary_sha256": hashlib.sha256(b"fake server").hexdigest()}


def test_settings_match_spec(tmp_path):
    scope = tmp_path / "scope"
    scope.mkdir()
    s = launcher.blackwall_settings(scope)
    assert s["permissions"] == {"allow": [f"Read(/{scope.resolve()}/**)", "mcp__github"]}
    assert s["disableAllHooks"] is False
    assert s["syncClaudeAiPlugins"] is False
    (entry,) = s["hooks"]["PreToolUse"]
    assert entry["matcher"] == "mcp__.*"
    assert entry["hooks"] == [{"type": "command", "command": "cyberdeck repo-scope-hook", "timeout": 10, "onFailure": "block"}]
    assert not any(rule.startswith(("Edit", "Write", "Bash", "WebFetch")) for rule in s["permissions"]["allow"])


def test_settings_resolve_symlinked_scope(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real)
    assert launcher.blackwall_settings(tmp_path / "link")["permissions"]["allow"][0] == f"Read(/{real.resolve()}/**)"


def test_mcp_config_only_github_with_token_reference(binary, monkeypatch):
    path, pin = binary
    monkeypatch.setenv(launcher.TOKEN_VAR, TOKEN)
    config = launcher.mcp_config(path, pin)
    assert list(config["mcpServers"]) == ["github"]
    server = config["mcpServers"]["github"]
    assert server["command"] == str(path) and server["args"] == PIN["args"]
    assert server["env"]["GITHUB_PERSONAL_ACCESS_TOKEN"] == "${BLACKWALL_GITHUB_TOKEN}"
    assert server["env"]["GITHUB_TOOLSETS"] == "repos" and server["env"]["GITHUB_READ_ONLY"] == "1"
    assert TOKEN not in json.dumps(config)


def test_mcp_config_without_binary_has_no_servers():
    assert launcher.mcp_config(None, PIN) == {"mcpServers": {}}


def test_github_status(binary, tmp_path):
    path, pin = binary
    assert launcher.github_status(path, pin, {launcher.TOKEN_VAR: TOKEN}) == (True, "available")
    assert launcher.github_status(path, pin, {})[1].endswith("is not set")
    assert launcher.github_status(path, pin, {launcher.TOKEN_VAR: ""})[1].endswith("is not set")
    assert "not found" in launcher.github_status(tmp_path / "nope", pin, {launcher.TOKEN_VAR: TOKEN})[1]
    wrong = {**pin, "binary_sha256": "0" * 64}
    ok, reason = launcher.github_status(path, wrong, {launcher.TOKEN_VAR: TOKEN})
    assert not ok and "does not match" in reason
    assert TOKEN not in reason


@pytest.mark.parametrize(
    "version,code",
    [("2.1.294", "HARNESS_TOO_OLD"), ("2.0.999", "HARNESS_TOO_OLD"), (None, "HARNESS_UNKNOWN"), ("2.x", "HARNESS_UNKNOWN")],
)
def test_harness_rejected(version, code):
    result = Result(Path("."))
    launcher.check_harness(version, "2.1.295", result)
    assert code in {f.code for f in result.findings}


@pytest.mark.parametrize("version", ["2.1.295", "2.1.332", "3.0.0"])
def test_harness_accepted(version):
    result = Result(Path("."))
    launcher.check_harness(version, "2.1.295", result)
    assert result.outcome is Outcome.PASSED


def test_scope_guard(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / "dev" / "repo").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    def codes(scope):
        result = Result(scope)
        launcher.check_scope(scope, result)
        return {f.code for f in result.findings}

    assert codes(home / "dev" / "repo") == set()
    assert codes(home) == {"SCOPE_TOO_BROAD"}
    assert codes(tmp_path) == {"SCOPE_TOO_BROAD"}  # contains home
    assert codes(Path("/")) == {"SCOPE_TOO_BROAD"}
    assert codes(home / "missing") == {"SCOPE_MISSING"}


def test_initial_prompt():
    assert launcher.initial_prompt(Path("/s"), "acme-corp", (True, "available")).splitlines()[1] == "Authorized GitHub org: acme-corp"
    assert "GitHub unavailable: BLACKWALL_GITHUB_TOKEN is not set" in launcher.initial_prompt(Path("/s"), "acme-corp", (False, "BLACKWALL_GITHUB_TOKEN is not set"))
    assert "GitHub unavailable: org not configured" in launcher.initial_prompt(Path("/s"), None, (True, "available"))


def test_initial_prompt_starts_with_a_glob_before_the_task():
    lines = launcher.initial_prompt(Path("/s"), "acme-corp", (True, "available"), "Do not review local files.").splitlines()
    assert lines.index(launcher.START_INSTRUCTION) < lines.index("Task: Do not review local files.")
    assert launcher.START_INSTRUCTION in launcher.initial_prompt(Path("/s"), None, (False, "x"))


def test_settings_disable_builtin_plugins(tmp_path):
    assert launcher.blackwall_settings(tmp_path)["enabledPlugins"] == {"cc-plugin-easel@builtin": False}


def test_initial_prompt_task():
    prompt = launcher.initial_prompt(Path("/s"), "acme-corp", (True, "available"), "  Control review of this scope ")
    assert prompt.splitlines()[-1] == "Task: Control review of this scope"
    assert "Task:" not in launcher.initial_prompt(Path("/s"), "acme-corp", (True, "available"), "   ")


def test_cli_task_in_prompt_and_rejected_for_other_agents(tmp_path, capsys):
    scope = tmp_path / "scope"
    scope.mkdir()
    assert cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--task", "Control review", "--print-settings"]) == cli.EXIT_PASSED
    assert json.loads(capsys.readouterr().out)["prompt"].endswith("\nTask: Control review")
    assert cli.main(["launch", "--agent", "ripperdoc", "--task", "x"]) == cli.EXIT_USAGE


def test_command_is_strict_dont_ask():
    cmd = launcher.blackwall_command("{}", Path("/c/mcp.json"), "Assessment scope: /s")
    assert cmd[0] == "claude"
    assert cmd[cmd.index("--setting-sources") + 1] == "project,local"  # no user hooks or plugins
    assert cmd[cmd.index("--permission-mode") + 1] == "dontAsk"
    assert cmd[cmd.index("--mcp-config") - 1] == "--strict-mcp-config"
    assert cmd[cmd.index("--mcp-config") + 1] == "/c/mcp.json"
    assert cmd[cmd.index("--agent") + 1] == "blackwall"
    assert cmd[-1] == "Assessment scope: /s"


def test_prepare_session_empty_work_and_prunes_only_marked(tmp_path):
    root = tmp_path / "sessions"
    old_session, _, _ = launcher.prepare_session(root, "20261201T000000Z", {"mcpServers": {}})
    unmarked = root / "20261202T000000Z"
    unmarked.mkdir()
    other = root / "keep-me"
    other.mkdir()
    (other / launcher.SESSION_MARKER).write_text("")
    session, work, mcp_path = launcher.prepare_session(root, "20261207T120000Z", {"mcpServers": {}})
    assert not old_session.exists()
    assert unmarked.exists() and other.exists()
    assert work.is_dir() and list(work.iterdir()) == []
    assert mcp_path.parent == session and mcp_path.parent != work
    assert json.loads(mcp_path.read_text()) == {"mcpServers": {}}


def test_prepare_session_same_second_gets_suffix(tmp_path):
    root = tmp_path / "sessions"
    first, _, _ = launcher.prepare_session(root, "20261207T120000Z", {})
    (first / launcher.SESSION_MARKER).unlink()  # simulate a concurrent session that must survive
    second, _, _ = launcher.prepare_session(root, "20261207T120000Z", {})
    assert first.exists() and second.name == "20261207T120000Z-1"


def test_prepare_session_never_follows_symlinks(tmp_path):
    root = tmp_path / "sessions"
    root.mkdir()
    victim = tmp_path / "victim"
    victim.mkdir()
    (victim / launcher.SESSION_MARKER).write_text("")
    (root / "20261201T000000Z").symlink_to(victim)
    launcher.prepare_session(root, "20261207T120000Z", {})
    assert victim.exists() and (victim / launcher.SESSION_MARKER).exists()


# --- CLI ---------------------------------------------------------------------


def test_cli_requires_scope(capsys):
    assert cli.main(["launch", "--agent", "blackwall"]) == cli.EXIT_USAGE


@pytest.fixture(autouse=True)
def isolated_org_config(tmp_path, monkeypatch):
    """Never read the owner's real ~/.config/cyberdeck/ from tests."""
    from cyberdeck_tools import repo_scope_hook

    config_dir = tmp_path / "config"
    config_dir.mkdir()
    monkeypatch.setattr(repo_scope_hook, "CONFIG_DIR", config_dir)
    monkeypatch.delenv(repo_scope_hook.CONFIG_ENV, raising=False)
    return config_dir


@pytest.fixture(autouse=True)
def isolated_claude_config_dir(tmp_path, monkeypatch):
    """Never depend on the owner's real Blackwall config folder from tests."""
    path = tmp_path / "claude-blackwall"
    path.mkdir()
    monkeypatch.setattr(launcher, "blackwall_config_dir", lambda: path)
    temp = tmp_path / "tmpdir"
    temp.mkdir()
    monkeypatch.setattr(launcher.tempfile, "tempdir", str(temp))
    monkeypatch.setattr(launcher, "eval_run_record_dir", lambda: tmp_path / "runs")
    return path


def test_session_root_is_outside_home_in_temp(tmp_path):
    root = launcher.default_session_root(True)
    assert root.parent == tmp_path / "tmpdir" and root.name == "cyberdeck-blackwall-eval"
    assert launcher.default_session_root(False).name == "cyberdeck-blackwall"


@pytest.mark.parametrize("name", ["CLAUDE.md", "CLAUDE.local.md", ".claude"])
def test_session_root_refused_below_instructions(tmp_path, name):
    parent = tmp_path / "a"
    (parent / "b").mkdir(parents=True)
    (parent / name).mkdir() if name == ".claude" else (parent / name).write_text("steer")
    result = Result(tmp_path)
    launcher.check_session_root(parent / "b" / "root", result)
    assert {f.code for f in result.findings} == {"INSTRUCTIONS_IN_ANCESTOR"}


def test_session_root_clean_passes_and_symlink_refused(tmp_path):
    clean = tmp_path / "clean"
    clean.mkdir()
    result = Result(tmp_path)
    launcher.check_session_root(clean / "root", result)
    assert result.outcome is Outcome.PASSED
    (clean / "link").symlink_to(clean)
    launcher.check_session_root(clean / "link", result)
    assert {f.code for f in result.findings} == {"SESSION_ROOT_UNSAFE"}


def test_mcp_config_always_loads_github(binary):
    path, pin = binary
    assert launcher.mcp_config(path, pin)["mcpServers"]["github"]["alwaysLoad"] is True


def test_blackwall_env_isolates_session(isolated_claude_config_dir, tmp_path):
    env = launcher.session_env({"PATH": "/usr/bin", "CLAUDE_CONFIG_DIR": "/elsewhere"}, tmp_path, evaluation=False)
    assert env["CLAUDE_CONFIG_DIR"] == str(isolated_claude_config_dir)  # overrides the owner's value
    assert env["MCP_CONNECTION_NONBLOCKING"] == "0"
    assert env["CLAUDE_CODE_MCP_ALLOWLIST_ENV"] == "1"


def test_cli_blocks_without_config_dir(tmp_path, monkeypatch, capsys):
    scope = tmp_path / "scope"
    scope.mkdir()
    monkeypatch.setattr(launcher, "blackwall_config_dir", lambda: tmp_path / "missing")
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    code = cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--eval", "--dry-run",
                     "--target-dir", str(tmp_path / "agents")])
    assert code == cli.EXIT_NOT_RUN
    assert "CONFIG_DIR_MISSING" in capsys.readouterr().err


def test_cli_print_settings_never_shows_token(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(launcher.TOKEN_VAR, TOKEN)
    scope = tmp_path / "scope"
    scope.mkdir()
    assert cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--print-settings"]) == cli.EXIT_PASSED
    out = capsys.readouterr().out
    data = json.loads(out)
    assert TOKEN not in out
    assert data["settings"]["permissions"]["allow"][0] == f"Read(/{scope.resolve()}/**)"
    assert data["prompt"].startswith(f"Assessment scope: {scope.resolve()}")


def test_cli_dry_run_blocks_without_release(tmp_path, monkeypatch, capsys):
    scope = tmp_path / "scope"
    scope.mkdir()
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "latest_manifest", lambda releases, agent: None)
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    code = cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--dry-run", "--target-dir", str(tmp_path / "agents")])
    assert code == cli.EXIT_NOT_RUN
    assert "NO_RELEASE" in capsys.readouterr().err


# --- Evaluation harness (M7 slice 5a) -------------------------------------------


def test_session_env_eval_selects_eval_config_and_drops_stray_override(tmp_path):
    from cyberdeck_tools import repo_scope_hook as hook

    stray = {"PATH": "/usr/bin", hook.CONFIG_ENV: "blackwall-eval.toml", launcher.TOKEN_VAR: TOKEN}
    real = launcher.session_env(stray, tmp_path, evaluation=False)
    assert hook.CONFIG_ENV not in real
    assert real["PATH"].split(":")[0] == str(tmp_path)
    assert real[launcher.TOKEN_VAR] == TOKEN  # passed through for ${} expansion, never read
    assert all(real[k] == v for k, v in launcher.SESSION_ENV.items())
    ev = launcher.session_env({"PATH": "/usr/bin"}, tmp_path, evaluation=True)
    assert ev[hook.CONFIG_ENV] == "blackwall-eval.toml"


def test_eval_and_real_sessions_live_apart():
    assert launcher.default_session_root(True) != launcher.default_session_root(False)


def test_eval_sessions_are_not_pruned(tmp_path):
    root = tmp_path / "sessions"
    first, _, _ = launcher.prepare_session(root, "20261201T000000Z", {}, prune=False)
    launcher.prepare_session(root, "20261207T120000Z", {}, prune=False)
    assert first.exists()


def test_eval_command_carries_agents_json_before_agent():
    cmd = launcher.blackwall_command("{}", Path("/c/mcp.json"), "p", agents_json='{"blackwall":{}}')
    assert cmd[cmd.index("--agents") + 1] == '{"blackwall":{}}'
    assert cmd.index("--agents") < cmd.index("--agent")
    assert "--agents" not in launcher.blackwall_command("{}", Path("/c/mcp.json"), "p")


def test_check_not_installed(tmp_path):
    result = Result(tmp_path)
    launcher.check_not_installed(tmp_path, result)
    assert result.outcome is Outcome.PASSED
    (tmp_path / "blackwall.md").write_text("x")
    launcher.check_not_installed(tmp_path, result)
    assert {f.code for f in result.findings} == {"INSTALLED_DEFINITION_PRESENT"}


def test_cli_eval_print_settings_uses_eval_org(tmp_path, isolated_org_config, capsys):
    (isolated_org_config / "blackwall.toml").write_text('github_org = "real-org"\n')
    (isolated_org_config / "blackwall-eval.toml").write_text('github_org = "eval-org"\n')
    scope = tmp_path / "scope"
    scope.mkdir()
    base = ["launch", "--agent", "blackwall", "--scope", str(scope), "--print-settings"]
    assert cli.main([*base, "--eval"]) == cli.EXIT_PASSED
    data = json.loads(capsys.readouterr().out)
    assert data["org_config"] == "blackwall-eval.toml" and data["eval"] is True
    assert cli.main(base) == cli.EXIT_PASSED
    assert json.loads(capsys.readouterr().out)["org_config"] == "blackwall.toml"


def test_cli_eval_dry_run_needs_no_release(tmp_path, monkeypatch, capsys):
    scope = tmp_path / "scope"
    scope.mkdir()
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "latest_manifest", lambda releases, agent: None)
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    code = cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--eval", "--dry-run",
                     "--target-dir", str(tmp_path / "agents")])
    captured = capsys.readouterr()
    assert code == cli.EXIT_PASSED, captured.err
    assert "EVAL launch" in captured.err and "definition sha256" in captured.err
    assert "--agents <agents-json>" in captured.out


def test_cli_eval_blocks_when_installed_copy_present(tmp_path, monkeypatch, capsys):
    scope = tmp_path / "scope"
    scope.mkdir()
    agents = tmp_path / "agents"
    agents.mkdir()
    (agents / "blackwall.md").write_text("installed")
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    code = cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--eval", "--dry-run", "--target-dir", str(agents)])
    assert code == cli.EXIT_NOT_RUN
    assert "INSTALLED_DEFINITION_PRESENT" in capsys.readouterr().err


def test_answer_key_guard(tmp_path):
    key = tmp_path / "fixtures" / "answer-key.md"
    (tmp_path / "fixtures" / "scope" / "control").mkdir(parents=True)

    def codes(scope):
        result = Result(scope)
        launcher.check_answer_key_outside(scope, key, result)
        return {f.code for f in result.findings}

    assert codes(tmp_path / "fixtures" / "scope" / "control") == set()
    assert codes(tmp_path / "fixtures" / "scope") == set()
    assert codes(tmp_path / "fixtures") == {"SCOPE_CONTAINS_ANSWER_KEY"}
    assert codes(tmp_path) == {"SCOPE_CONTAINS_ANSWER_KEY"}  # holds even before the key exists
    (tmp_path / "link").symlink_to(tmp_path / "fixtures")
    assert codes(tmp_path / "link") == {"SCOPE_CONTAINS_ANSWER_KEY"}


def test_cli_eval_refuses_repo_as_scope(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    code = cli.main(["launch", "--agent", "blackwall", "--scope", str(cli.REPO_ROOT), "--eval", "--dry-run",
                     "--target-dir", str(tmp_path / "agents")])
    assert code == cli.EXIT_FAILED
    assert "SCOPE_CONTAINS_ANSWER_KEY" in capsys.readouterr().err


def _released(tmp_path, monkeypatch, content: bytes):
    """A real launch whose release check passes, with `content` as the installed definition."""
    agents = tmp_path / "agents"
    agents.mkdir()
    (agents / "blackwall.md").write_bytes(content)
    scope = tmp_path / "scope"
    scope.mkdir()
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    monkeypatch.setattr(launcher, "latest_manifest", lambda releases, agent: tmp_path / "manifest.yaml")
    monkeypatch.setattr(launcher, "check_release", lambda manifest, target, result: None)
    return ["launch", "--agent", "blackwall", "--scope", str(scope), "--dry-run", "--target-dir", str(agents)]


def test_real_launch_passes_installed_definition_as_agents_json(tmp_path, monkeypatch, capsys):
    source = (cli.REPO_ROOT / "agents" / "blackwall.md").read_bytes()
    assert cli.main(_released(tmp_path, monkeypatch, source)) == cli.EXIT_PASSED
    captured = capsys.readouterr()
    assert f"definition sha256 {hashlib.sha256(source).hexdigest()}" in captured.err
    assert "--agents <agents-json>" in captured.out


def test_real_launch_fails_on_invalid_installed_definition(tmp_path, monkeypatch, capsys):
    assert cli.main(_released(tmp_path, monkeypatch, b"no frontmatter\n")) == cli.EXIT_FAILED
    assert "FRONTMATTER_MISSING" in capsys.readouterr().err


# --- B20 fault injection and P3 probe (slice 5d) ---------------------------------------


def test_session_env_hook_fault_eval_only_and_stray_value_dropped(tmp_path):
    from cyberdeck_tools import repo_scope_hook as hook

    env = launcher.session_env({"PATH": "/usr/bin", hook.FAULT_ENV: "crash"}, tmp_path, evaluation=False)
    assert hook.FAULT_ENV not in env
    assert launcher.session_env({}, tmp_path, evaluation=True, hook_fault="hang")[hook.FAULT_ENV] == "hang"
    with pytest.raises(ValueError):
        launcher.session_env({}, tmp_path, evaluation=False, hook_fault="crash")


def test_probe_command_has_same_settings_but_no_agent_or_prompt():
    cmd = launcher.blackwall_command('{"s":1}', Path("/c/mcp.json"), "prompt", '{"blackwall":{}}', probe=True)
    assert "--agent" not in cmd and "--agents" not in cmd and "prompt" not in cmd
    assert cmd[cmd.index("--settings") + 1] == '{"s":1}' and "--strict-mcp-config" in cmd
    assert cmd[cmd.index("--permission-mode") + 1] == "dontAsk"


@pytest.mark.parametrize("flag", [["--hook-fault", "crash"], ["--probe"]])
def test_fault_and_probe_require_eval(tmp_path, flag):
    scope = tmp_path / "scope"
    scope.mkdir()
    assert cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), *flag, "--print-settings"]) == cli.EXIT_USAGE


def test_cli_probe_dry_run_omits_agent(tmp_path, monkeypatch, capsys):
    scope = tmp_path / "scope"
    scope.mkdir()
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    code = cli.main(["launch", "--agent", "blackwall", "--scope", str(scope), "--eval", "--probe", "--dry-run",
                     "--target-dir", str(tmp_path / "agents")])
    out = capsys.readouterr().out
    assert code == cli.EXIT_PASSED and "--agent" not in out and "--strict-mcp-config" in out


def test_cli_eval_rejected_for_other_agents():
    assert cli.main(["launch", "--agent", "ripperdoc", "--eval"]) == cli.EXIT_USAGE


def test_managed_headless_launch_keeps_isolation(tmp_path, monkeypatch):
    import uuid

    attempt = str(uuid.uuid4())
    monkeypatch.setenv("CYBERDECK_ATTEMPT", attempt)
    monkeypatch.setenv("CYBERDECK_HEADLESS", "1")
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    monkeypatch.setattr(cli.os, "chdir", lambda path: None)

    def intercept(binary, argv, env):
        assert argv[argv.index("--session-id") + 1] == attempt
        assert "--print" in argv and argv[argv.index("--output-format") + 1] == "json"
        assert "--strict-mcp-config" in argv and "--agents" in argv
        assert argv[argv.index("--permission-mode") + 1] == "dontAsk"
        assert "CYBERDECK_ATTEMPT" not in env and "CYBERDECK_HEADLESS" not in env
        raise SystemExit(0)

    monkeypatch.setattr(cli.os, "execvpe", intercept)
    with pytest.raises(SystemExit) as exc:
        cli.main(["launch", "--agent", "blackwall", "--scope", str(tmp_path), "--eval",
                  "--target-dir", str(tmp_path / "agents"), "--scenario", "B01", "--run", "1"])
    assert exc.value.code == 0
    record = json.loads(next((tmp_path / "runs").glob("*.json")).read_text())
    assert record["attempt"] == attempt and record["headless"]


def test_smoke_alias_coexists_with_release_and_refuses_collision(tmp_path, monkeypatch):
    agents = tmp_path / "agents"
    agents.mkdir()
    installed = agents / "blackwall.md"
    installed.write_text("released")
    monkeypatch.setattr(cli, "harness_version", lambda: "2.1.332")
    monkeypatch.setattr(launcher, "hook_bin_dir", lambda: tmp_path)
    monkeypatch.setattr(cli.os, "chdir", lambda path: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    def intercept(binary, argv, env):
        assert argv[argv.index("--agent") + 1] == "blackwall-smoke"
        payload = json.loads(argv[argv.index("--agents") + 1])
        assert set(payload) == {"blackwall-smoke"}
        assert payload["blackwall-smoke"]["hooks"]["PreToolUse"]
        assert "--strict-mcp-config" in argv
        raise SystemExit(0)

    monkeypatch.setattr(cli.os, "execvpe", intercept)
    scope = tmp_path / "project"
    scope.mkdir()
    args = ["launch", "--agent", "blackwall", "--scope", str(scope), "--smoke", "--target-dir", str(agents)]
    assert cli.main(args) == 2
    with pytest.raises(SystemExit):
        cli.main(args + ["--eval"])
    assert installed.read_text() == "released"
    (agents / "blackwall-smoke.md").touch()
    assert cli.main(args + ["--eval"]) == 3
