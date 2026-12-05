#!/usr/bin/env bash
# scripts/stage-skills.sh <skill>... : replace eval config skills with pinned copies, verify tree hashes
set -euo pipefail
E="$HOME/.claude-cyberdeck-eval"; REPO="$(git -C "$(dirname "$0")/.." rev-parse --show-toplevel)"; S="$(mktemp -d)"
rm -rf "$E/skills"; mkdir -p "$E/skills"
for s in "$@"; do
  cp -RL "$HOME/.agents/skills/$s" "$E/skills/$s"
  rm -rf "$S/hh"; git init -q "$S/hh"
  h=$(cd "$E/skills/$s" && GIT_DIR="$S/hh/.git" GIT_WORK_TREE=. sh -c 'git add -A . && git write-tree')
  grep -q "$h" "$REPO/dependencies.yaml" || { echo "HASH MISMATCH $s $h" >&2; exit 1; }
  echo "staged $s $h" >&2
done
