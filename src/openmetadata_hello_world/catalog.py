# Catalog the two databases in OpenMetadata: ingest them, describe them, tag the personal data,
# give them an owner, add the glossary and its term relationships, add the domain and data product, draw the lineage, run
# the profiler, run the data quality tests, add and validate the data contract, search the PII
# columns, read the version history and index the lineage between the services for search
#
# python -m openmetadata_hello_world.catalog

import base64
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any, NamedTuple, cast

from metadata.generated.schema.api.data.createDataContract import CreateDataContractRequest
from metadata.generated.schema.api.data.createGlossary import CreateGlossaryRequest
from metadata.generated.schema.api.data.createGlossaryTerm import CreateGlossaryTermRequest
from metadata.generated.schema.api.domains.createDataProduct import CreateDataProductRequest
from metadata.generated.schema.api.domains.createDomain import CreateDomainRequest
from metadata.generated.schema.api.lineage.addLineage import AddLineageRequest
from metadata.generated.schema.api.teams.createTeam import CreateTeamRequest
from metadata.generated.schema.entity.data.table import (
    Column,
    ColumnName,
    Constraint,
    DataType,
    Table,
)
from metadata.generated.schema.entity.domains.domain import DomainType
from metadata.generated.schema.entity.services.connections.metadata.openMetadataConnection import (
    OpenMetadataConnection,
)
from metadata.generated.schema.entity.teams.team import TeamType
from metadata.generated.schema.tests.testCase import TestCase
from metadata.generated.schema.type.basic import (
    EntityName,
    FullyQualifiedEntityName,
    Markdown,
    SemanticsRule,
    Uuid,
)
from metadata.generated.schema.type.entityHistory import EntityVersionHistory
from metadata.generated.schema.type.entityLineage import (
    ColumnLineage,
    EntitiesEdge,
    LineageDetails,
)
from metadata.generated.schema.type.entityReference import EntityReference
from metadata.generated.schema.type.entityReferenceList import EntityReferenceList
from metadata.generated.schema.type.status import EntityStatus
from metadata.generated.schema.type.tagLabel import LabelType, State, TagFQN, TagLabel, TagSource
from metadata.ingestion.models.table_metadata import ColumnDescription, ColumnTag

# The client and the workflows are used through their modules, so the tests can replace them
from metadata.ingestion.ometa import ometa_api
from metadata.ingestion.ometa.client import APIError
from metadata.workflow import data_quality, profiler
from metadata.workflow import metadata as metadata_workflow

from openmetadata_hello_world import catalog_content as content
from openmetadata_hello_world import config

# How long to wait for the validation of the data contract to end
CONTRACT_TIMEOUT_SECONDS = 120
CONTRACT_POLL_SECONDS = 2
# How long to wait for the search index, which is updated a little after each change
SEARCH_TIMEOUT_SECONDS = 60
SEARCH_POLL_SECONDS = 2

# Login


def login_request(url: str, email: str, password: str) -> urllib.request.Request:
    """The request of the login page of the UI. It sends the password in base64."""
    body = {"email": email, "password": base64.b64encode(password.encode()).decode()}
    return urllib.request.Request(
        f"{url}/api/v1/users/login",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )


def login(url: str, email: str, password: str) -> str:
    """Log in like the UI does and return the access token, which the SDK uses as JWT token."""
    try:
        with urllib.request.urlopen(login_request(url, email, password), timeout=30) as response:
            return json.load(response)["accessToken"]
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise RuntimeError(
                f"OpenMetadata refused the login of {email}. Check OPENMETADATA_ADMIN_EMAIL and"
                " OPENMETADATA_ADMIN_PASSWORD in .env."
            ) from None
        raise


# Pure builders of the workflow configs and of the SDK requests


def server_config(url: str, token: str) -> dict[str, Any]:
    return {
        "hostPort": f"{url}/api",
        "authProvider": "openmetadata",
        "securityConfig": {"jwtToken": token},
    }


def shop_connection() -> dict[str, Any]:
    return {
        "type": "Postgres",
        "username": config.SHOP_DB_USER,
        "authType": {"password": config.SHOP_DB_PASSWORD},
        "hostPort": f"{config.SHOP_DB_HOST}:{config.SHOP_DB_PORT}",
        "database": config.SHOP_DB_NAME,
    }


