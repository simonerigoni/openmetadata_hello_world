"""docker-compose.yml reads the login info from .env, and .env.example defines every variable."""

import re

import yaml
from dotenv import dotenv_values

from openmetadata_hello_world import config

COMPOSE_FILES = ["docker-compose.yml", "docker/openmetadata/docker-compose-postgres.yml"]
COMPOSE = yaml.safe_load((config.ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
SHOP = COMPOSE["services"]["shop-db"]
ANALYTICS = COMPOSE["services"]["analytics-db"]
# ${VAR} or ${VAR:-default}. $${VAR} is the container's own variable, escaped for compose.
VARIABLE = re.compile(r"(?<!\$)\$\{([A-Z_]+)(:-[^}]*)?\}")
EXAMPLE = dotenv_values(config.ROOT / ".env.example")
LOGIN_INFO = [
    "SHOP_DB_USER",
    "SHOP_DB_PASSWORD",
    "ANALYTICS_DB_USER",
    "ANALYTICS_DB_PASSWORD",
    "ANALYTICS_DB_ROOT_PASSWORD",
    "OPENMETADATA_ADMIN_EMAIL",
    "OPENMETADATA_ADMIN_PASSWORD",
]


def host_port(service: dict) -> int:
    """The host side of the first published port, for example 5433 in "5433:5432"."""
    return int(str(service["ports"][0]).split(":")[0])


def test_env_example_defines_the_login_info() -> None:
    assert sorted(EXAMPLE) == sorted(LOGIN_INFO)
    assert all(EXAMPLE.values())


def test_shop_database_reads_the_login_info_from_env() -> None:
    env = SHOP["environment"]
    assert env["POSTGRES_DB"] == config.SHOP_DB_NAME
    assert env["POSTGRES_USER"] == "${SHOP_DB_USER}"
    assert env["POSTGRES_PASSWORD"] == "${SHOP_DB_PASSWORD}"
    assert host_port(SHOP) == config.SHOP_DB_PORT


def test_analytics_database_reads_the_login_info_from_env() -> None:
    env = ANALYTICS["environment"]
    assert env["MYSQL_DATABASE"] == config.ANALYTICS_DB_NAME
    assert env["MYSQL_USER"] == "${ANALYTICS_DB_USER}"
    assert env["MYSQL_PASSWORD"] == "${ANALYTICS_DB_PASSWORD}"
    assert env["MYSQL_ROOT_PASSWORD"] == "${ANALYTICS_DB_ROOT_PASSWORD}"
    assert host_port(ANALYTICS) == config.ANALYTICS_DB_PORT


def test_every_compose_variable_is_defined_or_has_a_default() -> None:
    """A variable without a default must be in .env.example, otherwise compose gets an empty value.

    The official OpenMetadata file uses ${VAR:-default} everywhere, so it needs nothing from .env.
    """
    for name in COMPOSE_FILES:
        text = (config.ROOT / name).read_text(encoding="utf-8")
        for variable, default in VARIABLE.findall(text):  # default is '' when there is no :-
            assert default or variable in EXAMPLE, f"{name}: ${{{variable}}} is not in .env.example"


def test_our_compose_variables_are_the_login_info() -> None:
    text = (config.ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    used = {variable for variable, _ in VARIABLE.findall(text)}
    assert used == set(LOGIN_INFO) - {"OPENMETADATA_ADMIN_EMAIL", "OPENMETADATA_ADMIN_PASSWORD"}


def test_no_compose_file_has_the_obsolete_version_attribute() -> None:
    for name in COMPOSE_FILES:
        assert "version" not in yaml.safe_load((config.ROOT / name).read_text(encoding="utf-8"))


def test_server_healthcheck_has_time_to_start() -> None:
    """On a slow machine the server needs minutes to start, so failures during that time must not
    count. The override in docker-compose.yml gives it a long start period."""
    check = COMPOSE["services"]["openmetadata-server"]["healthcheck"]
    assert check["start_period"] == "15m"
    assert check["test"] == ["CMD", "wget", "-q", "--spider", "http://localhost:8586/healthcheck"]


def test_official_openmetadata_file_is_included() -> None:
    assert COMPOSE["include"] == ["docker/openmetadata/docker-compose-postgres.yml"]
    assert (config.ROOT / COMPOSE["include"][0]).is_file()


def test_airflow_is_off_unless_its_profile_is_started() -> None:
    """The project never uses Airflow, so its container only starts with --profile airflow."""
    assert COMPOSE["services"]["ingestion"]["profiles"] == ["airflow"]
    # Without Airflow the server must not try to reach it
    assert COMPOSE["services"]["openmetadata-server"]["environment"] == {
        "PIPELINE_SERVICE_CLIENT_ENABLED": "false"
    }
