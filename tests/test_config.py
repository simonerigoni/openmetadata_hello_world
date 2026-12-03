"""Unit tests of the config module."""

import os
import runpy
from pathlib import Path

import pytest

from openmetadata_hello_world import config

# Printed by `python -m openmetadata_hello_world.config`, in definition order.
CONSTANTS = [
    "PROJECT_NAME",
    "ROOT",
    "ENV",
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


def test_load_local_settings_raises_without_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A missing .env is an error, so a wrong setup is noticed straight away."""
    monkeypatch.setattr(config, "ROOT", tmp_path)
    with pytest.raises(Exception, match=r"Error: \.env was not found in the project folder"):
        config._load_local_settings()


def test_load_local_settings_loads_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").write_text("OPENMETADATA_HELLO_WORLD_TEST=from_file\n", encoding="utf-8")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.delenv("OPENMETADATA_HELLO_WORLD_TEST", raising=False)
    config._load_local_settings()
    # Remove the variable again, so it does not leak into the other tests
    assert os.environ.pop("OPENMETADATA_HELLO_WORLD_TEST") == "from_file"


def test_process_environment_wins_over_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").write_text("OPENMETADATA_HELLO_WORLD_TEST=from_file\n", encoding="utf-8")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setenv("OPENMETADATA_HELLO_WORLD_TEST", "from_process")
    config._load_local_settings()
    assert os.environ["OPENMETADATA_HELLO_WORLD_TEST"] == "from_process"


def test_env_file_is_loaded_only_when_env_is_not_set(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without ENV the module loads .env. Faked here, so it works the same with and without .env."""
    loaded = []
    monkeypatch.delenv("ENV")
    monkeypatch.setattr(Path, "is_file", lambda self: True)
    monkeypatch.setattr("dotenv.load_dotenv", lambda path, override: loaded.append(path))
    runpy.run_module("openmetadata_hello_world.config")
    assert loaded == [config.ROOT / ".env"]


def test_ports_are_numbers() -> None:
    assert isinstance(config.SHOP_DB_PORT, int)
    assert isinstance(config.ANALYTICS_DB_PORT, int)


def test_order_dates_are_in_order() -> None:
    assert config.FIRST_ORDER_DATE < config.LAST_ORDER_DATE


def test_python_dash_m_prints_constants_and_hides_secrets(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """python -m openmetadata_hello_world.config prints the settings but not the passwords."""
    monkeypatch.setenv("SHOP_DB_PASSWORD", "very-secret-shop")
    monkeypatch.setenv("ANALYTICS_DB_PASSWORD", "very-secret-analytics")
    monkeypatch.delenv("OPENMETADATA_ADMIN_PASSWORD", raising=False)
    namespace = runpy.run_module("openmetadata_hello_world.config", run_name="__main__")
    output = capsys.readouterr().out
    expected = [f"{name} = {namespace[name]!r}" for name in CONSTANTS] + [
        "SHOP_DB_PASSWORD is set = True",
        "ANALYTICS_DB_PASSWORD is set = True",
        "OPENMETADATA_ADMIN_PASSWORD is set = False",
    ]
    assert output.splitlines() == expected
    assert "very-secret" not in output
