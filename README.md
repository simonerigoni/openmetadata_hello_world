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
- **Adds a glossary** with the business terms of the shop, like `Customer` and `Revenue`, and links every term to the columns it describes.
- **Runs the profiler**, so OpenMetadata shows the statistics of every column.
- **Adds data quality tests** and runs them: no null `customers.email`, unique `orders.order_id` and positive `orders.amount`.
- **Adds a data contract** to `orders`, with the columns it promises and a rule that it has an owner, and validates it.
- **Adds a domain and a data product**: the `Sales` domain, and the `Shop analytics` data product with the two analytics tables.
- **Searches** the columns tagged `PII.Sensitive` through the SDK, and prints them.
- **Reads the version history** of `customers`, and prints what changed in every version.
- **Indexes the lineage between the services** for search, so the **Lineage** page shows `shop_postgres` and `analytics_mysql` linked, and prints it.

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
- [openmetadata-ingestion](https://pypi.org/project/openmetadata-ingestion/) 2.1.2.0, the OpenMetadata SDK, with the `postgres` and `mysql` extras. It must have the same version as the server, so it is pinned.
- [faker](https://faker.readthedocs.io/) for the fake data.
- [python-dotenv](https://pypi.org/project/python-dotenv/) for the login info in `.env`.
- [sqlalchemy](https://www.sqlalchemy.org/) for the tables. It is already a dependency of the SDK, and the same table definitions work on Postgres, on MySQL and on the SQLite of the tests.

It is a Python package with the `src` layout, built with `uv_build`.

The Docker images are pinned in `docker-compose.yml`: OpenMetadata 2.1.2 (server, Postgres, Elasticsearch 9.3.0 and the Airflow ingestion), `postgres:18.7` for the shop and `mysql:8.4.13` for the analytics. The OpenMetadata part is the official [docker-compose-postgres.yml](https://github.com/open-metadata/OpenMetadata/releases/tag/2.1.2-release) of the 2.1.2 release, copied to `docker/openmetadata/` and included by `docker-compose.yml`. The only change is that its obsolete top-level `version:` attribute is removed. `docker-compose.yml` also gives the OpenMetadata server a longer healthcheck start period, so it has time to start on slower machines. The official file also starts Airflow, which runs ingestion pipelines from the UI. This project does not use it, because it runs the ingestion, the profiler and the data quality tests in process with the SDK, so `docker-compose.yml` starts Airflow only with the `airflow` profile: `docker compose --profile airflow up -d`. Without Airflow, ingestion pipelines cannot be run from the UI. To upgrade, copy the file of the new release and bump `openmetadata-ingestion` to the same version.

## Project structure

The package lives in `src/openmetadata_hello_world`, in the `src` layout:

```text
src/openmetadata_hello_world
├── __main__.py          # the one command: starts Docker Compose, then seed, build_analytics and catalog
├── config.py            # settings: the login info from .env, the rest as constants
├── fake_data.py         # the fake customers, products and orders, made with Faker
├── databases.py         # the tables and how to connect to the two databases
├── seed.py              # loads the fake data into the Postgres shop database
├── build_analytics.py   # builds the MySQL analytics tables from the shop tables
├── catalog_content.py   # what the catalog adds: descriptions, tags, glossary, lineage, tests, contract, domain
└── catalog.py           # catalogs both databases in OpenMetadata with the SDK
```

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

Tests are implemented using `pytest` and coverage is tracked with `pytest-cov`. See [tests/TESTS.md](tests/TESTS.md) for how to run them and what each test file covers; the coverage report is in [tests/COVERAGE.md](tests/COVERAGE.md).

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

   The SDK logs a lot. At the end the script prints the columns tagged `PII.Sensitive` that it found with the search, the version history of `customers`, the lineage between the services, and the result of the data quality tests and of the data contract:

   ```text
   Search: 4 columns tagged PII.Sensitive:
     shop_postgres.shop.public.customers.email
     shop_postgres.shop.public.customers.first_name
     shop_postgres.shop.public.customers.last_name
     shop_postgres.shop.public.customers.phone
   Versions of shop_postgres.shop.public.customers:
     0.1: created
     0.2: added description
     ...
   Service lineage: shop_postgres -> analytics_mysql
   Data quality tests:
     customers_email_not_null: Success
     orders_order_id_unique: Success
     orders_amount_positive: Success
     orders_contract: Success
   Open http://localhost:8585 and log in as admin@open-metadata.org
   ```

   The versions depend on the history of the table, so they can be different.

4. Open [http://localhost:8585](http://localhost:8585) and log in as `OPENMETADATA_ADMIN_EMAIL`, with the password `OPENMETADATA_ADMIN_PASSWORD` in `.env`. Search for `customers`, or go to **Explore** > **Databases**, and open a table:
   - **Columns** has the descriptions and the `PII.Sensitive` tags, and the owner is at the top.
   - **Lineage** shows where the table comes from or goes to.
   - **Data Observability** > **Data Quality** has the tests and their results.
   - **Data Observability** > **Column Profile** has the statistics of every column, like the number of distinct values and of nulls.
   - The **Glossary Terms** column of the **Columns** tab shows the glossary terms of each column. **Govern** > **Glossary** > **Shop** lists all the terms.
   - **Contract** of `orders` has the data contract and the result of its validation.
   - **Domains** at the top of `daily_sales` and `customer_stats` shows `Sales`. **Data Marketplace** > **Data Products** > **Shop analytics** has the two analytics tables in its **Assets** tab.
   - The version at the top right of a table opens its version history.

   **Lineage** in the menu on the left shows the lineage between the two database services, from `shop_postgres` to `analytics_mysql`.

All the steps can be run again: the seed and the analytics job recreate their tables, and the catalog updates what is already there. To see a test fail, empty an email and run the catalog again:

```bash
docker exec shop_db psql -U shop -d shop -c "UPDATE customers SET email = NULL WHERE customer_id = 3"
uv run python -m openmetadata_hello_world.catalog
```

`customers_email_not_null` is now `Failed`. Run the seed again to fix it.

Other useful commands:

| Command | What it does |
| --- | --- |
| `uv run python -m openmetadata_hello_world` | Does everything: starts Docker Compose, then runs the seed, the analytics job and the catalog |
| `uv run python -m openmetadata_hello_world.config` | Prints the settings, without the passwords |
| `uv run python -m openmetadata_hello_world.fake_data` | Prints the first fake customer, product and order |
| `uv run python -m openmetadata_hello_world.databases` | Prints the connection URLs, without the passwords, and the columns of every table |
| `uv run python -m openmetadata_hello_world.catalog_content` | Prints the tables, the lineage, the tests and the glossary terms that the catalog adds |

### Troubleshooting

- **Docker is not installed or not running**: the one command stops straight away with a message that says so. Start Docker Desktop and try again.
- **OpenMetadata needs memory**: give Docker about 6 GB of memory. With less, the OpenMetadata server can stop or stay unhealthy.
- **A port is already used**: the project uses port 8585 for OpenMetadata, 5433 for the shop database and 3306 for the analytics database. If another program, like a local MySQL on port 3306, already uses one of them, Docker Compose cannot start that container. Stop the other program, or change the port on the left side of `ports` in `docker-compose.yml` and the same port in `config.py`.
- **The first start is slow**: it downloads the images, which takes a few minutes, and the OpenMetadata server needs a few minutes to start. `docker compose ps -a` shows the state of every container, and `docker compose logs openmetadata-server` shows why the server does not start.
- **OpenMetadata refused the login**: check `OPENMETADATA_ADMIN_EMAIL` and `OPENMETADATA_ADMIN_PASSWORD` in `.env`.
- **The databases keep an old user or password**: they only create their users and passwords the first time they start, on an empty volume. Delete the volumes with `docker compose down -v` and start again.
- **Lineage in the menu on the left is empty**: the page reads the lineage between the services from the search index. The catalog reindexes the two database services at the end, so the page shows them. If it is still empty, go to **Settings** > **Applications** > **Search Indexing** and click **Run now**.
- **The row count of the column profile is -1**: the profiler reads the row count from the statistics of Postgres, which are not there yet just after the seed recreates the tables. It is right after a later run, or after `docker exec shop_db psql -U shop -d shop -c "ANALYZE"`.

### Clean up

`docker compose down` stops and removes the containers, and keeps the data in the Docker volumes. `docker compose down -v` also deletes the volumes, with the data of OpenMetadata and of the two databases. To also remove the Airflow container, if it was started, use `docker compose --profile airflow down`.

## Results

The screenshots come from a run of the steps above against OpenMetadata 2.1.2.

The `customers` table with its description, the `Data Team` owner and the `PII.Sensitive` tag on the email:

![The customers table in OpenMetadata](images/customers.png)

The lineage of `customer_stats`, which comes from `orders` and `customers`:

![The lineage of customer_stats in OpenMetadata](images/lineage.png)

The data quality tests of `orders`:

![The data quality tests of orders in OpenMetadata](images/data-quality.png)

The column profile of `orders`, with the row count and the statistics of every column:

![The column profile of orders in OpenMetadata](images/column-profile.png)

The `Shop` glossary with its five business terms:

![The Shop glossary in OpenMetadata](images/glossary.png)

The data contract of `orders`, with its columns and the result of the schema validation:

![The data contract of orders in OpenMetadata](images/data-contract.png)

The `Shop analytics` data product of the `Sales` domain, with its two analytics tables:

![The Shop analytics data product in OpenMetadata](images/data-product.png)

## List of activities

In the [TODO.md](TODO.md) file you can find the list of tasks and ongoing activities.

## Licensing and Acknowledgements

Have a look at [LICENSE.md](LICENSE.md). OpenMetadata is licensed under the Apache License 2.0, and `docker/openmetadata/docker-compose-postgres.yml` comes from its [repository](https://github.com/open-metadata/OpenMetadata), without its obsolete `version:` attribute.

## Outro

I hope this repository was interesting and thank you for taking the time to check it out. Let me know if you have any question and if you like the content that I create feel free to [buy me a coffee](https://www.buymeacoffee.com/simonerigoni).
