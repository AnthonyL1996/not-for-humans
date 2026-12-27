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
        --clean also removes each database and worktree; dirty worktrees are kept.
        --discard-uncommitted lets --clean delete uncommitted files too.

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

uncommitted() { git -C "$1" status --porcelain | wc -l | tr -d ' '; }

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
  local slot="$1" dir="$state_root/$1" path
  path="$(path_of "$slot")"
  # Only drop a database that passed its check: otherwise it may be an older
  # one that this run did not create.
  if [[ -e "$dir/checked" ]]; then
    worktree-db clean "$path" || say "slot $slot: database not removed; see worktree-db list"
  else
    say "slot $slot: database left alone, as it may be older than this run. See worktree-db list."
    say "  If you do not need it: worktree-db clean $path"
  fi
  if [[ -e "$path" ]] && ! git worktree remove "$path"; then
    say "slot $slot: worktree kept at $path"
    return
  fi
  # Delete the branch only if it still points at its base (no commits on it).
  git update-ref -d "refs/heads/agent/worker-$slot" "$(cat "$dir/base")" 2>/dev/null
  rm -rf "$dir"
}

prepare_slot() {
  local slot="$1" base="$2" resume="$3"
  local dir="$state_root/$slot" path="$workers_dir/worker-$slot" branch="agent/worker-$slot"
  if [[ -d "$dir" ]]; then
    case "$(state_of "$slot")" in
      running | orphaned) die "slot $slot still has live processes; run: workers.sh status" ;;
    esac
  fi
  if [[ "$resume" == 1 && -d "$dir" && -d "$(path_of "$slot")" ]]; then
    path="$(path_of "$slot")"
    [[ "$(git -C "$path" symbolic-ref --short HEAD)" == "$branch" ]] ||
      die "slot $slot: $path is not on $branch"
  else
    [[ ! -d "$dir" && ! -e "$path" ]] || die "slot $slot already exists; use --resume or stop --clean"
    ! git show-ref --verify --quiet "refs/heads/$branch" ||
      die "branch $branch already exists; merge, rename or delete it first"
    mkdir -p "$dir"
    printf '%s\n' "$path" >"$dir/path"
    printf '%s\n' "$base" >"$dir/base"
    created+=("$slot")
    git worktree add -q -b "$branch" "$path" "$base" || die "slot $slot: worktree or its hook failed"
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
  init
  lock
  base="$(git rev-parse --verify "$base^{commit}")"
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
  local slot path dirty commits
  for slot in $(slots); do
    path="$(path_of "$slot")"
    dirty="?" commits="?"
    if [[ -d "$path" ]]; then
      dirty="$(uncommitted "$path")"
      commits="$(git rev-list --count "$(cat "$state_root/$slot/base")..agent/worker-$slot" 2>/dev/null || echo '?')"
    else
      path="$path (missing)"
    fi
    echo "slot=$slot state=$(state_of "$slot") uncommitted=$dirty commits=$commits path=$path"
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
  local slot="$1" discard="$2" dir="$state_root/$1" path dirty=0
  path="$(path_of "$slot")"
  if [[ -d "$path" ]]; then
    dirty="$(uncommitted "$path")" || { say "slot $slot: cannot read Git status; kept"; return 1; }
    if [[ "$dirty" != 0 && "$discard" != 1 ]]; then
      say "slot $slot: $dirty uncommitted file(s) in $path; kept with its database"
      return 1
    fi
  fi
  if ! worktree-db clean "$path"; then
    say "slot $slot: database not removed; worktree kept. Check worktree-db list."
    return 1
  fi
  if [[ -d "$path" ]]; then
    if [[ "$dirty" != 0 ]]; then
      git worktree remove --force "$path" || return 1
    else
      git worktree remove "$path" || return 1
    fi
  fi
  git update-ref -d "refs/heads/agent/worker-$slot" "$(cat "$dir/base")" 2>/dev/null ||
    say "slot $slot: branch agent/worker-$slot has commits and is kept"
  rm -rf "$dir"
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
