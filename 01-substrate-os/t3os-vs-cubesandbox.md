# Interactive VM or microVM sandbox

Last verified: 2026-12-26

| | [t3os](https://github.com/pingdotgg/t3os) | [CubeSandbox](https://github.com/TencentCloud/CubeSandbox) |
|---|---|---|
| Use | A long-lived dev machine you work on with agents | Many short-lived sandboxes for evals and untrusted code |
| Maturity | Early alpha; its own README says to be careful | Actively developed by Tencent |
| Licence | MIT | Apache-2.0, except listed third-party components |
| Isolation | Whatever you run it in | RustVMM and KVM microVMs |

## t3os caveats

It erases the target disk, has no disk encryption, snapshots or rollback, and is x86-64 only. Run it inside a VM (KVM, Proxmox) so the hypervisor gives you snapshots. Never install it on the machine that holds your GPU server or personal files.

## CubeSandbox notes

- The cold start under 60 ms is the vendor's bare-metal figure at concurrency 1. At 50 concurrent creations they report a 67 ms average and 137 ms P99.
- Storage snapshots use XFS reflink. End-to-end snapshots are described as taking hundreds of milliseconds.
- It is E2B SDK compatible, with gaps still on its roadmap.
- CubeEgress filters outbound traffic and injects credentials outside the sandbox.
