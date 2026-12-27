# Agent integrations, protocols, and free vs. paid boundaries

Last verified: 2026-12-27

Protocol standardization does not solve prompt injection. Connecting untrusted inbound data (email, web, social) alongside write/exfil tools creates the [lethal trifecta](../01-substrate-os/security.md) regardless of whether the transport is MCP, CLI, or REST.

## 1. Protocols: MCP vs. CLI, A2A, and AG-UI

- **Prefer native CLIs over MCP in shell agents:** Clients without tool search load every MCP schema up front; measure yours ([Claude tool search](https://code.claude.com/docs/en/agent-sdk/tool-search) defers loading by default). When the agent has a shell, `gh`, `cf`/`wrangler`, `kubectl`, and `psql` cost zero baseline context. Reserve [MCP](https://github.com/modelcontextprotocol/servers) (`Apache-2.0`) and [FastMCP](https://github.com/PrefectHQ/fastmcp) (`Apache-2.0`) for no-shell apps, remote OAuth, or typed business APIs.
- **[A2A v1.0](https://github.com/a2aproject/A2A)** (`Apache-2.0`, Linux Foundation AAIF): Cross-vendor enterprise agent delegation via Agent Cards. Overkill for solo/homelab setups—use local subagents or plain HTTP.
- **[AG-UI](https://github.com/ag-ui-protocol/ag-ui)** (`MIT`): Lightweight HTTP/SSE event stream (31 event types + HITL interrupts) for agent-to-frontend UIs.

## 2. Integration aggregators (self-host vs. SaaS)

Never hand an agent raw OAuth access to an aggregator holding personal + cloud + finance tokens; expose narrow, schema-validated webhook endpoints instead.

| Tool | Licence | Free / Self-host reality |
|---|---|---|
| [Windmill](https://github.com/windmill-labs/windmill) | `AGPL-3.0` core; `enterprise` proprietary | Free self-host (unlimited runs, 50 users in total, 10 with SSO); best code-first runner |
| [Activepieces](https://github.com/activepieces/activepieces) | `MIT` core; `packages/ee/` proprietary | Free unmetered Community Edition; Cloud Free 1k credits |
| [n8n](https://github.com/n8n-io/n8n) | Sustainable Use License (fair-code, not OSI) + `.ee.` | Free self-host (unlimited runs; no SSO/Git sync); Cloud ~€20/mo |
| [Composio](https://github.com/ComposioHQ/composio) | `MIT` SDK only; backend proprietary SaaS | Free Hobby 100k calls/mo; self-host is Enterprise-only |
| [Pipedream](https://pipedream.com) / [Zapier](https://zapier.com) | Proprietary SaaS | Cloud-only; small free tiers, paid starts ~$20–$99/mo |

## 3. Infrastructure, cloud, and homelab

- **Cloudflare:** Use `cf`/`wrangler` CLI in coding agents; use [mcp-server-cloudflare](https://github.com/cloudflare/mcp-server-cloudflare) (`Apache-2.0`) or hosted Remote MCP for OAuth chat clients. Scope API tokens per zone/resource.
- **Proxmox VE:** No official MCP—skip community MCPs for production homelabs. Use a read-only `PVEAPIToken` (`PVEAuditor`) for inspection and [bpg/terraform-provider-proxmox](https://github.com/bpg/terraform-provider-proxmox) (`MPL-2.0`) behind PR/plan review for changes.
- **GitHub & Kubernetes:** Prefer `gh` and `kubectl` in shell agents; use [github-mcp-server](https://github.com/github/github-mcp-server) (`MIT`, `--read-only`) or [kubernetes-mcp-server](https://github.com/containers/kubernetes-mcp-server) (`Apache-2.0`) with a read-only RBAC ServiceAccount denying `secrets` reads.

## 4. Banking and stockbroker APIs

**Mandatory guardrails:** Read-only keys by default (withdrawals/trading off); paper-trading endpoints for dev; any live order or transfer requires a deterministic risk engine + out-of-band human confirmation.

- **EU/Global Banks:** **GoCardless Bank Account Data (fka Nordigen) shut down self-serve free signups in 2025.** Use [Enable Banking](https://enablebanking.com) (free personal tier across 2,700+ EEA banks), [SimpleFIN](https://www.simplefin.org) (US/CA, $1.50/mo read-only), [Teller](https://teller.io) (US, free ≤100 live), [Plaid](https://plaid.com) (US/CA, free ≤10 live items), or [Ponto](https://myponto.com) (EU, paid prod).
- **Brokers & Market Data:** **IBKR** (free API + [ib_async](https://github.com/ib-api-reloaded/ib_async), `BSD-2-Clause`), **Alpaca** (free paper/trading + [alpaca-mcp-server](https://github.com/alpacahq/alpaca-mcp-server), `MIT`; paid SIP $99/mo), [CCXT](https://github.com/ccxt/ccxt) (`MIT`), and [OpenBB](https://github.com/OpenBB-finance/OpenBB) (`Apache-2.0`).

## 5. Email, notes, social media, and web search

- **Dedicated agent inbox (never personal Gmail/Outlook):** Standard IMAP/SMTP, **Cloudflare Email Routing** (free inbound) + Email Sending (Workers Paid $5/mo = 3k/mo), [Resend](https://resend.com) (free 3k/mo, 100/day), or [AgentMail](https://agentmail.to) (free 3 inboxes, 3k/mo).
- **Notes:** **Obsidian** (plain local Markdown + git—skip MCP), hosted **Remote Notion MCP** (`https://mcp.notion.com/mcp`; local `makenotion/notion-mcp-server` is deprecated), [SiYuan](https://github.com/siyuan-note/siyuan) (`AGPL-3.0`), or [Memos](https://github.com/usememos/memos) (`MIT`).
- **Social & Search:** Free/open APIs: **Bluesky** (ATProto), **Mastodon**, **Telegram**, **Discord**, **Slack**. Restricted/paid: **X API v2** (free tier discontinued; pay-per-use credits) and **Reddit** (non-commercial approval only). Use [Postiz](https://github.com/gitroomhq/postiz-app) (`AGPL-3.0`, official MCP/API) as a draft-only buffer, and [SearXNG](https://github.com/searxng/searxng) (`AGPL-3.0`) for free self-hosted JSON search.
