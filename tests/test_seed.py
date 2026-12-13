"""Unit tests of the seed job, on SQLite in place of Postgres."""

import runpy

import pytest
from sqlalchemy import Engine, func, select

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
