# The tables of the two databases and how to connect to them
#
# python -m openmetadata_hello_world.databases

from collections.abc import Mapping, Sequence
from typing import NamedTuple

from sqlalchemy import (
    URL,
    Column,
    Date,
    Engine,
    ForeignKey,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    create_engine,
)

from openmetadata_hello_world import config

# SQLAlchemy Core tables. The same definitions create the tables on Postgres, MySQL and on the
# SQLite of the tests. Columns are nullable unless they are keys, like in many real databases,
# so the data quality tests in OpenMetadata have something to check.
SHOP = MetaData()

CUSTOMERS = Table(
    "customers",
    SHOP,
    Column("customer_id", Integer, primary_key=True, autoincrement=False),
    Column("first_name", String(100)),
    Column("last_name", String(100)),
    Column("email", String(200)),
    Column("phone", String(50)),
    Column("country", String(100)),
    Column("signup_date", Date),
)

PRODUCTS = Table(
    "products",
    SHOP,
    Column("product_id", Integer, primary_key=True, autoincrement=False),
    Column("name", String(100)),
    Column("category", String(50)),
    Column("price", Numeric(10, 2)),
)

ORDERS = Table(
    "orders",
    SHOP,
    Column("order_id", Integer, primary_key=True, autoincrement=False),
    Column("customer_id", Integer, ForeignKey("customers.customer_id")),
    Column("product_id", Integer, ForeignKey("products.product_id")),
    Column("quantity", Integer),
    Column("amount", Numeric(10, 2)),
    Column("order_date", Date),
)

ANALYTICS = MetaData()

DAILY_SALES = Table(
    "daily_sales",
    ANALYTICS,
    Column("sales_date", Date, primary_key=True),
    Column("orders", Integer),
    Column("items_sold", Integer),
    Column("revenue", Numeric(12, 2)),
)

CUSTOMER_STATS = Table(
    "customer_stats",
    ANALYTICS,
    Column("customer_id", Integer, primary_key=True, autoincrement=False),
    Column("country", String(100)),
    Column("orders", Integer),
    Column("total_spent", Numeric(12, 2)),
    Column("first_order_date", Date),
    Column("last_order_date", Date),
)


def shop_url() -> URL:
    return URL.create(
        "postgresql+psycopg2",
        username=config.SHOP_DB_USER,
        password=config.SHOP_DB_PASSWORD,
        host=config.SHOP_DB_HOST,
        port=config.SHOP_DB_PORT,
        database=config.SHOP_DB_NAME,
    )


def analytics_url() -> URL:
    return URL.create(
        "mysql+pymysql",
        username=config.ANALYTICS_DB_USER,
        password=config.ANALYTICS_DB_PASSWORD,
        host=config.ANALYTICS_DB_HOST,
        port=config.ANALYTICS_DB_PORT,
        database=config.ANALYTICS_DB_NAME,
    )


def shop_engine() -> Engine:
    return create_engine(shop_url())


def analytics_engine() -> Engine:
    return create_engine(analytics_url())


def replace_tables(
    engine: Engine, metadata: MetaData, rows: Mapping[Table, Sequence[NamedTuple]]
) -> None:
    """Drop and create all the tables of `metadata`, then insert the rows, in one transaction."""
    with engine.begin() as connection:
        metadata.drop_all(connection)
        metadata.create_all(connection)
        for table, table_rows in rows.items():
            if table_rows:
                connection.execute(table.insert(), [row._asdict() for row in table_rows])


if __name__ == "__main__":
    # render_as_string hides the password by default
    print(f"shop: {shop_url().render_as_string()}")
    print(f"analytics: {analytics_url().render_as_string()}")
    for table in [*SHOP.tables.values(), *ANALYTICS.tables.values()]:
        print(f"{table.name}: {', '.join(table.columns.keys())}")
