from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

import bootstrap_operational_scenario as base
from sqlalchemy import MetaData, Table, create_engine, text

from app.core.config import Settings

HISTORY_CODE = "PORTFOLIO-HISTORY-2026"
HISTORY_START = datetime(2025, 11, 30, tzinfo=UTC)
HISTORY_END = datetime(2026, 8, 31, tzinfo=UTC)
CUSTOMER_COUNT = 48
QUOTE_COUNT = 120
NAMESPACE = uuid5(NAMESPACE_URL, "muebleria-ivan/portfolio-history/v1")
STREETS = (
    "Av. Universitaria",
    "Av. Túpac Amaru",
    "Av. Carlos Izaguirre",
    "Av. Próceres",
    "Jr. Los Pinos",
    "Jr. Las Palmeras",
    "Calle Los Cedros",
    "Calle Santa Rosa",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Amplía el historial operativo con 39 semanas previas y Gmail controlado."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true")
    mode.add_argument("--apply", action="store_true")
    parser.add_argument("--gmail-base", action="append", required=True)
    parser.add_argument("--database-url")
    parser.add_argument("--target", choices=("local", "isolated"))
    parser.add_argument("--confirm-database")
    return parser.parse_args()


def normalize_gmails(values: list[str]) -> tuple[str, ...]:
    emails: list[str] = []
    for value in values:
        email = value.strip().lower()
        parts = email.split("@")
        if len(parts) != 2 or parts[1] != "gmail.com" or not parts[0] or "+" in parts[0]:
            raise SystemExit("Cada --gmail-base debe ser una dirección base válida de gmail.com.")
        if email not in emails:
            emails.append(email)
    if not emails:
        raise SystemExit("Indica al menos un --gmail-base controlado.")
    return tuple(emails)


def require_safe_target(database_url: str, args: argparse.Namespace) -> None:
    if not args.apply:
        return
    if args.target is None:
        raise SystemExit("--apply exige --target local|isolated.")
    parsed = urlsplit(database_url.replace("postgresql+psycopg://", "postgresql://", 1))
    host = (parsed.hostname or "").lower()
    database = parsed.path.lstrip("/")
    if args.target == "local" and host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("--target local rechazado: el host no es local.")
    if args.target == "isolated" and args.confirm_database != database:
        raise SystemExit(
            "--target isolated exige --confirm-database con el nombre exacto del destino."
        )


def configure_history_profile() -> None:
    base.SCENARIO_CODE = HISTORY_CODE
    base.DATA_LABEL = "Datos de evaluación"
    base.WINDOW_START = HISTORY_START
    base.WINDOW_END = HISTORY_END
    base.NAMESPACE = NAMESPACE
    base.CUSTOMER_COUNT = CUSTOMER_COUNT
    base.QUOTE_COUNT = QUOTE_COUNT


def profile_ids(connection, emails: tuple[str, ...]) -> dict[str, object]:
    rows = connection.execute(
        text(
            """
            select lower(u.email), p.user_id
            from auth.users u join app.profiles p on p.user_id = u.id
            where lower(u.email) = any(:emails)
            """
        ),
        {"emails": list(emails)},
    ).all()
    return {email: user_id for email, user_id in rows}


def gmail_alias(email: str, number: int) -> str:
    local, domain = email.split("@", 1)
    return f"{local}+cliente{number:03d}@{domain}"


def customer_email(number: int, gmails: tuple[str, ...]) -> str:
    base_email = gmails[(number - 1) % len(gmails)]
    return base_email if number <= len(gmails) else gmail_alias(base_email, number)


