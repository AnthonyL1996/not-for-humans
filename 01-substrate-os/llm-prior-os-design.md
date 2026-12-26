# Design the machine for the model

Last verified: 2026-12-26

Models have seen far more Ubuntu and Bash than other setups, and permission dialogs or unusual shells break commands. Give agents a boring machine.

[Theo's t3os](https://github.com/pingdotgg/t3os) packages this idea. His anecdotal report is about 70% fewer machine-caused agent errors on it than on his Macs. No method is published, and it compares whole setups, not Ubuntu against another shell.

## Settings worth copying

| Setting | Why |
|---|---|
| Ubuntu Server with Bash everywhere | Fewer surprises across shells and tool versions |
| Passwordless `sudo`, only inside a disposable VM | The agent installs a missing package instead of writing a workaround |
| XFS with `reflink=1` on `/home` | `cp --reflink=auto` makes worktree copies near instant |
| `/tmp` on disk, not `tmpfs` | Large datasets and builds do not exhaust RAM |
| Separate volume for orchestrator data | A runaway job cannot fill the control plane's disk |
| Headless by default, one X11/VNC display and browser profile per session | Parallel UI agents do not collide |

Passwordless `sudo` is only acceptable when the whole VM can be thrown away. See [security](security.md).
