# OpenMetadata Hello World

## TODO

Overview of the status of the tasks of this project.

## Tasks

### To do

- [ ] Add a Medium story and a Blogspot post about the project

### In Progress

- [ ] None

### Done ✓

- [x] Project initialization
- [x] Docker Compose with OpenMetadata 2.1.2 and the two databases
- [x] Fake shop data with Faker in Postgres
- [x] Analytics tables in MySQL built from the shop data
- [x] Metadata ingestion of both databases with the OpenMetadata SDK
- [x] Table and column descriptions, PII tags and an owner
- [x] Table and column lineage from the shop to the analytics tables
- [x] Data quality tests as code
- [x] Login info in `.env`, other settings as constants in `config.py`
- [x] Screenshots of the OpenMetadata UI
- [x] Use uv and pre-commit
- [x] Add CI
- [x] One command that does everything
- [x] Glossary with the business terms of the shop, like revenue and customer, linked to the columns
- [x] Profiler, so OpenMetadata shows the statistics of every column
- [x] Upgrade to OpenMetadata 2.1.2
- [x] Clear error messages when a step fails
- [x] Start the Airflow container only with the `airflow` profile
- [x] Data contract for the `orders` table, with its validation
- [x] Sales domain and Shop analytics data product
- [x] Search the columns tagged `PII.Sensitive` through the SDK
- [x] Version history of the `customers` table
- [x] Project structure, troubleshooting and clean up in the README, and AI-mode screenshots from OpenMetadata 2.1.2
- [x] Automatic Service Lineage indexing through the Search Indexing API
- [x] Relationships between the glossary terms, shown in the Ontology Explorer
