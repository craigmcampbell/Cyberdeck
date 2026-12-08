"""Agent definition parsing and session-only --agents JSON generation (M3)."""

import json
from pathlib import Path

import pytest

from cyberdeck_tools import cli
from cyberdeck_tools.agent_definition import Outcome, build_session_json

REPO = Path(__file__).resolve().parents[1]

VALID = """\
---
name: demo
description: Demo agent for tests.
tools: Read, Grep
model: claude-opus-5-5
permissionMode: default
---
You are a demo agent.
"""


def write(tmp_path, text=VALID, name="demo"):
    path = tmp_path / f"{name}.md"
    path.write_text(text)
    return path


def edit(old, new, text=VALID):
    assert old in text, old
    return text.replace(old, new, 1)


def codes(result):
    return {f.code for f in result.findings}


def test_valid_definition_builds_json(tmp_path):
    result = build_session_json(write(tmp_path))
    assert result.outcome is Outcome.PASSED, result.findings
    assert result.payload == {
        "demo": {
            "description": "Demo agent for tests.",
            "prompt": "You are a demo agent.",
            "tools": ["Read", "Grep"],
            "model": "claude-opus-5-5",
            "permissionMode": "default",
        }
    }


def test_ripperdoc_definition_builds():
    result = build_session_json(REPO / "agents/ripperdoc.md")
    assert result.outcome is Outcome.PASSED, result.findings
    agent = result.payload["ripperdoc"]
    assert agent["model"] == "claude-opus-5-5"
    assert "Bash" not in agent["tools"] and "Agent" not in agent["tools"]
    assert agent["prompt"].startswith("You are Ripperdoc")


def test_blackwall_definition_builds():
    """agents/blackwall.md matches specs/blackwall.md Runtime design (Q28a, Q37, Q38c)."""
    result = build_session_json(REPO / "agents/blackwall.md")
    assert result.outcome is Outcome.PASSED, result.findings
    agent = result.payload["blackwall"]
    assert agent["tools"] == ["Read", "Glob", "Grep", "mcp__github__*"]
    assert agent["permissionMode"] == "dontAsk"
    assert agent["model"] == "claude-opus-5-5"
    assert "mcpServers" not in agent
    (entry,) = agent["hooks"]["PreToolUse"]
    assert entry["matcher"] == "mcp__.*"
    (hook,) = entry["hooks"]
    assert hook == {"type": "command", "command": "cyberdeck repo-scope-hook", "timeout": 10, "onFailure": "block"}
    assert agent["prompt"].startswith("You are Blackwall")


def test_dont_ask_mode_accepted(tmp_path):
    text = edit("permissionMode: default", "permissionMode: dontAsk")
    assert build_session_json(write(tmp_path, text)).outcome is Outcome.PASSED


def test_yaml_list_tools_accepted(tmp_path):
    text = edit("tools: Read, Grep", "tools: [Read, Grep]")
    assert build_session_json(write(tmp_path, text)).payload["demo"]["tools"] == ["Read", "Grep"]


@pytest.mark.parametrize(
    "old,new,code",
    [
        ("tools: Read, Grep\n", "", "MISSING_FIELD"),  # explicit allowlist required
        ("description: Demo agent for tests.\n", "", "MISSING_FIELD"),
        ("model: claude-opus-5-5", "model: opus", "MODEL_NOT_PINNED"),
        ("permissionMode: default", "permissionMode: bypassPermissions", "POLICY"),
        ("permissionMode: default", "permissionMode: acceptEdits", "POLICY"),
        ("permissionMode: default", "permissionMode: auto", "POLICY"),
        ("permissionMode: default", "permissionMode: default\nmemory: project", "POLICY"),
        ("permissionMode: default", "permissionMode: default\nmcpServers: [slack]", "POLICY"),
        ("permissionMode: default", "permissionMode: default\ncolour: red", "UNSUPPORTED_FIELD"),
        ("permissionMode: default", "permissionMode: default\nmodel: claude-opus-5-5", "DUPLICATE_KEY"),
        ("tools: Read, Grep", "tools: ''", "INVALID_VALUE"),
    ],
)
def test_rejected_definitions(tmp_path, old, new, code):
    result = build_session_json(write(tmp_path, edit(old, new)))
    assert result.outcome is Outcome.FAILED
    assert code in codes(result)
    assert result.payload is None


def test_name_must_match_file(tmp_path):
    assert "NAME_MISMATCH" in codes(build_session_json(write(tmp_path, name="other")))


def test_empty_prompt_rejected(tmp_path):
    text = VALID.replace("You are a demo agent.\n", "")
    assert "EMPTY_PROMPT" in codes(build_session_json(write(tmp_path, text)))


def test_missing_file_blocked(tmp_path):
    assert build_session_json(tmp_path / "nope.md").outcome is Outcome.BLOCKED


def test_cli_prints_json_only_on_stdout(tmp_path, capsys):
    assert cli.main(["agent-json", str(write(tmp_path))]) == cli.EXIT_PASSED
    out, err = capsys.readouterr()
    assert json.loads(out)["demo"]["model"] == "claude-opus-5-5"
    assert "PASSED" in err


def test_cli_failure_prints_no_json(tmp_path, capsys):
    bad = write(tmp_path, edit("model: claude-opus-5-5", "model: opus"))
    assert cli.main(["agent-json", str(bad)]) == cli.EXIT_FAILED
    out, err = capsys.readouterr()
    assert out == "" and "MODEL_NOT_PINNED" in err
