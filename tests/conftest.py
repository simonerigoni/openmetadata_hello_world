"""Fixtures shared by the tests. None of them needs Docker, a real database or the network."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine

from openmetadata_hello_world.fake_data import Shop, make_shop


@pytest.fixture(scope="session")
def shop() -> Shop:
    """A small shop, so the tests are fast and the numbers easy to check."""
    return make_shop(seed=7, customers=10, products=5, orders=40)


@pytest.fixture
def shop_engine() -> Iterator[Engine]:
    """An in-memory SQLite database in place of the Postgres shop database."""
    engine = create_engine("sqlite://")
    yield engine
    # Close the connection, so Python does not warn about an unclosed database
    engine.dispose()


@pytest.fixture
def analytics_engine() -> Iterator[Engine]:
    """An in-memory SQLite database in place of the MySQL analytics database."""
    engine = create_engine("sqlite://")
    yield engine
    # Close the connection, so Python does not warn about an unclosed database
    engine.dispose()
