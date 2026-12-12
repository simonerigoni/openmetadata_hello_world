"""Unit tests of the config module."""

import os
import runpy
import shutil
import subprocess
from pathlib import Path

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
# The login info, read from .env
LOGIN_INFO = [
    "SHOP_DB_USER",
    "SHOP_DB_PASSWORD",
    "ANALYTICS_DB_USER",
    "ANALYTICS_DB_PASSWORD",
    "OPENMETADATA_ADMIN_EMAIL",
    "OPENMETADATA_ADMIN_PASSWORD",
]


@pytest.fixture
def project(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A project folder with .env.example and no .env, and no login info in the environment."""
    shutil.copy(config.ROOT / ".env.example", tmp_path / ".env.example")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    for name in LOGIN_INFO:
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_hosts_ports_and_names_are_constants() -> None:
    """The settings that are not login info stay constants in config.py."""
    assert (config.SHOP_DB_HOST, config.SHOP_DB_PORT, config.SHOP_DB_NAME) == ("localhost", 5433, "shop")  # fmt: skip
    assert (config.ANALYTICS_DB_HOST, config.ANALYTICS_DB_PORT, config.ANALYTICS_DB_NAME) == (
        "localhost",
        3306,
        "analytics",
    )
    assert config.OPENMETADATA_URL == "http://localhost:8585"


def test_env_example_is_committed_and_env_is_ignored() -> None:
    tracked = subprocess.run(
        ["git", "ls-files", ".env", ".env.example"],
        cwd=config.ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert tracked == [".env.example"]
    ignored = subprocess.run(
        ["git", "check-ignore", ".env"], cwd=config.ROOT, capture_output=True, text=True
    )
    assert ignored.returncode == 0


def test_missing_env_is_copied_from_the_example(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Out of the box there is no .env: it is created from .env.example, with one line."""
    config.ensure_env_file()
    assert (project / ".env").read_text(encoding="utf-8") == (project / ".env.example").read_text(
        encoding="utf-8"
    )
    assert capsys.readouterr().out.splitlines() == ["Created .env from .env.example"]


def test_existing_env_is_kept(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (project / ".env").write_text("SHOP_DB_USER=mine\n", encoding="utf-8")
    config.ensure_env_file()
    assert (project / ".env").read_text(encoding="utf-8") == "SHOP_DB_USER=mine\n"
    assert capsys.readouterr().out == ""


def test_login_info_comes_from_the_env_file(project: Path) -> None:
    (project / ".env").write_text(
        "SHOP_DB_USER=shop_user\nSHOP_DB_PASSWORD=shop_pw\n"
        "ANALYTICS_DB_USER=analytics_user\nANALYTICS_DB_PASSWORD=analytics_pw\n"
        "OPENMETADATA_ADMIN_EMAIL=me@example.com\nOPENMETADATA_ADMIN_PASSWORD=me_pw\n",
        encoding="utf-8",
    )
    config.load_env_file()
    assert [os.environ[name] for name in LOGIN_INFO] == [
        "shop_user",
        "shop_pw",
        "analytics_user",
        "analytics_pw",
        "me@example.com",
        "me_pw",
    ]
    # Loading the module creates no .env, only ensure_env_file does
    assert (project / ".env").exists()


def test_shell_environment_wins_over_the_env_file(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (project / ".env").write_text("SHOP_DB_USER=from_file\n", encoding="utf-8")
    monkeypatch.setenv("SHOP_DB_USER", "from_shell")
    config.load_env_file()
    assert os.environ["SHOP_DB_USER"] == "from_shell"


def test_without_env_file_the_login_info_is_empty(project: Path) -> None:
    config.load_env_file()
    assert [os.environ.get(name, "") for name in LOGIN_INFO] == [""] * len(LOGIN_INFO)
    assert not (project / ".env").exists()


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
        if namespace[name]:
            assert namespace[name] not in output.split(f"{name} is set")[1].splitlines()[0]


def test_python_dash_m_hides_a_password_that_is_set(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(config, "SHOP_DB_PASSWORD", "very-secret-shop")
    runpy.run_module("openmetadata_hello_world.config", run_name="__main__")
    output = capsys.readouterr().out
    assert "SHOP_DB_PASSWORD is set = True" in output
    assert "very-secret-shop" not in output
