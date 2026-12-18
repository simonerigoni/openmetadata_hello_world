# Build the MySQL analytics tables daily_sales and customer_stats from the Postgres shop tables
#
# python -m openmetadata_hello_world.build_analytics

import sys
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from sqlalchemy import Engine, Table, select

from openmetadata_hello_world import databases
from openmetadata_hello_world.fake_data import Customer, Order, Product, Shop


class DailySales(NamedTuple):
    sales_date: date
    orders: int
    items_sold: int
    revenue: Decimal


class CustomerStats(NamedTuple):
    customer_id: int
    country: str
    orders: int
    total_spent: Decimal
    first_order_date: date | None
    last_order_date: date | None


def daily_sales(orders: list[Order]) -> list[DailySales]:
    """One row per day with orders, in date order."""
    orders_by_day: dict[date, list[Order]] = defaultdict(list)
    for order in orders:
        orders_by_day[order.order_date].append(order)
    return [
        DailySales(
            sales_date=day,
            orders=len(day_orders),
            items_sold=sum(order.quantity for order in day_orders),
            revenue=sum((order.amount for order in day_orders), Decimal("0")),
        )
        for day, day_orders in sorted(orders_by_day.items())
    ]


def customer_stats(customers: list[Customer], orders: list[Order]) -> list[CustomerStats]:
    """One row per customer, also for the ones that never ordered, in customer order."""
    orders_by_customer: dict[int, list[Order]] = defaultdict(list)
    for order in orders:
        orders_by_customer[order.customer_id].append(order)
    stats = []
    for customer in customers:
        customer_orders = orders_by_customer[customer.customer_id]
        order_dates = [order.order_date for order in customer_orders]
        stats.append(
            CustomerStats(
                customer_id=customer.customer_id,
                country=customer.country,
                orders=len(customer_orders),
                total_spent=sum((order.amount for order in customer_orders), Decimal("0")),
                first_order_date=min(order_dates, default=None),
                last_order_date=max(order_dates, default=None),
            )
        )
    return stats


def _read_table(engine: Engine, table: Table, row_type: type) -> list:
    """All the rows of a table, ordered by its key, as named tuples of `row_type`."""
    key = table.primary_key.columns.values()[0]
    with engine.connect() as connection:
        rows = connection.execute(select(table).order_by(key)).all()
    return [row_type(*row) for row in rows]


def read_shop(engine: Engine) -> Shop:
    return Shop(
        customers=_read_table(engine, databases.CUSTOMERS, Customer),
        products=_read_table(engine, databases.PRODUCTS, Product),
        orders=_read_table(engine, databases.ORDERS, Order),
    )


def build(
    shop_engine: Engine, analytics_engine: Engine
) -> tuple[list[DailySales], list[CustomerStats]]:
    """Read the shop, compute both tables in Python and replace them in the analytics database.

    The shop is small, so plain Python is simpler than SQL across two different databases.
    """
    shop = read_shop(shop_engine)
    sales = daily_sales(shop.orders)
    stats = customer_stats(shop.customers, shop.orders)
    databases.replace_tables(
        analytics_engine,
        databases.ANALYTICS,
        {databases.DAILY_SALES: sales, databases.CUSTOMER_STATS: stats},
    )
    return sales, stats


def main() -> None:
    sales, stats = build(databases.shop_engine(), databases.analytics_engine())
    print(
        f"Built the analytics database: {len(sales)} rows in daily_sales"
        f" and {len(stats)} rows in customer_stats"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # A database that is down is an error message, not a traceback
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
