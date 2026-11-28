"""Reproduce the legacy demo fixtures without retaining database mutations."""

import os
from pathlib import Path
from urllib.parse import urlparse

import pytest
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv("SUPABASE_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="Requires disposable local Supabase")
MIGRATION = (
    Path(__file__).resolve().parents[3]
    / "supabase/migrations/20261128182312_repair_demo_quote_snapshots.sql"
)


def _snapshot(connection):
    return {
        table: connection.scalar(
            text(f"select jsonb_agg(to_jsonb(t) - 'updated_at' order by id) from app.{table} t")
        )
        for table in ("quote_items", "quotes", "orders", "payments")
    }


def test_legacy_seed_repair_preserves_snapshots_totals_and_is_idempotent():
    assert DATABASE_URL and urlparse(DATABASE_URL).hostname in {"localhost", "127.0.0.1", "::1"}
    engine = create_engine(DATABASE_URL)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                before = _snapshot(connection)
                restored = connection.execute(text("""
                    update app.quote_items
                    set accessories = calculation_breakdown->'legacySeedSnapshot'->'accessories',
                        calculation_breakdown =
                            calculation_breakdown->'legacySeedSnapshot'->'pricing'
                    where id in (
                        '61000000-0000-4000-8000-000000000001'::uuid,
                        '61000000-0000-4000-8000-000000000002'::uuid,
                        '61000000-0000-4000-8000-000000000003'::uuid
                    ) and calculation_breakdown ? 'legacySeedSnapshot'
                """))
                assert restored.rowcount == 3, "Prepare the current migrations and seed first"
                repair = MIGRATION.read_text(encoding="utf-8")
                connection.exec_driver_sql(repair)
                assert _snapshot(connection) == before
                connection.exec_driver_sql(repair)
                assert _snapshot(connection) == before
            finally:
                transaction.rollback()
    finally:
        engine.dispose()
