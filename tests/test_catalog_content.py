"""The catalog content matches the real tables, so no description, tag or test is lost."""

import runpy

import pytest
from sqlalchemy import Table

from openmetadata_hello_world import catalog_content as content
from openmetadata_hello_world import databases

TABLES = {
    content.CUSTOMERS: databases.CUSTOMERS,
    content.PRODUCTS: databases.PRODUCTS,
    content.ORDERS: databases.ORDERS,
    content.DAILY_SALES: databases.DAILY_SALES,
    content.CUSTOMER_STATS: databases.CUSTOMER_STATS,
}


def columns(fqn: str) -> list[str]:
    table: Table = TABLES[fqn]
    return table.columns.keys()


def test_fully_qualified_names() -> None:
    assert content.CUSTOMERS == "shop_postgres.shop.public.customers"
    assert content.DAILY_SALES == "analytics_mysql.default.analytics.daily_sales"


def test_every_table_and_every_column_has_a_description() -> None:
    assert list(content.TABLE_DOCS) == list(TABLES)
    for fqn, docs in content.TABLE_DOCS.items():
        assert docs.description
        assert list(docs.columns) == columns(fqn)
        assert all(docs.columns.values())


def test_pii_columns_exist() -> None:
    for fqn, pii_columns in content.PII_COLUMNS.items():
        assert set(pii_columns) <= set(columns(fqn))


def test_lineage_goes_from_shop_to_analytics_with_existing_columns() -> None:
    for edge in content.LINEAGE:
        assert edge.source.startswith(content.SHOP_SCHEMA)
        assert edge.target.startswith(content.ANALYTICS_SCHEMA)
        assert set(edge.columns) <= set(columns(edge.target))
        for source_columns in edge.columns.values():
            assert set(source_columns) <= set(columns(edge.source))


def test_every_analytics_table_has_lineage() -> None:
    assert {edge.target for edge in content.LINEAGE} == {
        content.DAILY_SALES,
        content.CUSTOMER_STATS,
    }


def test_test_cases_use_existing_columns_and_unique_names() -> None:
    names = []
    for fqn, test_cases in content.TEST_CASES.items():
        for test_case in test_cases:
            assert test_case["columnName"] in columns(fqn)
            names.append(test_case["name"])
    assert len(names) == len(set(names)) == 3


def test_python_dash_m_prints_the_content(capsys: pytest.CaptureFixture[str]) -> None:
    runpy.run_module("openmetadata_hello_world.catalog_content", run_name="__main__")
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == (
        len(content.TABLE_DOCS)
        + len(content.LINEAGE)
        + 3
        + len(content.GLOSSARY_TERMS)
        + len(content.GLOSSARY_TERM_RELATIONS)
    )
    assert f"{content.ORDERS} -> {content.DAILY_SALES}" in lines
    assert f"{content.ORDERS}: orders_amount_positive" in lines
    assert f"{content.GLOSSARY}.Revenue: The money paid for orders, in euro." in lines
    assert f"{content.GLOSSARY}.Revenue calculatedFrom {content.GLOSSARY}.Order" in lines


def test_glossary_terms_link_existing_columns() -> None:
    names = [term.name for term in content.GLOSSARY_TERMS]
    assert len(names) == len(set(names))
    assert {"Customer", "Revenue"} <= set(names)
    for term in content.GLOSSARY_TERMS:
        assert term.description
        assert term.columns
        for fqn, term_columns in term.columns.items():
            assert fqn in TABLES
            assert set(term_columns) <= set(columns(fqn))


def test_contract_describes_the_columns_of_orders() -> None:
    assert content.CONTRACT_TABLE == content.ORDERS
    assert list(content.CONTRACT_COLUMNS) == columns(content.ORDERS)
    assert content.CONTRACT_COLUMNS["order_id"].constraint == "PRIMARY_KEY"


def test_domain_holds_every_table_and_data_product_holds_the_analytics_tables() -> None:
    assert set(content.DOMAIN_ASSETS) == set(TABLES)
    assert content.DATA_PRODUCT_ASSETS == [content.DAILY_SALES, content.CUSTOMER_STATS]
    assert content.DOMAIN and content.DATA_PRODUCT


def test_glossary_term_relations_link_existing_terms() -> None:
    names = {term.name for term in content.GLOSSARY_TERMS}
    assert len(content.GLOSSARY_TERM_RELATIONS) == 4
    assert content.GLOSSARY_TERM_RELATIONS == [
        ("Country", "relatedTo", "Customer"),
        ("Order", "relatedTo", "Customer"),
        ("Product", "partOf", "Order"),
        ("Revenue", "calculatedFrom", "Order"),
    ]
    linked = set()
    for source, relation_type, target in content.GLOSSARY_TERM_RELATIONS:
        assert source in names and target in names
        assert source != target
        assert relation_type in {"relatedTo", "partOf", "calculatedFrom"}
        linked |= {source, target}
    # Every term has a relation, so Ontology Explorer shows no isolated term
    assert linked == names
