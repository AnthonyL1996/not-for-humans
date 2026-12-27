#!/usr/bin/env bash
# Remove a worktree's isolated Postgres DB or Neon branch before/after `git worktree remove`.
# Usage: ./templates/cleanup-worktree-db.sh <worktree-path> [postgres|neon]
set -euo pipefail

worktree_path="${1:?usage: cleanup-worktree-db.sh <worktree-path> [postgres|neon]}"
mode="${2:-postgres}"
raw_parent="$(dirname "$worktree_path")"
if parent_dir="$(cd "$raw_parent" 2>/dev/null && pwd -P)"; then
  :
else
  parent_dir="$raw_parent"
fi
root="${parent_dir%/}/$(basename "$worktree_path")"
hash="$(printf '%s' "$root" | cksum | cut -d' ' -f1)"

case "$mode" in
  postgres)
    pg_user="${PGUSER:?set PGUSER to the role that owns the worktree DB}"
    pg_host="${PGHOST:-127.0.0.1}"
    pg_port="${PGPORT:-5432}"
    slug="$(basename "$root" | tr -cs '[:alnum:]' '_' | tr '[:upper:]' '[:lower:]' | sed 's/^_//;s/_$//')"
    db_name="wt_${slug:0:32}_${hash}"
    dropdb -w --if-exists -h "$pg_host" -p "$pg_port" -U "$pg_user" "$db_name"
    ;;
  neon)
    project_id="${NEON_PROJECT_ID:?set NEON_PROJECT_ID}"
    branch="agent/$(basename "$root")-${hash}"
    neon branches delete "$branch" --project-id "$project_id"
    ;;
  *)
    echo "error: unknown mode '$mode' (expected postgres or neon)" >&2
    exit 1
    ;;
esac
