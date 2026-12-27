# Run the experiment with `claude -p`

Last verified: 2026-12-27. **No agent runs yet.** This runs the [protocol](../PROTOCOL.md) on your machine: Claude Code 2.1.358, model `claude-sonnet-5-6`, effort medium (its default) ([config.json](config.json)). Change them before the pilot, never after.

**You need** Docker running (Docker Desktop, OrbStack or Colima; Apple Silicon is fine), Python 3.9 or newer, Git and about 40 GB of disk. In Docker, allow at least 6 GB of memory.

## 1. Free: test the setup

```bash
cd evidence/agents
python3 bench.py preflight
```

It builds an image and runs the real Claude Code against a fake API: does the hook block, does the cap stop a run, is the network closed, does any of your own setup leak in?

## 2. Sign in for the containers

A container cannot read the login in your Mac's Keychain. Make a separate token with `claude setup-token`. It opens your browser and prints the token once. Then, in zsh, paste it at this prompt, not into a file or a chat:

```bash
read -rs 'CLAUDE_CODE_OAUTH_TOKEN?Token: ' && export CLAUDE_CODE_OAUTH_TOKEN
python3 bench.py preflight --live     # one paid call, a few cents
```

To pay by API key instead, set `ANTHROPIC_API_KEY` and put `--auth api` before each command name.

## 3. Free, but slow: find tasks and read them

```bash
for p in sqlglot pytest hono; do python3 bench.py mine $p; done    # hours; run it overnight
python3 bench.py approve              # list, then: bench.py approve <task>
```

Read every instruction. It must say what should happen, not how. Nothing runs without your approval.

## 4. Paid: pilot, plan, run

```bash
caffeinate -i python3 bench.py pilot  # 12 runs, at most about USD 30
python3 bench.py grade
python3 bench.py plan                 # fixes the size; read study/prereg.md and commit study/
caffeinate -i python3 bench.py run    # repeat until it says that all runs are done
python3 bench.py grade && python3 bench.py summarise
```

`bench.py status` shows progress and cost. `touch ~/nfh-bench/pause` stops after the current run. Ctrl-C loses the run in progress and charges it at its cap. After USD 200 in total it starts nothing more. Optional: `mine sc4mp-client`, then `run --set extra`, reported apart.

## Money

Amounts are Claude Code's own estimate, not your bill. With a subscription, runs use your plan's limits, and extra usage may be billed if you turned that on. When a limit is reached, the runner pauses. Start the same command again later: finished runs are never repeated, and the interrupted one counts as a fault, not as a failure.

## Safety

The agent runs other people's code. Each run gets a new container without your home folder, your Claude Code settings or a Git remote. Its network reaches only `api.anthropic.com`. The runner never uses `--dangerously-skip-permissions`. Hidden tests stay outside the container.

What remains possible:

- **Code in the container can read the token** and use it, or send data to the model API. So revoke the token when you are done.
- Containers share a kernel. For more distance, run all of this in a virtual machine.
- The model may remember public code. [Anthropic](https://platform.claude.com/docs/en/models/sonnet-5-6/overview) gives its training data cutoff as October 2026, and the tasks are from November 2026 or later. That is close, so record each change's merge date.

Logs stay in `~/nfh-bench`. Read them before you publish any. Only `study/` is meant for the repository.

## Tested so far

The free preflight passed with the real program in Docker on Linux (amd64), on a stand-in base image, because Docker Hub was not reachable. So did a whole run of the `checks` and `verifier` setups on a real sqlglot task, with a fake API that applied the real fix, and mining one task from each of sqlglot, pytest and hono. pytest's whole suite failed once and passed once on the same code, so its check uses a steadier part. Not tested: the official base image and its `apt-get` step, macOS, arm64, a real sign-in, a real model call.
