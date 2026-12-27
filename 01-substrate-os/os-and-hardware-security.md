# OS, kernel, reverse-engineering, and hardware security

Last verified: 2026-12-27

Defense in depth below the application layer—covering Linux isolation, eBPF runtime enforcement, agent-assisted binary analysis, firmware auditing, and self-hosted GPU/AI-server hardening.

## 1. OS, kernel, and sandbox boundaries

| Layer / Tool | Role | Licence | Caveat |
|---|---|---|---|
| [Landlock](https://docs.kernel.org/userspace-api/landlock.html) + [seccomp-bpf](https://docs.kernel.org/userspace-api/seccomp_filter.html) | Unprivileged filesystem/TCP + syscall confinement for local agents | GPL-2.0-only (kernel) | Shares host kernel; ABI varies by kernel version |
| [AppArmor](https://docs.kernel.org/admin-guide/LSM/apparmor.html) | Host MAC profiles for daemons and container runtimes | GPL-2.0 / LGPL-2.1 | Path-based; pair with seccomp/namespaces |
| [Firecracker](https://github.com/firecracker-microvm/firecracker) / [CubeSandbox](https://github.com/TencentCloud/CubeSandbox) | KVM microVMs with separate guest kernels | Apache-2.0 | Eliminates shared-kernel escapes; audit bundled components |
| [Falco](https://github.com/falcosecurity/falco) | eBPF syscall runtime threat detection and alerting | Apache-2.0 | Async detection; pair with Tetragon for blocking |
| [Cilium Tetragon](https://github.com/cilium/tetragon) | eBPF observability + synchronous in-kernel enforcement (`SIGKILL`) | Apache-2.0 | Requires modern Linux kernel with BTF |

## 2. Binary analysis, reverse engineering, and fuzzing

| Tool | Role | Licence | Caveat |
|---|---|---|---|
| [Ghidra](https://github.com/NationalSecurityAgency/ghidra) + [bethington/ghidra-mcp](https://github.com/bethington/ghidra-mcp) | Decompiler + headless/Docker MCP bridge for agent-assisted RE | Apache-2.0 | Bind MCP strictly to `127.0.0.1` with auth |
| [rizin](https://github.com/rizinorg/rizin) | Scriptable CLI binary analysis with JSON output (`-j`) | LGPL-3.0 | Clean-architecture fork of radare2 |
| [angr](https://github.com/angr/angr) | Python symbolic execution and path constraint solving | BSD-2-Clause | Path explosion on large binaries; scope targets first |
| [AFL++](https://github.com/AFLplusplus/AFLplusplus) | SOTA coverage-guided grey-box fuzzer (QEMU/Unicorn modes) | **AGPL-3.0** | Copyleft—flag for networked fuzzing services |
| [libFuzzer](https://llvm.org/docs/LibFuzzer.html) + [OSS-Fuzz](https://github.com/google/oss-fuzz) | In-process fuzzing + continuous fuzz infra | Apache-2.0 | `oss-fuzz-gen` is archived; validate agent harnesses via coverage + ASan/UBSan |

## 3. Firmware and authorized hardware assessment

| Tool | Role | Licence | Caveat |
|---|---|---|---|
| [chipsec](https://github.com/chipsec/chipsec) | Audits UEFI/BIOS, SPI flash locks, SMRAM, Secure Boot, IOMMU | GPL-2.0 | Ring-0 driver; run only on dedicated audit hosts |
| [binwalk](https://github.com/ReFirmLabs/binwalk) (v3 Rust) | Fast, memory-safe firmware extraction and analysis | MIT | Extract untrusted images only inside a disposable sandbox |
| [fwupd](https://github.com/fwupd/fwupd) | LVFS firmware updates + `fwupdmgr security` Host Security ID (HSI) | LGPL-2.1 | Defensive baseline for TPM, SPI lock, IOMMU, SEV/TDX |
| [QEMU](https://github.com/qemu/qemu) | Cross-architecture full-system and user-mode emulation | GPL-2.0 | Backbone for dynamic firmware analysis and fuzzing |
| [ChipWhisperer](https://github.com/newaetech/chipwhisperer) | Power side-channel analysis (CPA/DPA) and clock/voltage glitching | Apache-2.0 | Requires dedicated capture hardware; authorized testing only |
| [OpenOCD](https://github.com/openocd-org/openocd) | JTAG/SWD/UART debugging, flash dumps, readout-protection checks | GPL-2.0-or-later | Verify debug ports and RDP/eFuses are locked on production silicon |

## 4. Self-hosted GPU and AI-server hardware hardening

- **CPU + GPU Confidential Computing:** Pair **AMD SEV-SNP** or **Intel TDX** with [NVIDIA Confidential Computing](https://docs.nvidia.com/confidential-computing/) and remote attestation via [NVIDIA/nvtrust](https://github.com/NVIDIA/nvtrust) (`Apache-2.0`) before releasing model weights or secrets into a CVM. *Caveat:* Hopper H100 Protected PCIe (PPCIe) encrypts CPU↔GPU PCIe but **not** NVLink P2P; Blackwell B200 multi-GPU CC extends encryption across NVLink.
- **BMC / IPMI isolation:** Put BMCs on a dedicated, firewalled out-of-band VLAN with zero internet access, disable legacy IPMI v1.5 / cipher-0, enforce Redfish over TLS, and keep BMC firmware patched.
- **Strict IOMMU & PCIe ACS ([Linux kernel parameters](https://docs.kernel.org/admin-guide/kernel-parameters.html)):** Prevent rogue PCIe/BMC peer-to-peer DMA with `iommu.passthrough=0 iommu.strict=1` plus `intel_iommu=on,strict` (Intel VT-d) or `amd_iommu=force_isolation` (AMD-Vi), and verify PCIe Access Control Services (`lspci -vvv | grep -i "Access Control"`) and `/sys/kernel/iommu_groups/`.
