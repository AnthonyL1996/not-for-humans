#!/usr/bin/env bash
# Install: cp templates/neon-branch-hook.sh .git/hooks/post-checkout && chmod +x .git/hooks/post-checkout
# Needs: neon CLI (authenticated) and NEON_PROJECT_ID set in the environment.
# Creates a schema-only branch by default (counts against Neon's root-branch cap:
#   3 on Free, 5 on Launch, 25 on Scale — including main, leaving 2 or 4 workers on Free/Launch).
# Set NEON_COPY_DATA=1 to copy parent data (never use with production data).
# Cleanup when removing a worktree: see templates/cleanup-worktree-db.sh
# Tested against a stub neon CLI; not yet run against a live Neon project.
set -euo pipefail

# git passes an all-zero previous HEAD for a new worktree (and for a fresh clone)
[[ "${1:-}" =~ ^0+$ ]] || exit 0

# Only run in linked worktrees, not the main checkout (resolve symlinks on both sides)
git_dir="$(cd "$(git rev-parse --git-dir)" && pwd -P)"
common_dir="$(cd "$(git rev-parse --git-common-dir)" && pwd -P)"
[[ "$git_dir" != "$common_dir" ]] || exit 0

if [[ -z "${NEON_PROJECT_ID:-}" ]]; then
  echo "error: NEON_PROJECT_ID is not set; refusing to leave worktree without an isolated branch." >&2
  exit 1
fi

root="$(git rev-parse --show-toplevel)"
branch="agent/$(basename "$root")-$(printf '%s' "$root" | cksum | cut -d' ' -f1)"
expires="$(date -u -d '+7 days' +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date -u -v+7d +%Y-%m-%dT%H:%M:%SZ)"

if neon branches get "$branch" --project-id "$NEON_PROJECT_ID" >/dev/null 2>&1; then
  echo "error: Neon branch '$branch' already exists for $root (stale worktree?)." >&2
  echo "Run: neon branches delete '$branch' --project-id '$NEON_PROJECT_ID'" >&2
  exit 1
fi

args=(--name "$branch" --project-id "$NEON_PROJECT_ID" --expires-at "$expires")
[[ -z "${NEON_PARENT_BRANCH:-}" ]] || args+=(--parent "$NEON_PARENT_BRANCH")
[[ "${NEON_COPY_DATA:-}" == 1 ]] || args+=(--schema-only)

neon branches create "${args[@]}"
url="$(neon connection-string "$branch" --project-id "$NEON_PROJECT_ID")"

exclude_file="$common_dir/info/exclude"
mkdir -p "$(dirname "$exclude_file")"
grep -qxF '.env.neon' "$exclude_file" 2>/dev/null || printf '\n.env.neon\n' >> "$exclude_file"

(umask 077; printf 'DATABASE_URL=%s\n' "$url" > "$root/.env.neon")
