# OpenMetadata Hello World: design

Date: 2026-12-03. Approved by Simone ("Yes, go ahead").

## Goal

A small, standalone showcase of [OpenMetadata](https://open-metadata.org/): two databases with fake
data, catalogued by a Python script that uses the OpenMetadata SDK. It does not depend on the other
hello_world repositories.

## Pieces

| Piece | What it is |
| --- | --- |
| `docker-compose.yml` | Includes the official OpenMetadata 2.1.1 compose file (server, Postgres, Elasticsearch, migrations, ingestion) and adds the two fake-data databases |
| Postgres `shop` | `customers`, `products` and `orders`, generated with Faker and a fixed seed |
| MySQL `analytics` | `daily_sales` and `customer_stats`, built from the shop tables by a Python job |
| `seed` | Generates the fake data and loads it into `shop` |
| `build_analytics` | Reads `shop`, computes the two analytics tables in Python and writes them to `analytics` |
| `catalog` | Logs in to OpenMetadata, ingests both databases, adds descriptions, PII tags, an owner, lineage and data quality tests, and runs the tests |

## Decisions

- **Official compose file, unchanged.** It is copied to `docker/openmetadata/` and included from
  `docker-compose.yml`, so an upgrade is a copy of the new release file. The shop database uses host
  port 5433 because the OpenMetadata Postgres already uses 5432.
- **SDK pinned to the server version.** `openmetadata-ingestion==2.1.1.0` matches the 2.1.1 server.
  The client and the server must have the same version.
- **Python 3.15**, as dagster_hello_world. `openmetadata-ingestion` 2.1.1.0 installs and imports on
  3.15, so no older version is needed.
- **SQLAlchemy Core** for the tables (it is already a dependency of the SDK). The same table
  definitions work on Postgres, MySQL and on SQLite in the tests.
- **Ingestion runs in-process** with `MetadataWorkflow`, not through the Airflow container, so the
  catalog script is one command and easy to read.
- **Login with the default admin** (`admin@open-metadata.org` / `admin`), whose access token is used
  by the SDK. Simple for a local showcase. The password comes from `.env` and is never printed.
- **Data quality as code.** The tests are defined in the `TestSuiteWorkflow` processor config, which
  creates the test cases and runs them in one go. The database credentials are passed in the
  workflow config, because the server hides them when they are read back.
- **Owner**: a `Data Team` group team, created by the script, owns every table.
- **PII**: `first_name`, `last_name`, `email` and `phone` get `PII.Sensitive`.
- **Lineage**: `orders` feeds `daily_sales`; `customers` and `orders` feed `customer_stats`, with
  column lineage. `products` has no downstream table, because the order amount already includes
  the price.
- **Data quality tests**: no null `customers.email`, unique `orders.order_id`, positive
  `orders.amount` (at least 0.01).

## Testing

No Docker and no network in the tests: the fake data and the analytics transforms are pure
functions, the seed and build jobs run on SQLite, and the catalog builders return plain dicts and
SDK request objects. The catalog steps run against a fake OpenMetadata client and fake workflows.
The goal is 100% coverage, like dagster_hello_world.

## Conventions

Copied from dagster_hello_world: uv, src layout, `config.py` with a mandatory `.env` unless `ENV`
is set, aligned `.env.example`, a `__main__` block in every module, ruff, pyright, pytest-cov with a
tracked `COVERAGE.md`, pre-commit (ruff-format also formats markdown), renovate, FUNDING and the
shared CI `python-uv-ci.yml` v1.4.
