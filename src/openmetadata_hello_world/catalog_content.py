# What the catalog says about the two databases: descriptions, PII, owner, lineage, tests,
# glossary and its term relationships, data contract, domain and data product.
# Plain data, so it is easy to read and to change. catalog.py sends it to OpenMetadata.
#
# python -m openmetadata_hello_world.catalog_content

from typing import NamedTuple

from openmetadata_hello_world import config

# The names of the two database services in OpenMetadata
SHOP_SERVICE = "shop_postgres"
ANALYTICS_SERVICE = "analytics_mysql"

# The schema of the shop tables, the default one of Postgres
SHOP_DB_SCHEMA = "public"

# Fully qualified names (FQN) are service.database.schema.table. MySQL has no databases above the
# schemas, so OpenMetadata calls its database "default".
SHOP_SCHEMA = f"{SHOP_SERVICE}.{config.SHOP_DB_NAME}.{SHOP_DB_SCHEMA}"
ANALYTICS_SCHEMA = f"{ANALYTICS_SERVICE}.default.{config.ANALYTICS_DB_NAME}"
CUSTOMERS = f"{SHOP_SCHEMA}.customers"
PRODUCTS = f"{SHOP_SCHEMA}.products"
ORDERS = f"{SHOP_SCHEMA}.orders"
DAILY_SALES = f"{ANALYTICS_SCHEMA}.daily_sales"
CUSTOMER_STATS = f"{ANALYTICS_SCHEMA}.customer_stats"


class TableDocs(NamedTuple):
    description: str
    columns: dict[str, str]


TABLE_DOCS = {
    CUSTOMERS: TableDocs(
        "People who signed up to the shop. Fake data made with Faker.",
        {
            "customer_id": "Unique id of the customer.",
            "first_name": "First name.",
            "last_name": "Last name.",
            "email": "Email address, always on the reserved example.com domain.",
            "phone": "Phone number.",
            "country": "Country the customer lives in.",
            "signup_date": "Day the customer signed up.",
        },
    ),
    PRODUCTS: TableDocs(
        "Things the shop sells.",
        {
            "product_id": "Unique id of the product.",
            "name": "Name shown in the shop.",
            "category": "Kitchen, Office or Outdoor.",
            "price": "Price of one item in euro.",
        },
    ),
    ORDERS: TableDocs(
        "One row per order. An order is one product, bought one or more times.",
        {
            "order_id": "Unique id of the order.",
            "customer_id": "Customer who placed the order.",
            "product_id": "Product that was bought.",
            "quantity": "Number of items, from 1 to 5.",
            "amount": "Total paid in euro: quantity times the price of the product.",
            "order_date": "Day the order was placed.",
        },
    ),
    DAILY_SALES: TableDocs(
        "Sales of every day, built from the shop orders by build_analytics.",
        {
            "sales_date": "Day of the sales.",
            "orders": "Number of orders placed that day.",
            "items_sold": "Number of items sold that day.",
            "revenue": "Total amount of the orders of the day in euro.",
        },
    ),
    CUSTOMER_STATS: TableDocs(
        "One row per customer with their orders, built by build_analytics.",
        {
            "customer_id": "Customer of the shop.",
            "country": "Country of the customer.",
            "orders": "Number of orders, 0 for customers who never ordered.",
            "total_spent": "Total amount of all the orders in euro.",
            "first_order_date": "Day of the first order, empty without orders.",
            "last_order_date": "Day of the last order, empty without orders.",
        },
    ),
}

# Personal data. PII.Sensitive comes with OpenMetadata, in the PII classification.
PII_TAG = "PII.Sensitive"
PII_COLUMNS = {CUSTOMERS: ["first_name", "last_name", "email", "phone"]}

# Every table gets this team as owner
OWNER_TEAM = "data_team"
OWNER_TEAM_DISPLAY_NAME = "Data Team"


class LineageEdge(NamedTuple):
    source: str
    target: str
    # Column of the target table: the columns of the source table it is computed from
    columns: dict[str, list[str]]


LINEAGE_DESCRIPTION = "Computed in Python by openmetadata_hello_world.build_analytics"
LINEAGE = [
    LineageEdge(
        ORDERS,
        DAILY_SALES,
        {
            "sales_date": ["order_date"],
            "orders": ["order_id"],
            "items_sold": ["quantity"],
            "revenue": ["amount"],
        },
    ),
    LineageEdge(
        CUSTOMERS, CUSTOMER_STATS, {"customer_id": ["customer_id"], "country": ["country"]}
    ),
    LineageEdge(
        ORDERS,
        CUSTOMER_STATS,
        {
            "orders": ["order_id"],
            "total_spent": ["amount"],
            "first_order_date": ["order_date"],
            "last_order_date": ["order_date"],
        },
    ),
]

# Data quality tests, per table. testDefinitionName is one of the test definitions that come with
# OpenMetadata. The server lists them all at /api/v1/dataQuality/testDefinitions.
TEST_CASES = {
    CUSTOMERS: [
        {
            "name": "customers_email_not_null",
            "testDefinitionName": "columnValuesToBeNotNull",
            "columnName": "email",
        },
    ],
    ORDERS: [
        {
            "name": "orders_order_id_unique",
            "testDefinitionName": "columnValuesToBeUnique",
            "columnName": "order_id",
        },
        {
            "name": "orders_amount_positive",
            "testDefinitionName": "columnValuesToBeBetween",
            "columnName": "amount",
            # The smallest amount is one cent. maxValue is left out, so there is no upper limit.
            "parameterValues": [{"name": "minValue", "value": "0.01"}],
        },
    ],
}

