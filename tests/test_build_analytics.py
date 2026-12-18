"""Unit tests of the analytics job: the pure transforms and the run on SQLite."""

import runpy
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.exc import OperationalError

from openmetadata_hello_world import databases
from openmetadata_hello_world.build_analytics import (
    CustomerStats,
    DailySales,
    build,
    customer_stats,
    daily_sales,
    read_shop,
)
from openmetadata_hello_world.fake_data import Customer, Order, Shop
from openmetadata_hello_world.seed import seed

NOV_1 = date(2026, 11, 1)
NOV_2 = date(2026, 11, 2)
ADA = Customer(1, "Ada", "Lovelace", "ada@example.com", "123", "Italy", date(2026, 1, 1))
BOB = Customer(2, "Bob", "Smith", "bob@example.com", "456", "Norway", date(2026, 1, 2))
ORDERS = [
    Order(1, customer_id=1, product_id=1, quantity=2, amount=Decimal("10.00"), order_date=NOV_2),
    Order(2, customer_id=1, product_id=2, quantity=1, amount=Decimal("5.50"), order_date=NOV_1),
    Order(3, customer_id=1, product_id=1, quantity=3, amount=Decimal("15.00"), order_date=NOV_2),
]


def test_daily_sales_has_one_row_per_day_in_date_order() -> None:
    assert daily_sales(ORDERS) == [
        DailySales(NOV_1, orders=1, items_sold=1, revenue=Decimal("5.50")),
        DailySales(NOV_2, orders=2, items_sold=5, revenue=Decimal("25.00")),
    ]


def test_daily_sales_of_no_orders_is_empty() -> None:
    assert daily_sales([]) == []


def test_customer_stats_has_every_customer_even_without_orders() -> None:
    assert customer_stats([ADA, BOB], ORDERS) == [
        CustomerStats(1, "Italy", orders=3, total_spent=Decimal("30.50"), first_order_date=NOV_1,
                      last_order_date=NOV_2),
        CustomerStats(2, "Norway", orders=0, total_spent=Decimal("0"), first_order_date=None,
                      last_order_date=None),
    ]  # fmt: skip


def test_analytics_columns_match_the_tables() -> None:
    assert list(DailySales._fields) == databases.DAILY_SALES.columns.keys()
    assert list(CustomerStats._fields) == databases.CUSTOMER_STATS.columns.keys()


def test_read_shop_gives_back_the_seeded_data(shop_engine: Engine, shop: Shop) -> None:
    seed(shop_engine, shop)
    assert read_shop(shop_engine) == shop


def test_build_writes_both_tables(
    shop_engine: Engine, analytics_engine: Engine, shop: Shop
) -> None:
    seed(shop_engine, shop)
    sales, stats = build(shop_engine, analytics_engine)
    with analytics_engine.connect() as connection:
        sales_rows = connection.execute(select(databases.DAILY_SALES)).all()
        stats_rows = connection.execute(select(databases.CUSTOMER_STATS)).all()
    assert [DailySales(*row) for row in sales_rows] == sales
    assert [CustomerStats(*row) for row in stats_rows] == stats
    # Every order is counted once in each table
    assert sum(row.orders for row in sales) == len(shop.orders)
    assert sum(row.orders for row in stats) == len(shop.orders)
    assert sum(row.revenue for row in sales) == sum(row.total_spent for row in stats)


def test_python_dash_m_builds_the_analytics_database(
    monkeypatch: pytest.MonkeyPatch,
    shop_engine: Engine,
    analytics_engine: Engine,
    capsys: pytest.CaptureFixture[str],
) -> None:
    seed(shop_engine, Shop([], [], []))
    monkeypatch.setattr(databases, "shop_engine", lambda: shop_engine)
    monkeypatch.setattr(databases, "analytics_engine", lambda: analytics_engine)
    runpy.run_module("openmetadata_hello_world.build_analytics", run_name="__main__")
    assert capsys.readouterr().out.splitlines() == [
        "Built the analytics database: 0 rows in daily_sales and 0 rows in customer_stats"
    ]


def test_python_dash_m_stops_with_a_clear_error_when_a_database_is_down(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A database that is down is an error message, not a long traceback."""

    def refused() -> Engine:
        raise OperationalError("connect", None, Exception("Connection refused"))

    monkeypatch.setattr(databases, "shop_engine", refused)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("openmetadata_hello_world.build_analytics", run_name="__main__")
    assert exit_info.value.code == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("Error: ")
    assert "Connection refused" in captured.err
    assert "Traceback" not in captured.err
