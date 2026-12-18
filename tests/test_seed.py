"""Unit tests of the seed job, on SQLite in place of Postgres."""

import runpy

import pytest
from sqlalchemy import Engine, event, func, select
from sqlalchemy.exc import OperationalError

from openmetadata_hello_world import config, databases
from openmetadata_hello_world.fake_data import Shop
from openmetadata_hello_world.seed import seed


def count(engine: Engine, table) -> int:
    with engine.connect() as connection:
        return connection.execute(select(func.count()).select_from(table)).scalar_one()


def test_seed_loads_every_table(shop_engine: Engine, shop: Shop) -> None:
    seed(shop_engine, shop)
    assert count(shop_engine, databases.CUSTOMERS) == len(shop.customers)
    assert count(shop_engine, databases.PRODUCTS) == len(shop.products)
    assert count(shop_engine, databases.ORDERS) == len(shop.orders)


def test_seed_keeps_the_values(shop_engine: Engine, shop: Shop) -> None:
    seed(shop_engine, shop)
    with shop_engine.connect() as connection:
        first_order = connection.execute(
            select(databases.ORDERS).order_by(databases.ORDERS.c.order_id)
        ).first()
    assert first_order is not None
    assert tuple(first_order) == tuple(shop.orders[0])


def test_python_dash_m_seeds_the_shop_database(
    monkeypatch: pytest.MonkeyPatch, shop_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(databases, "shop_engine", lambda: shop_engine)
    runpy.run_module("openmetadata_hello_world.seed", run_name="__main__")
    assert count(shop_engine, databases.ORDERS) == config.ORDERS
    assert capsys.readouterr().out.splitlines() == [
        f"Seeded the shop database: {config.CUSTOMERS} customers, {config.PRODUCTS} products"
        f" and {config.ORDERS} orders"
    ]


def recorded_statements(engine: Engine) -> list[str]:
    """The SQL statements run on the engine from now on."""
    statements: list[str] = []

    def record(connection, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    return statements


def test_seed_updates_the_statistics_of_the_shop_tables_on_postgres(
    monkeypatch: pytest.MonkeyPatch, shop_engine: Engine, shop: Shop
) -> None:
    """The profiler reads the row count from the statistics of Postgres, which are missing just
    after the seed recreates the tables, so the seed updates them."""
    statements = recorded_statements(shop_engine)
    monkeypatch.setattr(shop_engine.dialect, "name", "postgresql")
    seed(shop_engine, shop)
    assert [s for s in statements if s.startswith("ANALYZE")] == [
        "ANALYZE customers",
        "ANALYZE products",
        "ANALYZE orders",
    ]


def test_seed_does_not_analyze_on_other_databases(shop_engine: Engine, shop: Shop) -> None:
    statements = recorded_statements(shop_engine)
    seed(shop_engine, shop)
    assert not [s for s in statements if s.startswith("ANALYZE")]


def test_python_dash_m_stops_with_a_clear_error_when_the_shop_database_is_down(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A database that is down is an error message, not a long traceback."""

    def refused() -> Engine:
        raise OperationalError("connect", None, Exception("Connection refused"))

    monkeypatch.setattr(databases, "shop_engine", refused)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("openmetadata_hello_world.seed", run_name="__main__")
    assert exit_info.value.code == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("Error: ")
    assert "Connection refused" in captured.err
    assert "Traceback" not in captured.err
