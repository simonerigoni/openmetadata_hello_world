"""Unit tests of the config module."""

import runpy
import subprocess
import sys

import pytest

from openmetadata_hello_world import config

# Printed by `python -m openmetadata_hello_world.config`, in definition order.
CONSTANTS = [
    "PROJECT_NAME",
    "ROOT",
    "SHOP_DB_HOST",
    "SHOP_DB_PORT",
    "SHOP_DB_NAME",
    "SHOP_DB_USER",
    "ANALYTICS_DB_HOST",
    "ANALYTICS_DB_PORT",
    "ANALYTICS_DB_NAME",
    "ANALYTICS_DB_USER",
    "OPENMETADATA_URL",
    "OPENMETADATA_ADMIN_EMAIL",
    "FAKE_DATA_SEED",
    "CUSTOMERS",
    "PRODUCTS",
    "ORDERS",
    "FIRST_ORDER_DATE",
    "LAST_ORDER_DATE",
]
# Printed only as `X is set = True/False`, never with their value.
SECRETS = ["SHOP_DB_PASSWORD", "ANALYTICS_DB_PASSWORD", "OPENMETADATA_ADMIN_PASSWORD"]


def test_settings_are_fixed_constants() -> None:
    """None of the settings is a real secret, so they are plain constants and need no .env."""
    assert (config.SHOP_DB_HOST, config.SHOP_DB_PORT) == ("localhost", 5433)
    assert (config.SHOP_DB_NAME, config.SHOP_DB_USER, config.SHOP_DB_PASSWORD) == (
        "shop",
        "shop",
        "shop",
    )
    assert (config.ANALYTICS_DB_HOST, config.ANALYTICS_DB_PORT) == ("localhost", 3306)
    assert (config.ANALYTICS_DB_NAME, config.ANALYTICS_DB_USER, config.ANALYTICS_DB_PASSWORD) == (
        "analytics",
        "analytics",
        "analytics",
    )
    assert config.OPENMETADATA_URL == "http://localhost:8585"
    assert (config.OPENMETADATA_ADMIN_EMAIL, config.OPENMETADATA_ADMIN_PASSWORD) == (
        "admin@open-metadata.org",
        "admin",
    )


def test_config_loads_without_a_dotenv_file(tmp_path) -> None:
    """There is no .env any more: a project folder without one is not an error."""
    code = (
        "import sys; from openmetadata_hello_world import config; "
        "print(hasattr(config, '_load_local_settings'), hasattr(config, 'ENV'), "
        "'dotenv' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env={"PATH": ""},
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "False False False"


def test_env_file_does_not_change_the_settings(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """A stray .env or shell variables for the settings are ignored, the constants win."""
    (tmp_path / ".env").write_text("SHOP_DB_NAME=other\n", encoding="utf-8")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setenv("SHOP_DB_NAME", "other")
    assert runpy.run_module("openmetadata_hello_world.config")["SHOP_DB_NAME"] == "shop"


def test_order_dates_are_in_order() -> None:
    assert config.FIRST_ORDER_DATE < config.LAST_ORDER_DATE


def test_python_dash_m_prints_constants_and_hides_passwords(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """python -m openmetadata_hello_world.config prints the settings but not the passwords."""
    namespace = runpy.run_module("openmetadata_hello_world.config", run_name="__main__")
    output = capsys.readouterr().out
    expected = [f"{name} = {namespace[name]!r}" for name in CONSTANTS] + [
        f"{name} is set = {bool(namespace[name])}" for name in SECRETS
    ]
    assert output.splitlines() == expected
    for name in SECRETS:
        assert f"{name} = " not in output
