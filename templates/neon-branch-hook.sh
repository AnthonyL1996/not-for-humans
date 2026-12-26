#!/usr/bin/env bash
# Install: cp templates/neon-branch-hook.sh .git/hooks/post-checkout && chmod +x .git/hooks/post-checkout
# Needs: neon CLI (authenticated), NEON_PROJECT_ID. Add .env.neon to .gitignore and load it in your app.
# Creates a schema-only branch. NEON_COPY_DATA=1 copies the parent data too: never for production data.
# Not yet run against a real Neon project.
# Cleanup: neon branches delete <name> --project-id "$NEON_PROJECT_ID"
set -euo pipefail

# git passes an all-zero previous HEAD for a new worktree, and also for a fresh clone
[[ "$1" =~ ^0+$ ]] || exit 0
[[ "$(git rev-parse --absolute-git-dir)" != "$(cd "$(git rev-parse --git-common-dir)" && pwd -P)" ]] || exit 0
[[ -n "${NEON_PROJECT_ID:-}" ]] || exit 0

root="$(git rev-parse --show-toplevel)"
branch="agent/$(basename "$root")-$(printf '%s' "$root" | cksum | cut -d' ' -f1)"
expires="$(date -u -d '+7 days' +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date -u -v+7d +%Y-%m-%dT%H:%M:%SZ)"

args=(--name "$branch" --project-id "$NEON_PROJECT_ID" --expires-at "$expires")
[[ -z "${NEON_PARENT_BRANCH:-}" ]] || args+=(--parent "$NEON_PARENT_BRANCH")
[[ "${NEON_COPY_DATA:-}" == 1 ]] || args+=(--schema-only)

neon branches get "$branch" --project-id "$NEON_PROJECT_ID" >/dev/null 2>&1 || neon branches create "${args[@]}"
url="$(neon connection-string "$branch" --project-id "$NEON_PROJECT_ID")"
(umask 077; printf 'DATABASE_URL=%s\n' "$url" > .env.neon)
