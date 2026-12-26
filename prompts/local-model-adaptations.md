# Adapting prompts for a local model

Last verified: 2026-12-26

- Name a worker limit your KV cache can serve. "Use 30 agents" will not work.
- State the exact verify command; do not rely on the model to infer it.
- Split long audits into one file or module per fresh session.
- Require a structured report (schema or fixed headings) and reject output that does not parse.
- Remove auto-merge and bulk-close steps.
- Check tool-call error rate on your eval before and after each model or parser change.
- If thinking is on by default, give enough `max_tokens` or answers can come back empty (noted in the [V4.1 Flash recipe](https://recipes.vllm.ai/deepseek-ai/DeepSeek-V4.1-Flash)).