def analytics_connection() -> dict[str, Any]:
    return {
        "type": "Mysql",
        "username": config.ANALYTICS_DB_USER,
        "authType": {"password": config.ANALYTICS_DB_PASSWORD},
        "hostPort": f"{config.ANALYTICS_DB_HOST}:{config.ANALYTICS_DB_PORT}",
        # Read only this schema, not the system schemas of MySQL
        "databaseSchema": config.ANALYTICS_DB_NAME,
    }


class Service(NamedTuple):
    name: str
    source_type: str
    connection: Callable[[], dict[str, Any]]
    # The only schema to ingest, so the system tables like information_schema are left out
    schema: str


SERVICES = [
    Service(content.SHOP_SERVICE, "postgres", shop_connection, content.SHOP_DB_SCHEMA),
    Service(content.ANALYTICS_SERVICE, "mysql", analytics_connection, config.ANALYTICS_DB_NAME),
]


def ingestion_config(
    service_name: str,
    source_type: str,
    connection: dict[str, Any],
    schema: str,
    url: str,
    token: str,
) -> dict[str, Any]:
    """The config of a metadata ingestion, the same as the YAML of `metadata ingest`.

    It creates the database service if it does not exist yet and reads the tables and columns of
    one schema.
    """
    return {
        "source": {
            "type": source_type,
            "serviceName": service_name,
            "serviceConnection": {"config": connection},
            "sourceConfig": {
                "config": {
                    "type": "DatabaseMetadata",
                    # A regular expression, so ^ and $ keep out schemas that only contain the name
                    "schemaFilterPattern": {"includes": [f"^{schema}$"]},
                }
            },
        },
        "sink": {"type": "metadata-rest", "config": {}},
        "workflowConfig": {"openMetadataServerConfig": server_config(url, token)},
    }


def test_suite_config(
    table_fqn: str,
    service_name: str,
    connection: dict[str, Any],
    test_cases: list[dict[str, Any]],
    url: str,
    token: str,
) -> dict[str, Any]:
    """The config of a data quality run on one table: it creates the test cases and runs them."""
    return {
        "source": {
            "type": "testsuite",
            "serviceName": service_name,
            "sourceConfig": {
                "config": {
                    "type": "TestSuite",
                    "entityFullyQualifiedName": table_fqn,
                    # The server hides the stored password, so the run gets it from here
                    "serviceConnections": [
                        {"serviceName": service_name, "serviceConnection": {"config": connection}}
                    ],
                }
            },
        },
        "processor": {"type": "orm-test-runner", "config": {"testCases": test_cases}},
        "sink": {"type": "metadata-rest", "config": {}},
        "workflowConfig": {"openMetadataServerConfig": server_config(url, token)},
    }


def profiler_config(
    service_name: str,
    source_type: str,
    connection: dict[str, Any],
    schema: str,
    url: str,
    token: str,
) -> dict[str, Any]:
    """The config of a profiler run on one database: it computes the statistics of every column."""
    return {
        "source": {
            "type": source_type,
            "serviceName": service_name,
            "serviceConnection": {"config": connection},
            "sourceConfig": {
                "config": {
                    "type": "Profiler",
                    "schemaFilterPattern": {"includes": [f"^{schema}$"]},
                }
            },
        },
        "processor": {"type": "orm-profiler", "config": {}},
        "sink": {"type": "metadata-rest", "config": {}},
        "workflowConfig": {"openMetadataServerConfig": server_config(url, token)},
    }


def pii_tag_label() -> TagLabel:
    return TagLabel(
        tagFQN=TagFQN(content.PII_TAG),
        source=TagSource.Classification,
        labelType=LabelType.Manual,
        state=State.Confirmed,
    )


def glossary_tag_label(term_name: str) -> TagLabel:
    """A glossary term is linked to a column as a tag whose source is the glossary."""
    return TagLabel(
        tagFQN=TagFQN(f"{content.GLOSSARY}.{term_name}"),
        source=TagSource.Glossary,
        labelType=LabelType.Manual,
        state=State.Confirmed,
    )


def lineage_request(
    edge: content.LineageEdge, source_id: Uuid, target_id: Uuid
) -> AddLineageRequest:
    columns = [
        ColumnLineage(
            fromColumns=[
                FullyQualifiedEntityName(f"{edge.source}.{column}") for column in source_columns
            ],
            toColumn=FullyQualifiedEntityName(f"{edge.target}.{target_column}"),
        )
        for target_column, source_columns in edge.columns.items()
    ]
    return AddLineageRequest(
        edge=EntitiesEdge(
            fromEntity=EntityReference(id=source_id, type="table"),
            toEntity=EntityReference(id=target_id, type="table"),
            lineageDetails=LineageDetails(
                columnsLineage=columns, description=content.LINEAGE_DESCRIPTION
            ),
        )
    )


