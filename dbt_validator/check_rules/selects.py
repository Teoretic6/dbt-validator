from __future__ import annotations

import re

from dbt_validator.check_rules.base import DeterministicCheck, added_sql_lines, finding
from dbt_validator.models import ChangedFile, Finding, Severity


class SelectStarCheck(DeterministicCheck):
    name = "select_star"
    select_star_re = re.compile(r"\bselect\s+(?:distinct\s+)?\*", re.IGNORECASE)

    def run(self, file: ChangedFile) -> list[Finding]:
        """Report added SELECT * patterns in a changed SQL file."""
        findings: list[Finding] = []
        for line in added_sql_lines(file):
            if self.select_star_re.search(line.content):
                findings.append(
                    finding(
                        check=self,
                        file=file,
                        line=line.new_line,
                        severity=Severity.WARNING,
                        title="Avoid SELECT * in dbt models",
                        message=(
                            "SELECT * makes downstream contracts fragile. Select the "
                            "required columns explicitly."
                        ),
                        code="select-star",
                    )
                )
        return findings
