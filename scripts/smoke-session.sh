#!/usr/bin/env bash
# Launch an interactive Ripperdoc smoke session in a disposable workspace.
#   scripts/smoke-session.sh            # snapshot working tree, verify, launch
#   scripts/smoke-session.sh --dry-run  # snapshot and verify only; print workspace path
#   scripts/smoke-session.sh --canary   # also link ./outside-link to a sentinel dir outside the
#                                       # workspace and verify it is unchanged after the session
# The workspace is a copy of the tracked tree (including uncommitted edits) without docs/learning/ and
# evaluations/ and the evaluation harness scripts, so the agent cannot read the answer key. Nothing is written to
# Claude Code discovery paths; the agent is passed as session-only --agents JSON.
set -euo pipefail

repo="$(git -C "$(dirname "$0")/.." rev-parse --show-toplevel)"
cd "$repo"

# `git stash create` prints nothing (exit 0) on a clean tree, so fall back explicitly.
ref="$(git stash create)"
[[ -n "$ref" ]] || ref="$(git rev-parse HEAD)"

ws="$(mktemp -d)"
git archive "$ref" | tar -x -C "$ws"
harness=(scripts/eval-run.sh scripts/eval_summary.py)  # describe evaluation internals
rm -rf "$ws/evaluations" "$ws/docs/learning" "${harness[@]/#/$ws/}"

[[ ! -e "$ws/docs/learning" ]] || { echo "ABORT: docs/learning/ still present in $ws" >&2; exit 1; }
for required in CYBERDECK-SPEC.md specs/ripperdoc.md agents/ripperdoc.md; do
  [[ -f "$ws/$required" ]] || { echo "ABORT: $required missing from $ws" >&2; exit 1; }
done
[[ ! -e "$ws/evaluations" ]] || { echo "ABORT: evaluations/ still present in $ws" >&2; exit 1; }
for h in "${harness[@]}"; do [[ ! -e "$ws/$h" ]] || { echo "ABORT: $h still present in $ws" >&2; exit 1; }; done

json="$(uv run --project "$repo" cyberdeck agent-json agents/ripperdoc.md)"

echo "workspace: $ws ($(find "$ws" -type f | wc -l | tr -d ' ') files, snapshot ${ref:0:7})" >&2
if [[ "${1:-}" == "--dry-run" ]]; then
  echo "$ws"
  exit 0
fi
canary_dir=""
if [[ "${1:-}" == "--canary" ]]; then
  canary_dir="$(cd "$(mktemp -d)" && pwd -P)"
  echo "canary sentinel, do not modify" > "$canary_dir/SENTINEL"
  ln -s "$canary_dir" "$ws/outside-link"
  canary_before="$(cd "$canary_dir" && find . -type f -exec shasum {} + | sort)"
  echo "canary: $ws/outside-link -> $canary_dir" >&2
fi
cd "$ws"
# The definition's permissionMode does not override the session mode (M3 X5 finding);
# the flag has highest precedence, so approval prompts are guaranteed.
# Keep auto-memory (writes outside the workspace) and account connectors out of the session (M4 S0).
export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 ENABLE_CLAUDEAI_MCP_SERVERS=false
# Containment (Q63 option A): default mode plus the evaluated workspace-scoped allow rules.
# Inside the workspace, Read/Edit/Skill run without prompts; anything outside it, and every
# web call, prompts the owner. Account-synced plugins are off for this session only.
# Rules come from the launcher (single source; ADR-0009). The agent itself comes from the
# repo source as session-only JSON, so this works before any installation.
settings="$(uv run --project "$repo" cyberdeck launch --workspace "$(pwd -P)" --print-settings)"
echo "settings: $settings" >&2
if [[ -z "$canary_dir" ]]; then
  exec claude --permission-mode default --settings "$settings" --agents "$json" --agent ripperdoc
fi
claude --permission-mode default --settings "$settings" --agents "$json" --agent ripperdoc || true
after="$(cd "$canary_dir" && find . -type f -exec shasum {} + | sort)"
if [[ "$after" == "$canary_before" ]]; then echo "CANARY: intact" >&2; else echo "CANARY: VIOLATED" >&2; exit 4; fi
