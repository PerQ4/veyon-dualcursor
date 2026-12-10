#!/usr/bin/env bash
# Creates a local commit and a GitHub repository, then pushes it.
#
# Usage:
#   scripts/github_setup.sh [repo-name] [private|public]
#
# Login is interactive: GitHub CLI prints a one-time code and URL. Open the URL
# in any browser, sign in, enter the code and approve access.

set -euo pipefail

REPO_NAME="${1:-veyon-dualcursor}"
VISIBILITY="${2:-private}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! command -v git >/dev/null 2>&1; then
  echo "git is not installed" >&2
  exit 1
fi
if ! command -v gh >/dev/null 2>&1; then
  echo "GitHub CLI is not installed: https://cli.github.com/" >&2
  exit 1
fi

if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  echo "GitHub login is required."
  gh auth login --hostname github.com --git-protocol https --web
fi

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git init -b main
fi

git add -A
if ! git diff --cached --quiet; then
  git commit -m "Veyon DualCursor 2.1.0: Rust core, DXGI capture and native input"
fi

case "$VISIBILITY" in
  private) VISIBILITY_FLAG="--private" ;;
  public) VISIBILITY_FLAG="--public" ;;
  *) echo "visibility must be private or public" >&2; exit 1 ;;
esac

if git remote get-url origin >/dev/null 2>&1; then
  git push -u origin main
else
  gh repo create "$REPO_NAME" "$VISIBILITY_FLAG" --source=. --remote=origin --push
fi

echo "Repository: $(git remote get-url origin)"
