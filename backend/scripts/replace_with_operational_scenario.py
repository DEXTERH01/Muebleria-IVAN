from __future__ import annotations

import argparse
import json
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import create_engine, text

from app.core.config import Settings

SCENARIO_CODE = "SCENARIO-90D-2026"
HISTORY_CODE = "PORTFOLIO-HISTORY-2026"
QUOTE_PREFIX = "COT-SYN-2026-"
HISTORY_QUOTE_PREFIX = "COT-HIST-2026-"
ORDER_PREFIX = "PED-SYN-2026-"
HISTORY_ORDER_PREFIX = "PED-HIST-2026-"
KEY_PREFIX = "scenario-90d-2026:"
HISTORY_KEY_PREFIX = "portfolio-history-2026:"
MINIMUM_COUNTS = {
    "customers": 24,
    "quotes": 60,
    "orders": 36,
    "payments": 66,
    "expenses": 32,
    "audit_logs": 731,
}
TRIGGERS = (
    ("audit_logs", "audit_logs_append_only"),
    ("payments", "payments_no_delete"),
    ("order_status_events", "order_status_events_append_only"),
    ("order_items", "order_items_immutable"),
    ("expenses", "expenses_no_delete"),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Retira el historial anterior y conserva el escenario operativo de 90 días."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="Solo muestra qué se conservará.")
    mode.add_argument("--apply", action="store_true", help="Ejecuta la limpieza transaccional.")
    parser.add_argument("--database-url", help="Sobrescribe MUEBLERIA_DATABASE_URL.")
    parser.add_argument("--target", choices=("local", "isolated"))
    parser.add_argument("--confirm-database")
    parser.add_argument("--confirm-scenario")
    return parser.parse_args()


def require_safe_target(database_url: str, args: argparse.Namespace) -> None:
    if not args.apply:
        return
    if args.target is None:
        raise SystemExit("--apply exige --target local|isolated.")
    if args.confirm_scenario != SCENARIO_CODE:
        raise SystemExit(f"--apply exige --confirm-scenario {SCENARIO_CODE}.")
    parsed = urlsplit(database_url.replace("postgresql+psycopg://", "postgresql://", 1))
    host = (parsed.hostname or "").lower()
    database = parsed.path.lstrip("/")
    if args.target == "local" and host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("--target local rechazado: el host no es local.")
    if args.target == "isolated" and args.confirm_database != database:
        raise SystemExit(
            "--target isolated exige --confirm-database con el nombre exacto del destino."
        )


COUNT_QUERIES = {
    "customers": """
        select count(*) from app.customers
        where notes like '%' || :scenario || '%'
           or notes like '%' || :history || '%'
    """,
    "quotes": """
        select count(*) from app.quotes
        where code::text like :quote_pattern or code::text like :history_quote_pattern
    """,
    "orders": """
        select count(*) from app.orders
        where code::text like :order_pattern or code::text like :history_order_pattern
    """,
    "payments": """
        select count(*) from app.payments
        where idempotency_key like :key_pattern or idempotency_key like :history_key_pattern
    """,
    "expenses": """
        select count(*) from app.expenses
        where idempotency_key like :key_pattern or idempotency_key like :history_key_pattern
    """,
    "audit_logs": """
        select count(*) from app.audit_logs
        where new_values ->> 'scenarioCode' in (:scenario, :history)
    """,
}

TOTAL_QUERIES = {
    "customers": "select count(*) from app.customers",
    "quotes": "select count(*) from app.quotes",
    "orders": "select count(*) from app.orders",
    "payments": "select count(*) from app.payments",
    "expenses": "select count(*) from app.expenses",
    "audit_logs": "select count(*) from app.audit_logs",
    "customer_events": "select count(*) from app.customer_events",
    "predictions": "select count(*) from app.predictions",
    "optimization_runs": "select count(*) from app.optimization_runs",
    "media_assets": "select count(*) from app.media_assets",
}


def parameters() -> dict[str, str]:
    return {
        "scenario": SCENARIO_CODE,
        "history": HISTORY_CODE,
        "quote_pattern": f"{QUOTE_PREFIX}%",
        "history_quote_pattern": f"{HISTORY_QUOTE_PREFIX}%",
        "order_pattern": f"{ORDER_PREFIX}%",
        "history_order_pattern": f"{HISTORY_ORDER_PREFIX}%",
        "key_pattern": f"{KEY_PREFIX}%",
        "history_key_pattern": f"{HISTORY_KEY_PREFIX}%",
    }


def scenario_counts(connection) -> dict[str, int]:
    params = parameters()
    return {
        name: int(connection.execute(text(query), params).scalar_one())
        for name, query in COUNT_QUERIES.items()
    }


def total_counts(connection) -> dict[str, int]:
    return {
        name: int(connection.execute(text(query)).scalar_one())
        for name, query in TOTAL_QUERIES.items()
    }


def validate_scenario(counts: dict[str, int]) -> None:
    missing = {
        name: {"expected": expected, "found": counts.get(name, 0)}
        for name, expected in MINIMUM_COUNTS.items()
        if counts.get(name, 0) < expected
    }
    if missing:
        raise SystemExit(
            "El escenario está incompleto; se canceló la limpieza: "
            + json.dumps(missing, ensure_ascii=False)
        )


def preview(connection) -> dict[str, object]:
    keep = scenario_counts(connection)
    validate_scenario(keep)
    totals = total_counts(connection)
    remove = {
        name: totals[name] - keep.get(name, 0)
        for name in totals
        if name in keep
    }
    remove.update(
        {
            name: totals[name]
            for name in ("customer_events", "predictions", "optimization_runs", "media_assets")
        }
    )
    return {"scenarioCode": SCENARIO_CODE, "keep": keep, "remove": remove}


DELETE_STATEMENTS = (
    (
        "audit_logs",
        """
        delete from app.audit_logs
        where coalesce(new_values ->> 'scenarioCode', '') not in (:scenario, :history)
        """,
    ),
    ("predictions", "delete from app.predictions"),
    ("optimization_runs", "delete from app.optimization_runs"),
    ("customer_events", "delete from app.customer_events"),
    (
        "payments",
        """
        delete from app.payments
        where idempotency_key not like :key_pattern
          and idempotency_key not like :history_key_pattern
        """,
    ),
    (
        "deliveries",
        """
        delete from app.deliveries d
        where not exists (
          select 1 from app.orders o
          where o.id = d.order_id
            and (o.code::text like :order_pattern or o.code::text like :history_order_pattern)
        )
        """,
    ),
    (
        "production_jobs",
        """
        delete from app.production_jobs j
        where not exists (
          select 1 from app.orders o
          where o.id = j.order_id
            and (o.code::text like :order_pattern or o.code::text like :history_order_pattern)
        )
        """,
    ),
    (
        "order_status_events",
        """
        delete from app.order_status_events e
        where not exists (
          select 1 from app.orders o
          where o.id = e.order_id
            and (o.code::text like :order_pattern or o.code::text like :history_order_pattern)
        )
        """,
    ),
    (
        "order_items",
        """
        delete from app.order_items i
        where not exists (
          select 1 from app.orders o
          where o.id = i.order_id
            and (o.code::text like :order_pattern or o.code::text like :history_order_pattern)
        )
        """,
    ),
    (
        "orders",
        """
        delete from app.orders
        where code::text not like :order_pattern
          and code::text not like :history_order_pattern
        """,
    ),
    (
        "quote_items",
        """
        delete from app.quote_items i
        where not exists (
          select 1 from app.quotes q
          where q.id = i.quote_id
            and (q.code::text like :quote_pattern or q.code::text like :history_quote_pattern)
        )
        """,
    ),
    (
        "quotes",
        """
        delete from app.quotes
        where code::text not like :quote_pattern
          and code::text not like :history_quote_pattern
        """,
    ),
    (
        "delivery_locations",
        """
        delete from app.delivery_locations l
        where not exists (
          select 1 from app.customers c
          where c.id = l.customer_id
            and (c.notes like '%' || :scenario || '%' or c.notes like '%' || :history || '%')
        )
        """,
    ),
    (
        "customers",
        """
        delete from app.customers
        where notes is null
           or (notes not like '%' || :scenario || '%' and notes not like '%' || :history || '%')
        """,
    ),
    (
        "media_assets",
        """
        delete from app.media_assets m
        where not exists (
          select 1 from app.payments p where p.voucher_asset_id = m.id
        )
        """,
    ),
    (
        "expenses",
        """
        delete from app.expenses
        where idempotency_key not like :key_pattern
          and idempotency_key not like :history_key_pattern
        """,
    ),
)


def rename_evaluation_accounts(connection) -> int:
    result = connection.execute(
        text(
            """
            update app.profiles p
            set full_name = names.full_name,
                updated_at = timezone('utc', now())
            from auth.users u,
                 (values
                   ('admin.demo@example.com', 'Administrador de evaluación'),
                   ('operador.demo@example.com', 'Operador de evaluación'),
                   ('cliente.ana.demo@example.com', 'Ana, cliente de evaluación'),
                   ('cliente.luis.demo@example.com', 'Luis, cliente de evaluación')
                 ) as names(email, full_name)
            where p.user_id = u.id and lower(u.email) = names.email
            """
        )
    )
    return result.rowcount


def apply_cleanup(connection) -> dict[str, int]:
    keep = scenario_counts(connection)
    validate_scenario(keep)
    for table_name, trigger_name in TRIGGERS:
        connection.execute(text(f'alter table app.{table_name} disable trigger "{trigger_name}"'))
    deleted: dict[str, int] = {}
    try:
        params = parameters()
        for name, statement in DELETE_STATEMENTS:
            deleted[name] = connection.execute(text(statement), params).rowcount
    finally:
        for table_name, trigger_name in reversed(TRIGGERS):
            connection.execute(
                text(f'alter table app.{table_name} enable trigger "{trigger_name}"')
            )
    renamed = rename_evaluation_accounts(connection)
    cleanup_id = uuid5(NAMESPACE_URL, "muebleria-ivan/scenario-90d/legacy-cleanup/v1")
    connection.execute(
        text(
            """
            insert into app.audit_logs (
              id, action, entity_type, new_values, request_id, ip_hash, created_at
            ) values (
              :id, 'scenario.legacy_history_replaced', 'scenario',
              cast(:new_values as jsonb), :id, 'scenario.local', timezone('utc', now())
            ) on conflict (id) do nothing
            """
        ),
        {
            "id": cleanup_id,
            "new_values": json.dumps(
                {
                    "scenarioCode": SCENARIO_CODE,
                    "dataOrigin": "synthetic",
                    "dataLabel": "Datos de prueba",
                    "deleted": deleted,
                    "renamedEvaluationProfiles": renamed,
                }
            ),
        },
    )
    return deleted


def main() -> int:
    args = parse_args()
    settings = Settings()
    database_url = args.database_url or settings.database_url
    if not database_url:
        raise SystemExit("Configura MUEBLERIA_DATABASE_URL o usa --database-url.")
    require_safe_target(database_url, args)
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            before = preview(connection)
            print(json.dumps(before, ensure_ascii=False, indent=2), flush=True)
        if not args.apply:
            print("Previsualización completada; no se eliminó ningún registro.", flush=True)
            return 0
        with engine.begin() as connection:
            deleted = apply_cleanup(connection)
        with engine.connect() as connection:
            after = preview(connection)
        print(json.dumps({"deleted": deleted, "after": after}, ensure_ascii=False, indent=2))
        print(f"Sustitución por {SCENARIO_CODE} completada.", flush=True)
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
