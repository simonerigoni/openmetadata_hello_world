"""Unit tests of the fake data, no database needed."""

import runpy
from datetime import date
from decimal import Decimal

import pytest

from openmetadata_hello_world import config
from openmetadata_hello_world.fake_data import COUNTRIES, Shop, make_shop


def test_sizes(shop: Shop) -> None:
    assert (len(shop.customers), len(shop.products), len(shop.orders)) == (10, 5, 40)


def test_same_seed_gives_same_data(shop: Shop) -> None:
    assert make_shop(seed=7, customers=10, products=5, orders=40) == shop


def test_other_seed_gives_other_data(shop: Shop) -> None:
    assert make_shop(seed=8, customers=10, products=5, orders=40) != shop


def test_ids_start_at_one_and_are_unique(shop: Shop) -> None:
    assert [c.customer_id for c in shop.customers] == list(range(1, 11))
    assert [p.product_id for p in shop.products] == list(range(1, 6))
    assert [o.order_id for o in shop.orders] == list(range(1, 41))


def test_customers_look_real(shop: Shop) -> None:
    emails = [c.email for c in shop.customers]
    assert len(set(emails)) == len(emails)
    for customer in shop.customers:
        # example.com is reserved for examples, so no real address is ever generated
        assert customer.email.endswith("@example.com")
        assert customer.first_name and customer.last_name and customer.phone
        assert customer.country in COUNTRIES
        assert customer.signup_date < config.FIRST_ORDER_DATE


def test_products_have_a_positive_price(shop: Shop) -> None:
    for product in shop.products:
        assert product.name and product.category
        assert product.price > 0
        assert product.price == product.price.quantize(Decimal("0.01"))


def test_orders_point_to_existing_rows_and_amount_is_quantity_times_price(shop: Shop) -> None:
    prices = {p.product_id: p.price for p in shop.products}
    customer_ids = {c.customer_id for c in shop.customers}
    for order in shop.orders:
        assert order.customer_id in customer_ids
        assert 1 <= order.quantity <= 5
        assert order.amount == order.quantity * prices[order.product_id]
        assert date(2026, 11, 1) <= order.order_date <= date(2026, 11, 30)


def test_python_dash_m_prints_a_sample(capsys: pytest.CaptureFixture[str]) -> None:
    runpy.run_module("openmetadata_hello_world.fake_data", run_name="__main__")
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == (
        f"{config.CUSTOMERS} customers, {config.PRODUCTS} products, {config.ORDERS} orders"
    )
    assert lines[1].startswith("Customer(customer_id=1,")
    assert lines[2].startswith("Product(product_id=1,")
    assert lines[3].startswith("Order(order_id=1,")


def test_orders_cover_the_first_and_the_last_day() -> None:
    """With the default 500 orders every day of the month has orders, the last one too."""
    order_dates = {order.order_date for order in make_shop().orders}
    days = (config.LAST_ORDER_DATE - config.FIRST_ORDER_DATE).days + 1
    assert len(order_dates) == days
    assert max(order_dates) == config.LAST_ORDER_DATE