def test_case_fqn(table_fqn: str, test_case: dict[str, Any]) -> str:
    """Column test cases are named table.column.test_name in OpenMetadata."""
    return f"{table_fqn}.{test_case['columnName']}.{test_case['name']}"


def contract_request(table_id: Uuid) -> CreateDataContractRequest:
    """The data contract of the orders table: its columns and the owner rule."""
    columns = [
        Column(
            name=ColumnName(name),
            dataType=DataType(column.data_type),
            constraint=Constraint(column.constraint) if column.constraint else None,
        )
        for name, column in content.CONTRACT_COLUMNS.items()
    ]
    # The field is called schema_ in Python, because schema is a name of pydantic, and the
    # request only accepts its alias "schema", so it is built from a dict
    return CreateDataContractRequest.model_validate(
        {
            "name": content.CONTRACT_NAME,
            "displayName": content.CONTRACT_DISPLAY_NAME,
            "description": content.CONTRACT_DESCRIPTION,
            # Without entityStatus the server leaves the contract as Unprocessed
            "entityStatus": EntityStatus.Approved,
            "entity": EntityReference(id=table_id, type="table"),
            "schema": columns,
            "semantics": [
                SemanticsRule(
                    name=content.OWNER_RULE_NAME,
                    description=Markdown(content.OWNER_RULE_DESCRIPTION),
                    rule=content.OWNER_RULE,
                    enabled=True,
                )
            ],
        }
    )


def domain_request() -> CreateDomainRequest:
    return CreateDomainRequest(
        name=EntityName(content.DOMAIN),
        displayName=content.DOMAIN_DISPLAY_NAME,
        description=Markdown(content.DOMAIN_DESCRIPTION),
        domainType=DomainType.Aggregate,
    )


def data_product_request() -> CreateDataProductRequest:
    return CreateDataProductRequest(
        name=EntityName(content.DATA_PRODUCT),
        displayName=content.DATA_PRODUCT_DISPLAY_NAME,
        description=Markdown(content.DATA_PRODUCT_DESCRIPTION),
        domains=[FullyQualifiedEntityName(content.DOMAIN)],
    )


# Steps


def run_workflow(workflow_class: Any, workflow_config: dict[str, Any]) -> None:
    """Run a workflow of the SDK and raise if it failed, like the `metadata` CLI does."""
    workflow = workflow_class.create(workflow_config)
    try:
        workflow.execute()
        workflow.raise_from_status()
    finally:
        # stop() closes the connections of the workflow, also when it failed
        workflow.stop()


def ingest(url: str, token: str) -> None:
    for service in SERVICES:
        print(f"Ingesting {service.name}...")
        workflow_config = ingestion_config(
            service.name, service.source_type, service.connection(), service.schema, url, token
        )
        run_workflow(metadata_workflow.MetadataWorkflow, workflow_config)


def client(url: str, token: str) -> ometa_api.OpenMetadata:
    return ometa_api.OpenMetadata(OpenMetadataConnection.model_validate(server_config(url, token)))


def get_table(metadata: ometa_api.OpenMetadata, fqn: str) -> Table:
    table = metadata.get_by_name(entity=Table, fqn=fqn, fields=["columns"])
    if table is None:
        raise LookupError(f"Table {fqn} is not in OpenMetadata. Run the ingestion first.")
    return table


def describe(metadata: ometa_api.OpenMetadata) -> None:
    # force=True: running the catalog again replaces the descriptions with the ones of the code
    for fqn, docs in content.TABLE_DOCS.items():
        table = get_table(metadata, fqn)
        metadata.patch_description(
            entity=Table, source=table, description=docs.description, force=True
        )
        column_descriptions = [
            ColumnDescription(column_fqn=f"{fqn}.{column}", description=Markdown(description))
            for column, description in docs.columns.items()
        ]
        metadata.patch_column_descriptions(
            table=table, column_descriptions=column_descriptions, force=True
        )


def tag_pii(metadata: ometa_api.OpenMetadata) -> None:
    for fqn, columns in content.PII_COLUMNS.items():
        column_tags = [
            ColumnTag(column_fqn=f"{fqn}.{column}", tag_label=pii_tag_label()) for column in columns
        ]
        metadata.patch_column_tags(entity=get_table(metadata, fqn), column_tags=column_tags)


