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
SECRETS = [
    "SHOP_DB_PASSWORD",
    "ANALYTICS_DB_PASSWORD",
    "ANALYTICS_DB_ROOT_PASSWORD",
    "OPENMETADATA_ADMIN_PASSWORD",
]
# The login info, read from .env
LOGIN_INFO = [
    "SHOP_DB_USER",
    "SHOP_DB_PASSWORD",
    "ANALYTICS_DB_USER",
    "ANALYTICS_DB_PASSWORD",
    "ANALYTICS_DB_ROOT_PASSWORD",
    "OPENMETADATA_ADMIN_EMAIL",
    "OPENMETADATA_ADMIN_PASSWORD",
]


@pytest.fixture
def project(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A project folder with .env.example and no .env, and no login info in the environment."""
    shutil.copy(config.ROOT / ".env.example", tmp_path / ".env.example")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.delenv("ENV", raising=False)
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


def test_missing_env_raises_and_says_to_copy_the_example(project: Path) -> None:
    """A missing .env is an error that says how to create it."""
    with pytest.raises(
        Exception,
        match=r"Error: \.env was not found in the project folder, copy \.env\.example to \.env",
    ):
        config._load_local_settings()
    assert not (project / ".env").exists()


def test_existing_env_is_kept(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (project / ".env").write_text("SHOP_DB_USER=mine\n", encoding="utf-8")
    config._load_local_settings()
    assert (project / ".env").read_text(encoding="utf-8") == "SHOP_DB_USER=mine\n"
    assert capsys.readouterr().out == ""


def test_login_info_comes_from_the_env_file(project: Path) -> None:
    (project / ".env").write_text(
        "SHOP_DB_USER=shop_user\nSHOP_DB_PASSWORD=shop_pw\n"
        "ANALYTICS_DB_USER=analytics_user\nANALYTICS_DB_PASSWORD=analytics_pw\n"
        "ANALYTICS_DB_ROOT_PASSWORD=analytics_root_pw\n"
        "OPENMETADATA_ADMIN_EMAIL=me@example.com\nOPENMETADATA_ADMIN_PASSWORD=me_pw\n",
        encoding="utf-8",
    )
    config._load_local_settings()
    assert [os.environ[name] for name in LOGIN_INFO] == [
        "shop_user",
        "shop_pw",
        "analytics_user",
        "analytics_pw",
        "analytics_root_pw",
        "me@example.com",
        "me_pw",
    ]
    assert (project / ".env").exists()


def test_shell_environment_wins_over_the_env_file(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (project / ".env").write_text("SHOP_DB_USER=from_file\n", encoding="utf-8")
    monkeypatch.setenv("SHOP_DB_USER", "from_shell")
    config._load_local_settings()
    assert os.environ["SHOP_DB_USER"] == "from_shell"


def test_env_set_skips_the_local_settings(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """When ENV is set, like ENV=github in CI, .env is not needed and is not read."""
    monkeypatch.setenv("ENV", "github")
    namespace = runpy.run_module("openmetadata_hello_world.config")
    assert namespace["ENV"] == "github"
    assert not (project / ".env").exists()
    assert [os.environ.get(name) for name in LOGIN_INFO] == [None] * len(LOGIN_INFO)
    assert capsys.readouterr().out == ""


def test_env_constant_is_the_env_variable() -> None:
    assert config.ENV == os.environ.get("ENV")


def test_order_dates_are_in_order() -> None:
    assert config.FIRST_ORDER_DATE < config.LAST_ORDER_DATE


def test_python_dash_m_prints_constants(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """python -m openmetadata_hello_world.config prints the settings but not the passwords."""
    namespace = runpy.run_module("openmetadata_hello_world.config", run_name="__main__")
    output = capsys.readouterr().out
    expected = (
        ["Config"]
        + [f"{name} = {namespace[name]!r}" for name in CONSTANTS]
        + [f"{name} is set = {bool(namespace[name])}" for name in SECRETS]
    )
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


def test_login_info_comes_from_the_environment_when_env_is_set(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In CI, ENV=github and no .env: the login info is read from the environment as it is."""
    values = ["u1", "p1", "u2", "p2", "r2", "ci@example.com", "p3"]
    for name, value in zip(LOGIN_INFO, values, strict=True):
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("ENV", "github")
    namespace = runpy.run_module("openmetadata_hello_world.config")
    assert not (project / ".env").exists()
    assert [namespace[name] for name in LOGIN_INFO] == values


def test_login_info_is_none_when_not_set_and_env_is_set(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No demo defaults in the code: a login value that is not set stays None."""
    for name in LOGIN_INFO:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ENV", "github")
    namespace = runpy.run_module("openmetadata_hello_world.config")
    assert [namespace[name] for name in LOGIN_INFO] == [None] * len(LOGIN_INFO)


def test_module_loads_the_env_file_when_env_is_not_set(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """When ENV is not set, importing config loads .env, also when the tests run with ENV=github."""
    # Importing the module sets ROOT again from the location of config.py. While it is imported,
    # make Path(__file__).resolve() point into tmp_path, so the project folder is tmp_path.
    config_file = Path(config.__file__)
    fake_file = tmp_path / "src" / "openmetadata_hello_world" / "config.py"
    real_resolve = Path.resolve

    def resolve(self: Path, strict: bool = False) -> Path:
        return fake_file if self == config_file else real_resolve(self, strict)

    (tmp_path / ".env").write_text("SHOP_DB_USER=shop_user\n", encoding="utf-8")
    monkeypatch.setattr(Path, "resolve", resolve)
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.delenv("SHOP_DB_USER", raising=False)
    namespace = runpy.run_module("openmetadata_hello_world.config")
    assert namespace["ROOT"] == tmp_path
    assert namespace["SHOP_DB_USER"] == "shop_user"
