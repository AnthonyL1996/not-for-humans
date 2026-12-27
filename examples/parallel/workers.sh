#!/usr/bin/env bash
# Start, inspect and stop N coding agents, each in its own worktree and database.
# Needs Git, Bash, ps and `worktree-db` with its hook installed (worktree-db install).
# Usage: see `workers.sh help` and README.md beside this file.
set -euo pipefail

usage() {
  cat <<'USAGE'
workers.sh start [--base REF] [--resume] N -- COMMAND [ARG...]
workers.sh status
workers.sh stop [--clean] [--discard-uncommitted] [SLOT...]

start   prepare slots 1..N, then run COMMAND in each worktree. All or nothing.
        --resume keeps worktrees that already exist. Their database is still checked.
status  one line per slot: state, uncommitted files, commits since base, path.
stop    stop the workers and keep their work.
        --clean also removes each database and worktree. It keeps a slot that has
        uncommitted files, commits on no branch, or an unfinished rebase or merge.
        --discard-uncommitted lets --clean delete uncommitted files. Never commits.

Environment: WORKERS_DIR   parent of the worktrees (default: ../<repo>-workers)
             WORKERS_GRACE seconds to watch for an early crash (default 2)
             WORKERS_KILL_AFTER seconds between TERM and KILL (default 10)
USAGE
}

say() { printf '%s\n' "$*" >&2; }
die() { say "error: $*"; exit 1; }

