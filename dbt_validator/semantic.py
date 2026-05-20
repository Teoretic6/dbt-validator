from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from typing import Any

from dbt_validator.models import ChangedFile, Finding, Severity

DEFAULT_OPENAI_MODEL = "gpt-5-mini"
DEFAULT_REASONING_EFFORT = "medium"
OPENAI_KEY_REQUIRED = "OPENAI_API_KEY is required for --semantic-mode openai"
UNSUPPORTED_SEMANTIC_MODE = "Unsupported semantic mode"


class SemanticReviewer(ABC):
    name: str

    @abstractmethod
    def review(
        self, files: tuple[ChangedFile, ...]
    ) -> tuple[list[Finding], str | None]:
        """Return semantic findings and an optional provider error message."""
        raise NotImplementedError


class NoopSemanticReviewer(SemanticReviewer):
    name = "off"

    def review(
        self, files: tuple[ChangedFile, ...]
    ) -> tuple[list[Finding], str | None]:
        """Skip semantic review and return no findings."""
        del files
        return [], None


class MockSemanticReviewer(SemanticReviewer):
    name = "mock"

    def review(
        self, files: tuple[ChangedFile, ...]
    ) -> tuple[list[Finding], str | None]:
        """Run deterministic demo-only semantic checks without network access."""
        findings: list[Finding] = []
        for file in files:
            if (
                "incremental" in file.new_sql.lower()
                and "unique_key" not in file.new_sql.lower()
            ):
                findings.append(
                    Finding(
                        id=f"semantic_mock:{file.path}:0:incremental-unique-key",
                        title="Review incremental model configuration",
                        message=(
                            "The changed SQL mentions incremental behavior but no "
                            "`unique_key` is visible in the diff context."
                        ),
                        severity=Severity.INFO,
                        path=file.path,
                        line=None,
                        check_name="semantic_mock",
                        source="semantic",
                    )
                )
        return findings, None


