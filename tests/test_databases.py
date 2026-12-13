"""Unit tests of the table definitions and of the database connections."""

import runpy

import pytest
from sqlalchemy import Engine, select

from openmetadata_hello_world import config, databases
from openmetadata_hello_world.fake_data import Shop


def test_shop_url_points_to_postgres() -> None:
    url = databases.shop_url()
    assert url.drivername == "postgresql+psycopg2"
    assert (url.host, url.port, url.database) == (
        config.SHOP_DB_HOST,
        config.SHOP_DB_PORT,
        config.SHOP_DB_NAME,
    )
    assert url.username == config.SHOP_DB_USER


def test_analytics_url_points_to_mysql() -> None:
    url = databases.analytics_url()
    assert url.drivername == "mysql+pymysql"
    assert (url.host, url.port, url.database) == (
        config.ANALYTICS_DB_HOST,
        config.ANALYTICS_DB_PORT,
        config.ANALYTICS_DB_NAME,
    )


def test_engines_use_the_urls() -> None:
    # create_engine does not connect yet, so no database is needed
    assert databases.shop_engine().url == databases.shop_url()
    assert databases.analytics_engine().url == databases.analytics_url()


def test_table_names() -> None:
    assert list(databases.SHOP.tables) == ["customers", "products", "orders"]
    assert list(databases.ANALYTICS.tables) == ["daily_sales", "customer_stats"]


def test_columns_match_the_fake_data() -> None:
    """The named tuples and the tables have the same columns, so rows can be inserted as they are."""
    assert databases.CUSTOMERS.columns.keys() == [
        "customer_id",
        "first_name",
        "last_name",
        "email",
        "phone",
        "country",
        "signup_date",
    ]
    assert databases.PRODUCTS.columns.keys() == ["product_id", "name", "category", "price"]
    assert databases.ORDERS.columns.keys() == [
        "order_id",
        "customer_id",
        "product_id",
        "quantity",
        "amount",
        "order_date",
    ]


def test_replace_tables_creates_and_fills_the_tables(shop_engine: Engine, shop: Shop) -> None:
    databases.replace_tables(shop_engine, databases.SHOP, {databases.CUSTOMERS: shop.customers})
    with shop_engine.connect() as connection:
        rows = connection.execute(select(databases.CUSTOMERS)).all()
    assert [tuple(row) for row in rows] == [tuple(c) for c in shop.customers]


def test_replace_tables_twice_keeps_one_copy(shop_engine: Engine, shop: Shop) -> None:
    for _ in range(2):
        databases.replace_tables(shop_engine, databases.SHOP, {databases.CUSTOMERS: shop.customers})
    with shop_engine.connect() as connection:
        rows = connection.execute(select(databases.CUSTOMERS)).all()
    assert len(rows) == len(shop.customers)


def test_python_dash_m_prints_urls_without_passwords(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(config, "SHOP_DB_PASSWORD", "very-secret-shop")
    monkeypatch.setattr(config, "ANALYTICS_DB_PASSWORD", "very-secret-analytics")
    runpy.run_module("openmetadata_hello_world.databases", run_name="__main__")
    output = capsys.readouterr().out
    assert "shop: postgresql+psycopg2://" in output
    assert "analytics: mysql+pymysql://" in output
    assert "customers: customer_id, first_name" in output
    assert "very-secret" not in output