def set_owner(metadata: ometa_api.OpenMetadata) -> None:
    team = metadata.create_or_update(
        CreateTeamRequest(
            name=EntityName(content.OWNER_TEAM),
            displayName=content.OWNER_TEAM_DISPLAY_NAME,
            teamType=TeamType.Group,
        )
    )
    owners = EntityReferenceList(root=[EntityReference(id=team.id, type="team")])
    for fqn in content.TABLE_DOCS:
        metadata.patch_owner(
            entity=Table, source=get_table(metadata, fqn), owners=owners, force=True
        )


def add_glossary_term_relations(
    metadata: ometa_api.OpenMetadata, term_ids: dict[str, Uuid]
) -> None:
    """Link the glossary terms to each other, so Ontology Explorer shows the relationships."""
    for source, relation_type, target in content.GLOSSARY_TERM_RELATIONS:
        metadata.client.post(
            f"/glossaryTerms/{term_ids[source].root}/relations",
            json={
                "term": {"id": str(term_ids[target].root), "type": "glossaryTerm"},
                "relationType": relation_type,
            },
        )


def add_glossary(metadata: ometa_api.OpenMetadata) -> None:
    """Create the glossary and its terms, link every term to the columns it describes, and
    link the terms to each other."""
    metadata.create_or_update(
        CreateGlossaryRequest(
            name=EntityName(content.GLOSSARY),
            displayName=content.GLOSSARY_DISPLAY_NAME,
            description=Markdown(content.GLOSSARY_DESCRIPTION),
        )
    )
    term_ids: dict[str, Uuid] = {}
    for term in content.GLOSSARY_TERMS:
        created = metadata.create_or_update(
            CreateGlossaryTermRequest(
                glossary=FullyQualifiedEntityName(content.GLOSSARY),
                name=EntityName(term.name),
                description=Markdown(term.description),
            )
        )
        term_ids[term.name] = created.id
        # One patch per table, with the columns of that table that the term describes
        for fqn, columns in term.columns.items():
            column_tags = [
                ColumnTag(column_fqn=f"{fqn}.{column}", tag_label=glossary_tag_label(term.name))
                for column in columns
            ]
            metadata.patch_column_tags(entity=get_table(metadata, fqn), column_tags=column_tags)
    # The relations are added after all the terms are saved: saving a term again (a PUT)
    # removes the relations it already has. Posting the same relation again changes nothing.
    add_glossary_term_relations(metadata, term_ids)


def add_lineage(metadata: ometa_api.OpenMetadata) -> None:
    for edge in content.LINEAGE:
        source = get_table(metadata, edge.source)
        target = get_table(metadata, edge.target)
        metadata.add_lineage(lineage_request(edge, source.id, target.id))


def profile(url: str, token: str) -> None:
    """Profile both databases, so OpenMetadata shows the statistics of every column."""
    for service in SERVICES:
        print(f"Profiling {service.name}...")
        workflow_config = profiler_config(
            service.name, service.source_type, service.connection(), service.schema, url, token
        )
        run_workflow(profiler.ProfilerWorkflow, workflow_config)


def run_data_quality(metadata: ometa_api.OpenMetadata, url: str, token: str) -> dict[str, str]:
    """Run the tests of every table and return the status of each test, like Success or Failed."""
    connections = {service.name: service.connection for service in SERVICES}
    results = {}
    for fqn, test_cases in content.TEST_CASES.items():
        # The service is the first part of the fully qualified name of the table
        service_name = fqn.split(".")[0]
        workflow_config = test_suite_config(
            fqn, service_name, connections[service_name](), test_cases, url, token
        )
        run_workflow(data_quality.TestSuiteWorkflow, workflow_config)
        for test_case in test_cases:
            result = metadata.get_by_name(
                entity=TestCase,
                fqn=test_case_fqn(fqn, test_case),
                fields=["testCaseResult", "testDefinition", "testSuite"],
            )
            status = "No result"
            if result is not None and result.testCaseResult is not None:
                status = result.testCaseResult.testCaseStatus.value
            results[test_case["name"]] = status
    return results


def contract_status(result: Any) -> str:
    if result is None or result.contractExecutionStatus is None:
        return "No result"
    return result.contractExecutionStatus.value


