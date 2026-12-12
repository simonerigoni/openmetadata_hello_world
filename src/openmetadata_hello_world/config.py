# Config
#
# python -m openmetadata_hello_world.config
"""The settings of the project.

The login info (the users and passwords of the two databases and the OpenMetadata admin login)
comes from .env, which docker compose reads too. If .env is missing, it is copied from
.env.example. The other settings are constants here.
"""

import os
import shutil
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

PROJECT_NAME = "openmetadata_hello_world"

# Paths. The package lives in src/openmetadata_hello_world, the repository root is two levels up.
ROOT = Path(__file__).resolve().parents[2]


def ensure_env_file() -> None:
    """Create .env from .env.example when it is missing, so the project works out of the box."""
    env_path = ROOT / ".env"
    if not env_path.is_file():
        shutil.copy(ROOT / ".env.example", env_path)
        print("Created .env from .env.example")


def load_env_file() -> None:
    # override=False: the shell environment wins over .env.
    load_dotenv(ROOT / ".env", override=False)


ensure_env_file()
load_env_file()

# The Postgres "shop" database. Port 5433 because the Postgres of OpenMetadata uses 5432.
SHOP_DB_HOST = "localhost"
SHOP_DB_PORT = 5433
SHOP_DB_NAME = "shop"
SHOP_DB_USER = os.getenv("SHOP_DB_USER", "")
SHOP_DB_PASSWORD = os.getenv("SHOP_DB_PASSWORD", "")

# The MySQL "analytics" database.
ANALYTICS_DB_HOST = "localhost"
ANALYTICS_DB_PORT = 3306
ANALYTICS_DB_NAME = "analytics"
ANALYTICS_DB_USER = os.getenv("ANALYTICS_DB_USER", "")
ANALYTICS_DB_PASSWORD = os.getenv("ANALYTICS_DB_PASSWORD", "")

# The OpenMetadata server and its default admin, see docker/openmetadata.
OPENMETADATA_URL = "http://localhost:8585"
OPENMETADATA_ADMIN_EMAIL = os.getenv("OPENMETADATA_ADMIN_EMAIL", "")
OPENMETADATA_ADMIN_PASSWORD = os.getenv("OPENMETADATA_ADMIN_PASSWORD", "")

# The fake data. A fixed seed gives the same rows on every run, so the README stays true.
FAKE_DATA_SEED = 42
CUSTOMERS = 50
PRODUCTS = 20
ORDERS = 500
FIRST_ORDER_DATE = date(2026, 11, 1)
LAST_ORDER_DATE = date(2026, 11, 30)

if __name__ == "__main__":
    ensure_env_file()
    print(f"{PROJECT_NAME = }")
    print(f"{ROOT = }")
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
