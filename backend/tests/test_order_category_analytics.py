from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

from app.api.v1.analytics import order_category_summary, orders_by_category_query


def test_category_query_counts_distinct_non_cancelled_orders():
    query = str(orders_by_category_query().compile(
        dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
    )).lower()

    assert "count(distinct(app.orders.id))" in query
    assert "app.products.category" in query
    assert "cancelled" in query
    assert "group by app.products.category" in query


def test_category_summary_returns_database_counts():
    session = MagicMock()
    session.execute.return_value.all.return_value = [("Dormitorio", 3), ("Oficina", 1)]

    result = order_category_summary(session)

    assert [(item.category, item.order_count) for item in result.data] == [
        ("Dormitorio", 3), ("Oficina", 1),
    ]
