# Durable runtimes

Last verified: 2026-12-26. For custom research, eval and data pipelines that must survive restarts.

| Runtime | Language | Licence | Note |
|---|---|---|---|
| [LangGraph](https://github.com/langchain-ai/langgraph) | Python | MIT | Built in the 2024 rigid-graph era; use only when you need durable checkpointing/resume, not to micromanage a modern model's tool loop |
| [Dapr Agents](https://github.com/dapr/dapr-agents) | Python | Apache-2.0 | Durable workflows on Dapr, runs on Kubernetes |
| [Google AX](https://github.com/google/ax) | Go | Apache-2.0 | Early; expect breaking changes; Kubernetes-based |

Try a plain script with Git as its state first. Rigid state graphs were often crutches for weaker models that could not drive their own tool loops.
