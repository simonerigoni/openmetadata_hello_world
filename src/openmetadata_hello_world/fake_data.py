# Fake data of the shop: customers, products and orders, made with Faker
#
# python -m openmetadata_hello_world.fake_data

from datetime import date, timedelta
from decimal import Decimal
from typing import NamedTuple

from faker import Faker

from openmetadata_hello_world import config

# A short list, so the customer_stats table has a few customers per country
COUNTRIES = ["Italy", "Netherlands", "Norway", "Portugal", "Switzerland"]
# Every category with the things it sells. The product name is a colour plus one of them.
CATEGORIES = {
    "Kitchen": ["Mug", "Teapot", "Cutting Board"],
    "Office": ["Notebook", "Desk Lamp", "Pen Set"],
    "Outdoor": ["Water Bottle", "Backpack", "Umbrella"],
}
# Customers signed up during the year before the first order
FIRST_SIGNUP_DATE = date(2025, 11, 1)


class Customer(NamedTuple):
    customer_id: int
    first_name: str
    last_name: str
    email: str
    phone: str
    country: str
    signup_date: date


class Product(NamedTuple):
    product_id: int
    name: str
    category: str
    price: Decimal


class Order(NamedTuple):
    order_id: int
    customer_id: int
    product_id: int
    quantity: int
    amount: Decimal
    order_date: date


class Shop(NamedTuple):
    customers: list[Customer]
    products: list[Product]
    orders: list[Order]


def make_customers(fake: Faker, count: int) -> list[Customer]:
    customers = []
    for customer_id in range(1, count + 1):
        first_name = fake.first_name()
        last_name = fake.last_name()
        customers.append(
            Customer(
                customer_id=customer_id,
                first_name=first_name,
                last_name=last_name,
                # The id makes the address unique. example.com is reserved, so no one gets mail.
                email=f"{first_name}.{last_name}.{customer_id}@example.com".lower(),
                phone=fake.phone_number(),
                country=fake.random_element(COUNTRIES),
                signup_date=fake.date_between(FIRST_SIGNUP_DATE, config.FIRST_ORDER_DATE),
            )
        )
    return customers


def make_products(fake: Faker, count: int) -> list[Product]:
    products = []
    for product_id in range(1, count + 1):
        category = fake.random_element(list(CATEGORIES))
        thing = fake.random_element(CATEGORIES[category])
        cents = fake.random_int(min=200, max=9_900)
        products.append(
            Product(
                product_id=product_id,
                name=f"{fake.safe_color_name().title()} {thing}",
                category=category,
                # scaleb(-2) moves the point two places: 1999 cents is 19.99
                price=Decimal(cents).scaleb(-2),
            )
        )
    return products


def make_orders(
    fake: Faker, count: int, customers: list[Customer], products: list[Product]
) -> list[Order]:
    # Faker's date_between never picks the last day, so pick a day number of the month instead
    days = (config.LAST_ORDER_DATE - config.FIRST_ORDER_DATE).days + 1
    orders = []
    for order_id in range(1, count + 1):
        customer = fake.random_element(customers)
        product = fake.random_element(products)
        quantity = fake.random_int(min=1, max=5)
        orders.append(
            Order(
                order_id=order_id,
                customer_id=customer.customer_id,
                product_id=product.product_id,
                quantity=quantity,
                amount=quantity * product.price,
                order_date=config.FIRST_ORDER_DATE + timedelta(days=fake.random_int(0, days - 1)),
            )
        )
    return orders


def make_shop(
    seed: int = config.FAKE_DATA_SEED,
    customers: int = config.CUSTOMERS,
    products: int = config.PRODUCTS,
    orders: int = config.ORDERS,
) -> Shop:
    """All the shop data. The same seed always gives the same rows."""
    fake = Faker()
    fake.seed_instance(seed)
    shop_customers = make_customers(fake, customers)
    shop_products = make_products(fake, products)
    shop_orders = make_orders(fake, orders, shop_customers, shop_products)
    return Shop(shop_customers, shop_products, shop_orders)


if __name__ == "__main__":
    shop = make_shop()
    print(
        f"{len(shop.customers)} customers, {len(shop.products)} products, {len(shop.orders)} orders"
    )
    print(shop.customers[0])
    print(shop.products[0])
    print(shop.orders[0])
