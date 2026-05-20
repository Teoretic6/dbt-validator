from dbt_validator.checks import run_deterministic_checks
from dbt_validator.diff_parser import parse_unified_diff


def test_deterministic_checks_find_core_dbt_risks() -> None:
    """Verify core deterministic dbt risk checks return findings."""
    parsed = parse_unified_diff(
        """diff --git a/models/customer_orders.sql b/models/customer_orders.sql
--- a/models/customer_orders.sql
+++ b/models/customer_orders.sql
@@ -1,5 +1,9 @@
+select * from analytics.raw.orders
 from {{ ref('customers') }} c
+left join {{ ref('order_items') }} oi
+    on true
+cross join {{ ref('calendar_spine') }} d
+inner join {{ ref('events') }} e
 where c.is_active
"""
    )

    findings = run_deterministic_checks(parsed.files)
    check_names = {finding.check_name for finding in findings}

    assert "select_star" in check_names
    assert "hardcoded_relation" in check_names
    assert "cross_join" in check_names
    assert "join_predicate" in check_names
    assert "join_fanout" in check_names


def test_join_without_predicate_is_reported() -> None:
    """Verify joins without visible predicates are reported."""
    parsed = parse_unified_diff("""diff --git a/models/orders.sql b/models/orders.sql
--- a/models/orders.sql
+++ b/models/orders.sql
@@ -1,3 +1,4 @@
 select o.order_id
 from {{ ref('orders') }} o
+left join {{ ref('customers') }} c
 where o.created_at is not null
""")

    findings = run_deterministic_checks(parsed.files)

    assert any(finding.id.endswith("missing-predicate") for finding in findings)


def test_null_comparison_is_reported() -> None:
    """Verify equality-style NULL comparisons are reported."""
    diff = """diff --git a/models/customers.sql b/models/customers.sql
--- a/models/customers.sql
+++ b/models/customers.sql
@@ -1,3 +1,4 @@
 select customer_id
 from {{ ref('stg_customers') }}
+where deleted_at = null
"""
    parsed = parse_unified_diff(diff)

    findings = run_deterministic_checks(parsed.files)

    assert any(finding.check_name == "null_comparison" for finding in findings)


def test_date_risks_are_reported() -> None:
    """Verify hardcoded and runtime-relative date risks are reported."""
    diff = """diff --git a/models/recent_orders.sql b/models/recent_orders.sql
--- a/models/recent_orders.sql
+++ b/models/recent_orders.sql
@@ -1,3 +1,5 @@
 select order_id
 from {{ ref('stg_orders') }}
+where order_date >= '2025-01-01'
+  and loaded_at < current_timestamp()
"""
    parsed = parse_unified_diff(diff)

    findings = run_deterministic_checks(parsed.files)
    check_names = {finding.check_name for finding in findings}

    assert "hardcoded_date_filter" in check_names
    assert "relative_date_function" in check_names
