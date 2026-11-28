from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from random import Random
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import MetaData, Table, create_engine, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.config import Settings

SEED = 20261128
SCENARIO_CODE = "SCENARIO-90D-2026"
DATA_LABEL = "Datos de prueba"
WINDOW_START = datetime(2026, 8, 31, tzinfo=UTC)
WINDOW_END = datetime(2026, 11, 29, tzinfo=UTC)
NAMESPACE = uuid5(NAMESPACE_URL, "muebleria-ivan/scenario-90d/v1")
CUSTOMER_COUNT = 24
QUOTE_COUNT = 60
ORDER_STAGES = (
    "confirmed",
    "materials_pending",
    "cutting",
    "assembly",
    "finishing",
    "ready",
    "delivered",
    "installed",
)
PRODUCTION_STAGES = ("materials_pending", "cutting", "assembly", "finishing")
METHODS = ("bank_transfer", "cash", "card", "other")
DISTRICTS = (
    ("Los Olivos", -11.9680, -77.0740),
    ("San Martín de Porres", -12.0060, -77.0920),
    ("Comas", -11.9340, -77.0450),
    ("Independencia", -11.9910, -77.0510),
    ("Puente Piedra", -11.8650, -77.0760),
    ("Carabayllo", -11.8900, -77.0270),
)
FIRST_NAMES = (
    "Ariana",
    "Bruno",
    "Camila",
    "Diego",
    "Elena",
    "Fabio",
    "Gabriela",
    "Hugo",
    "Inés",
    "Javier",
    "Karina",
    "Luis",
)
LAST_NAMES = (
    "Campos",
    "Flores",
    "García",
    "Huamán",
    "López",
    "Mendoza",
    "Paredes",
    "Quispe",
    "Ramos",
    "Salazar",
    "Torres",
    "Vega",
)


def stable_id(kind: str, value: object) -> UUID:
    return uuid5(NAMESPACE, f"{kind}:{value}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Previsualiza o carga el escenario transaccional sintético de 90 días."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="Solo valida y muestra conteos.")
    mode.add_argument("--apply", action="store_true", help="Escribe de forma idempotente.")
    parser.add_argument("--database-url", help="Sobrescribe MUEBLERIA_DATABASE_URL.")
    parser.add_argument(
        "--target",
        choices=("local", "isolated"),
        help="Destino obligatorio con --apply.",
    )
    parser.add_argument(
        "--confirm-database",
        help="Nombre exacto de la base; obligatorio para un destino isolated.",
    )
    return parser.parse_args()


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


def load_catalog(connection) -> dict[str, list[dict]]:
    products = list(
        connection.execute(
            text(
                """
                select id, slug::text, name, category, base_price_minor,
                       min_production_days, max_production_days,
                       min_width_mm, max_width_mm, min_height_mm, max_height_mm,
                       min_depth_mm, max_depth_mm
                from app.products where active order by slug
                """
            )
        ).mappings()
    )
    materials = list(
        connection.execute(
            text("select id, code::text, name from app.materials where active order by code")
        ).mappings()
    )
    finishes = list(
        connection.execute(
            text("select id, code::text, name from app.finishes where active order by code")
        ).mappings()
    )
    if not products or not materials or not finishes:
        raise SystemExit("El destino requiere catálogo, materiales y acabados activos.")
    return {"products": products, "materials": materials, "finishes": finishes}


def operation_days() -> list[datetime]:
    closed = {
        datetime(2026, 9, 8).date(),
        datetime(2026, 10, 19).date(),
        datetime(2026, 11, 16).date(),
    }
    days: list[datetime] = []
    current = WINDOW_START
    while current < WINDOW_END:
        if current.weekday() != 6 and current.date() not in closed:
            days.append(current)
        current += timedelta(days=1)
    return days


