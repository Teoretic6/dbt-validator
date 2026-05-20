import json
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest

from dbt_validator.cli import main


def test_cli_reads_file_and_prints_json(tmp_path) -> None:
    """Verify the CLI accepts a diff file and emits JSON findings."""
    diff_path = tmp_path / "sample.diff"
    diff_path.write_text(
        """diff --git a/models/orders.sql b/models/orders.sql
--- a/models/orders.sql
+++ b/models/orders.sql
@@ -1,2 +1,3 @@
+select * from raw.analytics.orders
 select order_id
 from {{ ref('orders') }}
""",
        encoding="utf-8",
    )
    stdout = StringIO()

    exit_code = main([str(diff_path), "--semantic-mode", "off"], stdout=stdout)

    assert exit_code == 0
    payload = json.loads(stdout.getvalue())
    assert payload["summary"]["semantic_provider"] == "off"
    assert payload["summary"]["findings"] == 2


def test_cli_text_mode(tmp_path) -> None:
    """Verify text output reports a clean review when no findings exist."""
    diff_path = tmp_path / "empty.diff"
    diff_path.write_text("", encoding="utf-8")
    stdout = StringIO()

    exit_code = main(
        [str(diff_path), "--semantic-mode", "off", "--format", "text"],
        stdout=stdout,
    )

    assert exit_code == 0
    assert stdout.getvalue().strip() == "No findings."


def test_cli_reads_stdin_and_uses_required_severity_vocabulary() -> None:
    """Verify stdin input and the public severity vocabulary."""
    stdout = StringIO()
    diff = """diff --git a/models/orders.sql b/models/orders.sql
--- a/models/orders.sql
+++ b/models/orders.sql
@@ -1,2 +1,3 @@
+select * from raw.analytics.orders
 select order_id
 from {{ ref('orders') }}
"""

    with patch("sys.stdin", StringIO(diff)):
        exit_code = main(["-", "--semantic-mode", "off"], stdout=stdout)

    payload = json.loads(stdout.getvalue())
    severities = {finding["severity"] for finding in payload["findings"]}

    assert exit_code == 0
    assert severities <= {"error", "warning", "info"}


@pytest.mark.parametrize(
    ("diff_path", "output_path", "semantic_mode"),
    (
        (
            "samples/dbt_model_changes.diff",
            "samples/sample_output.json",
            "mock",
        ),
        (
            "samples/join_risks.diff",
            "samples/join_risks_output.json",
            "off",
        ),
        (
            "samples/relation_select_risks.diff",
            "samples/relation_select_risks_output.json",
            "off",
        ),
        (
            "samples/date_null_risks.diff",
            "samples/date_null_risks_output.json",
            "off",
        ),
    ),
)
def test_sample_outputs_match_cli(
    diff_path: str, output_path: str, semantic_mode: str
) -> None:
    """Verify checked-in sample outputs match the CLI behavior."""
    stdout = StringIO()

    exit_code = main([diff_path, "--semantic-mode", semantic_mode], stdout=stdout)

    assert exit_code == 0
    assert json.loads(stdout.getvalue()) == json.loads(
        Path(output_path).read_text(encoding="utf-8")
    )
