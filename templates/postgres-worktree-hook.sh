#!/usr/bin/env bash
# Fully local Postgres alternative to Neon branching for parallel Git worktrees.
# Install: cp templates/postgres-worktree-hook.sh .git/hooks/post-checkout && chmod +x .git/hooks/post-checkout
# One-time setup (use a non-superuser role that owns the template DB):
#   CREATE ROLE agent LOGIN CREATEDB;
#   CREATE DATABASE app_template OWNER agent;
# Note: that role can still access any database it owns, including other workers' DBs.
# Needs: local PostgreSQL (createdb, psql) and PGUSER set to that non-superuser role.
# Cleanup when removing a worktree: see templates/cleanup-worktree-db.sh
set -euo pipefail

[[ "${1:-}" =~ ^0+$ ]] || exit 0

# Only run in linked worktrees, not the main checkout (resolve symlinks on both sides)
git_dir="$(cd "$(git rev-parse --git-dir)" && pwd -P)"
common_dir="$(cd "$(git rev-parse --git-common-dir)" && pwd -P)"
[[ "$git_dir" != "$common_dir" ]] || exit 0

pg_user="${PGUSER:?set PGUSER to a non-superuser role with CREATEDB that owns the template}"
template_db="${PG_TEMPLATE_DB:-app_template}"
pg_host="${PGHOST:-127.0.0.1}"
pg_port="${PGPORT:-5432}"

root="$(git rev-parse --show-toplevel)"
slug="$(basename "$root" | tr -cs '[:alnum:]' '_' | tr '[:upper:]' '[:lower:]' | sed 's/^_//;s/_$//')"
hash="$(printf '%s' "$root" | cksum | cut -d' ' -f1)"
db_name="wt_${slug:0:32}_${hash}"

exists="$(psql -w -h "$pg_host" -p "$pg_port" -U "$pg_user" -d postgres -Atc \
  "SELECT 1 FROM pg_database WHERE datname = '$db_name'")"
if [[ "$exists" == 1 ]]; then
  echo "error: database '$db_name' already exists for $root (stale worktree?)." >&2
  echo "Run: dropdb -h $pg_host -p $pg_port -U $pg_user $db_name" >&2
  exit 1
fi

createdb -w -h "$pg_host" -p "$pg_port" -U "$pg_user" -T "$template_db" "$db_name"

exclude_file="$common_dir/info/exclude"
mkdir -p "$(dirname "$exclude_file")"
grep -qxF '.env.localdb' "$exclude_file" 2>/dev/null || printf '\n.env.localdb\n' >> "$exclude_file"

url="postgresql://${pg_user}@${pg_host}:${pg_port}/${db_name}"
(umask 077; printf 'DATABASE_URL=%s\n' "$url" > "$root/.env.localdb")
