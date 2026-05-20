import json
from typing import cast
from urllib.request import Request

import pytest

from dbt_validator.diff_parser import parse_unified_diff
from dbt_validator.semantic import (
    MockSemanticReviewer,
    OpenAISemanticReviewer,
    reviewer_for_mode,
)


def test_auto_semantic_mode_falls_back_to_mock_without_key() -> None:
    """Verify auto mode uses the mock reviewer without an API key."""
    reviewer = reviewer_for_mode("auto", env={})

    assert reviewer.name == "mock"


def test_openai_mode_requires_key() -> None:
    """Verify explicit OpenAI mode requires OPENAI_API_KEY."""
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        reviewer_for_mode("openai", env={})


def test_mock_semantic_reviewer_returns_deterministic_findings() -> None:
    """Verify mock semantic review returns stable local findings."""
    parsed = parse_unified_diff("""diff --git a/models/inc.sql b/models/inc.sql
--- a/models/inc.sql
+++ b/models/inc.sql
@@ -1,2 +1,3 @@
+{{ config(materialized='incremental') }}
 select order_id
 from {{ ref('orders') }}
""")

    findings, error = MockSemanticReviewer().review(parsed.files)

    assert error is None
    assert len(findings) == 1
    assert findings[0].source == "semantic"


def test_openai_reviewer_reports_non_object_json(monkeypatch) -> None:
    """Verify OpenAI semantic review rejects non-object JSON output."""
    parsed = parse_unified_diff("""diff --git a/models/orders.sql b/models/orders.sql
--- a/models/orders.sql
+++ b/models/orders.sql
@@ -1 +1,2 @@
+select order_id
 from {{ ref('orders') }}
""")

    class FakeResponse:
        def __enter__(self) -> "FakeResponse":
            """Enter the fake HTTP response context."""
            return self

        def __exit__(self, *args: object) -> None:
            """Exit the fake HTTP response context."""
            return

        def read(self) -> bytes:
            """Return a response body with invalid top-level semantic JSON."""
            return b'{"output_text": "[]"}'

    def fake_urlopen(*_args: object, **_kwargs: object) -> FakeResponse:
        """Return a fake OpenAI response for the monkeypatched request."""
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    findings, error = OpenAISemanticReviewer(api_key="test").review(parsed.files)

    assert findings == []
    assert error == "OpenAI semantic review returned a non-object JSON payload"


def test_openai_reviewer_reports_invalid_findings_shape(monkeypatch) -> None:
    """Verify OpenAI semantic review rejects invalid findings payloads."""
    parsed = parse_unified_diff("""diff --git a/models/orders.sql b/models/orders.sql
--- a/models/orders.sql
+++ b/models/orders.sql
@@ -1 +1,2 @@
+select order_id
 from {{ ref('orders') }}
""")

    class FakeResponse:
        def __enter__(self) -> "FakeResponse":
            """Enter the fake HTTP response context."""
            return self

        def __exit__(self, *args: object) -> None:
            """Exit the fake HTTP response context."""
            return

        def read(self) -> bytes:
            """Return a response body with invalid findings JSON."""
            return b'{"output_text": "{\\"findings\\": \\"not-a-list\\"}"}'

    def fake_urlopen(*_args: object, **_kwargs: object) -> FakeResponse:
        """Return a fake OpenAI response for the monkeypatched request."""
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    findings, error = OpenAISemanticReviewer(api_key="test").review(parsed.files)

    assert findings == []
    assert error == (
        "OpenAI semantic review returned invalid JSON: findings must be a list"
    )


def test_openai_reviewer_uses_env_key_and_medium_reasoning(monkeypatch) -> None:
    """Verify OpenAI review uses the env key and medium reasoning effort."""
    parsed = parse_unified_diff("""diff --git a/models/orders.sql b/models/orders.sql
--- a/models/orders.sql
+++ b/models/orders.sql
@@ -1 +1,2 @@
+select order_id
 from {{ ref('orders') }}
""")
    captured: dict[str, object] = {}

    class FakeResponse:
        def __enter__(self) -> "FakeResponse":
            """Enter the fake HTTP response context."""
            return self

        def __exit__(self, *args: object) -> None:
            """Exit the fake HTTP response context."""
            return

        def read(self) -> bytes:
            """Return a response body with an empty valid findings list."""
            return b'{"output_text": "{\\"findings\\": []}"}'

    def fake_urlopen(request: Request, **_kwargs: object) -> FakeResponse:
        """Capture the OpenAI request and return a fake response."""
        data = request.data
        assert data is not None
        captured["payload"] = json.loads(cast(bytes, data).decode("utf-8"))
        captured["authorization"] = request.get_header("Authorization")
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    reviewer = reviewer_for_mode(
        "auto",
        env={"OPENAI_API_KEY": "env-secret"},
    )
    findings, error = reviewer.review(parsed.files)

    payload = captured["payload"]
    assert isinstance(payload, dict)
    assert findings == []
    assert error is None
    assert captured["authorization"] == "Bearer env-secret"
    assert payload["reasoning"] == {"effort": "medium"}
