# Config
#
# python -m openmetadata_hello_world.config
"""The settings of the project.

The login info (the users and passwords of the two databases and the OpenMetadata admin login)
comes from .env, which docker compose reads too. .env is required unless ENV is set: copy
.env.example to .env. The other settings are constants here. When ENV is set, like ENV=github in
CI, .env is not read, and the login info comes from the environment, which CI sets.
"""

import os
from datetime import date
from pathlib import Path

PROJECT_NAME = "openmetadata_hello_world"

# Paths. The package lives in src/openmetadata_hello_world, the repository root is two levels up.
ROOT = Path(__file__).resolve().parents[2]


def _load_local_settings():
    """
    Load the local settings
    """
    from dotenv import load_dotenv

    env_path = ROOT / ".env"

    if env_path.is_file():
        # override=False: the shell environment wins over .env.
        load_dotenv(env_path, override=False)
    else:
        raise Exception(
            "Error: .env was not found in the project folder, copy .env.example to .env"
        )


if not os.getenv("ENV"):
    _load_local_settings()
else:
    pass

ENV = os.getenv("ENV")

# The Postgres "shop" database. Port 5433 because the Postgres of OpenMetadata uses 5432.
SHOP_DB_HOST = "localhost"
SHOP_DB_PORT = 5433
SHOP_DB_NAME = "shop"
SHOP_DB_USER = os.getenv("SHOP_DB_USER")
SHOP_DB_PASSWORD = os.getenv("SHOP_DB_PASSWORD")

# The MySQL "analytics" database.
ANALYTICS_DB_HOST = "localhost"
ANALYTICS_DB_PORT = 3306
ANALYTICS_DB_NAME = "analytics"
ANALYTICS_DB_USER = os.getenv("ANALYTICS_DB_USER")
ANALYTICS_DB_PASSWORD = os.getenv("ANALYTICS_DB_PASSWORD")
# Only used by Docker Compose for the MySQL container
ANALYTICS_DB_ROOT_PASSWORD = os.getenv("ANALYTICS_DB_ROOT_PASSWORD")

# The OpenMetadata server and its default admin, see docker/openmetadata.
OPENMETADATA_URL = "http://localhost:8585"
OPENMETADATA_ADMIN_EMAIL = os.getenv("OPENMETADATA_ADMIN_EMAIL")
OPENMETADATA_ADMIN_PASSWORD = os.getenv("OPENMETADATA_ADMIN_PASSWORD")

# The fake data. A fixed seed gives the same rows on every run, so the README stays true.
FAKE_DATA_SEED = 42
CUSTOMERS = 50
PRODUCTS = 20
ORDERS = 500
FIRST_ORDER_DATE = date(2026, 11, 1)
LAST_ORDER_DATE = date(2026, 11, 30)

if __name__ == "__main__":
    print("Config")
    print(f"{PROJECT_NAME = }")
    print(f"{ROOT = }")
    print(f"{ENV = }")
    print(f"{SHOP_DB_HOST = }")
    print(f"{SHOP_DB_PORT = }")
    print(f"{SHOP_DB_NAME = }")
    print(f"{SHOP_DB_USER = }")
    print(f"{ANALYTICS_DB_HOST = }")
    print(f"{ANALYTICS_DB_PORT = }")
    print(f"{ANALYTICS_DB_NAME = }")
    print(f"{ANALYTICS_DB_USER = }")
    print(f"{OPENMETADATA_URL = }")
    print(f"{OPENMETADATA_ADMIN_EMAIL = }")
    print(f"{FAKE_DATA_SEED = }")
    print(f"{CUSTOMERS = }")
    print(f"{PRODUCTS = }")
    print(f"{ORDERS = }")
    print(f"{FIRST_ORDER_DATE = }")
    print(f"{LAST_ORDER_DATE = }")
    # Never print the passwords, only whether they are set
    print(f"SHOP_DB_PASSWORD is set = {bool(SHOP_DB_PASSWORD)}")
    print(f"ANALYTICS_DB_PASSWORD is set = {bool(ANALYTICS_DB_PASSWORD)}")
    print(f"ANALYTICS_DB_ROOT_PASSWORD is set = {bool(ANALYTICS_DB_ROOT_PASSWORD)}")
    print(f"OPENMETADATA_ADMIN_PASSWORD is set = {bool(OPENMETADATA_ADMIN_PASSWORD)}")
else:
    pass