def target_status(created_at: datetime, index: int) -> str:
    age = (WINDOW_END - created_at).days
    if index % 19 == 0:
        return "cancelled"
    if age >= 38:
        return "installed" if index % 4 else "delivered"
    if age >= 27:
        return "ready" if index % 3 else "finishing"
    if age >= 18:
        return "assembly"
    if age >= 10:
        return "cutting"
    return "materials_pending" if index % 2 else "confirmed"


def add_origin_audits(rows: dict[str, list[dict]]) -> None:
    audits: list[dict] = []
    for table_name, table_rows in list(rows.items()):
        if table_name == "audit_logs":
            continue
        for row in table_rows:
            entity_id = row.get("id")
            if entity_id is None:
                continue
            created_at = row.get("created_at", WINDOW_START)
            audits.append(
                {
                    "id": stable_id("origin-audit", f"{table_name}:{entity_id}"),
                    "actor_user_id": None,
                    "action": "scenario.synthetic_record_created",
                    "entity_type": table_name,
                    "entity_id": entity_id,
                    "old_values": {},
                    "new_values": {
                        "dataOrigin": "synthetic",
                        "dataLabel": DATA_LABEL,
                        "scenarioCode": SCENARIO_CODE,
                        "seed": SEED,
                    },
                    "request_id": stable_id("origin-request", f"{table_name}:{entity_id}"),
                    "ip_hash": "scenario.local",
                    "created_at": created_at,
                }
            )
    rows["audit_logs"].extend(audits)


