# Load the fake customers, products and orders into the Postgres shop database
#
# python -m openmetadata_hello_world.seed

from sqlalchemy import Engine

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


def main() -> None:
    shop = make_shop()
    seed(databases.shop_engine(), shop)
    print(
        f"Seeded the shop database: {len(shop.customers)} customers, {len(shop.products)} products"
        f" and {len(shop.orders)} orders"
    )


if __name__ == "__main__":
    main()
