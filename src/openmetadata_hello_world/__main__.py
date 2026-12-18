# One command that does everything: starts Docker Compose, then runs seed, build_analytics
# and catalog
#
# python -m openmetadata_hello_world

import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from typing import Any

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from openmetadata_hello_world import build_analytics, catalog, config, databases, seed

# How long `docker compose up -d --wait` waits for the containers to become healthy. The first
# start also downloads the images, which can take a few minutes.
COMPOSE_WAIT_SECONDS = 1200
# How long to wait for the OpenMetadata server and the databases to answer after that
READY_TIMEOUT_SECONDS = 300
READY_POLL_SECONDS = 5


class StepError(Exception):
    """A step failed. The message is printed as it is, so it should say what to do."""


def docker(*arguments: str, quiet: bool = False) -> int:
    """Run a docker command from the repository root and return its exit code.

    With quiet=True the output of the command is hidden, for checks whose output is not useful.
    """
    output: dict[str, Any] = (
        {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL} if quiet else {}
    )
    try:
        return subprocess.run(["docker", *arguments], cwd=config.ROOT, **output).returncode
    except FileNotFoundError:
        raise StepError(
            "Docker is not installed, or not on the PATH. Install Docker Desktop and try again."
        ) from None


def start_containers() -> bool:
    """Start the containers. Returns False when `docker compose up -d --wait` failed."""
    # docker info prints a long report, so only the result is used
    if docker("info", quiet=True) != 0:
        raise StepError("Docker is not running. Start Docker Desktop and try again.")
    print("Docker is running")
    print("Starting OpenMetadata and the two databases with Docker Compose...")
    code = docker("compose", "up", "-d", "--wait", "--wait-timeout", str(COMPOSE_WAIT_SECONDS))
    if code != 0:
        # Some Compose versions fail --wait when the OpenMetadata migration container exits,
        # even with exit code 0. wait_until_ready decides whether everything is up anyway.
        print(
            "docker compose up -d --wait failed, checking whether OpenMetadata and the"
            " databases answer anyway..."
        )
    return code == 0


def server_answers() -> bool:
    url = f"{config.OPENMETADATA_URL}/api/v1/system/version"
    try:
        with urllib.request.urlopen(url, timeout=READY_POLL_SECONDS):
            return True
    except OSError:  # URLError is an OSError
        return False


def database_answers(make_engine: Callable[[], Engine]) -> bool:
    try:
        make_engine().connect().close()
        return True
    except SQLAlchemyError:
        return False


def wait_until_ready() -> None:
    """Wait until the server and both databases answer.

    `docker compose up -d --wait` returns when the containers are healthy, but the official
    OpenMetadata compose file has a migration container that stops when it is done, and some
    Compose versions report that as a failure. So the answer of the server is the real check.
    """
    print("Waiting for OpenMetadata and the databases to be ready...")
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    while True:
        if server_answers() and all(
            database_answers(make_engine)
            for make_engine in (databases.shop_engine, databases.analytics_engine)
        ):
            return
        if time.monotonic() >= deadline:
            raise StepError(
                f"OpenMetadata or the databases did not answer at {config.OPENMETADATA_URL}"
                f" within {READY_TIMEOUT_SECONDS} seconds. `docker compose ps -a` and"
                " `docker compose logs openmetadata-server` show why."
            )
        time.sleep(READY_POLL_SECONDS)


def main() -> int:
    try:
        compose_ok = start_containers()
        try:
            wait_until_ready()
        except StepError as error:
            if not compose_ok:
                raise StepError(
                    "docker compose up -d --wait failed, see its messages above. " + str(error)
                ) from None
            raise
    except StepError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    try:
        print("\nSeeding the shop database...")
        seed.main()
        print("\nBuilding the analytics database...")
        build_analytics.main()
        print("\nCataloguing both databases in OpenMetadata...")
        catalog.main()
    except Exception as error:
        # A refused login, a failed workflow or a database error is an error message,
        # not a traceback
        print(f"Error: {catalog.error_message(error)}", file=sys.stderr)
        return 1
    print(
        f"\nDone. Open {config.OPENMETADATA_URL} and log in as {config.OPENMETADATA_ADMIN_EMAIL}"
        ". The password is OPENMETADATA_ADMIN_PASSWORD in .env"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
