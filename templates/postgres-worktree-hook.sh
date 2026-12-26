#!/usr/bin/env bash
# Fully local Postgres alternative to Neon branching for parallel Git worktrees.
# Install: cp -n templates/postgres-worktree-hook.sh .git/hooks/post-checkout && chmod +x .git/hooks/post-checkout
# Needs: local PostgreSQL (createdb, psql) and a clean template DB (default: app_template).
# createdb -T fails while anything is connected to the template database.
# Add .env.localdb to .gitignore and load it in your app/tests.
# Cleanup when removing a worktree:
#   dropdb --if-exists <db-name>
# cp -n keeps an existing post-checkout hook (Git LFS installs one): merge by hand then.
# With core.hooksPath set (Husky does), install there instead of .git/hooks.
# On failure the worktree still exists without a database: do not start the worker.
# The URL file is readable by the agent: use a dedicated low-privilege role.
set -euo pipefail

[[ "${1:-}" =~ ^0+$ ]] || exit 0

# Only run in linked worktrees, not the main checkout (resolve symlinks on both sides)
git_dir="$(cd "$(git rev-parse --git-dir)" && pwd -P)"
common_dir="$(cd "$(git rev-parse --git-common-dir)" && pwd -P)"
[[ "$git_dir" != "$common_dir" ]] || exit 0

template_db="${PG_TEMPLATE_DB:-app_template}"
pg_host="${PGHOST:-127.0.0.1}"
pg_port="${PGPORT:-5432}"
pg_user="${PGUSER:-postgres}"

root="$(git rev-parse --show-toplevel)"
slug="$(basename "$root" | tr -cs '[:alnum:]' '_' | tr '[:upper:]' '[:lower:]' | sed 's/^_//;s/_$//')"
hash="$(printf '%s' "$root" | cksum | cut -d' ' -f1)"
db_name="wt_${slug:0:32}_${hash}"

if ! psql -w -h "$pg_host" -p "$pg_port" -U "$pg_user" -lqt | cut -d'|' -f1 | grep -qw "$db_name"; then
  createdb -w -h "$pg_host" -p "$pg_port" -U "$pg_user" -T "$template_db" "$db_name"
fi

url="postgresql://${pg_user}@${pg_host}:${pg_port}/${db_name}"
(umask 077; printf 'DATABASE_URL=%s\n' "$url" > "$root/.env.localdb")
