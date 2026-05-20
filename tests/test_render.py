import json

from dbt_validator.models import Finding, ReviewResult, Severity
from dbt_validator.render import render_json, render_text


def test_render_json_is_structured() -> None:
    """Verify JSON rendering includes summary and finding details."""
    result = ReviewResult(
        findings=(
            Finding(
                id="check:path:1:test",
                title="Title",
                message="Message",
                severity=Severity.ERROR,
                path="models/a.sql",
                line=1,
                check_name="check",
                source="deterministic",
            ),
        ),
        files_reviewed=("models/a.sql",),
        semantic_provider="mock",
    )

    payload = json.loads(render_json(result))

    assert payload["summary"]["findings"] == 1
    assert payload["findings"][0]["severity"] == "error"


def test_render_text_empty_result() -> None:
    """Verify text rendering for an empty successful review."""
    result = ReviewResult(
        findings=(),
        files_reviewed=(),
        semantic_provider="off",
    )

    assert render_text(result) == "No findings."


def test_render_text_empty_result_includes_semantic_error() -> None:
    """Verify text rendering preserves semantic provider errors."""
    result = ReviewResult(
        findings=(),
        files_reviewed=("models/a.sql",),
        semantic_provider="openai",
        semantic_error="OpenAI semantic review failed",
    )

    assert render_text(result) == (
        "No findings.\n\n" "Semantic review warning: OpenAI semantic review failed"
    )
