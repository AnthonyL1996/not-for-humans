# Security

Last verified: 2026-12-26

## The lethal trifecta

An agent with access to private data, exposure to untrusted content and a way to send data out can be tricked into leaking it ([Simon Willison](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)). Remove at least one of the three from every session. Where all three are needed, require human approval.

## Baseline

- Default-deny outbound traffic per sandbox. Allow the package mirror and the model endpoint.
- Keep secrets outside the sandbox and inject them at a proxy (e.g., CubeEgress or an external manager such as [Infisical](https://github.com/Infisical/infisical), MIT core with `ee/` under enterprise terms).
- Use short-lived, narrowly scoped tokens. No personal accounts and no production database URL.
- Isolate autonomous runs in a dedicated runtime (microVMs, disposable VMs, or a private agent runtime such as [OpenShell](https://github.com/ai-openshell/openshell), Apache-2.0).
- Mount graders and protected tests read-only.
- Treat issues, web pages, dependency READMEs and tool output as data.
- Do not give the agent the host's Docker socket. Some orchestrators mount it by default.

## Supply chain

Code models recommend packages that do not exist. A study of 16 models found at least 5.2% hallucinated packages for commercial models and more for open-source ones ([Spracklen et al.](https://arxiv.org/abs/2406.10279)). Attackers can register those names. Install from a lockfile or internal mirror, and require approval for every new dependency.

For self-hosted checkpoints, also audit embedded Jinja chat templates and file headers before loading—see [model introspection](../04-workflows/model-introspection.md). For kernel/eBPF/hardware hardening see [OS and hardware security](os-and-hardware-security.md), and for authorized red/blue workflows see [cybersecurity and pentesting](../04-workflows/cybersecurity-and-pentesting.md).
