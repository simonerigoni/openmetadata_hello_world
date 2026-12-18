# Load the fake customers, products and orders into the Postgres shop database
#
# python -m openmetadata_hello_world.seed

import sys

from sqlalchemy import Engine, text

from openmetadata_hello_world import databases
from openmetadata_hello_world.fake_data import Shop, make_shop


def seed(engine: Engine, shop: Shop) -> None:
    """Recreate the shop tables with the fake data, so running it again gives the same tables."""
    databases.replace_tables(
        engine,
        databases.SHOP,
        {
            databases.CUSTOMERS: shop.customers,
            databases.PRODUCTS: shop.products,
            databases.ORDERS: shop.orders,
        },
    )
    analyze(engine)


def analyze(engine: Engine) -> None:
    """Update the statistics of the shop tables in Postgres.

    The profiler reads the row count from those statistics, which are missing just after the
    tables are recreated, and then shows -1 rows. Other databases, like the SQLite of the tests,
    do not need this.
    """
    if engine.dialect.name != "postgresql":
        return
    with engine.begin() as connection:
        for table in databases.SHOP.tables.values():
            connection.execute(text(f"ANALYZE {table.name}"))


def main() -> None:
    shop = make_shop()
    seed(databases.shop_engine(), shop)
    print(
        f"Seeded the shop database: {len(shop.customers)} customers, {len(shop.products)} products"
        f" and {len(shop.orders)} orders"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # A database that is down is an error message, not a traceback
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
