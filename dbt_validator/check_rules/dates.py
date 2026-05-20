from __future__ import annotations

import re

from dbt_validator.check_rules.base import DeterministicCheck, added_sql_lines, finding
from dbt_validator.models import ChangedFile, Finding, Severity


class HardcodedDateFilterCheck(DeterministicCheck):
    name = "hardcoded_date_filter"
    date_literal_re = re.compile(
        r"\bwhere\b.*\b\d{4}-\d{2}-\d{2}\b|\band\b.*\b\d{4}-\d{2}-\d{2}\b",
        re.IGNORECASE,
    )

    def run(self, file: ChangedFile) -> list[Finding]:
        """Report fixed date literals in added SQL filter predicates."""
        findings: list[Finding] = []
        for line in added_sql_lines(file):
            if self.date_literal_re.search(line.content):
                findings.append(
                    finding(
                        check=self,
                        file=file,
                        line=line.new_line,
                        severity=Severity.INFO,
                        title="Hardcoded date filter",
                        message=(
                            "A fixed date in model SQL can silently age. Prefer a "
                            "documented variable, source freshness boundary, or "
                            "incremental predicate when this is intentional."
                        ),
                        code="hardcoded-date-filter",
                    )
                )
        return findings


class RelativeDateFunctionCheck(DeterministicCheck):
    name = "relative_date_function"
    relative_date_re = re.compile(
        r"\b(?:current_date|current_timestamp|now)\b\s*(?:\(\s*\))?",
        re.IGNORECASE,
    )

    def run(self, file: ChangedFile) -> list[Finding]:
        """Report runtime clock functions in added SQL lines."""
        findings: list[Finding] = []
        for line in added_sql_lines(file):
            if self.relative_date_re.search(line.content):
                findings.append(
                    finding(
                        check=self,
                        file=file,
                        line=line.new_line,
                        severity=Severity.INFO,
                        title="Non-deterministic date function in model SQL",
                        message=(
                            "Relative clock functions make dbt model output depend on "
                            "run time. Confirm the model should change as time passes."
                        ),
                        code="relative-date-function",
                    )
                )
        return findings
