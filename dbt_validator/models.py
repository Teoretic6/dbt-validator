from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class LineKind(StrEnum):
    ADDED = "added"
    REMOVED = "removed"
    CONTEXT = "context"


@dataclass(frozen=True)
class DiffLine:
    kind: LineKind
    content: str
    old_line: int | None
    new_line: int | None


@dataclass(frozen=True)
class ChangedFile:
    path: str
    old_path: str | None
    lines: tuple[DiffLine, ...]
    repo_sql: str | None = None

    @property
    def added_lines(self) -> tuple[DiffLine, ...]:
        """Return only added lines from this changed file."""
        return tuple(line for line in self.lines if line.kind == LineKind.ADDED)

    @property
    def new_sql(self) -> str:
        """Reconstruct the new-side SQL visible in the diff context."""
        return "\n".join(
            line.content
            for line in self.lines
            if line.kind in {LineKind.ADDED, LineKind.CONTEXT}
        )


@dataclass(frozen=True)
class ParsedDiff:
    files: tuple[ChangedFile, ...]


@dataclass(frozen=True)
class Finding:
    id: str
    title: str
    message: str
    severity: Severity
    path: str
    line: int | None
    check_name: str
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ReviewResult:
    findings: tuple[Finding, ...]
    files_reviewed: tuple[str, ...]
    semantic_provider: str
    semantic_error: str | None = None
