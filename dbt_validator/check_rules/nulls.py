from __future__ import annotations

import re

from dbt_validator.check_rules.base import DeterministicCheck, added_sql_lines, finding
from dbt_validator.models import ChangedFile, Finding, Severity


class NullComparisonCheck(DeterministicCheck):
    name = "null_comparison"
    null_comparison_re = re.compile(r"(?:=|!=|<>)\s*null\b", re.IGNORECASE)

    def run(self, file: ChangedFile) -> list[Finding]:
        """Report equality-style NULL comparisons in added SQL lines."""
        findings: list[Finding] = []
        for line in added_sql_lines(file):
            if self.null_comparison_re.search(line.content):
                findings.append(
                    finding(
                        check=self,
                        file=file,
                        line=line.new_line,
                        severity=Severity.WARNING,
                        title="Suspicious NULL comparison",
                        message=(
                            "SQL NULL checks should usually use `IS NULL` or "
                            "`IS NOT NULL`; equality comparisons with NULL do not "
                            "behave like normal boolean comparisons."
                        ),
                        code="null-comparison",
                    )
                )
        return findings
