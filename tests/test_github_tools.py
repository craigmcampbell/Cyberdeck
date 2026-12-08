"""`cyberdeck github-tools` generator (M7 slice 2), exercised against a fake stdio MCP server."""

import json
import os
import stat
import sys

import pytest

from cyberdeck_tools import github_tools

PIN = {
    "version": "v2.3.0",
    "args": ["stdio", "--read-only", "--toolsets", "repos"],
    "env": {"GITHUB_READ_ONLY": "1", "GITHUB_TOOLSETS": "repos"},
    "tool_table": "tests/fixtures/out.json",
}

FAKE_SERVER = r'''#!{python}
import json, os, sys
if "--version" in sys.argv:
    print("{version_output}")
    sys.exit(0)
if os.environ.get("FAKE_FAIL"):
    sys.stderr.write("token rejected\n"); sys.exit(1)
# Record what the server saw, for assertions.
with open(os.environ["FAKE_RECORD"], "w") as f:
    json.dump({{"argv": sys.argv[1:], "env": {{k: v for k, v in os.environ.items() if k.startswith("GITHUB")}}}}, f)
pages = [
    {{"tools": [{{"name": "get_file_contents", "inputSchema": {{"properties": {{"repo": {{}}, "owner": {{}}, "path": {{}}}}, "required": ["owner", "repo"]}}, "annotations": {{"readOnlyHint": True}}}}], "nextCursor": "p2"}},
    {{"tools": [{{"name": "search_code", "inputSchema": {{"properties": {{"query": {{}}}}, "required": ["query"]}}}}]}},
]
for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    print("log line, not json", flush=True)
    if msg["method"] == "initialize":
        result = {{"protocolVersion": "2025-06-18", "capabilities": {{"tools": {{}}}}, "serverInfo": {{"name": "fake"}}}}
    elif msg["method"] == "tools/list":
        result = pages[1] if msg["params"].get("cursor") == "p2" else pages[0]
    print(json.dumps({{"jsonrpc": "2.0", "id": msg["id"], "result": result}}), flush=True)
'''


@pytest.fixture
def fake(tmp_path, monkeypatch):
    def make(version_output="github-mcp-server version v2.3.0"):
        path = tmp_path / "fake-server"
        path.write_text(FAKE_SERVER.format(python=sys.executable, version_output=version_output))
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return path

    monkeypatch.setenv("FAKE_RECORD", str(tmp_path / "record.json"))
    return make


@pytest.fixture
def root(tmp_path):
    import yaml

    (tmp_path / "dependencies.yaml").write_text(yaml.safe_dump({"blackwall": {"github_mcp_server": PIN}}))
    return tmp_path


def test_generate_lists_all_pages(fake, root, tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_TOOLSETS", "all")  # a stray variable in the owner's shell
    monkeypatch.setenv("GITHUB_PERSONAL_ACCESS_TOKEN", "real-looking-token")
    # FAKE_RECORD must survive the minimal environment for the fake to work.
    monkeypatch.setattr(github_tools, "_session_env", _env_with_record(github_tools._session_env))
    fixture, out = github_tools.generate(fake(), root)
    assert out == root / "tests/fixtures/out.json"
    assert [t["name"] for t in fixture["tools"]] == ["get_file_contents", "search_code"]
    assert fixture["tools"][0] == {
        "name": "get_file_contents", "params": ["owner", "path", "repo"], "required": ["owner", "repo"], "readOnlyHint": True,
    }
    assert fixture["tools"][1]["readOnlyHint"] is None
    seen = json.loads((tmp_path / "record.json").read_text())
    assert seen["argv"] == PIN["args"]
    assert seen["env"]["GITHUB_TOOLSETS"] == "repos"  # pinned value, not the stray "all"
    assert seen["env"]["GITHUB_PERSONAL_ACCESS_TOKEN"] == github_tools.PLACEHOLDER_TOKEN


def _env_with_record(original):
    def wrapped(pin):
        env = original(pin)
        env["FAKE_RECORD"] = os.environ["FAKE_RECORD"]
        if "FAKE_FAIL" in os.environ:
            env["FAKE_FAIL"] = os.environ["FAKE_FAIL"]
        return env
    return wrapped


def test_session_env_excludes_caller_secrets(monkeypatch):
    monkeypatch.setenv("GITHUB_PERSONAL_ACCESS_TOKEN", "real-looking-token")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x")
    env = github_tools._session_env(PIN)
    assert env["GITHUB_PERSONAL_ACCESS_TOKEN"] == github_tools.PLACEHOLDER_TOKEN
    assert "AWS_SECRET_ACCESS_KEY" not in env
    assert set(env) <= {"PATH", "HOME", "GITHUB_READ_ONLY", "GITHUB_TOOLSETS", "GITHUB_PERSONAL_ACCESS_TOKEN"}


def test_version_mismatch_blocks(fake, root):
    with pytest.raises(github_tools.ToolListError, match="pinned version is v2.3.0"):
        github_tools.generate(fake("github-mcp-server version v2.2.0"), root)


def test_server_failure_blocks_with_stderr(fake, root, monkeypatch):
    monkeypatch.setenv("FAKE_FAIL", "1")
    monkeypatch.setattr(github_tools, "_session_env", _env_with_record(github_tools._session_env))
    with pytest.raises(github_tools.ToolListError, match="token rejected"):
        github_tools.generate(fake(), root)


def test_directory_instead_of_binary_blocks_with_hint(tmp_path, root):
    folder = tmp_path / "github-mcp-server_Darwin_arm64"
    folder.mkdir()
    (folder / "github-mcp-server").write_text("")
    with pytest.raises(github_tools.ToolListError, match="is a directory.*did you mean .*github-mcp-server\\?"):
        github_tools.generate(folder, root)


def test_missing_or_non_executable_binary_blocks(tmp_path, root):
    with pytest.raises(github_tools.ToolListError, match="does not exist"):
        github_tools.generate(tmp_path / "nope", root)
    plain = tmp_path / "plain"
    plain.write_text("")
    plain.chmod(0o644)
    with pytest.raises(github_tools.ToolListError, match="not executable"):
        github_tools.generate(plain, root)


def test_missing_pin_blocks(tmp_path):
    (tmp_path / "dependencies.yaml").write_text("upstream: {}\n")
    with pytest.raises(github_tools.ToolListError, match="no blackwall.github_mcp_server pin"):
        github_tools.pinned_config(tmp_path)
