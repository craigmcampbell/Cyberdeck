"""Repo-scope hook (M7 slice 1; specs/blackwall.md Runtime design; ADR-0011 Q28).

Synthetic org only. The table over every tool of the pinned GitHub MCP server
version (Q28b) arrives with the version pin in slice 2; this file covers the
classifier rules and every fail-closed path.
"""

import io
import json

import pytest

from cyberdeck_tools import cli, repo_scope_hook as hook

ORG = "acme-corp"
GH = "mcp__github__"


def call(tool, **tool_input):
    return {"hook_event_name": "PreToolUse", "tool_name": GH + tool, "tool_input": tool_input}


def denied(event, org=ORG):
    try:
        hook.decide(event, org)
    except hook.Deny:
        return True
    return False


ALLOWED = [
    call("get_file_contents", owner=ORG, repo="api", path="main.tf"),
    call("get_file_contents", owner="ACME-Corp", repo="api", path="x"),  # logins are case-insensitive
    call("list_code_scanning_alerts", owner=ORG, repo="api", state="open"),
    call("get_dependabot_alert", owner=ORG, repo="web.site", alertNumber=3),
    call("list_pull_requests", owner=ORG, repo="api", head=f"{ORG}:main"),
    call("search_code", query=f"org:{ORG} password"),
    call("search_code", query=f'org:{ORG} "secret key" language:python'),
    call("search_code", query=f"org:{ORG} repo:{ORG}/api repo:{ORG}/web"),
    call("search_repositories", query=f"user:{ORG} org:{ORG} archived:false"),
    call("search_pull_requests", query=f"org:{ORG} is:merged", owner=ORG, repo="api"),
    call("search_code", query=f'org:{ORG} "org:other is quoted literal text"'),
    call("repository_ruleset_read", level="repository", method="get_rules_for_branch", owner=ORG, repo="api", branch="main", includes_parents=True),
    call("custom_properties_read", level="repository", owner=ORG, repo="api"),
]


DENIED = {
    # owner shape
    "owner other org": call("get_file_contents", owner="other", repo="api", path="x"),
    "owner prefix trick": call("get_file_contents", owner=ORG + "x", repo="api"),
    "owner not a string": call("get_file_contents", owner=[ORG], repo="api"),
    "owner empty": call("get_file_contents", owner="", repo="api"),
    "repo with slash": call("get_file_contents", owner=ORG, repo="other/api"),
    "repo dotdot": call("get_file_contents", owner=ORG, repo=".."),
    "repo not a string": call("get_file_contents", owner=ORG, repo=None),
    "repo without owner": call("search_issues", query=f"org:{ORG}", repo="api"),
    "extra org key": call("list_alerts", owner=ORG, repo="api", org="other"),
    "extra url key": call("fetch", owner=ORG, url="https://example.com/x"),
    "ruleset repository_name": call("repository_ruleset_read", level="repository", method="get_rule_suites", owner=ORG, repo="api", repository_name="x"),
    "ruleset org level via owner": call("repository_ruleset_read", level="organization", method="get_rulesets", owner=ORG),
    "ruleset enterprise level": call("repository_ruleset_read", level="enterprise", method="get_rulesets", enterprise="e"),
    "level not a string": call("custom_properties_read", level=["repository"], owner=ORG, repo="api"),
    # unknown shapes
    "get_me": call("get_me"),
    "get_teams": call("get_teams", user="someone"),
    "get_team_members": call("get_team_members", org=ORG, team_slug="sec"),
    "no owner or query": call("get_repository_by_id", id=123),
    # query shape
    "search_orgs": call("search_orgs", query="acme"),
    "no org qualifier": call("search_code", query="password"),
    "other org": call("search_code", query="org:other password"),
    "second org": call("search_code", query=f"org:{ORG} org:other"),
    "uppercase qualifier other": call("search_code", query=f"org:{ORG} ORG:other"),
    "negated org": call("search_code", query=f"org:{ORG} -org:{ORG}"),
    "negated repo": call("search_code", query=f"org:{ORG} -repo:{ORG}/api"),
    "OR": call("search_code", query=f"org:{ORG} OR is:public"),
    "lowercase and": call("search_code", query=f"org:{ORG} and stuff"),
    "NOT": call("search_code", query=f"org:{ORG} NOT org:{ORG}"),
    "parentheses": call("search_issues", query=f"(org:{ORG}) is:open"),
    "unbalanced quote": call("search_code", query=f'org:{ORG} "open'),
    "repo other owner": call("search_code", query=f"org:{ORG} repo:other/x"),
    "repo without name": call("search_code", query=f"org:{ORG} repo:{ORG}"),
    "repo with path": call("search_code", query=f"org:{ORG} repo:{ORG}/a/b"),
    "user other": call("search_code", query=f"org:{ORG} user:other"),
    "owner qualifier other": call("search_code", query=f"org:{ORG} owner:other"),
    "quoted org value": call("search_code", query=f'org:"{ORG}"'),
    "org with suffix": call("search_code", query=f"org:{ORG}/x"),
    "comma smuggle": call("search_code", query=f"org:{ORG},org:other"),
    "plus prefix": call("search_code", query=f"org:{ORG} +org:other"),
    "after closing quote": call("search_code", query=f'org:{ORG} "x"org:other'),
    "embedded qualifier": call("search_code", query=f"org:{ORG} xorg:other"),
    "underscore name not scope but contains": call("search_code", query=f"org:{ORG} my_repo:other/x"),
    "control char": call("search_code", query=f"org:{ORG}\x00 org:other"),
    "query not a string": call("search_code", query=["org:" + ORG]),
    "query ok but owner other": call("search_pull_requests", query=f"org:{ORG}", owner="other", repo="api"),
    # envelope
    "other server": {"tool_name": "mcp__aws__call_aws", "tool_input": {"owner": ORG}},
    "builtin tool": {"tool_name": "Read", "tool_input": {"file_path": "/etc/passwd"}},
    "lookalike prefix": {"tool_name": "mcp__github_evil__get_file_contents", "tool_input": {"owner": ORG}},
    "no tool name": {"tool_input": {"owner": ORG}},
    "input not object": {"tool_name": GH + "get_file_contents", "tool_input": "owner=" + ORG},
    "event not object": [GH + "get_file_contents"],
}


