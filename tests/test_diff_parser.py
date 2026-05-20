from dbt_validator.diff_parser import parse_unified_diff
from dbt_validator.models import LineKind


def test_parse_unified_diff_keeps_only_sql_files() -> None:
    """Verify the parser keeps SQL files and ignores non-SQL diffs."""
    parsed = parse_unified_diff("""diff --git a/models/orders.sql b/models/orders.sql
--- a/models/orders.sql
+++ b/models/orders.sql
@@ -1,2 +1,3 @@
 select
+    *
 from orders
diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
""")

    assert len(parsed.files) == 1
    assert parsed.files[0].path == "models/orders.sql"
    added = parsed.files[0].added_lines
    assert added[0].kind == LineKind.ADDED
    assert added[0].content == "    *"
    assert added[0].new_line == 2


def test_parse_new_file_line_numbers() -> None:
    """Verify added line numbers are captured for new SQL files."""
    parsed = parse_unified_diff("""diff --git a/models/new.sql b/models/new.sql
--- /dev/null
+++ b/models/new.sql
@@ -0,0 +1,2 @@
+select *
+from analytics.orders
""")

    assert [line.new_line for line in parsed.files[0].added_lines] == [1, 2]
