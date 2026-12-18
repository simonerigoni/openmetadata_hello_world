"""Unit tests of the one command that does everything. Docker and HTTP are replaced by fakes."""

import io
import runpy
import subprocess
import urllib.error
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError

from openmetadata_hello_world import __main__ as entry
from openmetadata_hello_world import config, databases

COMPOSE_UP = ["docker", "compose", "up", "-d", "--wait", "--wait-timeout", "1200"]


class FakeDocker:
    """Records the docker commands. `missing` is True when docker is not installed."""

    def __init__(self, missing: bool = False, info: int = 0, up: int = 0) -> None:
        self.missing = missing
        self.info = info
        self.up = up
        self.commands: list[list[str]] = []
        self.folders: list[Any] = []
        self.output_hidden: list[bool] = []

    def __call__(self, command: list[str], cwd: Any = None, **kwargs: Any):
        if self.missing:
            raise FileNotFoundError(command[0])
        self.commands.append(command)
        self.folders.append(cwd)
        self.output_hidden.append(kwargs.get("stdout") == subprocess.DEVNULL)
        code = self.up if command[:3] == ["docker", "compose", "up"] else self.info
        return subprocess.CompletedProcess(command, code)


class FakeServer:
    """The OpenMetadata server. It answers the health check after `failures` failed tries."""

    def __init__(self, failures: int = 0) -> None:
        self.failures = failures
        self.calls: list[str] = []

    def __call__(self, url: str, timeout: float):
        self.calls.append(url)
        if self.failures:
            self.failures -= 1
            raise urllib.error.URLError("connection refused")
        return io.BytesIO(b'{"version": "2.1.1"}')


@pytest.fixture
def steps(
    monkeypatch: pytest.MonkeyPatch, shop_engine: Engine, analytics_engine: Engine
) -> list[str]:
    """Replace the three steps, and record the order they run in. The databases are SQLite."""
    monkeypatch.setattr(databases, "shop_engine", lambda: shop_engine)
    monkeypatch.setattr(databases, "analytics_engine", lambda: analytics_engine)
    done: list[str] = []
    monkeypatch.setattr(entry.seed, "main", lambda: done.append("seed"))
    monkeypatch.setattr(entry.build_analytics, "main", lambda: done.append("build_analytics"))
    monkeypatch.setattr(entry.catalog, "main", lambda: done.append("catalog"))
    monkeypatch.setattr(entry.time, "sleep", lambda seconds: None)
    return done


def use(monkeypatch: pytest.MonkeyPatch, docker: FakeDocker, server: FakeServer) -> None:
    monkeypatch.setattr(entry.subprocess, "run", docker)
    monkeypatch.setattr(entry.urllib.request, "urlopen", server)


def test_everything_runs_in_order(monkeypatch: pytest.MonkeyPatch, steps: list[str]) -> None:
    docker = FakeDocker()
    use(monkeypatch, docker, FakeServer())
    assert entry.main() == 0
    assert docker.commands == [["docker", "info"], COMPOSE_UP]
    # Compose runs from the repository root, where docker-compose.yml is
    assert docker.folders == [config.ROOT, config.ROOT]
    # docker info prints a long report, so its output is hidden. Compose keeps its own output.
    assert docker.output_hidden == [True, False]
    assert steps == ["seed", "build_analytics", "catalog"]