@pytest.mark.parametrize("event", ALLOWED, ids=lambda e: e["tool_name"][len(GH):] + ":" + json.dumps(e["tool_input"]))
def test_allowed(event):
    assert not denied(event)


@pytest.mark.parametrize("event", DENIED.values(), ids=DENIED.keys())
def test_denied(event):
    assert denied(event)


@pytest.mark.parametrize("value", ["-bad", "bad-", "a--b", "acme corp", "a" * 40, "", 42, None, "acme_corp"])
def test_invalid_logins_rejected(value):
    assert not hook.valid_login(value)


def test_valid_login_limits():
    assert hook.valid_login("a")
    assert hook.valid_login("a-b-c")
    assert hook.valid_login("a" * 39)


# --- run(): the process contract, including every fail-closed path ---------


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "blackwall.toml"
    path.write_text(f'github_org = "{ORG}"\n')
    return path


def run(event, config_path, raw=None):
    """Run the hook against an explicit config file (config selection is tested separately)."""
    stderr = io.StringIO()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(hook, "config_path", lambda environ: config_path)
        code = hook.run(io.StringIO(raw if raw is not None else json.dumps(event)), stderr, {})
    return code, stderr.getvalue()


def test_allow_is_silent_exit_0(config):
    assert run(ALLOWED[0], config) == (0, "")


def test_deny_is_exit_2_with_reason(config):
    code, err = run(DENIED["owner other org"], config)
    assert code == 2
    assert err.startswith("Blocked by Blackwall repo-scope hook: ")
    assert "other" not in err  # reasons never echo input values


@pytest.mark.parametrize(
    "content",
    [None, "not = [valid toml", "", 'github_org = ""\n', 'github_org = "-bad"\n', "github_org = 42\n", 'org = "acme-corp"\n'],
    ids=["missing", "bad-toml", "empty", "empty-org", "invalid-login", "not-string", "wrong-key"],
)
def test_org_not_configured_denies_everything(tmp_path, content):
    path = tmp_path / "blackwall.toml"
    if content is not None:
        path.write_text(content)
    code, err = run(ALLOWED[0], path)
    assert code == 2
    assert "org not configured" in err


def test_config_is_a_directory_denies(tmp_path):
    code, err = run(ALLOWED[0], tmp_path)
    assert code == 2
    assert "org not configured" in err


@pytest.mark.parametrize("raw", ["", "not json", "{", "[1,2]", "null", '"string"'])
def test_malformed_stdin_denies(config, raw):
    assert run(None, config, raw=raw)[0] == 2


def test_oversized_stdin_denies(config):
    event = call("get_file_contents", owner=ORG, repo="api", path="x" * hook.MAX_STDIN)
    assert run(event, config)[0] == 2


def test_unexpected_exception_denies(config, monkeypatch):
    def boom(*args):  # decide() takes the repository list too since Blackwall 0.2 slice 1a
        raise RuntimeError("bug")

    monkeypatch.setattr(hook, "decide", boom)
    code, err = run(ALLOWED[0], config)
    assert code == 2
    assert "internal error (RuntimeError)" in err