def make_realistic(rows: dict[str, list[dict]], gmails: tuple[str, ...], profiles) -> None:
    customer_by_id: dict[object, dict] = {}
    for position, customer in enumerate(rows["customers"], 1):
        email = customer_email(position, gmails)
        first_name = base.FIRST_NAMES[(position - 1) % len(base.FIRST_NAMES)]
        last_name = base.LAST_NAMES[(position * 5 + position // 12) % len(base.LAST_NAMES)]
        second_last = base.LAST_NAMES[(position * 7 + 3) % len(base.LAST_NAMES)]
        district = customer["district"]
        address = f"{STREETS[(position - 1) % len(STREETS)]} {240 + position * 7}, {district}"
        customer.update(
            {
                "profile_user_id": profiles.get(email),
                "full_name": f"{first_name} {last_name} {second_last}",
                "email": email,
                "phone": f"+51 9{71_000_000 + position * 137:08d}",
                "document_number": f"EVAL{position:05d}",
                "address": address,
                "notes": f"[{HISTORY_CODE}] Cliente autorizado para evaluación académica.",
            }
        )
        customer_by_id[customer["id"]] = customer

    for location in rows["delivery_locations"]:
        customer = customer_by_id[location["customer_id"]]
        location.update(
            {
                "address": customer["address"],
                "reference": "Referencia coordinada con el cliente para evaluación",
            }
        )
    for index, quote in enumerate(rows["quotes"], 1):
        customer = customer_by_id[quote["customer_id"]]
        quote.update(
            {
                "code": f"COT-HIST-2026-{index:04d}",
                "contact_name": customer["full_name"],
                "contact_email": customer["email"],
                "contact_phone": customer["phone"],
                "owner_user_id": customer["profile_user_id"],
            }
        )
    for index, order in enumerate(rows["orders"], 1):
        order["code"] = f"PED-HIST-2026-{index:04d}"


def validate(rows: dict[str, list[dict]]) -> dict[str, object]:
    if (HISTORY_END - HISTORY_START).days != 274:
        raise ValueError("La extensión histórica debe cubrir 274 días previos.")
    emails = [str(row["email"]) for row in rows["customers"]]
    names = [str(row["full_name"]) for row in rows["customers"]]
    if len(emails) != len(set(emails)) or any(not email.endswith("@gmail.com") for email in emails):
        raise ValueError("Los correos Gmail controlados deben ser únicos.")
    if len(names) != len(set(names)):
        raise ValueError("Los nombres generados deben ser únicos.")
    gmail_roots = {
        f"{email.split('@', 1)[0].split('+', 1)[0]}@gmail.com" for email in emails
    }
    return {
        "scenarioCode": HISTORY_CODE,
        "window": {
            "start": HISTORY_START.date().isoformat(),
            "endInclusive": (HISTORY_END - timedelta(days=1)).date().isoformat(),
            "days": (HISTORY_END - HISTORY_START).days,
        },
        "counts": {name: len(table_rows) for name, table_rows in rows.items()},
        "gmailBases": len(gmail_roots),
        "linkedAuthProfiles": sum(row["profile_user_id"] is not None for row in rows["customers"]),
    }


def main() -> int:
    args = parse_args()
    gmails = normalize_gmails(args.gmail_base)
    settings = Settings()
    database_url = args.database_url or settings.database_url
    if not database_url:
        raise SystemExit("Configura MUEBLERIA_DATABASE_URL o usa --database-url.")
    require_safe_target(database_url, args)
    configure_history_profile()
    engine = create_engine(database_url, pool_pre_ping=True)
    table_order = (
        "customers",
        "delivery_locations",
        "quotes",
        "quote_items",
        "orders",
        "order_items",
        "order_status_events",
        "production_jobs",
        "deliveries",
        "payments",
        "expenses",
        "audit_logs",
    )
    immutable = {"order_items", "order_status_events", "payments", "expenses", "audit_logs"}
    try:
        with engine.connect() as connection:
            catalog = base.load_catalog(connection)
            all_customer_emails = tuple(
                customer_email(index, gmails) for index in range(1, CUSTOMER_COUNT + 1)
            )
            profiles = profile_ids(connection, all_customer_emails)
            rows = base.build_rows(catalog)
            make_realistic(rows, gmails, profiles)
            summary = validate(rows)
            print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
        if not args.apply:
            print("Previsualización completada; no se escribió ningún registro.", flush=True)
            return 0
        with engine.begin() as connection:
            metadata = MetaData()
            for table_name in table_order:
                table = Table(table_name, metadata, schema="app", autoload_with=connection)
                base.upsert_rows(
                    connection,
                    table,
                    rows[table_name],
                    immutable=table_name in immutable,
                )
        print(f"Historial {HISTORY_CODE} aplicado de forma idempotente.", flush=True)
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
