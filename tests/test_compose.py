"""The databases in docker-compose.yml use the same names, users, passwords and ports as config.py."""

import re
from pathlib import Path

import yaml

from openmetadata_hello_world import config

COMPOSE = yaml.safe_load((config.ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
SHOP = COMPOSE["services"]["shop-db"]
ANALYTICS = COMPOSE["services"]["analytics-db"]
VARIABLE = re.compile(r"\$\{([A-Z_]+)(:-[^}]*)?\}")


def host_port(service: dict) -> int:
    """The host side of the first published port, for example 5433 in "5433:5432"."""
    return int(str(service["ports"][0]).split(":")[0])


def test_shop_database_matches_config() -> None:
    env = SHOP["environment"]
    assert env["POSTGRES_DB"] == config.SHOP_DB_NAME
    assert env["POSTGRES_USER"] == config.SHOP_DB_USER
    assert env["POSTGRES_PASSWORD"] == config.SHOP_DB_PASSWORD
    assert host_port(SHOP) == config.SHOP_DB_PORT


def test_analytics_database_matches_config() -> None:
    env = ANALYTICS["environment"]
    assert env["MYSQL_DATABASE"] == config.ANALYTICS_DB_NAME
    assert env["MYSQL_USER"] == config.ANALYTICS_DB_USER
    assert env["MYSQL_PASSWORD"] == config.ANALYTICS_DB_PASSWORD
    assert host_port(ANALYTICS) == config.ANALYTICS_DB_PORT


def test_compose_does_not_read_variables() -> None:
    """No ${VAR}: a stray .env or shell variable cannot make compose and config.py differ.

    $${POSTGRES_USER} is fine, that is the container's own variable, escaped for compose.
    """
    text = Path(config.ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    text = text.replace("$$", "")
    assert VARIABLE.findall(text) == []


def test_official_openmetadata_file_is_included() -> None:
    assert COMPOSE["include"] == ["docker/openmetadata/docker-compose-postgres.yml"]
    assert (config.ROOT / COMPOSE["include"][0]).is_file()