def build_rows(catalog: dict[str, list[dict]]) -> dict[str, list[dict]]:
    rng = Random(SEED)
    rows: dict[str, list[dict]] = defaultdict(list)
    products = catalog["products"]
    materials = catalog["materials"]
    finishes = catalog["finishes"]
    days = operation_days()
    customers: list[dict] = []
    locations: list[dict] = []

    for index in range(1, CUSTOMER_COUNT + 1):
        district, latitude, longitude = DISTRICTS[(index * 5) % len(DISTRICTS)]
        customer_id = stable_id("customer", index)
        created_at = WINDOW_START + timedelta(days=(index - 1) % 12, hours=14)
        full_name = (
            f"{FIRST_NAMES[index % len(FIRST_NAMES)]} {LAST_NAMES[(index * 7) % len(LAST_NAMES)]}"
        )
        customer = {
            "id": customer_id,
            "profile_user_id": None,
            "full_name": full_name,
            "email": f"cliente.escenario.{index:03d}@muebleria-ivan.test",
            "phone": f"+51 900 900 {index:03d}",
            "document_number": f"SYN{index:05d}",
            "address": f"Calle Escenario {100 + index}, {district}",
            "district": district,
            "notes": f"[{SCENARIO_CODE}] {DATA_LABEL}; contacto enteramente ficticio.",
            "created_at": created_at,
            "updated_at": created_at,
        }
        location = {
            "id": stable_id("location", index),
            "customer_id": customer_id,
            "label": "Dirección sintética",
            "address": customer["address"],
            "district": district,
            "reference": f"Referencia ficticia {index:03d} [{SCENARIO_CODE}]",
            "latitude": Decimal(str(latitude + (index % 4) * 0.0007)),
            "longitude": Decimal(str(longitude - (index % 3) * 0.0008)),
            "created_at": created_at,
            "updated_at": created_at,
        }
        customers.append(customer)
        locations.append(location)
    rows["customers"] = customers
    rows["delivery_locations"] = locations
    locations_by_customer = {row["customer_id"]: row for row in locations}

    converted_number = 0
    for index in range(1, QUOTE_COUNT + 1):
        quote_day = days[(index * 7 + index // 5) % len(days)]
        customer = customers[(index * 11 + rng.randrange(CUSTOMER_COUNT)) % CUSTOMER_COUNT]
        created_at = max(
            quote_day + timedelta(hours=13 + index % 5, minutes=(index * 11) % 60),
            customer["created_at"] + timedelta(hours=1),
        )
        product = products[(index * 13 + rng.randrange(len(products))) % len(products)]
        material = materials[(index * 3) % len(materials)]
        finish = finishes[(index * 5) % len(finishes)]
        width = round(rng.randint(product["min_width_mm"], product["max_width_mm"]) / 10) * 10
        height = round(rng.randint(product["min_height_mm"], product["max_height_mm"]) / 10) * 10
        depth = round(rng.randint(product["min_depth_mm"], product["max_depth_mm"]) / 10) * 10
        width = min(product["max_width_mm"], max(product["min_width_mm"], width))
        height = min(product["max_height_mm"], max(product["min_height_mm"], height))
        depth = min(product["max_depth_mm"], max(product["min_depth_mm"], depth))
        quantity = 2 if index % 10 == 0 else 1
        line_total = int(product["base_price_minor"] * (0.92 + (index % 7) * 0.035)) * quantity
        adjustment = -line_total // 20 if index % 9 == 0 else (8_000 if index % 7 == 0 else 0)
        total = line_total + adjustment
        if index % 10 in {0, 1, 2, 3, 4, 5}:
            quote_status = "converted"
        elif index % 10 == 6:
            quote_status = "expired"
        elif index % 10 == 7:
            quote_status = "rejected"
        elif index % 10 == 8:
            quote_status = "reviewing"
        else:
            quote_status = "approved"
        quote_id = stable_id("quote", index)
        quote_item_id = stable_id("quote-item", index)
        rows["quotes"].append(
            {
                "id": quote_id,
                "code": f"COT-SYN-2026-{index:04d}",
                "customer_id": customer["id"],
                "owner_user_id": None,
                "contact_name": customer["full_name"],
                "contact_email": customer["email"],
                "contact_phone": customer["phone"],
                "status": quote_status,
                "currency": "PEN",
                "subtotal_minor": line_total,
                "adjustments_minor": adjustment,
                "total_minor": total,
                "deposit_minor": total // 2,
                "expires_at": created_at + timedelta(days=7),
                "version": 2 if quote_status in {"converted", "rejected", "expired"} else 1,
                "created_at": created_at,
                "updated_at": min(
                    created_at + timedelta(days=2), WINDOW_END - timedelta(minutes=1)
                ),
            }
        )
        origin = {
            "dataOrigin": "synthetic",
            "dataLabel": DATA_LABEL,
            "scenarioCode": SCENARIO_CODE,
        }
        selected_material = {
            "id": str(material["id"]),
            "code": material["code"],
            "name": material["name"],
            "adjustmentMinor": 0,
        }
        selected_finish = {
            "id": str(finish["id"]),
            "code": finish["code"],
            "name": finish["name"],
            "adjustmentMinor": 0,
        }
        unit_total = line_total // quantity
        rows["quote_items"].append(
            {
                "id": quote_item_id,
                "quote_id": quote_id,
                "product_id": product["id"],
                "quantity": quantity,
                "width_mm": width,
                "height_mm": height,
                "depth_mm": depth,
                "material_id": material["id"],
                "finish_id": finish["id"],
                "accessories": [],
                "configuration": {
                    "material": material["name"],
                    "finish": finish["name"],
                    **origin,
                },
                "product_name_snapshot": product["name"],
                "base_price_minor": product["base_price_minor"],
                "calculation_breakdown": {
                    "pricing": {
                        "referenceBaseMinor": product["base_price_minor"],
                        "sizeAdjustedBaseMinor": unit_total,
                        "materialMinor": 0,
                        "finishMinor": 0,
                        "accessoriesMinor": 0,
                        "rulesMinor": 0,
                        "unitTotalMinor": unit_total,
                    },
                    "material": selected_material,
                    "finish": selected_finish,
                    "appliedRules": [],
                    **origin,
                },
                "line_total_minor": line_total,
                "created_at": created_at,
                "updated_at": created_at,
            }
        )
        if quote_status != "converted":
            continue

        converted_number += 1
        order_id = stable_id("order", index)
        order_created = min(created_at + timedelta(days=1), WINDOW_END - timedelta(days=1))
        status = target_status(order_created, index)
        if status == "cancelled":
            sequence = ("confirmed", "cancelled")
        else:
            sequence = ORDER_STAGES[: ORDER_STAGES.index(status) + 1]
        status_times: dict[str, datetime] = {}
        available_days = max(1, (WINDOW_END - order_created).days - 1)
        for position, stage in enumerate(sequence):
            occurred_at = order_created + timedelta(
                days=min(available_days, position * max(2, available_days // max(1, len(sequence))))
            )
            occurred_at = min(occurred_at, WINDOW_END - timedelta(hours=2))
            status_times[stage] = occurred_at
            rows["order_status_events"].append(
                {
                    "id": stable_id("status-event", f"{index}:{position}"),
                    "order_id": order_id,
                    "previous_status": sequence[position - 1] if position else None,
                    "new_status": stage,
                    "actor_user_id": None,
                    "note": f"[{SCENARIO_CODE}] Etapa sintética: {stage}",
                    "occurred_at": occurred_at,
                }
            )

        payments: list[dict] = []
        if status != "cancelled":
            deposit = total // 2
            deposit_time = min(order_created + timedelta(days=1), WINDOW_END - timedelta(hours=3))
            original_id = stable_id("payment", f"{index}:deposit")
            reversed_deposit = index % 13 == 0
            payments.append(
                {
                    "id": original_id,
                    "order_id": order_id,
                    "amount_minor": deposit,
                    "currency": "PEN",
                    "method": METHODS[index % len(METHODS)],
                    "reference": f"{SCENARIO_CODE}-PAGO-{index:04d}-A",
                    "paid_at": deposit_time,
                    "status": "voided" if reversed_deposit else "recorded",
                    "actor_user_id": None,
                    "voucher_asset_id": None,
                    "idempotency_key": f"{SCENARIO_CODE.lower()}:{index}:deposit",
                    "reverses_payment_id": None,
                    "created_at": deposit_time,
                }
            )
            if reversed_deposit:
                reversal_time = deposit_time + timedelta(hours=2)
                payments.extend(
                    [
                        {
                            "id": stable_id("payment", f"{index}:reversal"),
                            "order_id": order_id,
                            "amount_minor": deposit,
                            "currency": "PEN",
                            "method": METHODS[index % len(METHODS)],
                            "reference": f"{SCENARIO_CODE}-REV-{index:04d}",
                            "paid_at": reversal_time,
                            "status": "recorded",
                            "actor_user_id": None,
                            "voucher_asset_id": None,
                            "idempotency_key": f"{SCENARIO_CODE.lower()}:{index}:reversal",
                            "reverses_payment_id": original_id,
                            "created_at": reversal_time,
                        },
                        {
                            "id": stable_id("payment", f"{index}:replacement"),
                            "order_id": order_id,
                            "amount_minor": deposit,
                            "currency": "PEN",
                            "method": "bank_transfer",
                            "reference": f"{SCENARIO_CODE}-REEMPLAZO-{index:04d}",
                            "paid_at": reversal_time + timedelta(hours=1),
                            "status": "recorded",
                            "actor_user_id": None,
                            "voucher_asset_id": None,
                            "idempotency_key": f"{SCENARIO_CODE.lower()}:{index}:replacement",
                            "reverses_payment_id": None,
                            "created_at": reversal_time + timedelta(hours=1),
                        },
                    ]
                )
            if status in {"delivered", "installed"} or (status == "ready" and index % 3 != 0):
                balance_time = status_times.get("ready", WINDOW_END - timedelta(days=1))
                balance_time = min(
                    balance_time + timedelta(hours=1), WINDOW_END - timedelta(hours=1)
                )
                payments.append(
                    {
                        "id": stable_id("payment", f"{index}:balance"),
                        "order_id": order_id,
                        "amount_minor": total - deposit,
                        "currency": "PEN",
                        "method": METHODS[(index + 1) % len(METHODS)],
                        "reference": f"{SCENARIO_CODE}-PAGO-{index:04d}-S",
                        "paid_at": balance_time,
                        "status": "recorded",
                        "actor_user_id": None,
                        "voucher_asset_id": None,
                        "idempotency_key": f"{SCENARIO_CODE.lower()}:{index}:balance",
                        "reverses_payment_id": None,
                        "created_at": balance_time,
                    }
                )
        rows["payments"].extend(payments)
        paid_minor = sum(
            payment["amount_minor"]
            for payment in payments
            if payment["status"] == "recorded" and payment["reverses_payment_id"] is None
        )
        location = locations_by_customer[customer["id"]]
        delivered_at = status_times.get("delivered")
        installed_at = status_times.get("installed")
        promised_days = min(product["max_production_days"] + 5, 13 + index % 9)
        rows["orders"].append(
            {
                "id": order_id,
                "code": f"PED-SYN-2026-{converted_number:04d}",
                "quote_id": quote_id,
                "customer_id": customer["id"],
                "status": status,
                "currency": "PEN",
                "total_minor": total,
                "deposit_required_minor": total // 2,
                "paid_minor": paid_minor,
                "version": len(sequence),
                "promised_date": (order_created + timedelta(days=promised_days)).date(),
                "delivered_at": delivered_at,
                "installed_at": installed_at,
                "delivery_address_snapshot": {
                    "label": location["label"],
                    "address": location["address"],
                    "district": location["district"],
                    "reference": location["reference"],
                    **origin,
                },
                "created_at": order_created,
                "updated_at": status_times[sequence[-1]],
            }
        )
        rows["order_items"].append(
            {
                "id": stable_id("order-item", index),
                "order_id": order_id,
                "source_quote_item_id": quote_item_id,
                "product_id": product["id"],
                "product_name_snapshot": product["name"],
                "quantity": quantity,
                "width_mm": width,
                "height_mm": height,
                "depth_mm": depth,
                "configuration_snapshot": {
                    "material": material["name"],
                    "finish": finish["name"],
                    **origin,
                },
                "unit_price_minor": line_total // quantity,
                "line_total_minor": line_total,
                "created_at": order_created,
            }
        )
        complexity = Decimal(str(round(1.2 + (index % 8) * 0.21 + quantity * 0.18, 3)))
        for position, stage in enumerate(PRODUCTION_STAGES):
            planned_start = order_created + timedelta(days=1 + position * 3)
            estimated_hours = Decimal(str(round(5.5 + float(complexity) * (1.5 + position), 2)))
            reached = stage in status_times
            actual_start = status_times.get(stage) if reached else None
            actual_hours = (
                Decimal(str(round(float(estimated_hours) * (0.92 + (index % 5) * 0.04), 2)))
                if reached and status != stage
                else None
            )
            rows["production_jobs"].append(
                {
                    "id": stable_id("production-job", f"{index}:{stage}"),
                    "order_id": order_id,
                    "stage": stage,
                    "priority": 50 + (index * 9 + position * 5) % 51,
                    "complexity": complexity,
                    "estimated_hours": estimated_hours,
                    "actual_hours": actual_hours,
                    "planned_start_at": planned_start,
                    "planned_end_at": planned_start + timedelta(hours=float(estimated_hours)),
                    "actual_start_at": actual_start,
                    "actual_end_at": (
                        actual_start + timedelta(hours=float(actual_hours))
                        if actual_start and actual_hours is not None
                        else None
                    ),
                    "created_at": order_created,
                    "updated_at": min(
                        WINDOW_END - timedelta(minutes=1), actual_start or order_created
                    ),
                }
            )
        if status in {"ready", "delivered", "installed"}:
            delivery_time = delivered_at or min(
                datetime.combine(
                    (order_created + timedelta(days=promised_days)).date(),
                    datetime.min.time(),
                    tzinfo=UTC,
                ).replace(hour=14),
                WINDOW_END - timedelta(hours=5),
            )
            rows["deliveries"].append(
                {
                    "id": stable_id("delivery", index),
                    "order_id": order_id,
                    "delivery_location_id": location["id"],
                    "window_start_at": delivery_time,
                    "window_end_at": delivery_time + timedelta(hours=4),
                    "sequence": 1 + index % 5,
                    "estimated_distance_m": 4_000 + (index * 1_371) % 24_000,
                    "status": "delivered" if delivered_at else "scheduled",
                    "created_at": order_created,
                    "updated_at": delivered_at or order_created,
                }
            )

    expense_categories = (
        "materials",
        "labor",
        "rent_services",
        "delivery",
        "maintenance",
        "other",
    )
    expense_descriptions = {
        "materials": "Compra de melamina, MDF y herrajes",
        "labor": "Pago de mano de obra del taller",
        "rent_services": "Alquiler y servicios del taller",
        "delivery": "Transporte y entrega de pedidos",
        "maintenance": "Mantenimiento de herramientas y equipos",
        "other": "Insumos de acabado y embalaje",
    }
    for index in range(1, 31):
        paid_at = days[min(len(days) - 1, index * 2)] + timedelta(hours=16)
        amount = 8_500 + (index * 13_700) % 165_000
        original_id = stable_id("expense", index)
        reversed_expense = index in {11, 23}
        category = expense_categories[index % len(expense_categories)]
        rows["expenses"].append(
            {
                "id": original_id,
                "category": category,
                "description": expense_descriptions[category],
                "amount_minor": amount,
                "currency": "PEN",
                "method": METHODS[index % len(METHODS)],
                "reference": f"{SCENARIO_CODE}-GASTO-{index:03d}",
                "paid_at": paid_at,
                "status": "voided" if reversed_expense else "recorded",
                "actor_user_id": None,
                "idempotency_key": f"{SCENARIO_CODE.lower()}:expense:{index}",
                "reverses_expense_id": None,
                "created_at": paid_at,
            }
        )
        if reversed_expense:
            reversal_time = paid_at + timedelta(hours=1)
            rows["expenses"].append(
                {
                    "id": stable_id("expense-reversal", index),
                    "category": category,
                    "description": f"Reversión: {expense_descriptions[category]}",
                    "amount_minor": amount,
                    "currency": "PEN",
                    "method": METHODS[index % len(METHODS)],
                    "reference": f"{SCENARIO_CODE}-REV-GASTO-{index:03d}",
                    "paid_at": reversal_time,
                    "status": "recorded",
                    "actor_user_id": None,
                    "idempotency_key": f"{SCENARIO_CODE.lower()}:expense-reversal:{index}",
                    "reverses_expense_id": original_id,
                    "created_at": reversal_time,
                }
            )

    add_origin_audits(rows)
    return rows


def validate(rows: dict[str, list[dict]]) -> dict[str, object]:
    if (WINDOW_END - WINDOW_START).days != 90:
        raise ValueError("La ventana debe medir exactamente 90 días.")
    ids_by_table: dict[str, set[UUID]] = {}
    for table_name, table_rows in rows.items():
        ids = [row["id"] for row in table_rows]
        if len(ids) != len(set(ids)):
            raise ValueError(f"IDs duplicados en {table_name}.")
        ids_by_table[table_name] = set(ids)
    for customer in rows["customers"]:
        if not str(customer["email"]).endswith(".test"):
            raise ValueError("Todos los correos del escenario deben usar .test.")
    quote_ids = ids_by_table["quotes"]
    order_ids = ids_by_table["orders"]
    if any(item["quote_id"] not in quote_ids for item in rows["quote_items"]):
        raise ValueError("Hay artículos sin cotización.")
    if any(item["order_id"] not in order_ids for item in rows["order_items"]):
        raise ValueError("Hay artículos sin pedido.")
    if any(event["order_id"] not in order_ids for event in rows["order_status_events"]):
        raise ValueError("Hay eventos sin pedido.")
    payments_by_order: dict[UUID, list[dict]] = defaultdict(list)
    for payment in rows["payments"]:
        payments_by_order[payment["order_id"]].append(payment)
    for order in rows["orders"]:
        net = sum(
            payment["amount_minor"]
            for payment in payments_by_order[order["id"]]
            if payment["status"] == "recorded" and payment["reverses_payment_id"] is None
        )
        if net != order["paid_minor"] or net > order["total_minor"]:
            raise ValueError(f"Saldo incoherente en {order['code']}.")
        if order["deposit_required_minor"] != order["total_minor"] // 2:
            raise ValueError(f"Anticipo distinto de 50% en {order['code']}.")
    events_by_order: dict[UUID, list[datetime]] = defaultdict(list)
    for event in rows["order_status_events"]:
        events_by_order[event["order_id"]].append(event["occurred_at"])
    if any(times != sorted(times) for times in events_by_order.values()):
        raise ValueError("La cronología de estados no es creciente.")
    payment_reversals = sum(
        payment["reverses_payment_id"] is not None for payment in rows["payments"]
    )
    expense_reversals = sum(
        expense["reverses_expense_id"] is not None for expense in rows["expenses"]
    )
    income_minor = sum(
        payment["amount_minor"]
        for payment in rows["payments"]
        if payment["status"] == "recorded" and payment["reverses_payment_id"] is None
    )
    expense_minor = sum(
        expense["amount_minor"]
        for expense in rows["expenses"]
        if expense["status"] == "recorded" and expense["reverses_expense_id"] is None
    )
    return {
        "scenarioCode": SCENARIO_CODE,
        "dataLabel": DATA_LABEL,
        "seed": SEED,
        "window": {
            "start": WINDOW_START.date().isoformat(),
            "endInclusive": (WINDOW_END - timedelta(days=1)).date().isoformat(),
            "days": 90,
        },
        "counts": {name: len(table_rows) for name, table_rows in rows.items()},
        "paymentReversals": payment_reversals,
        "expenseReversals": expense_reversals,
        "incomeMinor": income_minor,
        "expenseMinor": expense_minor,
        "cashResultMinor": income_minor - expense_minor,
        "operationDays": len(operation_days()),
        "closedDays": 90 - len(operation_days()),
    }


def upsert_rows(connection, table: Table, rows: list[dict], *, immutable: bool) -> None:
    for offset in range(0, len(rows), 300):
        chunk = rows[offset : offset + 300]
        if not chunk:
            continue
        statement = pg_insert(table).values(chunk)
        if immutable:
            statement = statement.on_conflict_do_nothing(index_elements=[table.c.id])
        else:
            mutable = {
                key: statement.excluded[key] for key in chunk[0] if key != "id" and key in table.c
            }
            statement = statement.on_conflict_do_update(index_elements=[table.c.id], set_=mutable)
        connection.execute(statement)


def main() -> int:
    args = parse_args()
    settings = Settings()
    database_url = args.database_url or settings.database_url
    if not database_url:
        raise SystemExit("Configura MUEBLERIA_DATABASE_URL o usa --database-url.")
    require_safe_target(database_url, args)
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
            catalog = load_catalog(connection)
            rows = build_rows(catalog)
            summary = validate(rows)
            print(json.dumps(summary, ensure_ascii=False, indent=2, default=str), flush=True)
        if not args.apply:
            print("Previsualización completada; no se escribió ningún registro.", flush=True)
            return 0
        with engine.begin() as connection:
            metadata = MetaData()
            for table_name in table_order:
                table = Table(table_name, metadata, schema="app", autoload_with=connection)
                upsert_rows(
                    connection,
                    table,
                    rows[table_name],
                    immutable=table_name in immutable,
                )
        print(f"Escenario {SCENARIO_CODE} aplicado de forma idempotente.", flush=True)
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
