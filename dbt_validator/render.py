from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from dbt_validator.models import Finding, ReviewResult


def render_json(result: ReviewResult) -> str:
    """Render a review result as structured JSON."""
    payload: dict[str, Any] = {
        "summary": {
            "files_reviewed": len(result.files_reviewed),
            "findings": len(result.findings),
            "semantic_provider": result.semantic_provider,
            "semantic_error": result.semantic_error,
        },
        "files_reviewed": list(result.files_reviewed),
        "findings": [_finding_to_dict(finding) for finding in result.findings],
    }
    return json.dumps(payload, indent=2, sort_keys=True)


def render_text(result: ReviewResult) -> str:
    """Render a review result as human-readable text."""
    if not result.findings:
        lines = ["No findings."]
        if result.semantic_error:
            lines.extend(["", f"Semantic review warning: {result.semantic_error}"])
        return "\n".join(lines)

    lines = [
        f"Reviewed {len(result.files_reviewed)} file(s); "
        f"found {len(result.findings)} issue(s).",
        "",
    ]
    for finding in result.findings:
        location = finding.path
        if finding.line is not None:
            location = f"{location}:{finding.line}"
        lines.extend(
            [
                f"[{finding.severity.value.upper()}] {finding.title}",
                f"{location} ({finding.source}/{finding.check_name})",
                finding.message,
                "",
            ]
        )
    if result.semantic_error:
        lines.append(f"Semantic review warning: {result.semantic_error}")
    return "\n".join(lines).rstrip()


def _finding_to_dict(finding: Finding) -> dict[str, Any]:
    """Convert a finding dataclass into a JSON-serializable dictionary."""
    data = asdict(finding)
    data["severity"] = finding.severity.value
    return data