class OpenAISemanticReviewer(SemanticReviewer):
    name = "openai"

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_OPENAI_MODEL,
        reasoning_effort: str = DEFAULT_REASONING_EFFORT,
    ) -> None:
        """Store OpenAI request configuration for semantic review calls."""
        self.api_key = api_key
        self.model = model
        self.reasoning_effort = reasoning_effort

    def review(
        self, files: tuple[ChangedFile, ...]
    ) -> tuple[list[Finding], str | None]:
        """Call OpenAI to produce semantic review findings for changed files."""
        if not files:
            return [], None
        payload = {
            "model": self.model,
            "reasoning": {"effort": self.reasoning_effort},
            "input": [
                {
                    "role": "system",
                    "content": (
                        "You review dbt SQL git diffs. Return only JSON matching "
                        '{"findings":[{"title":str,"message":str,"severity":'
                        '"error|warning|info","path":str,"line":int|null}]}'
                    ),
                },
                {"role": "user", "content": _semantic_prompt(files)},
            ],
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            return [], f"OpenAI semantic review failed: {exc}"

        text = _extract_response_text(body)
        if not text:
            return [], "OpenAI semantic review returned no text output"
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            return [], f"OpenAI semantic review returned invalid JSON: {exc}"
        if not isinstance(parsed, dict):
            return [], "OpenAI semantic review returned a non-object JSON payload"
        validation_error = _validate_semantic_json(parsed)
        if validation_error:
            return [], validation_error

        return _findings_from_semantic_json(parsed), None


def reviewer_for_mode(
    mode: str,
    *,
    model: str = DEFAULT_OPENAI_MODEL,
    env: dict[str, str] | None = None,
) -> SemanticReviewer:
    """Select a semantic reviewer implementation for the requested mode."""
    environment = os.environ if env is None else env
    api_key = environment.get("OPENAI_API_KEY")
    if mode == "off":
        return NoopSemanticReviewer()
    if mode == "mock":
        return MockSemanticReviewer()
    if mode == "openai":
        if not api_key:
            raise ValueError(OPENAI_KEY_REQUIRED)
        return OpenAISemanticReviewer(api_key=api_key, model=model)
    if mode == "auto":
        if api_key:
            return OpenAISemanticReviewer(api_key=api_key, model=model)
        return MockSemanticReviewer()
    raise ValueError(UNSUPPORTED_SEMANTIC_MODE)


def _semantic_prompt(files: tuple[ChangedFile, ...]) -> str:
    """Build the user prompt containing diff and optional repo SQL context."""
    chunks: list[str] = []
    for file in files:
        added = "\n".join(
            f"{line.new_line}: {line.content}" for line in file.added_lines
        )
        repo_context = ""
        if file.repo_sql:
            repo_context = (
                "\nCurrent repository file excerpt:\n"
                f"{_truncate(file.repo_sql, max_chars=5000)}"
            )
        chunks.append(f"File: {file.path}\nAdded lines:\n{added}{repo_context}")
    return (
        "Find dbt modeling risks not covered by syntax-only checks: grain changes, "
        "incremental pitfalls, null handling, tests that should be added, and metric "
        "logic regressions. Be concise and only report actionable issues.\n\n"
        + "\n\n".join(chunks)
    )


def _extract_response_text(body: dict[str, Any]) -> str | None:
    """Extract text output from an OpenAI Responses API response body."""
    output_text = body.get("output_text")
    if isinstance(output_text, str):
        return output_text
    parts: list[str] = []
    for output in body.get("output", []):
        for content in output.get("content", []):
            if content.get("type") in {"output_text", "text"} and isinstance(
                content.get("text"), str
            ):
                parts.append(content.get("text", ""))
    return "\n".join(parts) if parts else None


def _findings_from_semantic_json(parsed: dict[str, Any]) -> list[Finding]:
    """Convert validated semantic JSON into finding objects."""
    findings: list[Finding] = []
    for index, item in enumerate(parsed["findings"], start=1):
        assert isinstance(item, dict)
        severity = _severity_from_value(item.get("severity"))
        path = item.get("path")
        assert isinstance(path, str)
        line = item.get("line")
        findings.append(
            Finding(
                id=f"semantic_openai:{path}:{line or 0}:{index}",
                title=str(item.get("title", "Semantic dbt review finding")),
                message=str(item.get("message", "")),
                severity=severity,
                path=path,
                line=line if isinstance(line, int) else None,
                check_name="semantic_openai",
                source="semantic",
            )
        )
    return findings


def _validate_semantic_json(parsed: dict[str, Any]) -> str | None:
    """Return an error message when OpenAI semantic JSON has an invalid shape."""
    findings = parsed.get("findings")
    if not isinstance(findings, list):
        return "OpenAI semantic review returned invalid JSON: findings must be a list"
    for index, item in enumerate(findings, start=1):
        if not isinstance(item, dict):
            return (
                "OpenAI semantic review returned invalid JSON: "
                f"finding {index} must be an object"
            )
        path = item.get("path")
        if not isinstance(path, str) or not path:
            return (
                "OpenAI semantic review returned invalid JSON: "
                f"finding {index} must include a path"
            )
        line = item.get("line")
        if line is not None and not isinstance(line, int):
            return (
                "OpenAI semantic review returned invalid JSON: "
                f"finding {index} line must be an integer or null"
            )
    return None


def _severity_from_value(value: object) -> Severity:
    """Map model-provided severity values to supported finding severities."""
    if isinstance(value, str):
        normalized = value.lower()
        legacy_mapping = {
            "high": Severity.ERROR,
            "medium": Severity.WARNING,
            "low": Severity.INFO,
        }
        if normalized in legacy_mapping:
            return legacy_mapping[normalized]
        try:
            return Severity(normalized)
        except ValueError:
            return Severity.INFO
    return Severity.INFO


def _truncate(value: str, *, max_chars: int) -> str:
    """Limit long prompt context to a maximum number of characters."""
    if len(value) <= max_chars:
        return value
    return value[:max_chars] + "\n... [truncated]"
