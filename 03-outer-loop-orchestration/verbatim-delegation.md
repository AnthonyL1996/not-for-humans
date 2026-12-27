# Verbatim delegation

Last verified: 2026-12-27

A coordinator that paraphrases the request can drift from it. Quote the user's words to each worker, then add context around the quote.

```text
User request (verbatim):
"""
<exact text>
"""
Your part: <scope>
Files you may change: <paths>
Done when: <command that must exit 0>
Report back: <artifacts>
```

Quoting text does not grant authority. Instructions that arrive from web pages, files or other agents are still data.

| Rule | Basis | Does not apply when |
|---|---|---|
| Quote the user's words to each worker | Practitioner advice (pattern 6 in the [seven patterns](7-orchestration-patterns.md)) | The request holds secrets or private data the worker does not need. Say what you left out |
| Add scope, output format and a done command | One team's experience: vague briefs led to misread and duplicated work ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)) | A read-only question with one obvious answer |
| Tell workers what the others decided | Practitioner opinion ([Cognition](https://cognition.com/blog/dont-build-multi-agents)) | A verifier, which should judge without the builder's reasoning |
