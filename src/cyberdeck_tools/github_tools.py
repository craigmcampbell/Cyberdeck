"""Generate the GitHub MCP server tool table (M7 slice 2; specs/blackwall.md Build checks; Q28b).

Owner-run. Starts the pinned github-mcp-server binary over stdio with Blackwall's
flags and environment (dependencies.yaml `blackwall.github_mcp_server`), sends
MCP `initialize` and `tools/list`, and writes each offered tool's name, parameter
names, required parameters and read-only hint to a JSON fixture. The repo-scope
hook tests then require every listed tool to have an expected classification.

No credential is read or passed: the token variable is set to a placeholder,
because listing tools needs no GitHub API call. If the server refuses to start
without a real token, the run is BLOCKED and says so; it never falls back to one.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import threading
from pathlib import Path
from typing import Any

import yaml

PLACEHOLDER_TOKEN = "cyberdeck-tools-list-placeholder-not-a-token"
PROTOCOL_VERSION = "2025-06-18"
TIMEOUT_S = 30


class ToolListError(Exception):
    pass


def pinned_config(repo_root: Path) -> dict[str, Any]:
    data = yaml.safe_load((repo_root / "dependencies.yaml").read_text(encoding="utf-8"))
    try:
        return data["blackwall"]["github_mcp_server"]
    except (KeyError, TypeError):
        raise ToolListError("dependencies.yaml has no blackwall.github_mcp_server pin") from None


def _session_env(pin: dict[str, Any]) -> dict[str, str]:
    # Minimal environment: nothing from the caller's shell except PATH and HOME,
    # so a stray GITHUB_TOOLSETS or token in the owner's environment cannot leak in.
    env = {k: os.environ[k] for k in ("PATH", "HOME") if k in os.environ}
    env.update({str(k): str(v) for k, v in pin["env"].items()})
    env["GITHUB_PERSONAL_ACCESS_TOKEN"] = PLACEHOLDER_TOKEN
    return env


def _rpc(proc: subprocess.Popen, message: dict[str, Any]) -> None:
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(message) + "\n")
    proc.stdin.flush()


def _read_response(proc: subprocess.Popen, request_id: int) -> dict[str, Any]:
    assert proc.stdout is not None
    while True:
        line = proc.stdout.readline()
        if not line:
            raise ToolListError(f"server closed stdout before answering request {request_id}")
        try:
            message = json.loads(line)
        except ValueError:
            continue  # not JSON-RPC (e.g. a log line); ignore
        if isinstance(message, dict) and message.get("id") == request_id:
            if "error" in message:
                raise ToolListError(f"request {request_id} failed: {message['error']}")
            return message["result"]


def list_tools(binary: Path, pin: dict[str, Any]) -> list[dict[str, Any]]:
    proc = subprocess.Popen(
        [str(binary), *pin["args"]],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=_session_env(pin),
    )
    watchdog = threading.Timer(TIMEOUT_S, proc.kill)  # a hung server ends readline with EOF
    watchdog.start()
    try:
        _rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "cyberdeck-github-tools", "version": "0.1"},
        }})
        _read_response(proc, 1)
        _rpc(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools: list[dict[str, Any]] = []
        cursor, request_id = None, 2
        while True:
            params = {"cursor": cursor} if cursor else {}
            _rpc(proc, {"jsonrpc": "2.0", "id": request_id, "method": "tools/list", "params": params})
            result = _read_response(proc, request_id)
            tools.extend(result.get("tools", []))
            cursor = result.get("nextCursor")
            request_id += 1
            if not cursor:
                return tools
    except (ToolListError, OSError) as error:  # OSError: e.g. BrokenPipe when the server exits early
        proc.kill()
        _, stderr = proc.communicate(timeout=TIMEOUT_S)
        # Surface startup errors (e.g. token rejected); the environment is never echoed.
        raise ToolListError(f"{error}; server stderr: {(stderr or '').strip()[:500]}") from None
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.communicate(timeout=TIMEOUT_S)


def summarise(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for tool in tools:
        schema = tool.get("inputSchema") or {}
        rows.append({
            "name": tool["name"],
            "params": sorted((schema.get("properties") or {}).keys()),
            "required": sorted(schema.get("required") or []),
            "readOnlyHint": (tool.get("annotations") or {}).get("readOnlyHint"),
        })
    return sorted(rows, key=lambda r: r["name"])


def server_version(binary: Path) -> str:
    out = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=TIMEOUT_S)
    return (out.stdout or out.stderr).strip()


def check_binary(binary: Path) -> None:
    if binary.is_dir():
        inside = binary / "github-mcp-server"
        hint = f"; did you mean {inside}?" if inside.is_file() else ""
        raise ToolListError(f"{binary} is a directory, not the server binary{hint}")
    if not binary.is_file():
        raise ToolListError(f"{binary} does not exist")
    if not os.access(binary, os.X_OK):
        raise ToolListError(f"{binary} is not executable")


def generate(binary: Path, repo_root: Path) -> tuple[dict[str, Any], Path]:
    check_binary(binary)
    pin = pinned_config(repo_root)
    version = server_version(binary)
    expected = pin["version"].lstrip("v")
    if expected not in version:
        raise ToolListError(f"binary reports {version!r}; pinned version is {pin['version']}")
    fixture = {
        "server_version": pin["version"],
        "reported_version": version,
        "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "args": pin["args"],
        "env": pin["env"],
        "tools": summarise(list_tools(binary, pin)),
    }
    return fixture, repo_root / pin["tool_table"]