# Glossary of the business terms of the shop. Each term is linked to the columns it describes,
# and OpenMetadata shows glossary terms on columns like tags.
GLOSSARY = "shop"
GLOSSARY_DISPLAY_NAME = "Shop"
GLOSSARY_DESCRIPTION = "Business terms of the shop and its analytics."


class GlossaryTerm(NamedTuple):
    name: str
    description: str
    # Table: the columns of that table that the term describes
    columns: dict[str, list[str]]


GLOSSARY_TERMS = [
    GlossaryTerm(
        "Customer",
        "A person who signed up to the shop.",
        {CUSTOMERS: ["customer_id"], ORDERS: ["customer_id"], CUSTOMER_STATS: ["customer_id"]},
    ),
    GlossaryTerm(
        "Product",
        "A thing that the shop sells.",
        {PRODUCTS: ["product_id"], ORDERS: ["product_id"]},
    ),
    GlossaryTerm(
        "Order",
        "One purchase of one product by a customer.",
        {ORDERS: ["order_id"], DAILY_SALES: ["orders"], CUSTOMER_STATS: ["orders"]},
    ),
    GlossaryTerm(
        "Revenue",
        "The money paid for orders, in euro.",
        {ORDERS: ["amount"], DAILY_SALES: ["revenue"], CUSTOMER_STATS: ["total_spent"]},
    ),
    GlossaryTerm(
        "Country",
        "The country a customer lives in.",
        {CUSTOMERS: ["country"], CUSTOMER_STATS: ["country"]},
    ),
]


# Relationships between the glossary terms, shown in Governance > Ontology Explorer.
# Each one is (source term, relation type, target term). The relation types are the ones built
# into OpenMetadata: "relatedTo" goes both ways, "partOf" points from the part to the whole,
# and "calculatedFrom" points from the result to what it is calculated from. OpenMetadata adds
# the opposite relations itself, "hasPart" and "usedToCalculate".
GLOSSARY_TERM_RELATIONS = [
    ("Country", "relatedTo", "Customer"),
    ("Order", "relatedTo", "Customer"),
    ("Product", "partOf", "Order"),
    ("Revenue", "calculatedFrom", "Order"),
]


# Data contract of the orders table: the columns it promises, and a rule that it has an owner.
# The data types are the ones OpenMetadata reads from Postgres.
CONTRACT_TABLE = ORDERS
CONTRACT_NAME = "orders_contract"
CONTRACT_DISPLAY_NAME = "Orders contract"
CONTRACT_DESCRIPTION = "What the orders table promises: its columns and an owner."


class ContractColumn(NamedTuple):
    data_type: str
    constraint: str | None = None


CONTRACT_COLUMNS = {
    "order_id": ContractColumn("INT", "PRIMARY_KEY"),
    "customer_id": ContractColumn("INT"),
    "product_id": ContractColumn("INT"),
    "quantity": ContractColumn("INT"),
    "amount": ContractColumn("NUMERIC"),
    "order_date": ContractColumn("DATE"),
}

# A semantics rule is a JSON Logic expression on the table. This one checks that the table has
# an owner: some owner has a fully qualified name.
OWNER_RULE_NAME = "Owners is set"
OWNER_RULE_DESCRIPTION = "The table must have an owner."
OWNER_RULE = '{"and":[{"some":[{"var":"owners"},{"!=":[{"var":"fullyQualifiedName"},null]}]}]}'


# Domain and data product: the Sales domain groups all five tables of the shop and its
# analytics, and the Shop analytics data product holds the two analytics tables.
DOMAIN = "sales"
DOMAIN_DISPLAY_NAME = "Sales"
DOMAIN_DESCRIPTION = "The data of the shop and of its analytics."
DOMAIN_ASSETS = [CUSTOMERS, PRODUCTS, ORDERS, DAILY_SALES, CUSTOMER_STATS]
DATA_PRODUCT = "shop_analytics"
DATA_PRODUCT_DISPLAY_NAME = "Shop analytics"
DATA_PRODUCT_DESCRIPTION = "The analytics tables built from the shop data."
DATA_PRODUCT_ASSETS = [DAILY_SALES, CUSTOMER_STATS]

if __name__ == "__main__":
    for fqn, docs in TABLE_DOCS.items():
        print(f"{fqn}: {docs.description}")
    for edge in LINEAGE:
        print(f"{edge.source} -> {edge.target}")
    for fqn, test_cases in TEST_CASES.items():
        for test_case in test_cases:
            print(f"{fqn}: {test_case['name']}")
    for term in GLOSSARY_TERMS:
        print(f"{GLOSSARY}.{term.name}: {term.description}")
    for source, relation_type, target in GLOSSARY_TERM_RELATIONS:
        print(f"{GLOSSARY}.{source} {relation_type} {GLOSSARY}.{target}")
