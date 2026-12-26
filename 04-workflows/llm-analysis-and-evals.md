# LLM analysis and evals

Last verified: 2026-12-26

- Use best of N for prompt, chunking, and decoding sweeps.
- Fuzz parsers and scoring rubrics with property-based tests and strict schemas.
- Separate reviewers for data/prompt leakage, judge bias, and statistical validity.
- Keep a private held-out set. Do not tune on it.
- Mount graders read-only to the agent under test.
- Prefer deterministic graders; if a model judges, use a different model family from the one being judged.
- Report variance across runs and cost per solved task, not one pass rate.

Public benchmarks age. OpenAI [stopped reporting SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) in February 2026 after finding test or description problems in 59.4% of 138 audited problems that one of its models did not consistently solve.

The best eval for you is built from your own failures ([audit prompt 5](../prompts/maintenance-audits.md)).

## Example: fuzzing a structured judge parser

```python
from hypothesis import given, strategies as st
from pydantic import BaseModel, Field, ValidationError

class Grade(BaseModel):
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1)

@given(st.text())
def test_parser_never_accepts_garbage(raw: str):
    try:
        Grade.model_validate_json(raw)
    except ValidationError:
        pass  # Expected; any other exception fails the test
```
