from __future__ import annotations

import re

from dbt_validator.check_rules.base import (
    DeterministicCheck,
    added_sql_lines,
    changed_sql_lines,
    finding,
)
from dbt_validator.models import ChangedFile, Finding, Severity


class CrossJoinCheck(DeterministicCheck):
    name = "cross_join"
    cross_join_re = re.compile(r"\bcross\s+join\b", re.IGNORECASE)

    def run(self, file: ChangedFile) -> list[Finding]:
        """Report explicit CROSS JOIN statements in added SQL lines."""
        return [
            finding(
                check=self,
                file=file,
                line=line.new_line,
                severity=Severity.ERROR,
                title="Cross join introduced",
                message=(
                    "Cross joins can create large row multipliers. Confirm this is "
                    "intentional or add a join predicate."
                ),
                code="cross-join",
            )
            for line in added_sql_lines(file)
            if self.cross_join_re.search(line.content)
        ]


class JoinPredicateCheck(DeterministicCheck):
    name = "join_predicate"
    join_re = re.compile(
        r"\b(?:left|right|full|inner)?\s*join\b",
        re.IGNORECASE,
    )
    cross_join_re = re.compile(r"\bcross\s+join\b", re.IGNORECASE)
    weak_predicate_re = re.compile(r"\bon\s+(?:true|1\s*=\s*1)\b", re.IGNORECASE)
    clause_boundary_re = re.compile(
        r"^\s*(?:where|group\s+by|order\s+by|having|qualify|union)\b",
        re.IGNORECASE,
    )

    def run(self, file: ChangedFile) -> list[Finding]:
        """Report joins with missing or always-true predicates."""
        findings: list[Finding] = []
        lines = changed_sql_lines(file)
        for index, line in enumerate(lines):
            if (
                line.new_line is None
                or line.kind.value != "added"
                or self.cross_join_re.search(line.content)
                or not self.join_re.search(line.content)
            ):
                continue

            window_parts = [line.content]
            for next_line in lines[index + 1 : index + 6]:
                if self.join_re.search(
                    next_line.content
                ) or self.clause_boundary_re.search(next_line.content):
                    break
                window_parts.append(next_line.content)
                if re.search(r"\b(on|using)\b", next_line.content, re.IGNORECASE):
                    break
            window = " ".join(window_parts)

            if not re.search(r"\b(on|using)\b", window, re.IGNORECASE):
                findings.append(
                    finding(
                        check=self,
                        file=file,
                        line=line.new_line,
                        severity=Severity.ERROR,
                        title="Join without a visible predicate",
                        message=(
                            "This join does not include an ON or USING clause in the "
                            "changed diff context."
                        ),
                        code="missing-predicate",
                    )
                )
            elif self.weak_predicate_re.search(window):
                findings.append(
                    finding(
                        check=self,
                        file=file,
                        line=line.new_line,
                        severity=Severity.ERROR,
                        title="Join predicate is always true",
                        message=(
                            "The join predicate appears to be `ON true` or `ON 1 = 1`, "
                            "which behaves like a cross join."
                        ),
                        code="weak-predicate",
                    )
                )
        return findings


class JoinFanoutHeuristicCheck(DeterministicCheck):
    name = "join_fanout"
    join_table_re = re.compile(
        r"\b(?:left|inner|right|full)?\s*join\s+"
        r"(?P<table>(?:\{\{\s*ref\(['\"])?[A-Za-z_][\w$-]*)",
        re.IGNORECASE,
    )
    fanout_terms = ("events", "items", "lines", "transactions", "facts", "orders")

    def run(self, file: ChangedFile) -> list[Finding]:
        """Report joins to relation names that often imply fanout risk."""
        findings: list[Finding] = []
        for line in added_sql_lines(file):
            match = self.join_table_re.search(line.content)
            if not match:
                continue
            table = match.group("table").lower()
            if any(term in table for term in self.fanout_terms):
                findings.append(
                    finding(
                        check=self,
                        file=file,
                        line=line.new_line,
                        severity=Severity.INFO,
                        title="Possible join fanout",
                        message=(
                            "This join targets a relation name that often contains "
                            "multiple rows per entity. Confirm uniqueness or aggregate "
                            "before joining."
                        ),
                        code="fanout-heuristic",
                    )
                )
        return findings
