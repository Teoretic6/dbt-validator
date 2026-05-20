from __future__ import annotations

from abc import ABC, abstractmethod

from dbt_validator.models import ChangedFile, DiffLine, Finding, LineKind, Severity


class DeterministicCheck(ABC):
    name: str

    @abstractmethod
    def run(self, file: ChangedFile) -> list[Finding]:
        """Return findings for one changed SQL file."""
        raise NotImplementedError


def finding(
    *,
    check: DeterministicCheck,
    file: ChangedFile,
    line: int | None,
    severity: Severity,
    title: str,
    message: str,
    code: str,
) -> Finding:
    """Create a deterministic finding with a stable identifier."""
    return Finding(
        id=f"{check.name}:{file.path}:{line or 0}:{code}",
        title=title,
        message=message,
        severity=severity,
        path=file.path,
        line=line,
        check_name=check.name,
        source="deterministic",
    )


def added_sql_lines(file: ChangedFile) -> tuple[DiffLine, ...]:
    """Return uncommented added SQL lines from a changed file."""
    return tuple(
        line
        for line in file.lines
        if line.kind == LineKind.ADDED and not line.content.strip().startswith("--")
    )


def changed_sql_lines(file: ChangedFile) -> tuple[DiffLine, ...]:
    """Return uncommented new-side lines visible in the diff context."""
    return tuple(
        line
        for line in file.lines
        if line.kind in {LineKind.ADDED, LineKind.CONTEXT}
        and not line.content.strip().startswith("--")
    )
