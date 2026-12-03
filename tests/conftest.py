"""Fixtures shared by the tests. None of them needs Docker, a real database or the network."""

import pytest
from sqlalchemy import Engine, create_engine

from openmetadata_hello_world.fake_data import Shop, make_shop


@pytest.fixture(scope="session")
def shop() -> Shop:
    """A small shop, so the tests are fast and the numbers easy to check."""
    return make_shop(seed=7, customers=10, products=5, orders=40)


@pytest.fixture
def shop_engine() -> Engine:
    """An in-memory SQLite database in place of the Postgres shop database."""
    return create_engine("sqlite://")


@pytest.fixture
def analytics_engine() -> Engine:
    """An in-memory SQLite database in place of the MySQL analytics database."""
    return create_engine("sqlite://")
