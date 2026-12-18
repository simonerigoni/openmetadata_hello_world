# OpenMetadata Hello World

## Data

This folder contains the data used by the project.

All the data is fake. `uv run python -m openmetadata_hello_world.fake_data` prints the first rows.

- **customers**: 50 people with a name, an email on the reserved `example.com` domain (so no one ever gets mail), a phone number, one of five countries and a sign-up day.
- **products**: 20 things of three categories (Kitchen, Office and Outdoor) with a price between 2 and 99 euro.
- **orders**: 500 orders from 2026-11-01 to 2026-11-30. Every order is one product bought 1 to 5 times, and its amount is the quantity times the price.
- **daily_sales**: one row per day with the number of orders, the items sold and the revenue.
- **customer_stats**: one row per customer with their country, number of orders, total spent and first and last order day. Customers who never ordered have 0 orders.

The tables are defined in `src/openmetadata_hello_world/databases.py`. The databases live in Docker volumes, so they survive a restart.
