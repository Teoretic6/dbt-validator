from __future__ import annotations

from dbt_validator.check_rules import (
    CrossJoinCheck,
    DeterministicCheck,
    HardcodedDateFilterCheck,
    HardcodedRelationCheck,
    JoinFanoutHeuristicCheck,
    JoinPredicateCheck,
    NullComparisonCheck,
    RelativeDateFunctionCheck,
    SelectStarCheck,
)
from dbt_validator.models import ChangedFile, Finding


def run_deterministic_checks(files: tuple[ChangedFile, ...]) -> list[Finding]:
    """Run all deterministic checks against changed dbt SQL files."""
    checks: tuple[DeterministicCheck, ...] = (
        SelectStarCheck(),
        HardcodedRelationCheck(),
        CrossJoinCheck(),
        JoinPredicateCheck(),
        JoinFanoutHeuristicCheck(),
        NullComparisonCheck(),
        HardcodedDateFilterCheck(),
        RelativeDateFunctionCheck(),
    )
    findings: list[Finding] = []
    for file in files:
        for check in checks:
            findings.extend(check.run(file))
    return findings