common_dir="" state_root="" repo_root="" workers_dir=""
init() {
  common_dir="$(cd "$(git rev-parse --git-common-dir)" && pwd -P)" || die "not in a Git repository"
  repo_root="$(git worktree list --porcelain | sed -n '1s/^worktree //p')"
  state_root="$common_dir/parallel-workers"
  workers_dir="${WORKERS_DIR:-$(dirname "$repo_root")/$(basename "$repo_root")-workers}"
  [[ "$workers_dir" == /* ]] || workers_dir="$PWD/$workers_dir"
  # The caller may stand in a worktree that this run removes.
  cd "$repo_root" || die "cannot open $repo_root"
  command -v worktree-db >/dev/null || die "worktree-db is not on PATH"
  mkdir -p "$state_root"
}

# Two starts or stops at once could put two agents in one worktree.
lock() {
  mkdir "$state_root/lock" 2>/dev/null ||
    die "another workers.sh is running. If not, remove $state_root/lock"
  trap 'finish $?' EXIT
  trap 'exit 130' INT TERM HUP
}

path_of() { cat "$state_root/$1/path"; }
# Empty when the process is gone or a zombie.
started_at() {
  { LC_ALL=C ps -o stat=,lstart= -p "$1" || true; } 2>/dev/null | awk '$1 !~ /^Z/ { $1 = ""; print }'
}
group_alive() { ps -A -o pgid=,stat= | awk -v g="$1" '$1 == g && $2 !~ /^Z/ { f = 1 } END { exit !f }'; }

# running | exited | died | orphaned (leader gone, children alive) | prepared
state_of() {
  local dir="$state_root/$1" pid
  [[ -s "$dir/pid" ]] || { echo prepared; return; }
  pid="$(cat "$dir/pid")"
  # Compare start times: after a crash or reboot the pid may belong to someone else.
  if [[ -n "$(started_at "$pid")" ]]; then
    if [[ "$(started_at "$pid")" == "$(cat "$dir/started")" ]]; then echo running; return; fi
  elif group_alive "$pid"; then
    echo orphaned; return
  fi
  if [[ -s "$dir/exit" ]]; then echo "exited:$(cat "$dir/exit")"; else echo died; fi
}

# Do not let a user's status.showUntrackedFiles=no hide files that would be deleted.
# Do not trust the skip-worktree and assume-unchanged flags either: they hide edits.
uncommitted() { { git -C "$1" status --porcelain --untracked-files=normal && hidden "$1"; } | wc -l | tr -d ' '; }

# Tracked files that Git was told not to look at, if they exist. A sparse
# checkout sets the same flag, but its files are absent, so nothing can be lost.
hidden() {
  git -C "$1" ls-files -v -z | while IFS= read -r -d '' entry; do
    case "$entry" in
      S\ * | [[:lower:]]\ *)
        if [[ -e "$1/${entry:2}" || -L "$1/${entry:2}" ]]; then echo hidden; fi ;;
    esac
  done
}

# Git's own directory for a slot's worktree. It still holds HEAD after someone
# deletes the worktree's files.
admin_of() {
  local dir="$state_root/$1" admin=""
  if [[ -s "$dir/admin" ]]; then admin="$(cat "$dir/admin")"
  else admin="$(git -C "$(path_of "$1")" rev-parse --absolute-git-dir 2>/dev/null || true)"; fi
  if [[ "$admin" == "$common_dir/worktrees/"* && -d "$admin" ]]; then echo "$admin"; fi
}

# Can the worktree go without losing commits, and will Git agree to remove it?
# Asked before the database is dropped. Sets `force` when files are discarded.
force=0
removable() {
  local slot="$1" discard="$2" path admin head lost dirty file index
  force=0
  path="$(path_of "$slot")"
  admin="$(admin_of "$slot")"
  if [[ -z "$admin" ]]; then
    [[ ! -e "$path" ]] && return 0 # someone removed the worktree properly
    say "slot $slot: $path is no longer a worktree of this repository; kept"
    return 1
  fi
  if [[ $'\n'"$(git worktree list --porcelain)"$'\n' != *$'\n'"worktree $path"$'\n'* ]]; then
    say "slot $slot: the worktree is no longer at $path (moved?); kept"
    return 1
  fi
  if [[ -e "$admin/locked" ]]; then
    say "slot $slot: worktree is locked; kept. To release it: git worktree unlock $path"
    return 1
  fi
  for file in rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD BISECT_LOG; do
    if [[ -e "$admin/$file" ]]; then
      say "slot $slot: unfinished Git operation ($file) in $path; kept. Finish or abort it first."
      return 1
    fi
  done
  index="$(git --git-dir="$admin" ls-files -s)" || { say "slot $slot: cannot read the index; kept"; return 1; }
  if [[ -d "$admin/modules" || $'\n'"$index" == *$'\n'"160000 "* ]]; then
    say "slot $slot: $path has submodules, which may hold commits of their own; kept. Remove it by hand."
    return 1
  fi
  if head="$(git --git-dir="$admin" rev-parse -q --verify 'HEAD^{commit}')"; then
    lost="$(git rev-list --count "$head" --not --branches --tags)" || return 1
    if [[ "$lost" != 0 ]]; then
      say "slot $slot: $lost commit(s) on no branch in $path; kept with its database"
      say "  To save them: git branch NAME $head"
      return 1
    fi
  elif ! git --git-dir="$admin" symbolic-ref -q HEAD >/dev/null; then
    say "slot $slot: cannot read HEAD of $path; kept"
    return 1
  fi
  [[ -d "$path" ]] || return 0
  dirty="$(uncommitted "$path")" || { say "slot $slot: cannot read Git status; kept"; return 1; }
  if [[ "$dirty" != 0 ]]; then
    if [[ "$discard" != 1 ]]; then
      say "slot $slot: $dirty uncommitted file(s) in $path; kept with its database"
      [[ -z "$(hidden "$path")" ]] ||
        say "  Some carry skip-worktree or assume-unchanged, so git status hides them: git ls-files -v"
      return 1
    fi
    force=1
  fi
}

# Remove worktree, branch and state, after removable() said yes.
drop_slot() {
  local slot="$1" path branch="agent/worker-$1" tip others
  path="$(path_of "$slot")"
  if [[ -n "$(admin_of "$slot")" ]]; then # also when only its files are gone
    if [[ "$force" == 1 ]]; then git worktree remove --force "$path"; else git worktree remove "$path"; fi ||
      { say "slot $slot: worktree kept at $path"; return 1; }
  fi
  # Delete the branch only if it never moved and another ref still holds its commit.
  if tip="$(git rev-parse -q --verify "refs/heads/$branch")"; then
    others="$(git for-each-ref --contains "$tip" --format='%(refname)' refs/heads refs/tags |
      grep -vxF "refs/heads/$branch" || true)"
    if [[ "$tip" != "$(cat "$state_root/$slot/base")" ]]; then
      say "slot $slot: branch $branch has commits and is kept"
    elif [[ -z "$others" ]] && ! git merge-base --is-ancestor "$tip" HEAD; then
      say "slot $slot: branch $branch is kept: no other branch holds its commit"
    else
      git branch -q -D "$branch" || say "slot $slot: branch $branch is kept"
    fi
  fi
  rm -rf "${state_root:?}/$slot"
}

# Exit code 3 of `worktree-db clean`: there was nothing to delete. That is fine.
clean_database() {
  local code=0
  worktree-db clean "$1" || code=$?
  [[ "$code" == 0 || "$code" == 3 ]]
}

# --- start -----------------------------------------------------------------
created=() launched=() phase=idle

finish() {
  local code="$1" slot
  trap - EXIT INT TERM HUP
  set +e
  if [[ "$phase" == prepare && "$code" != 0 ]]; then
    say "start failed: no agent was started. Undoing what this run created."
    for slot in ${created[@]+"${created[@]}"}; do undo_slot "$slot"; done
  elif [[ "$phase" == launch && "$code" != 0 ]]; then
    say "start failed: stopping the workers of this run. Their worktrees are kept."
    for slot in ${launched[@]+"${launched[@]}"}; do stop_slot "$slot"; done
  fi
  rmdir "$state_root/lock" 2>/dev/null
  exit "$code"
}

undo_slot() {
  local slot="$1" path
  path="$(path_of "$slot")"
  removable "$slot" 0 || return
  # Only drop a database that passed its check: otherwise it may be an older
  # one that this run did not create.
  if [[ -e "$state_root/$slot/checked" ]]; then
    clean_database "$path" || say "slot $slot: database not removed; see worktree-db list"
  else
    say "slot $slot: database left alone, as it may be older than this run. See worktree-db list."
    say "  If you do not need it: worktree-db clean $path"
  fi
  drop_slot "$slot"
}

prepare_slot() {
  local slot="$1" base="$2" resume="$3"
  local dir="$state_root/$slot" path="$workers_dir/worker-$slot" branch="agent/worker-$slot" added=1
  if [[ -d "$dir" ]]; then
    case "$(state_of "$slot")" in
      running | orphaned) die "slot $slot still has live processes; run: workers.sh status" ;;
    esac
  fi
  if [[ "$resume" == 1 && -d "$dir" && -d "$(path_of "$slot")" ]]; then
    path="$(path_of "$slot")"
    [[ "$(git -C "$path" symbolic-ref -q --short HEAD)" == "$branch" ]] ||
      die "slot $slot: $path is not on $branch. Finish any rebase and switch back first"
    # Someone may have cleaned the database. `create` refuses if there still is one.
    if ! worktree-db check "$path"; then
      worktree-db create "$path" || die "slot $slot: no usable database for $path"
      say "slot $slot: made a new database, without the worker's changes. Run your migrations."
    fi
  else
    [[ ! -d "$dir" || -d "$(path_of "$slot")" ]] || die "slot $slot has lost its worktree; run: workers.sh stop --clean $slot"
    [[ ! -d "$dir" && ! -e "$path" ]] || die "slot $slot already exists; use --resume or stop --clean"
    ! git show-ref --verify --quiet "refs/heads/$branch" ||
      die "branch $branch already exists; merge, rename or delete it first"
    mkdir -p "$dir"
    printf '%s\n' "$path" >"$dir/path"
    printf '%s\n' "$base" >"$dir/base"
    created+=("$slot")
    git worktree add -q -b "$branch" "$path" "$base" || added=0
    admin_of "$slot" >"$dir/admin.new" && mv "$dir/admin.new" "$dir/admin"
    [[ "$added" == 1 ]] || die "slot $slot: worktree or its hook failed"
  fi
  worktree-db check "$path" || die "slot $slot: database check failed for $path"
  : >"$dir/checked"
}

launch_slot() {
  local slot="$1" dir path
  shift
  dir="$state_root/$slot"
  path="$(path_of "$slot")"
  rm -f "$dir/pid" "$dir/started" "$dir/exit"
  set -m # own process group, so stop reaches the agent's children
  (
    trap '' HUP
    cd "$path" || exit 1
    # An inherited URL could point at a shared or production database.
    unset DATABASE_URL PGDATABASE
    export WORKER_SLOT="$slot" PORT=$((3000 + slot)) API_PORT=$((8000 + slot)) DEBUG_PORT=$((9200 + slot))
    code=0
    "$@" || code=$?
    echo "$code" >"$dir/exit"
  ) </dev/null >>"$dir/log" 2>&1 &
  printf '%s\n' "$!" >"$dir/pid"
  set +m
  launched+=("$slot")
  started_at "$(cat "$dir/pid")" >"$dir/started"
}

cmd_start() {
  local base=HEAD resume=0 count slot state
  while [[ "${1:-}" == --* && "$1" != -- ]]; do
    case "$1" in
      --base) base="${2:?--base needs a ref}"; shift 2 ;;
      --resume) resume=1; shift ;;
      *) die "unknown option $1" ;;
    esac
  done
  count="${1:-}"
  [[ "$count" =~ ^[1-9][0-9]?$ ]] || die "N must be 1 to 99"
  [[ "${2:-}" == -- && $# -ge 3 ]] || die "usage: workers.sh start N -- COMMAND"
  shift 2
  base="$(git rev-parse --verify "$base^{commit}")" # before init changes directory
  init
  lock
  mkdir -p "$workers_dir"
  workers_dir="$(cd "$workers_dir" && pwd -P)"

  phase=prepare
  for ((slot = 1; slot <= count; slot++)); do prepare_slot "$slot" "$base" "$resume"; done
  phase=launch
  for ((slot = 1; slot <= count; slot++)); do launch_slot "$slot" "$@"; done
  sleep "${WORKERS_GRACE:-2}"
  for ((slot = 1; slot <= count; slot++)); do
    state="$(state_of "$slot")"
    case "$state" in
      running | exited:0) ;;
      *) die "slot $slot: $state just after start; see $state_root/$slot/log" ;;
    esac
  done
  phase=started
  cmd_status
}

# --- status and stop -------------------------------------------------------
slots() {
  local dir
  for dir in "$state_root"/*/; do
    dir="$(basename "$dir")"
    if [[ "$dir" =~ ^[0-9]+$ ]]; then echo "$dir"; fi
  done | sort -n
}

cmd_status() {
  local slot path admin dirty commits on
  for slot in $(slots); do
    path="$(path_of "$slot")"
    admin="$(admin_of "$slot")"
    dirty="?" commits="?" on="?"
    if [[ -n "$admin" ]]; then
      # From the worktree's own HEAD: an agent may commit on a detached HEAD.
      commits="$(git --git-dir="$admin" rev-list --count "$(cat "$state_root/$slot/base")..HEAD" 2>/dev/null || echo '?')"
      on="$(git --git-dir="$admin" symbolic-ref -q --short HEAD || echo detached)"
    fi
    if [[ -d "$path" ]]; then dirty="$(uncommitted "$path" || true)"; else path="$path (missing)"; fi
    echo "slot=$slot state=$(state_of "$slot") on=$on uncommitted=$dirty commits=$commits path=$path"
  done
}

stop_slot() {
  local slot="$1" pid deadline
  case "$(state_of "$slot")" in
    running) ;;
    orphaned)
      pid="$(cat "$state_root/$slot/pid")"
      say "slot $slot: the worker ended but process group $pid is alive. Look at it with"
      say "  ps -A -o pgid=,pid=,args= | awk '\$1 == $pid'   then stop it with: kill -- -$pid"
      return 1 ;;
    *) return 0 ;;
  esac
  pid="$(cat "$state_root/$slot/pid")"
  kill -TERM -- "-$pid" 2>/dev/null || true
  deadline=$((SECONDS + ${WORKERS_KILL_AFTER:-10}))
  while group_alive "$pid"; do
    if ((SECONDS >= deadline + 5)); then say "slot $slot: process group $pid will not die"; return 1; fi
    if ((SECONDS >= deadline)); then kill -KILL -- "-$pid" 2>/dev/null || true; fi
    sleep 0.1
  done
  [[ -s "$state_root/$slot/exit" ]] || echo stopped >"$state_root/$slot/exit"
}

