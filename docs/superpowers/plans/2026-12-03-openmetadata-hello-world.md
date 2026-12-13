# OpenMetadata Hello World: implementation plan

Spec: [2026-12-03-openmetadata-hello-world-design.md](../specs/2026-12-03-openmetadata-hello-world-design.md)

Every task is test first: write the failing test, see it fail, write the code, see it pass, commit.

1. **Scaffolding.** `pyproject.toml` (uv_build, Python 3.15, `openmetadata-ingestion[postgres,mysql]==2.1.1.0`,
   `faker`, `sqlalchemy`, `python-dotenv`), `.python-version`, `.env.example`, `.gitignore`,
   `.pre-commit-config.yaml`, `renovate.json`, `.github` (FUNDING, GITHUB.md, CI calling
   `python-uv-ci.yml@47b0f4c` v1.4), `uv.lock`.
2. **config.py.** Paths, the mandatory `.env`, the database and OpenMetadata settings, the fake data
   sizes. The `__main__` block prints the passwords as `X is set = True/False`.
3. **databases.py.** SQLAlchemy Core tables of `shop` and `analytics`, and the two connection URLs.
4. **fake_data.py.** `Customer`, `Product` and `Order` named tuples; `make_customers`,
   `make_products`, `make_orders`, all deterministic with a fixed seed.
5. **seed.py.** `seed(engine, ...)` recreates the shop tables and loads the rows. Tested on SQLite.
6. **build_analytics.py.** Pure `daily_sales(orders)` and `customer_stats(customers, orders)`, plus
   `build(shop_engine, analytics_engine)`. Tested on SQLite.
7. **catalog_content.py.** What the catalog says: FQNs, table and column descriptions, PII columns,
   lineage edges and test cases, as plain data.
8. **catalog.py.** Pure builders (login request, ingestion and test suite workflow configs, tag
   labels, lineage details, owner reference) and the steps (`login`, `ingest`, `describe`, `tag`,
   `own`, `link`, `test`, `run`), tested with a fake client and fake workflows.
9. **docker-compose.yml.** The official OpenMetadata 2.1.1 compose file in `docker/openmetadata/`,
   included unchanged, plus `shop-db` (Postgres 18.7, host port 5433) and `analytics-db`
   (MySQL 8.4.13, host port 3306).
10. **Docs.** README (walkthrough: `docker compose up -d`, seed, build_analytics, catalog, open
    http://localhost:8585 with `admin@open-metadata.org` / `admin`), a lineage diagram, `data/DATA.md`,
    `TODO.md`, `COVERAGE.md`.
11. **Review and verification.** Code review of the whole diff, pre-commit on all files, gitleaks, and
    an end-to-end run against a real OpenMetadata if the box can run one.
