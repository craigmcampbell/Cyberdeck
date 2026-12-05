#!/usr/bin/env bash
# Launch an interactive Ripperdoc smoke session in a disposable workspace.
#   scripts/smoke-session.sh            # snapshot working tree, verify, launch
#   scripts/smoke-session.sh --dry-run  # snapshot and verify only; print workspace path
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
cd "$ws"
# The definition's permissionMode does not override the session mode (M3 X5 finding);
# the flag has highest precedence, so approval prompts are guaranteed.
# Keep auto-memory (writes outside the workspace) and account connectors out of the session (M4 S0).
export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 ENABLE_CLAUDEAI_MCP_SERVERS=false
# syncClaudeAiPlugins=false via --settings: account plugins stay out of this session only (M5 batch 2).
exec claude --permission-mode default --settings '{"syncClaudeAiPlugins":false}' --agents "$json" --agent ripperdoc
