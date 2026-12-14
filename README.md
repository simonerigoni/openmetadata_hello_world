# OpenMetadata Hello World

[![CI](https://github.com/simonerigoni/openmetadata_hello_world/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/simonerigoni/openmetadata_hello_world/actions/workflows/ci.yml?query=branch%3Amain) [![License](https://img.shields.io/github/license/simonerigoni/openmetadata_hello_world)](LICENSE.md) [![Python](https://img.shields.io/badge/python-3.15-blue)](pyproject.toml) [![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv) [![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit) [![Renovate](https://img.shields.io/badge/renovate-enabled-brightgreen?logo=renovatebot)](https://renovatebot.com)

## Introduction

A simple [OpenMetadata](https://open-metadata.org/) Hello World. OpenMetadata is a data catalog: one place to find the tables of all the databases of a company, with their descriptions, owners, tags, lineage and data quality. This project starts OpenMetadata with Docker next to two small databases full of fake data, and catalogs them with a Python script that uses the OpenMetadata SDK:

- **shop** (Postgres): `customers`, `products` and `orders`, made up with [Faker](https://faker.readthedocs.io/). The seed is fixed, so every run gives the same rows.
- **analytics** (MySQL): `daily_sales` and `customer_stats`, computed from the shop tables by a small Python job.

The catalog script:

- **Ingests** both databases: it registers the `shop_postgres` and `analytics_mysql` database services and reads their tables and columns.
- **Describes** every table and every column.
- **Tags the personal data**: `first_name`, `last_name`, `email` and `phone` of `customers` get the `PII.Sensitive` tag, which comes with OpenMetadata.
- **Sets an owner**: it creates the `Data Team` team, which owns every table.
- **Draws the lineage** from the shop tables to the analytics tables, down to the columns.
- **Adds data quality tests** and runs them: no null `customers.email`, unique `orders.order_id` and positive `orders.amount`.

```mermaid
flowchart LR
    subgraph shop["shop (Postgres)"]
        customers
        products
        orders
    end
    subgraph analytics["analytics (MySQL)"]
        daily_sales
        customer_stats
    end
    orders --> daily_sales
    customers --> customer_stats
    orders --> customer_stats
```

`products` has no arrow, because the amount of an order already includes the price.

## Software and Libraries

This project uses Python 3.15 and the most important packages are:

- [uv](https://docs.astral.sh/uv/)
- [openmetadata-ingestion](https://pypi.org/project/openmetadata-ingestion/) 2.1.1.0, the OpenMetadata SDK, with the `postgres` and `mysql` extras. It must have the same version as the server, so it is pinned.
- [faker](https://faker.readthedocs.io/) for the fake data.
- [python-dotenv](https://pypi.org/project/python-dotenv/) for the login info in `.env`.
- [sqlalchemy](https://www.sqlalchemy.org/) for the tables. It is already a dependency of the SDK, and the same table definitions work on Postgres, on MySQL and on the SQLite of the tests.

It is a Python package with the `src` layout, built with `uv_build`.

The Docker images are pinned in `docker-compose.yml`: OpenMetadata 2.1.1 (server, Postgres, Elasticsearch 9.3.0 and the Airflow ingestion), `postgres:18.7` for the shop and `mysql:8.4.13` for the analytics. The OpenMetadata part is the official [docker-compose-postgres.yml](https://github.com/open-metadata/OpenMetadata/releases/tag/2.1.1-release) of the 2.1.1 release, copied to `docker/openmetadata/` and included by `docker-compose.yml`. The only change is that its obsolete top-level `version:` attribute is removed. `docker-compose.yml` also gives the OpenMetadata server a longer healthcheck start period, so it has time to start on slower machines. To upgrade, copy the file of the new release and bump `openmetadata-ingestion` to the same version.

## Data

All the data is fake. `uv run python -m openmetadata_hello_world.fake_data` prints the first rows.

- **customers**: 50 people with a name, an email on the reserved `example.com` domain (so no one ever gets mail), a phone number, one of five countries and a sign-up day.
- **products**: 20 things of three categories (Kitchen, Office and Outdoor) with a price between 2 and 99 euro.
- **orders**: 500 orders from 2026-11-01 to 2026-11-30. Every order is one product bought 1 to 5 times, and its amount is the quantity times the price.
- **daily_sales**: one row per day with the number of orders, the items sold and the revenue.
- **customer_stats**: one row per customer with their country, number of orders, total spent and first and last order day. Customers who never ordered have 0 orders.

The tables are defined in `src/openmetadata_hello_world/databases.py`. The databases live in Docker volumes, so they survive a restart.

## Local configuration

To set up a local environment and install all dependencies, run `uv sync` from the project folder.

The login info is in `.env`, which is ignored by Git. `.env` is required unless `ENV` is set, like in the CI where `ENV=github`. Copy `.env.example` to `.env`, in PowerShell on Windows:

```powershell
Copy-Item .env.example .env
```

On macOS or Linux use `cp .env.example .env`. To change a value, edit `.env`. `docker compose` reads the same file from the project folder, so the databases get the users and the passwords that the Python code uses. Values already set in the shell environment win over the file.

| Variable in `.env` | What it is | Demo value |
| --- | --- | --- |
| `SHOP_DB_USER`, `SHOP_DB_PASSWORD` | User and password of the Postgres shop database | `shop`, `shop` |
| `ANALYTICS_DB_USER`, `ANALYTICS_DB_PASSWORD` | User and password of the MySQL analytics database | `analytics`, `analytics` |
| `ANALYTICS_DB_ROOT_PASSWORD` | MySQL root password, only used by Docker Compose | `analytics_root` |
| `OPENMETADATA_ADMIN_EMAIL`, `OPENMETADATA_ADMIN_PASSWORD` | Login of the default admin of OpenMetadata | `admin@open-metadata.org`, `admin` |

The other settings are not login info, so they are constants in `src/openmetadata_hello_world/config.py`:

| Constant | What it is | Value |
| --- | --- | --- |
| `SHOP_DB_HOST`, `SHOP_DB_PORT`, `SHOP_DB_NAME` | Postgres shop database. Port 5433 because the Postgres of OpenMetadata uses 5432 | `localhost`, `5433`, `shop` |
| `ANALYTICS_DB_HOST`, `ANALYTICS_DB_PORT`, `ANALYTICS_DB_NAME` | MySQL analytics database | `localhost`, `3306`, `analytics` |
| `OPENMETADATA_URL` | OpenMetadata server | `http://localhost:8585` |

The passwords are local demo passwords. To see the current settings, run `uv run python -m openmetadata_hello_world.config`. It prints whether each password is set, never its value.

The databases only create their users and passwords the first time they start, on an empty volume. After changing a user or a password in `.env`, delete the volumes and start again, otherwise the databases keep the old ones:

```bash
docker compose down -v
```

Then run the checks with:

```bash
uv run pre-commit run --all-files
uv run pytest
```

## Code Quality

Code quality is maintained through automated checks and linting using pre-commit.

Pre-commit is a framework for managing and maintaining multi-language pre-commit hooks. A pre-commit hook is a script that runs before a commit operation in a version control system. This allows to shift left code quality checks and remediations. You can change the hooks by updating the file `.pre-commit-config.yaml`.

To trigger the pre-commit hooks without an actual commit you can run `uv run pre-commit run --all-files -v`.

It is also possible to run manually the individual tools:

- `uv run ruff check --fix`
- `uv run ruff format .`
- `uv run pyright .`

## Testing

Tests are implemented using `pytest` and coverage is tracked with `pytest-cov`. They need neither Docker, nor a database, nor the network:

- `tests/test_fake_data.py`: the fake data is the same for the same seed, the ids, emails, prices and amounts make sense and the orders cover the whole month
- `tests/test_databases.py`: the tables match the fake data, the connection URLs, and that recreating the tables keeps one copy of the rows
- `tests/test_seed.py` and `tests/test_build_analytics.py`: both jobs run on in-memory SQLite databases. The analytics transforms are pure functions, tested with a handful of orders whose totals are easy to check
- `tests/test_catalog_content.py`: every description, PII tag, lineage column and test case points to a column that exists
- `tests/test_catalog.py`: the login request, the workflow configs (validated with the SDK's own models), the tag, owner and lineage requests, and every step against a fake OpenMetadata client and fake workflows
- `tests/test_main.py`: the one command checks Docker quietly, starts Docker Compose from the repository root and runs the three steps in order, waits for the server, and stops with a clear error when Docker is not installed or not running, when Compose fails and nothing answers, or when the server does not answer in time. Docker and HTTP are replaced by fakes
- `tests/test_config.py`: the constants, that a missing `.env` is an error that says to copy `.env.example`, that loading is skipped when `ENV` is set, that the login info comes from `.env`, that the shell environment wins over the file, that `.env.example` is committed and `.env` ignored, and that the passwords are never printed
- `tests/test_compose.py`: `docker-compose.yml` reads the users and passwords from `.env`, every compose variable without a default is defined in `.env.example`, no compose file has the obsolete `version:` attribute, the server has its longer healthcheck start period, and the official OpenMetadata file is included

Every module also has an `if __name__ == "__main__":` block, which is tested too.

The detailed coverage report is generated by the pre-commit hook and it is available in [COVERAGE.md](COVERAGE.md) file.

It is also possible to run manually the individual tests:

- `uv run pytest`
- `uv run pytest tests/test_catalog.py`

## Running the code

OpenMetadata needs about 6 GB of memory for Docker. One command does everything.

First copy `.env.example` to `.env`, in PowerShell on Windows:

```powershell
Copy-Item .env.example .env
```

On macOS or Linux use `cp .env.example .env`. Then run, from the root of the repository:

```bash
uv run python -m openmetadata_hello_world
```

It works the same in PowerShell on Windows and in a Linux or macOS shell. It checks that Docker is running, then starts OpenMetadata and the two databases with `docker compose up -d --wait`, waits until the server and the databases answer (at most 5 minutes), then runs the seed, the analytics job and the catalog. The first start also downloads the images, which takes a few minutes. At the end it prints where to log in. The password is `OPENMETADATA_ADMIN_PASSWORD` in `.env`:

```text
Done. Open http://localhost:8585 and log in as admin@open-metadata.org. The password is OPENMETADATA_ADMIN_PASSWORD in .env
```

`docker compose up -d --wait` waits up to 20 minutes for the containers to become healthy. The OpenMetadata server gets 15 minutes to start before its healthcheck failures count, which is enough on slower machines. If `--wait` still fails or times out, the command keeps waiting until the server and the databases answer.

If Docker is not installed or not running, it stops straight away with a message that says so.

### Or step by step

1. Copy `.env.example` to `.env` if you have not done it yet, in PowerShell `Copy-Item .env.example .env`, on macOS or Linux `cp .env.example .env`. Then start OpenMetadata and the two databases:

   ```bash
   docker compose up -d
   docker compose ps
   ```

   Wait until `openmetadata_server` is `healthy`.

2. Load the fake data into the shop database, then build the analytics tables:

   ```bash
   uv run python -m openmetadata_hello_world.seed
   uv run python -m openmetadata_hello_world.build_analytics
   ```

3. Catalog both databases in OpenMetadata:

   ```bash
   uv run python -m openmetadata_hello_world.catalog
   ```

   The SDK logs a lot. At the end the script prints the result of the data quality tests:

   ```text
   Data quality tests:
     customers_email_not_null: Success
     orders_order_id_unique: Success
     orders_amount_positive: Success
   Open http://localhost:8585 and log in as admin@open-metadata.org
   ```

4. Open [http://localhost:8585](http://localhost:8585) and log in with the default admin, `admin@open-metadata.org` and password `admin`. Search for `customers`, or go to **Explore** > **Databases**, and open a table:
   - **Columns** has the descriptions and the `PII.Sensitive` tags, and the owner is at the top.
   - **Lineage** shows where the table comes from or goes to.
   - **Data Observability** > **Data Quality** has the tests and their results.

All the steps can be run again: the seed and the analytics job recreate their tables, and the catalog updates what is already there. To see a test fail, empty an email and run the catalog again:

```bash
docker exec shop_db psql -U shop -d shop -c "UPDATE customers SET email = NULL WHERE customer_id = 3"
uv run python -m openmetadata_hello_world.catalog
```

`customers_email_not_null` is now `Failed`. Run the seed again to fix it. `docker compose down` stops everything, and `docker compose down -v` also deletes the data.

Other useful commands:

| Command | What it does |
| --- | --- |
| `uv run python -m openmetadata_hello_world` | Does everything: starts Docker Compose, then runs the seed, the analytics job and the catalog |
| `uv run python -m openmetadata_hello_world.config` | Prints the settings, without the passwords |
| `uv run python -m openmetadata_hello_world.fake_data` | Prints the first fake customer, product and order |
| `uv run python -m openmetadata_hello_world.databases` | Prints the connection URLs, without the passwords, and the columns of every table |
| `uv run python -m openmetadata_hello_world.catalog_content` | Prints the tables, the lineage and the tests that the catalog adds |

## Results

These screenshots come from a run of the steps above against OpenMetadata 2.1.1.

The `customers` table with its description, the `Data Team` owner and the `PII.Sensitive` tag on the email:

![The customers table in OpenMetadata](images/customers.png)

The lineage of `customer_stats`, which comes from `orders` and `customers`:

![The lineage of customer_stats in OpenMetadata](images/lineage.png)

The data quality tests of `orders`:

![The data quality tests of orders in OpenMetadata](images/data-quality.png)

## List of activities

In the [TODO.md](TODO.md) file you can find the list of tasks and ongoing activities.

## Licensing and Acknowledgements

Have a look at [LICENSE.md](LICENSE.md). OpenMetadata is licensed under the Apache License 2.0, and `docker/openmetadata/docker-compose-postgres.yml` comes from its [repository], without its obsolete `version:` attribute(https://github.com/open-metadata/OpenMetadata).

## Outro

I hope this repository was interesting and thank you for taking the time to check it out. Let me know if you have any question and if you like the content that I create feel free to [buy me a coffee](https://www.buymeacoffee.com/simonerigoni).