def add_data_contract(metadata: ometa_api.OpenMetadata) -> str:
    """Create or update the data contract of the orders table, validate it and return its status."""
    table = get_table(metadata, content.CONTRACT_TABLE)
    contract = metadata.create_or_update(contract_request(table.id))
    status = contract_status(metadata.validate_data_contract(contract.id))
    deadline = time.monotonic() + CONTRACT_TIMEOUT_SECONDS
    # The validation can still be running when it answers, so read its result until it ends
    while status in ("Running", "Queued") and time.monotonic() < deadline:
        time.sleep(CONTRACT_POLL_SECONDS)
        status = contract_status(metadata.get_latest_data_contract_result(contract.id))
    return status


def add_domain_and_data_product(metadata: ometa_api.OpenMetadata) -> None:
    """Create the Sales domain with every table, and the Shop analytics data product."""
    domain = metadata.create_or_update(domain_request())
    metadata.create_or_update(data_product_request())
    # Every table belongs to Sales, and a data product only accepts assets of its own domain
    domains = EntityReferenceList(root=[EntityReference(id=domain.id, type="domain")])
    assets = []
    for fqn in content.DOMAIN_ASSETS:
        table = get_table(metadata, fqn)
        metadata.patch_domain(entity=Table, source=table, domains=domains)
        if fqn in content.DATA_PRODUCT_ASSETS:
            assets.append(EntityReference(id=table.id, type="table"))
    # Adding the same tables again changes nothing, so running the catalog again is fine
    metadata.add_assets_to_data_product(content.DATA_PRODUCT, assets)


def pii_search_query() -> str:
    """The search request for the columns tagged PII.Sensitive, in the index of the columns."""
    params = urllib.parse.urlencode(
        {
            "q": f'tags.tagFQN:"{content.PII_TAG}"',
            "index": "column_search_index",
            "size": 100,
        }
    )
    return "/search/query?" + params


def search_pii_columns(metadata: ometa_api.OpenMetadata) -> list[str]:
    """Search the columns tagged PII.Sensitive and return their names, in name order.

    The search index is updated a little after each change, so an empty answer is tried again
    for a while.
    """
    deadline = time.monotonic() + SEARCH_TIMEOUT_SECONDS
    while True:
        response = cast(dict[str, Any], metadata.client.get(pii_search_query()) or {})
        hits = response.get("hits", {}).get("hits", [])
        columns = sorted(hit["_source"]["fullyQualifiedName"] for hit in hits)
        if columns or time.monotonic() >= deadline:
            return columns
        time.sleep(SEARCH_POLL_SECONDS)


# The app behind Settings > Applications > Search Indexing in the UI
SEARCH_INDEXING_APP = "SearchIndexingApplication"


def reindex_config() -> dict[str, Any]:
    """The options of a search indexing run that rebuilds the database services and tables.

    The Service Lineage page reads the lineage between the services from their search documents,
    which are not always up to date right after the table lineage is added. Reindexing tables
    also builds column_search_index, which stays empty on a fresh server until table search
    indexing runs, so the PII column search finds the tagged columns on the first run. Both
    finish in a few seconds, a full reindex takes minutes. The server builds the new indices next
    to the old ones and swaps them at the end, so searching keeps working and running the catalog
    again is fine.
    """
    return {"entities": ["databaseService", "table"]}


def service_lineage(metadata: ometa_api.OpenMetadata) -> list[str]:
    """The edges of the Service Lineage page, like shop_postgres -> analytics_mysql."""
    response = cast(
        dict[str, Any], metadata.client.get("/lineage/getPlatformLineage?view=service") or {}
    )
    # The page lists every edge as an upstream edge of its target service
    edges = (response.get("upstreamEdges") or {}).values()
    return sorted(
        f"{edge['fromEntity']['fullyQualifiedName']} -> {edge['toEntity']['fullyQualifiedName']}"
        for edge in edges
    )


def index_service_lineage(metadata: ometa_api.OpenMetadata) -> list[str]:
    """Reindex the database services and tables, and return the edges of the Service Lineage page.

    The search indexing runs in the background after the trigger, so an empty answer is tried
    again for a while.
    """
    try:
        metadata.client.post(f"/apps/trigger/{SEARCH_INDEXING_APP}", json=reindex_config())
    except APIError as error:
        # 409 Conflict means a search indexing run is already going, so wait for it
        if error.status_code != 409:
            raise
    deadline = time.monotonic() + SEARCH_TIMEOUT_SECONDS
    while True:
        edges = service_lineage(metadata)
        if edges:
            return edges
        if time.monotonic() >= deadline:
            print(
                "Warning: the Service Lineage is not indexed yet. In the UI, go to Settings >"
                " Applications > Search Indexing and click Run now."
            )
            return edges
        time.sleep(SEARCH_POLL_SECONDS)