clean_slot() {
  removable "$1" "$2" || return 1
  if ! clean_database "$(path_of "$1")"; then
    say "slot $1: database not removed; worktree kept. See worktree-db list."
    return 1
  fi
  drop_slot "$1"
}

cmd_stop() {
  local clean=0 discard=0 failed=0 slot chosen
  while [[ "${1:-}" == --* ]]; do
    case "$1" in
      --clean) clean=1 ;;
      --discard-uncommitted) discard=1 ;;
      *) die "unknown option $1" ;;
    esac
    shift
  done
  [[ "$discard" == 0 || "$clean" == 1 ]] || die "--discard-uncommitted only works with --clean"
  init
  lock
  chosen="$*"
  [[ -n "$chosen" ]] || chosen="$(slots)"
  for slot in $chosen; do
    [[ "$slot" =~ ^[0-9]+$ && -d "$state_root/$slot" ]] || { say "no slot $slot"; failed=1; continue; }
    stop_slot "$slot" || { failed=1; continue; }
    [[ "$clean" == 0 ]] || clean_slot "$slot" "$discard" || failed=1
  done
  exit "$failed"
}

case "${1:-help}" in
  start) shift; cmd_start "$@" ;;
  status) init; cmd_status ;;
  stop) shift; cmd_stop "$@" ;;
  help | --help | -h) usage ;;
  *) usage >&2; exit 2 ;;
esac
