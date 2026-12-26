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
import pytest
from hypothesis import given, strategies as st
from pydantic import BaseModel, Field, ValidationError

class Grade(BaseModel):
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1)

def parse_grade(reply: str) -> Grade:
    """Replace with your own extraction of the judge's JSON."""
    return Grade.model_validate_json(reply[reply.index("{"):reply.rindex("}") + 1])

grades = st.builds(Grade, passed=st.booleans(), score=st.floats(0, 1), reason=st.text(min_size=1))
noise = st.text(st.characters(exclude_characters="{}", codec="utf-8"))

@given(noise, grades, noise)
def test_parser_finds_grade_inside_chatter(before, grade, after):
    assert parse_grade(before + grade.model_dump_json() + after) == grade

@given(st.floats().filter(lambda x: not 0 <= x <= 1))
def test_parser_rejects_out_of_range_score(score):
    with pytest.raises(ValidationError):
        parse_grade(f'{{"passed": true, "score": {score}, "reason": "x"}}')
```
