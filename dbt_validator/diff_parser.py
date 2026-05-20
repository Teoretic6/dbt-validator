from __future__ import annotations

import re
from collections.abc import Iterable

from dbt_validator.models import ChangedFile, DiffLine, LineKind, ParsedDiff

DIFF_HEADER_RE = re.compile(r"^diff --git a/(?P<old>.+?) b/(?P<new>.+)$")
HUNK_RE = re.compile(
    r"^@@ -(?P<old_start>\d+)(?:,\d+)? \+(?P<new_start>\d+)(?:,\d+)? @@"
)


def parse_unified_diff(diff_text: str) -> ParsedDiff:
    """Parse a unified git diff into changed SQL files with line metadata."""
    files: list[ChangedFile] = []
    current_path: str | None = None
    old_path: str | None = None
    current_lines: list[DiffLine] = []
    old_line: int | None = None
    new_line: int | None = None
    in_hunk = False

    def flush() -> None:
        """Store the current parsed SQL file before moving to the next diff file."""
        nonlocal current_lines, current_path, old_path
        if current_path and current_path.endswith(".sql"):
            files.append(
                ChangedFile(
                    path=current_path,
                    old_path=old_path,
                    lines=tuple(current_lines),
                )
            )
        current_lines = []

    for raw_line in diff_text.splitlines():
        header = DIFF_HEADER_RE.match(raw_line)
        if header:
            flush()
            old_path = header.group("old")
            current_path = header.group("new")
            old_line = None
            new_line = None
            in_hunk = False
            continue

        if current_path is None:
            continue

        if raw_line.startswith("+++ b/"):
            current_path = raw_line.removeprefix("+++ b/")
            continue
        if raw_line.startswith("--- a/"):
            old_path = raw_line.removeprefix("--- a/")
            continue

        hunk = HUNK_RE.match(raw_line)
        if hunk:
            old_line = int(hunk.group("old_start"))
            new_line = int(hunk.group("new_start"))
            in_hunk = True
            continue

        if not in_hunk or old_line is None or new_line is None:
            continue

        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            current_lines.append(DiffLine(LineKind.ADDED, raw_line[1:], None, new_line))
            new_line += 1
        elif raw_line.startswith("-") and not raw_line.startswith("---"):
            current_lines.append(
                DiffLine(LineKind.REMOVED, raw_line[1:], old_line, None)
            )
            old_line += 1
        elif raw_line.startswith(" "):
            current_lines.append(
                DiffLine(LineKind.CONTEXT, raw_line[1:], old_line, new_line)
            )
            old_line += 1
            new_line += 1
        elif raw_line == r"\ No newline at end of file":
            continue

    flush()
    return ParsedDiff(files=tuple(files))


def dbt_sql_files(files: Iterable[ChangedFile]) -> tuple[ChangedFile, ...]:
    """Return only changed files that are SQL model files."""
    return tuple(file for file in files if file.path.endswith(".sql"))
