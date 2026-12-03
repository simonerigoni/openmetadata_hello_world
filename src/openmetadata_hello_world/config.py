# Config
#
# python -m openmetadata_hello_world.config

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
        # override=False: the process environment wins over .env.
        load_dotenv(env_path, override=False)
    else:
        raise Exception("Error: .env was not found in the project folder")


if not os.getenv("ENV"):
    _load_local_settings()

ENV = os.getenv("ENV", "local")

# The Postgres "shop" database. Port 5433 because the Postgres of OpenMetadata uses 5432.
SHOP_DB_HOST = os.getenv("SHOP_DB_HOST", "localhost")
SHOP_DB_PORT = int(os.getenv("SHOP_DB_PORT", "5433"))
SHOP_DB_NAME = os.getenv("SHOP_DB_NAME", "shop")
SHOP_DB_USER = os.getenv("SHOP_DB_USER", "shop")
SHOP_DB_PASSWORD = os.getenv("SHOP_DB_PASSWORD", "")

# The MySQL "analytics" database.
ANALYTICS_DB_HOST = os.getenv("ANALYTICS_DB_HOST", "localhost")
ANALYTICS_DB_PORT = int(os.getenv("ANALYTICS_DB_PORT", "3306"))
ANALYTICS_DB_NAME = os.getenv("ANALYTICS_DB_NAME", "analytics")
ANALYTICS_DB_USER = os.getenv("ANALYTICS_DB_USER", "analytics")
ANALYTICS_DB_PASSWORD = os.getenv("ANALYTICS_DB_PASSWORD", "")

# The OpenMetadata server and its default admin, see docker/openmetadata.
OPENMETADATA_URL = os.getenv("OPENMETADATA_URL", "http://localhost:8585")
OPENMETADATA_ADMIN_EMAIL = os.getenv("OPENMETADATA_ADMIN_EMAIL", "admin@open-metadata.org")
OPENMETADATA_ADMIN_PASSWORD = os.getenv("OPENMETADATA_ADMIN_PASSWORD", "")

# The fake data. A fixed seed gives the same rows on every run, so the README stays true.
FAKE_DATA_SEED = 42
CUSTOMERS = 50
PRODUCTS = 20
ORDERS = 500
FIRST_ORDER_DATE = date(2026, 11, 1)
LAST_ORDER_DATE = date(2026, 11, 30)

if __name__ == "__main__":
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
    print(f"OPENMETADATA_ADMIN_PASSWORD is set = {bool(OPENMETADATA_ADMIN_PASSWORD)}")
