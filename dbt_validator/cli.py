from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path
from typing import TextIO

from dbt_validator.checks import run_deterministic_checks
from dbt_validator.diff_parser import dbt_sql_files, parse_unified_diff
from dbt_validator.models import ChangedFile, Finding, ReviewResult
from dbt_validator.render import render_json, render_text
from dbt_validator.semantic import DEFAULT_OPENAI_MODEL, reviewer_for_mode


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser for the dbt reviewer."""
    parser = argparse.ArgumentParser(
        prog="dbt-validator",
        description="Review dbt SQL model changes from a unified git diff.",
    )
    parser.add_argument(
        "diff_file",
        nargs="?",
        help="Path to a unified diff file. Reads stdin when omitted or set to '-'.",
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help=(
            "Repository root for future repo-aware checks. "
            "Defaults to current directory."
        ),
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Structured stdout format. Defaults to json.",
    )
    parser.add_argument(
        "--semantic-mode",
        choices=("auto", "openai", "mock", "off"),
        default="auto",
        help=(
            "Semantic review provider. auto uses OpenAI when OPENAI_API_KEY is set, "
            "otherwise mock."
        ),
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_OPENAI_MODEL,
        help=f"OpenAI model for semantic review. Defaults to {DEFAULT_OPENAI_MODEL}.",
    )
    return parser


def main(argv: list[str] | None = None, stdout: TextIO | None = None) -> int:
    """Run the CLI and write the rendered review to stdout."""
    parser = build_parser()
    args = parser.parse_args(argv)
    out = sys.stdout if stdout is None else stdout

    try:
        diff_text = _read_diff(args.diff_file)
        repo_root = Path(args.repo_root).resolve()
        parsed = parse_unified_diff(diff_text)
        files = _attach_repo_context(dbt_sql_files(parsed.files), repo_root)
        findings: list[Finding] = run_deterministic_checks(files)

        reviewer = reviewer_for_mode(args.semantic_mode, model=args.model)
        semantic_findings, semantic_error = reviewer.review(files)
        findings.extend(semantic_findings)

        result = ReviewResult(
            findings=tuple(
                sorted(
                    findings,
                    key=lambda finding: (
                        finding.path,
                        finding.line if finding.line is not None else 0,
                        finding.id,
                    ),
                )
            ),
            files_reviewed=tuple(file.path for file in files),
            semantic_provider=reviewer.name,
            semantic_error=semantic_error,
        )
        rendered = render_json(result) if args.format == "json" else render_text(result)
        print(rendered, file=out)
    except (OSError, ValueError) as exc:
        parser.exit(status=2, message=f"dbt-validator: error: {exc}\n")
        return 2
    else:
        return 0


def _read_diff(diff_file: str | None) -> str:
    """Read diff text from a file path or standard input."""
    if diff_file is None or diff_file == "-":
        return sys.stdin.read()
    return Path(diff_file).read_text(encoding="utf-8")


def _attach_repo_context(
    files: tuple[ChangedFile, ...], repo_root: Path
) -> tuple[ChangedFile, ...]:
    """Attach current repository SQL text to changed files when available."""
    enriched: list[ChangedFile] = []
    for file in files:
        candidate = (repo_root / file.path).resolve()
        repo_sql: str | None = None
        if candidate.is_file() and _is_relative_to(candidate, repo_root):
            repo_sql = candidate.read_text(encoding="utf-8")
        enriched.append(replace(file, repo_sql=repo_sql))
    return tuple(enriched)


def _is_relative_to(path: Path, parent: Path) -> bool:
    """Return whether a resolved path is contained by a parent directory."""
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True
