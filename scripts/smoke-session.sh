#!/usr/bin/env bash
# Launch an interactive Ripperdoc smoke session in a disposable workspace.
#   scripts/smoke-session.sh            # snapshot working tree, verify, launch
#   scripts/smoke-session.sh --dry-run  # snapshot and verify only; print workspace path
# The workspace is a copy of the tracked tree (including uncommitted edits) without
# evaluations/, so the agent cannot read the answer key. Nothing is written to
# Claude Code discovery paths; the agent is passed as session-only --agents JSON.
set -euo pipefail

repo="$(git -C "$(dirname "$0")/.." rev-parse --show-toplevel)"
cd "$repo"

# `git stash create` prints nothing (exit 0) on a clean tree, so fall back explicitly.
ref="$(git stash create)"
[[ -n "$ref" ]] || ref="$(git rev-parse HEAD)"

ws="$(mktemp -d)"
git archive "$ref" | tar -x -C "$ws"
rm -rf "$ws/evaluations"

for required in CYBERDECK-SPEC.md specs/ripperdoc.md agents/ripperdoc.md; do
  [[ -f "$ws/$required" ]] || { echo "ABORT: $required missing from $ws" >&2; exit 1; }
done
[[ ! -e "$ws/evaluations" ]] || { echo "ABORT: evaluations/ still present in $ws" >&2; exit 1; }

json="$(uv run --project "$repo" cyberdeck agent-json agents/ripperdoc.md)"

echo "workspace: $ws ($(find "$ws" -type f | wc -l | tr -d ' ') files, snapshot ${ref:0:7})" >&2
if [[ "${1:-}" == "--dry-run" ]]; then
  echo "$ws"
  exit 0
fi
cd "$ws"
# The definition's permissionMode does not override the session mode (M3 X5 finding);
# the flag has highest precedence, so approval prompts are guaranteed.
exec claude --permission-mode default --agents "$json" --agent ripperdoc
