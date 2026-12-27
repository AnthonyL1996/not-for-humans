# Run the experiment with `claude -p`

Last verified: 2026-12-27. **No agent runs yet.** This runs the [protocol](../PROTOCOL.md) on your machine: Claude Code 2.1.358, model `claude-sonnet-5-6`, effort medium (its default) ([config.json](config.json)). Change them before the pilot, never after.

**You need**

- a Mac with [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/) running, Apple Silicon or Intel. Give it at least 6 GB of memory under Settings > Resources. (OrbStack, Colima and Linux should work too.)
- Claude Code on the Mac with your Claude subscription, for `claude setup-token`
- Python 3.9 or newer, Git, and 40 GB of disk

## 1. Free: test the setup

```bash
cd evidence/agents
python3 bench.py preflight
```

It builds an image and runs the real Claude Code against a fake API: does the hook block, does the cap stop a run, is the network closed, does any of your own setup leak in?

## 2. Sign in for the containers

A container cannot read the login in your Mac's Keychain. So make a separate token: `claude setup-token` opens your browser and prints it once. Then, in zsh, paste it at this prompt, never into a file or a chat:

```bash
read -rs 'CLAUDE_CODE_OAUTH_TOKEN?Token: ' && export CLAUDE_CODE_OAUTH_TOKEN
python3 bench.py preflight --live     # one real call, a few cents of usage
```

This must pass before the pilot starts. It fails if Claude Code reports no cost for your login, because the USD limit would then not work. The variable lasts for this terminal window only.

**This token is inside the container, so code that runs there can read it.** That includes the agent and the projects' own code. Revoke it when the experiment is over: [Claude settings, Claude Code](https://claude.ai/settings/claude-code), under "Authorization tokens". We know that place from [a user's report](https://github.com/anthropics/claude-code/issues/56987), not from the documentation. So find your new token there now, before you start.

## 3. Free, but slow: find tasks and read them

```bash
for p in sqlglot pytest hono; do python3 bench.py mine $p; done    # hours; run it overnight
python3 bench.py approve              # list, then: bench.py approve <task>
```

GitHub allows 60 anonymous requests an hour; `mine` waits, or set a read-only `GITHUB_TOKEN`. A task marked `[no issue or pull request text]` uses the commit message, which often gives the fix away. Read every instruction. It must say what should happen, not how. Nothing runs without your approval.

## 4. Paid: pilot, plan, run

```bash
caffeinate -i python3 bench.py pilot  # 12 runs, at most about USD 24
python3 bench.py grade
python3 bench.py plan                 # fixes the size; read study/prereg.md and commit study/
caffeinate -i python3 bench.py run    # repeat until it says that all runs are done
python3 bench.py grade && python3 bench.py summarise
```

`caffeinate` does not help with a closed lid: keep it open. `bench.py status` shows progress and cost. `touch ~/nfh-bench/pause` stops after the current run. Ctrl-C loses the run in progress and charges its open call at its cap. Optional: `mine sc4mp-client`, then `run --set extra`, reported apart.

On a Mac, files shared with Docker are slow, so tests take longer than on the host. That costs `checks` the most time, and each run has one time limit for everything, hooks included.

## Usage and money

- **Usage limits will interrupt you.** The queue pauses, and the interrupted run counts as a fault, not as a failure. Start the same command again after the reset. Finished runs are never repeated.
- **USD amounts are estimates of usage, not a bill.** Claude Code computes them from list prices. Runs count against your plan.
- **Extra usage can be billed.** If you want no bill, turn usage credits off, or set a low monthly limit, under Settings > Usage in your Claude account [before you start](https://support.claude.com/en/articles/12429409-extra-usage-for-paid-claude-plans).
- Before each call, the runner writes its cap to `~/nfh-bench/ledger.jsonl`, and the reported cost after it. It starts no run if spent, reserved and that run's cap together pass USD 200. So the total can pass 200 only by what one last call overshoots its own cap.
- A call that used tokens but reports no cost is charged at its cap and stops the queue.
- Each `--work` folder has its own ledger and its own limit. Use one.

## Safety

The agent runs other people's code. Each run gets a new container without your home folder, your Claude Code settings or a Git remote. Its network reaches only `api.anthropic.com`. The runner never uses `--dangerously-skip-permissions`. Hidden tests stay outside the container.

What remains possible:

- **Code in the container can read the token**, use it, or send data to the model API. If the agent writes it to a file, the runner deletes that run's files, stops and tells you. It redacts logs and transcripts, and keeps no container home. `bench.py scan` searches all that is kept, and `summarise` refuses if it finds something. It knows plain text, Base64, hex and percent encoding; **other disguises escape**. So revoke the token at the end, whatever the scan says.
- Containers share a kernel. For more distance, run all of this in a virtual machine.
- The model may remember public code. [Anthropic](https://platform.claude.com/docs/en/models/sonnet-5-6/overview) gives its training data cutoff as October 2026, and the tasks are from November 2026 or later. That is close, so record each change's merge date.

Logs stay in `~/nfh-bench`. Read them before you publish any. Only `study/` is meant for the repository.

## Optional: an API key instead

Set `ANTHROPIC_API_KEY` and put `--auth api` before each command name. A small [gateway](https://code.claude.com/docs/en/llm-gateway) outside the container then holds the key, and the agent never gets it. Usage is billed per token. Give the key's workspace its own USD 200 limit in the Claude Console: a second stop that does not depend on this script. The documentation describes such a gateway for API keys, not for subscription tokens, so the subscription path does not use it.

## Tested so far

On Linux (amd64) in Docker, with the real Claude Code and a fake API: the free preflight for both kinds of login, as a normal user; whole runs of `checks` and `verifier` on a real sqlglot task; a run cut off by a server restart and resumed; an agent that stole a made-up token, caught before anything was stored; mining one task each from sqlglot, pytest and hono. pytest's whole suite was not steady, so its check uses a part. The base image was a stand-in, because Docker Hub was not reachable. Not tested: the official base image and its `apt-get` step, macOS, arm64, a real sign-in, a real model call.
