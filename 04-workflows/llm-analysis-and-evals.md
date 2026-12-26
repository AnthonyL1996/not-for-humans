# LLM analysis and evals

Last verified: 2026-12-26

- Use best of N for prompt, chunking and decoding sweeps.
- Fuzz parsers and rubrics with property-based tests and strict schemas.
- Separate reviewers for leakage, judge bias and statistics.
- Keep a private held-out set. Do not tune on it.
- Make graders read-only to the agent under test.
- Prefer deterministic graders; if a model judges, use a different one from the one being judged.
- Report variance across runs and cost per solved task, not one pass rate.

Public benchmarks age. OpenAI [stopped reporting SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) in February 2026 after finding test or description problems in 59.4% of 138 audited problems that one of its models did not consistently solve.

The best eval for you is built from your own failures ([audit prompt 5](../prompts/maintenance-audits.md)).