def version_lines(versions: list[Any]) -> list[str]:
    """One line per version, oldest first, with the fields that changed in that version.

    The server returns every version as a JSON string, newest first.
    """
    lines = []
    for version in versions:
        data = json.loads(version) if isinstance(version, str) else version
        changes = data.get("changeDescription") or {}
        parts = []
        for key, verb in (
            ("fieldsAdded", "added"),
            ("fieldsUpdated", "changed"),
            ("fieldsDeleted", "removed"),
        ):
            names = [field["name"] for field in changes.get(key) or []]
            if names:
                parts.append(f"{verb} {', '.join(names)}")
        lines.append(f"{data['version']}: {'; '.join(parts) or 'created'}")
    return sorted(lines, key=lambda line: float(line.split(":")[0]))


def table_versions(metadata: ometa_api.OpenMetadata) -> list[str]:
    """The version history of the customers table, one line per version."""
    table = get_table(metadata, content.CUSTOMERS)
    history = metadata.get_list_entity_versions(entity_id=table.id, entity=Table)
    return version_lines(cast(EntityVersionHistory, history).versions)


def run(url: str, email: str, password: str) -> dict[str, str]:
    token = login(url, email, password)
    print(f"Logged in to {url} as {email}")
    ingest(url, token)
    metadata = client(url, token)
    describe(metadata)
    print("Added the table and column descriptions")
    tag_pii(metadata)
    print(f"Tagged the personal data as {content.PII_TAG}")
    set_owner(metadata)
    print(f"Set {content.OWNER_TEAM_DISPLAY_NAME} as owner of every table")
    add_glossary(metadata)
    print(
        f"Added the {content.GLOSSARY_DISPLAY_NAME} glossary, linked its terms to the columns"
        " and to each other"
    )
    add_domain_and_data_product(metadata)
    add_lineage(metadata)
    print(
        f"Added the {content.DOMAIN_DISPLAY_NAME} domain and the"
        f" {content.DATA_PRODUCT_DISPLAY_NAME} data product"
    )
    print("Added the lineage from the shop to the analytics tables")
    profile(url, token)
    results = run_data_quality(metadata, url, token)
    results[content.CONTRACT_NAME] = add_data_contract(metadata)
    # Reindex before searching: on a fresh server column_search_index is empty until table
    # search indexing runs
    service_edges = index_service_lineage(metadata)
    pii_columns = search_pii_columns(metadata)
    print(f"Search: {len(pii_columns)} columns tagged {content.PII_TAG}:")
    for column in pii_columns:
        print(f"  {column}")
    versions = table_versions(metadata)
    print(f"Versions of {content.CUSTOMERS}:")
    for line in versions:
        print(f"  {line}")
    for edge in service_edges:
        print(f"Service lineage: {edge}")
    return results


def error_message(error: Exception) -> str:
    """The message of an error. A refused connection names the OpenMetadata server.

    urllib raises URLError, and the SDK raises the ConnectionError of requests. Both are
    OSErrors, and so is a timeout. An HTTPError is a URLError too, but it means the server
    answered, so it keeps its own message.
    """
    if isinstance(error, OSError) and not isinstance(error, urllib.error.HTTPError):
        return (
            f"Cannot reach OpenMetadata at {config.OPENMETADATA_URL}. Check that it is running"
            " with `docker compose ps`."
        )
    return str(error)


def main() -> None:
    results = run(
        config.OPENMETADATA_URL,
        # os.getenv returns str | None. When the login is not set it is None, and the login fails.
        config.OPENMETADATA_ADMIN_EMAIL or "",
        config.OPENMETADATA_ADMIN_PASSWORD or "",
    )
    print("Data quality tests:")
    for name, status in results.items():
        print(f"  {name}: {status}")
    print(f"Open {config.OPENMETADATA_URL} and log in as {config.OPENMETADATA_ADMIN_EMAIL}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # A refused login or a failed step is an error message, not a traceback
        print(f"Error: {error_message(error)}", file=sys.stderr)
        sys.exit(1)
