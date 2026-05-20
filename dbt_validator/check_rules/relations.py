from __future__ import annotations

import re

from dbt_validator.check_rules.base import DeterministicCheck, added_sql_lines, finding
from dbt_validator.models import ChangedFile, Finding, Severity


class HardcodedRelationCheck(DeterministicCheck):
    name = "hardcoded_relation"
    relation_re = re.compile(
        r"\b(?:from|join)\s+"
        r"(?P<relation>(?!\{\{)(?:[A-Za-z_][\w$-]*\.){1,2}[A-Za-z_][\w$-]*)",
        re.IGNORECASE,
    )

    def run(self, file: ChangedFile) -> list[Finding]:
        """Report hardcoded relation names in added SQL lines."""
        findings: list[Finding] = []
        for line in added_sql_lines(file):
            match = self.relation_re.search(line.content)
            if match:
                findings.append(
                    finding(
                        check=self,
                        file=file,
                        line=line.new_line,
                        severity=Severity.WARNING,
                        title="Hardcoded schema or database reference",
                        message=(
                            f"Relation `{match.group('relation')}` appears hardcoded. "
                            "Prefer dbt `ref()` or `source()` so environments remain "
                            "portable."
                        ),
                        code="hardcoded-relation",
                    )
                )
        return findings