def test_docker_running_prints_one_line(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    use(monkeypatch, FakeDocker(), FakeServer())
    entry.main()
    assert "Docker is running" in capsys.readouterr().out.splitlines()


def test_progress_and_the_login_at_the_end(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    use(monkeypatch, FakeDocker(), FakeServer())
    entry.main()
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == [
        "Docker is running",
        "Starting OpenMetadata and the two databases with Docker Compose...",
    ]
    assert lines[-1] == (
        f"Done. Open {config.OPENMETADATA_URL} and log in as {config.OPENMETADATA_ADMIN_EMAIL}"
        ". The password is OPENMETADATA_ADMIN_PASSWORD in .env"
    )


def test_docker_not_installed(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    docker = FakeDocker(missing=True)
    use(monkeypatch, docker, FakeServer())
    assert entry.main() == 1
    assert "Docker is not installed" in capsys.readouterr().err
    assert steps == []


def test_docker_not_running(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    docker = FakeDocker(info=1)
    use(monkeypatch, docker, FakeServer())
    assert entry.main() == 1
    assert "Docker is not running" in capsys.readouterr().err
    assert docker.commands == [["docker", "info"]]
    assert steps == []


def test_compose_failure_is_ignored_when_everything_answers(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """Some Compose versions fail --wait because the migration container exits, even with 0."""
    use(monkeypatch, FakeDocker(up=1), FakeServer())
    assert entry.main() == 0
    assert (
        "checking whether OpenMetadata and the databases answer anyway" in capsys.readouterr().out
    )
    assert steps == ["seed", "build_analytics", "catalog"]


def test_compose_failure_stops_when_the_server_does_not_answer(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(entry, "READY_TIMEOUT_SECONDS", 0)
    use(monkeypatch, FakeDocker(up=1), FakeServer(failures=100))
    assert entry.main() == 1
    assert "docker compose up -d --wait failed" in capsys.readouterr().err
    assert steps == []


def test_waits_until_the_server_answers(monkeypatch: pytest.MonkeyPatch, steps: list[str]) -> None:
    server = FakeServer(failures=3)
    use(monkeypatch, FakeDocker(), server)
    assert entry.main() == 0
    assert server.calls.count(f"{config.OPENMETADATA_URL}/api/v1/system/version") == 4
    assert steps == ["seed", "build_analytics", "catalog"]


def test_server_timeout(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(entry, "READY_TIMEOUT_SECONDS", 0)
    use(monkeypatch, FakeDocker(), FakeServer(failures=100))
    assert entry.main() == 1
    assert (
        f"did not answer at {config.OPENMETADATA_URL} within 0 seconds" in capsys.readouterr().err
    )
    assert steps == []


def test_databases_not_ready(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    use(monkeypatch, FakeDocker(), FakeServer())
    monkeypatch.setattr(entry, "READY_TIMEOUT_SECONDS", 0)

    def refused() -> Engine:
        raise OperationalError("connect", None, Exception("refused"))

    monkeypatch.setattr(databases, "shop_engine", refused)
    assert entry.main() == 1
    assert "or the databases did not answer" in capsys.readouterr().err
    assert steps == []


def test_python_dash_m_runs_everything(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    import time
    import urllib.request

    monkeypatch.setattr(subprocess, "run", FakeDocker())
    monkeypatch.setattr(urllib.request, "urlopen", FakeServer())
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("openmetadata_hello_world", run_name="__main__")
    assert exit_info.value.code == 0
    assert steps == ["seed", "build_analytics", "catalog"]


def test_a_failed_step_stops_with_a_clear_error(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """A refused login or a failed workflow is an error message, not a traceback."""
    use(monkeypatch, FakeDocker(), FakeServer())

    def refused() -> None:
        raise RuntimeError("OpenMetadata refused the login")

    monkeypatch.setattr(entry.catalog, "main", refused)
    assert entry.main() == 1
    assert "Error: OpenMetadata refused the login" in capsys.readouterr().err
    assert steps == ["seed", "build_analytics"]


def test_openmetadata_that_cannot_be_reached_is_named(
    monkeypatch: pytest.MonkeyPatch, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """When the catalog cannot connect to OpenMetadata, the error names the server."""
    use(monkeypatch, FakeDocker(), FakeServer())

    def refused() -> None:
        raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))

    monkeypatch.setattr(entry.catalog, "main", refused)
    assert entry.main() == 1
    assert (
        f"Error: Cannot reach OpenMetadata at {config.OPENMETADATA_URL}" in capsys.readouterr().err
    )