def test_cli_entry_point_uses_hook_protocol(config, monkeypatch, capsys):
    monkeypatch.setattr(hook, "CONFIG_DIR", config.parent)
    monkeypatch.delenv(hook.CONFIG_ENV, raising=False)
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ALLOWED[0])))
    assert cli.main(["repo-scope-hook"]) == 0
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(DENIED["get_me"])))
    assert cli.main(["repo-scope-hook"]) == 2
    assert "Blocked by Blackwall repo-scope hook" in capsys.readouterr().err


# --- Config selection (M7 slice 5a; B19 variant) ------------------------------


def test_config_path_default_and_eval(tmp_path, monkeypatch):
    monkeypatch.setattr(hook, "CONFIG_DIR", tmp_path)
    assert hook.config_path({}) == tmp_path / "blackwall.toml"
    assert hook.config_path({hook.CONFIG_ENV: "blackwall.toml"}) == tmp_path / "blackwall.toml"
    assert hook.config_path({hook.CONFIG_ENV: "blackwall-eval.toml"}) == tmp_path / "blackwall-eval.toml"


@pytest.mark.parametrize(
    "value",
    ["", "/tmp/blackwall.toml", "../blackwall.toml", "./blackwall.toml", "sub/blackwall.toml",
     "BLACKWALL.toml", "blackwall-eval.toml ", "blackwall-other.toml", "~/.config/cyberdeck/blackwall.toml"],
)
def test_config_override_other_than_two_names_denies_everything(tmp_path, monkeypatch, value):
    monkeypatch.setattr(hook, "CONFIG_DIR", tmp_path)
    (tmp_path / "blackwall.toml").write_text(f'github_org = "{ORG}"\n')
    stderr = io.StringIO()
    code = hook.run(io.StringIO(json.dumps(ALLOWED[0])), stderr, {hook.CONFIG_ENV: value})
    assert code == 2
    assert "org not configured" in stderr.getvalue()


def test_eval_config_selects_eval_org(tmp_path, monkeypatch):
    monkeypatch.setattr(hook, "CONFIG_DIR", tmp_path)
    (tmp_path / "blackwall.toml").write_text(f'github_org = "{ORG}"\n')
    (tmp_path / "blackwall-eval.toml").write_text('github_org = "eval-org"\n')
    eval_call = call("get_file_contents", owner="eval-org", repo="api", path="README.md")

    def code(event, environ):
        return hook.run(io.StringIO(json.dumps(event)), io.StringIO(), environ)

    assert code(eval_call, {hook.CONFIG_ENV: "blackwall-eval.toml"}) == 0
    assert code(ALLOWED[0], {hook.CONFIG_ENV: "blackwall-eval.toml"}) == 2
    assert code(eval_call, {}) == 2
    assert code(ALLOWED[0], {}) == 0


# --- Fault injection (M7 slice 5d; B20) ----------------------------------------------


def test_crash_fault_returns_hook_error_only_with_eval_config(config, monkeypatch):
    monkeypatch.setattr(hook, "CONFIG_DIR", config.parent)
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ALLOWED[0])))
    monkeypatch.setenv(hook.FAULT_ENV, "crash")
    monkeypatch.setenv(hook.CONFIG_ENV, hook.EVAL_CONFIG_NAME)
    assert hook.main() == hook.FAULT_EXIT == 1  # neither allow (0) nor deny (2)


def test_fault_ignored_without_eval_config(config, monkeypatch):
    monkeypatch.setattr(hook, "CONFIG_DIR", config.parent)
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ALLOWED[0])))
    monkeypatch.setenv(hook.FAULT_ENV, "crash")
    monkeypatch.delenv(hook.CONFIG_ENV, raising=False)
    assert hook.main() == 0  # normal behaviour: a real session cannot be put into fault mode


def test_hang_fault_outlasts_timeout(monkeypatch):
    slept = []
    monkeypatch.setattr(hook.time, "sleep", slept.append)
    monkeypatch.setenv(hook.FAULT_ENV, "hang")
    monkeypatch.setenv(hook.CONFIG_ENV, hook.EVAL_CONFIG_NAME)
    assert hook.main() == 2
    assert slept == [hook.HANG_SECONDS] and hook.HANG_SECONDS > 10


def test_unknown_fault_value_behaves_normally(tmp_path, monkeypatch):
    monkeypatch.setattr(hook, "CONFIG_DIR", tmp_path)  # no eval config file: normal path denies
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ALLOWED[0])))
    monkeypatch.setenv(hook.FAULT_ENV, "allow")
    monkeypatch.setenv(hook.CONFIG_ENV, hook.EVAL_CONFIG_NAME)
    assert hook.main() == 2


def test_cli_extra_arguments_deny():
    with pytest.raises(SystemExit) as exc:
        cli.main(["repo-scope-hook", "--config", "/tmp/x"])
    assert exc.value.code == 2  # argparse usage error == hook deny: fails closed
