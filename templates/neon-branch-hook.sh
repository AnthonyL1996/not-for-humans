#!/usr/bin/env bash
# Install: cp -n templates/neon-branch-hook.sh .git/hooks/post-checkout && chmod +x .git/hooks/post-checkout
# Needs: neon CLI (authenticated), NEON_PROJECT_ID. Add .env.neon to .gitignore and load it in your app.
# Creates a schema-only branch by default (counts against your plan's root-branch allowance).
# Set NEON_COPY_DATA=1 to copy parent data (never use with production data).
# Schema-only copies no rows, including migration history (_prisma_migrations,
# flyway_schema_history): baseline your migration tool first, or copy a sanitised parent.
# Root-branch limit per project: Free 3, Launch 5, Scale 25, including main.
# Cleanup when removing a worktree:
#   neon branches delete <branch-name> --project-id "$NEON_PROJECT_ID"
# Tested against a stub neon CLI; not yet run against a live Neon project.
# cp -n keeps an existing post-checkout hook (Git LFS installs one): merge by hand then.
# With core.hooksPath set (Husky does), install there instead of .git/hooks.
# On failure the worktree still exists without a database: do not start the worker.
# The URL file is readable by the agent: use a dedicated low-privilege role.
set -euo pipefail

# git passes an all-zero previous HEAD for a new worktree (and for a fresh clone)
[[ "${1:-}" =~ ^0+$ ]] || exit 0

# Only run in linked worktrees, not the main checkout (resolve symlinks on both sides)
git_dir="$(cd "$(git rev-parse --git-dir)" && pwd -P)"
common_dir="$(cd "$(git rev-parse --git-common-dir)" && pwd -P)"
[[ "$git_dir" != "$common_dir" ]] || exit 0
[[ -n "${NEON_PROJECT_ID:-}" ]] || exit 0

root="$(git rev-parse --show-toplevel)"
branch="agent/$(basename "$root")-$(printf '%s' "$root" | cksum | cut -d' ' -f1)"
expires="$(date -u -d '+7 days' +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date -u -v+7d +%Y-%m-%dT%H:%M:%SZ)"

args=(--name "$branch" --project-id "$NEON_PROJECT_ID" --expires-at "$expires")
[[ -z "${NEON_PARENT_BRANCH:-}" ]] || args+=(--parent "$NEON_PARENT_BRANCH")
[[ "${NEON_COPY_DATA:-}" == 1 ]] || args+=(--schema-only)

neon branches get "$branch" --project-id "$NEON_PROJECT_ID" >/dev/null 2>&1 || neon branches create "${args[@]}"
url="$(neon connection-string "$branch" --project-id "$NEON_PROJECT_ID")"
(umask 077; printf 'DATABASE_URL=%s\n' "$url" > "$root/.env.neon")
