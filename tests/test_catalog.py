"""Unit tests of the catalog script, with a fake OpenMetadata: no server, no Docker, no network."""

import base64
import io
import json
import runpy
import urllib.error
import uuid
from email.message import Message
from types import SimpleNamespace
from typing import Any, cast

import pytest
from metadata.generated.schema.api.data.createDataContract import CreateDataContractRequest
from metadata.generated.schema.api.data.createGlossaryTerm import CreateGlossaryTermRequest
from metadata.generated.schema.api.domains.createDomain import CreateDomainRequest
from metadata.generated.schema.api.lineage.addLineage import AddLineageRequest
from metadata.generated.schema.entity.applications.configuration.internal.searchIndexingAppConfig import (
    SearchIndexingApp,
)

# Renamed, so pytest does not take it for a class of tests
from metadata.generated.schema.tests.testCase import TestCase as OmTestCase
from metadata.generated.schema.type.basic import Uuid
from metadata.ingestion.ometa.client import APIError
from metadata.ingestion.ometa.ometa_api import OpenMetadata

from openmetadata_hello_world import catalog, config
from openmetadata_hello_world import catalog_content as content

URL = "http://om.test:8585"
TOKEN = "fake-token"


class FakeWorkflow:
    """Records the configs it is created with, in place of MetadataWorkflow and TestSuiteWorkflow."""

    configs: list[dict[str, Any]]
    steps: list[str]

    @classmethod
    def create(cls, workflow_config: dict[str, Any]) -> FakeWorkflow:
        cls.configs.append(workflow_config)
        return cls()

    def execute(self) -> None:
        self.steps.append("execute")

    def raise_from_status(self) -> None:
        self.steps.append("raise_from_status")

    def stop(self) -> None:
        self.steps.append("stop")


def fake_workflow_class() -> type[FakeWorkflow]:
    """A new class for every test, so the recorded configs do not leak between tests."""
    return cast(type[FakeWorkflow], type("Workflow", (FakeWorkflow,), {"configs": [], "steps": []}))


class FakeOpenMetadata:
    """Records what the catalog asks OpenMetadata to do. Tables exist unless listed as missing."""

    def __init__(self, missing: tuple[str, ...] = ()) -> None:
        self.missing = missing
        self.calls: list[tuple[str, Any]] = []
        self.team_id = uuid.uuid4()
        self.contract_id = uuid.uuid4()
        self.domain_id = uuid.uuid4()
        # None means the validation returned no result
        self.contract_status: str | None = "Success"
        self.client = FakeSearch(calls=self.calls)

    def get_by_name(self, entity: type, fqn: str, fields: list[str] | None = None) -> Any:
        if fqn in self.missing:
            return None
        if entity is OmTestCase:
            self.calls.append(("get_test_case", (fqn, fields)))
            status = SimpleNamespace(value="Success")
            return SimpleNamespace(
                id=Uuid(uuid.uuid5(uuid.NAMESPACE_URL, fqn)),
                testCaseResult=SimpleNamespace(testCaseStatus=status),
            )
        return SimpleNamespace(id=Uuid(uuid.uuid5(uuid.NAMESPACE_URL, fqn)), fullyQualifiedName=fqn)

    def create_or_update(self, data: Any) -> Any:
        self.calls.append(("create_or_update", data))
        if isinstance(data, CreateDataContractRequest):
            return SimpleNamespace(id=self.contract_id)
        if isinstance(data, CreateDomainRequest):
            return SimpleNamespace(id=self.domain_id)
        if isinstance(data, CreateGlossaryTermRequest):
            # Every glossary term gets its own id, like on the server
            return SimpleNamespace(id=Uuid(uuid.uuid5(uuid.NAMESPACE_URL, data.name.root)))
        return SimpleNamespace(id=self.team_id)

    def validate_data_contract(self, data_contract_id: Any) -> Any:
        self.calls.append(("validate_data_contract", data_contract_id))
        if self.contract_status is None:
            return None
        status = SimpleNamespace(value=self.contract_status)
        return SimpleNamespace(contractExecutionStatus=status)

    def patch_description(self, entity: type, source: Any, description: str, force: bool) -> None:
        self.calls.append(("patch_description", (source.fullyQualifiedName, description, force)))

    def patch_column_descriptions(self, table: Any, column_descriptions: list, force: bool) -> None:
        self.calls.append(("patch_column_descriptions", (table.fullyQualifiedName, force)))
        self.calls.extend(("column_description", c) for c in column_descriptions)

    def patch_column_tags(self, entity: Any, column_tags: list) -> None:
        self.calls.extend(("column_tag", c) for c in column_tags)

    def patch_owner(self, entity: type, source: Any, owners: Any, force: bool) -> None:
        self.calls.append(("patch_owner", (source.fullyQualifiedName, owners, force)))

    def patch_domain(self, entity: type, source: Any, domains: Any) -> None:
        self.calls.append(("patch_domain", (source.fullyQualifiedName, domains)))

    def add_assets_to_data_product(self, name: str, assets: list) -> dict:
        self.calls.append(("add_assets_to_data_product", (name, assets)))
        return {}

    def get_list_entity_versions(self, entity_id: Any, entity: type) -> Any:
        self.calls.append(("get_list_entity_versions", entity_id.root))
        versions = [
            version(0.2, updated=("description",)),
            version(0.1),
        ]
        return SimpleNamespace(versions=versions)

    def add_lineage(self, data: AddLineageRequest) -> None:
        self.calls.append(("add_lineage", data))

    def named(self, name: str) -> list[Any]:
        return [args for call, args in self.calls if call == name]


@pytest.fixture
def fake_om() -> FakeOpenMetadata:
    return FakeOpenMetadata()


@pytest.fixture
def om(fake_om: FakeOpenMetadata) -> OpenMetadata:
    return cast(OpenMetadata, fake_om)


# Login


def test_login_request_posts_the_email_and_the_base64_password() -> None:
    request = catalog.login_request(URL, "admin@example.com", "secret")
    assert request.full_url == f"{URL}/api/v1/users/login"
    assert request.get_method() == "POST"
    assert request.get_header("Content-type") == "application/json"
    body = json.loads(cast(bytes, request.data))
    assert body == {"email": "admin@example.com", "password": base64.b64encode(b"secret").decode()}


def test_login_returns_the_access_token(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = []

    def fake_urlopen(request, timeout):
        sent.append((request.full_url, timeout))
        return io.BytesIO(json.dumps({"accessToken": TOKEN, "tokenType": "Bearer"}).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert catalog.login(URL, "admin@example.com", "secret") == TOKEN
    assert sent == [(f"{URL}/api/v1/users/login", 30)]


# Pure builders


def test_server_config_uses_the_token() -> None:
    assert catalog.server_config(URL, TOKEN) == {
        "hostPort": f"{URL}/api",
        "authProvider": "openmetadata",
        "securityConfig": {"jwtToken": TOKEN},
    }


def test_shop_connection() -> None:
    assert catalog.shop_connection() == {
        "type": "Postgres",
        "username": config.SHOP_DB_USER,
        "authType": {"password": config.SHOP_DB_PASSWORD},
        "hostPort": f"{config.SHOP_DB_HOST}:{config.SHOP_DB_PORT}",
        "database": config.SHOP_DB_NAME,
    }


def test_analytics_connection_reads_only_the_analytics_schema() -> None:
    assert catalog.analytics_connection() == {
        "type": "Mysql",
        "username": config.ANALYTICS_DB_USER,
        "authType": {"password": config.ANALYTICS_DB_PASSWORD},
        "hostPort": f"{config.ANALYTICS_DB_HOST}:{config.ANALYTICS_DB_PORT}",
        "databaseSchema": config.ANALYTICS_DB_NAME,
    }


def test_ingestion_config_is_a_valid_workflow_config() -> None:
    from metadata.generated.schema.metadataIngestion.workflow import OpenMetadataWorkflowConfig

    workflow_config = catalog.ingestion_config(
        content.SHOP_SERVICE, "postgres", catalog.shop_connection(), "public", URL, TOKEN
    )
    assert workflow_config["source"]["serviceName"] == content.SHOP_SERVICE
    # Only the tables of the project, not the system tables of information_schema
    assert workflow_config["source"]["sourceConfig"]["config"]["schemaFilterPattern"] == {
        "includes": ["^public$"]
    }
    assert workflow_config["sink"] == {"type": "metadata-rest", "config": {}}
    # The SDK's own model accepts it, so the real workflow will too
    OpenMetadataWorkflowConfig.model_validate(workflow_config)


def test_test_suite_config_is_a_valid_workflow_config() -> None:
    from metadata.generated.schema.metadataIngestion.workflow import OpenMetadataWorkflowConfig

    test_cases = content.TEST_CASES[content.ORDERS]
    workflow_config = catalog.test_suite_config(
        content.ORDERS, content.SHOP_SERVICE, catalog.shop_connection(), test_cases, URL, TOKEN
    )
    source_config = workflow_config["source"]["sourceConfig"]["config"]
    assert source_config["entityFullyQualifiedName"] == content.ORDERS
    # The credentials are in the config, because the server hides them when they are read back
    assert source_config["serviceConnections"][0]["serviceName"] == content.SHOP_SERVICE
    assert workflow_config["processor"]["config"]["testCases"] == test_cases
    OpenMetadataWorkflowConfig.model_validate(workflow_config)


def test_pii_tag_label() -> None:
    label = catalog.pii_tag_label()
    assert label.tagFQN.root == "PII.Sensitive"
    assert label.source.value == "Classification"
    assert label.labelType.value == "Manual"
    assert label.state.value == "Confirmed"


def test_lineage_request_links_tables_and_columns() -> None:
    edge = content.LINEAGE[0]
    source_id, target_id = Uuid(uuid.uuid4()), Uuid(uuid.uuid4())
    request = catalog.lineage_request(edge, source_id, target_id)
    assert request.edge.fromEntity.id == source_id
    assert request.edge.toEntity.id == target_id
    assert request.edge.fromEntity.type == request.edge.toEntity.type == "table"
    details = request.edge.lineageDetails
    assert details is not None
    assert details.description == content.LINEAGE_DESCRIPTION
    columns = details.columnsLineage or []
    assert columns[0].toColumn is not None
    assert columns[0].toColumn.root == f"{content.DAILY_SALES}.sales_date"
    assert [c.root for c in columns[0].fromColumns or []] == [f"{content.ORDERS}.order_date"]
    assert len(columns) == len(edge.columns)


def test_test_case_fqn() -> None:
    test_case = content.TEST_CASES[content.ORDERS][0]
    assert catalog.test_case_fqn(content.ORDERS, test_case) == (
        f"{content.ORDERS}.order_id.orders_order_id_unique"
    )


# Steps, with the fake client and the fake workflows


def test_run_workflow_executes_checks_and_stops() -> None:
    workflow_class = fake_workflow_class()
    catalog.run_workflow(workflow_class, {"a": 1})
    assert workflow_class.configs == [{"a": 1}]
    assert workflow_class.steps == ["execute", "raise_from_status", "stop"]


def test_ingest_runs_one_metadata_workflow_per_database(monkeypatch: pytest.MonkeyPatch) -> None:
    workflow_class = fake_workflow_class()
    monkeypatch.setattr("metadata.workflow.metadata.MetadataWorkflow", workflow_class)
    catalog.ingest(URL, TOKEN)
    sources = [c["source"] for c in workflow_class.configs]
    assert [(s["type"], s["serviceName"]) for s in sources] == [
        ("postgres", content.SHOP_SERVICE),
        ("mysql", content.ANALYTICS_SERVICE),
    ]
    schemas = [s["sourceConfig"]["config"]["schemaFilterPattern"]["includes"] for s in sources]
    assert schemas == [["^public$"], [f"^{config.ANALYTICS_DB_NAME}$"]]


def test_describe_patches_every_table_and_column(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    catalog.describe(om)
    descriptions = fake_om.named("patch_description")
    assert [fqn for fqn, _, _ in descriptions] == list(content.TABLE_DOCS)
    # force=True, so running the catalog again updates the descriptions
    assert all(force for _, _, force in descriptions)
    columns = fake_om.named("column_description")
    assert len(columns) == sum(len(docs.columns) for docs in content.TABLE_DOCS.values())
    assert columns[0].column_fqn == f"{content.CUSTOMERS}.customer_id"


def test_get_table_fails_clearly_when_a_table_is_missing() -> None:
    om = cast(OpenMetadata, FakeOpenMetadata(missing=(content.CUSTOMERS,)))
    with pytest.raises(LookupError, match="Run the ingestion first"):
        catalog.get_table(om, content.CUSTOMERS)


def test_tag_pii_tags_the_personal_columns(fake_om: FakeOpenMetadata, om: OpenMetadata) -> None:
    catalog.tag_pii(om)
    tags = fake_om.named("column_tag")
    assert [t.column_fqn for t in tags] == [
        f"{content.CUSTOMERS}.{column}" for column in content.PII_COLUMNS[content.CUSTOMERS]
    ]
    assert {t.tag_label.tagFQN.root for t in tags} == {"PII.Sensitive"}


def test_set_owner_creates_the_team_and_owns_every_table(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    catalog.set_owner(om)
    (team,) = fake_om.named("create_or_update")
    assert team.name.root == content.OWNER_TEAM
    assert team.teamType.value == "Group"
    owners = fake_om.named("patch_owner")
    assert [fqn for fqn, _, _ in owners] == list(content.TABLE_DOCS)
    for _, owner_list, force in owners:
        assert force
        assert [(o.id.root, o.type) for o in owner_list.root] == [(fake_om.team_id, "team")]


def test_add_lineage_adds_every_edge(fake_om: FakeOpenMetadata, om: OpenMetadata) -> None:
    catalog.add_lineage(om)
    requests = fake_om.named("add_lineage")
    assert len(requests) == len(content.LINEAGE)
    first = requests[0].edge
    assert first.fromEntity.id.root == uuid.uuid5(uuid.NAMESPACE_URL, content.ORDERS)
    assert first.toEntity.id.root == uuid.uuid5(uuid.NAMESPACE_URL, content.DAILY_SALES)


def test_run_data_quality_runs_one_test_suite_per_table_and_reads_the_results(
    monkeypatch: pytest.MonkeyPatch, om: OpenMetadata
) -> None:
    workflow_class = fake_workflow_class()
    monkeypatch.setattr("metadata.workflow.data_quality.TestSuiteWorkflow", workflow_class)
    results = catalog.run_data_quality(om, URL, TOKEN)
    tables = [c["source"]["sourceConfig"]["config"]["entityFullyQualifiedName"] for c in workflow_class.configs]  # fmt: skip
    assert tables == list(content.TEST_CASES)
    assert results == {
        "customers_email_not_null": "Success",
        "orders_order_id_unique": "Success",
        "orders_amount_positive": "Success",
    }


def test_run_data_quality_reports_a_missing_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("metadata.workflow.data_quality.TestSuiteWorkflow", fake_workflow_class())
    missing = catalog.test_case_fqn(content.CUSTOMERS, content.TEST_CASES[content.CUSTOMERS][0])
    om = cast(OpenMetadata, FakeOpenMetadata(missing=(missing,)))
    results = catalog.run_data_quality(om, URL, TOKEN)
    assert results["customers_email_not_null"] == "No result"


def test_python_dash_m_runs_every_step(
    monkeypatch: pytest.MonkeyPatch, fake_om: FakeOpenMetadata, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_urlopen(request, timeout):
        return io.BytesIO(json.dumps({"accessToken": TOKEN}).encode())

    clients = []

    def fake_client(connection):
        clients.append(connection)
        return fake_om

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    monkeypatch.setattr("metadata.workflow.metadata.MetadataWorkflow", fake_workflow_class())
    monkeypatch.setattr("metadata.workflow.data_quality.TestSuiteWorkflow", fake_workflow_class())
    profiler_class = fake_workflow_class()
    monkeypatch.setattr("metadata.workflow.profiler.ProfilerWorkflow", profiler_class)
    monkeypatch.setattr("metadata.ingestion.ometa.ometa_api.OpenMetadata", fake_client)
    runpy.run_module("openmetadata_hello_world.catalog", run_name="__main__")
    output = capsys.readouterr().out
    assert clients[0].hostPort == f"{config.OPENMETADATA_URL}/api"
    assert fake_om.named("patch_description")
    assert fake_om.named("add_lineage")
    assert fake_om.named("column_tag")
    assert len(profiler_class.configs) == 2
    assert f"Added the {content.GLOSSARY_DISPLAY_NAME} glossary" in output
    assert "orders_amount_positive: Success" in output
    assert fake_om.client.posts
    assert f"Service lineage: {content.SHOP_SERVICE} -> {content.ANALYTICS_SERVICE}" in output
    assert f"Open {config.OPENMETADATA_URL}" in output
    assert TOKEN not in output


def test_run_reindexes_before_searching_pii_columns(
    monkeypatch: pytest.MonkeyPatch, fake_om: FakeOpenMetadata
) -> None:
    """On a fresh server, column_search_index is empty until table search indexing runs."""
    order: list[str] = []
    monkeypatch.setattr(catalog, "login", lambda url, email, password: TOKEN)
    monkeypatch.setattr(catalog, "ingest", lambda url, token: None)
    monkeypatch.setattr(catalog, "client", lambda url, token: fake_om)
    monkeypatch.setattr(catalog, "profile", lambda url, token: None)
    monkeypatch.setattr(catalog, "run_data_quality", lambda md, url, token: {})

    def record_reindex(md: OpenMetadata) -> list[str]:
        order.append("reindex")
        return [f"{content.SHOP_SERVICE} -> {content.ANALYTICS_SERVICE}"]

    def record_search(md: OpenMetadata) -> list[str]:
        order.append("search_pii")
        return ["customers.email"]

    monkeypatch.setattr(catalog, "index_service_lineage", record_reindex)
    monkeypatch.setattr(catalog, "search_pii_columns", record_search)
    catalog.run(URL, "admin@example.com", "secret")
    assert order == ["reindex", "search_pii"]


def test_glossary_tag_label() -> None:
    label = catalog.glossary_tag_label("Revenue")
    assert label.tagFQN.root == f"{content.GLOSSARY}.Revenue"
    assert label.source.value == "Glossary"
    assert label.labelType.value == "Manual"
    assert label.state.value == "Confirmed"


def test_add_glossary_creates_the_glossary_and_its_terms(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    catalog.add_glossary(om)
    created = fake_om.named("create_or_update")
    glossary, *terms = created
    assert glossary.name.root == content.GLOSSARY
    assert glossary.displayName == content.GLOSSARY_DISPLAY_NAME
    assert [t.name.root for t in terms] == [term.name for term in content.GLOSSARY_TERMS]
    assert {t.glossary.root for t in terms} == {content.GLOSSARY}


def test_add_glossary_links_every_term_to_its_columns(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    catalog.add_glossary(om)
    tags = fake_om.named("column_tag")
    linked = {(t.tag_label.tagFQN.root, t.column_fqn) for t in tags}
    expected = {
        (f"{content.GLOSSARY}.{term.name}", f"{fqn}.{column}")
        for term in content.GLOSSARY_TERMS
        for fqn, columns in term.columns.items()
        for column in columns
    }
    assert linked == expected
    assert {t.tag_label.source.value for t in tags} == {"Glossary"}


def term_id(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, name))


def test_add_glossary_adds_the_relations_between_its_terms(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    catalog.add_glossary(om)
    assert fake_om.client.posts == [
        (
            f"/glossaryTerms/{term_id(source)}/relations",
            {
                "term": {"id": term_id(target), "type": "glossaryTerm"},
                "relationType": relation_type,
            },
        )
        for source, relation_type, target in content.GLOSSARY_TERM_RELATIONS
    ]


def test_add_glossary_adds_the_relations_after_all_the_terms(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    catalog.add_glossary(om)
    # Saving a term again removes its relations, so the relations come after the last term
    steps = [
        "term" if isinstance(args, CreateGlossaryTermRequest) else "relation"
        for call, args in fake_om.calls
        if isinstance(args, CreateGlossaryTermRequest) or call == "post"
    ]
    terms = len(content.GLOSSARY_TERMS)
    relations = len(content.GLOSSARY_TERM_RELATIONS)
    assert steps == ["term"] * terms + ["relation"] * relations


def test_profiler_config_is_a_valid_workflow_config() -> None:
    from metadata.generated.schema.metadataIngestion.workflow import OpenMetadataWorkflowConfig

    workflow_config = catalog.profiler_config(
        content.SHOP_SERVICE, "postgres", catalog.shop_connection(), "public", URL, TOKEN
    )
    assert workflow_config["source"]["serviceName"] == content.SHOP_SERVICE
    source_config = workflow_config["source"]["sourceConfig"]["config"]
    assert source_config["type"] == "Profiler"
    # Only the tables of the project, like the metadata ingestion
    assert source_config["schemaFilterPattern"] == {"includes": ["^public$"]}
    # The credentials are in the config, because the server hides them when they are read back
    assert workflow_config["source"]["serviceConnection"]["config"] == catalog.shop_connection()
    assert workflow_config["sink"] == {"type": "metadata-rest", "config": {}}
    OpenMetadataWorkflowConfig.model_validate(workflow_config)


def test_profile_runs_one_profiler_workflow_per_database(monkeypatch: pytest.MonkeyPatch) -> None:
    workflow_class = fake_workflow_class()
    monkeypatch.setattr("metadata.workflow.profiler.ProfilerWorkflow", workflow_class)
    catalog.profile(URL, TOKEN)
    sources = [c["source"] for c in workflow_class.configs]
    assert [(s["type"], s["serviceName"]) for s in sources] == [
        ("postgres", content.SHOP_SERVICE),
        ("mysql", content.ANALYTICS_SERVICE),
    ]
    assert workflow_class.steps == ["execute", "raise_from_status", "stop"] * 2


def test_run_workflow_stops_even_when_the_workflow_fails() -> None:
    """stop() closes the connections of the workflow, so it must run after a failure too."""

    class FailingWorkflow(fake_workflow_class()):  # type: ignore[misc]
        def raise_from_status(self) -> None:
            self.steps.append("raise_from_status")
            raise RuntimeError("the workflow failed")

    with pytest.raises(RuntimeError, match="the workflow failed"):
        catalog.run_workflow(FailingWorkflow, {"a": 1})
    assert FailingWorkflow.steps == ["execute", "raise_from_status", "stop"]


@pytest.mark.parametrize("code", [401, 403])
def test_login_explains_a_refused_login(monkeypatch: pytest.MonkeyPatch, code: int) -> None:
    def refused(request, timeout):
        raise urllib.error.HTTPError(request.full_url, code, "Unauthorized", Message(), None)

    monkeypatch.setattr("urllib.request.urlopen", refused)
    with pytest.raises(RuntimeError, match="OPENMETADATA_ADMIN_PASSWORD"):
        catalog.login(URL, "admin@example.com", "wrong")


def test_login_keeps_other_http_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 500, "Server Error", Message(), None)

    monkeypatch.setattr("urllib.request.urlopen", broken)
    with pytest.raises(urllib.error.HTTPError):
        catalog.login(URL, "admin@example.com", "secret")


def test_python_dash_m_stops_with_a_clear_error_when_the_login_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refused(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", Message(), None)

    monkeypatch.setattr("urllib.request.urlopen", refused)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("openmetadata_hello_world.catalog", run_name="__main__")
    assert exit_info.value.code == 1
    assert "Error: OpenMetadata refused the login" in capsys.readouterr().err


# Data contract


def test_contract_request_has_the_schema_and_the_owner_rule() -> None:
    table_id = Uuid(uuid.uuid4())
    request = catalog.contract_request(table_id)
    assert request.name.root == content.CONTRACT_NAME
    assert request.entityStatus is not None
    assert request.entityStatus.value == "Approved"
    assert request.entity.id == table_id
    assert request.entity.type == "table"
    assert request.schema_ is not None
    assert [c.name.root for c in request.schema_] == list(content.CONTRACT_COLUMNS)
    assert request.schema_[0].constraint is not None
    assert request.schema_[0].constraint.value == "PRIMARY_KEY"
    assert request.semantics is not None
    assert [rule.name for rule in request.semantics] == ["Owners is set"]
    # No quality expectations: validating them needs Airflow, which is off by default, and
    # Airflow cannot reach the databases, which the services know as localhost
    assert not request.qualityExpectations


def test_add_data_contract_creates_the_contract_and_validates_it(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    status = catalog.add_data_contract(om)
    (request,) = fake_om.named("create_or_update")
    assert request.name.root == content.CONTRACT_NAME
    assert request.entity.id.root == uuid.uuid5(uuid.NAMESPACE_URL, content.ORDERS)
    assert fake_om.named("validate_data_contract") == [fake_om.contract_id]
    assert status == "Success"


def test_add_data_contract_waits_while_the_validation_is_running(
    monkeypatch: pytest.MonkeyPatch, fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    statuses = iter(["Running", "Running", "Success"])

    def validate(data_contract_id):
        fake_om.calls.append(("validate_data_contract", data_contract_id))
        return SimpleNamespace(contractExecutionStatus=SimpleNamespace(value=next(statuses)))

    monkeypatch.setattr(fake_om, "validate_data_contract", validate)
    monkeypatch.setattr(fake_om, "get_latest_data_contract_result", validate, raising=False)
    monkeypatch.setattr(catalog.time, "sleep", lambda seconds: None)
    assert catalog.add_data_contract(om) == "Success"


def test_add_data_contract_reports_a_missing_result(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    fake_om.contract_status = None
    assert catalog.add_data_contract(om) == "No result"


# Domain and data product


def test_domain_and_data_product_requests() -> None:
    domain = catalog.domain_request()
    assert domain.name.root == content.DOMAIN
    assert domain.domainType.value == "Aggregate"
    product = catalog.data_product_request()
    assert product.name.root == content.DATA_PRODUCT
    assert [d.root for d in product.domains] == [content.DOMAIN]


def test_add_domain_and_data_product_creates_both_and_adds_the_analytics_tables(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    catalog.add_domain_and_data_product(om)
    domain, product = fake_om.named("create_or_update")
    assert domain.name.root == content.DOMAIN
    assert product.name.root == content.DATA_PRODUCT
    ((name, assets),) = fake_om.named("add_assets_to_data_product")
    assert name == content.DATA_PRODUCT
    assert [(a.id.root, a.type) for a in assets] == [
        (uuid.uuid5(uuid.NAMESPACE_URL, fqn), "table") for fqn in content.DATA_PRODUCT_ASSETS
    ]


def test_add_domain_and_data_product_puts_every_table_in_the_domain_first(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    """All five tables belong to Sales, and a data product only accepts assets of its own domain."""
    catalog.add_domain_and_data_product(om)
    patched = fake_om.named("patch_domain")
    assert [fqn for fqn, _ in patched] == content.DOMAIN_ASSETS
    for _, domains in patched:
        assert [(d.id.root, d.type) for d in domains.root] == [(fake_om.domain_id, "domain")]
    names = [call for call, _ in fake_om.calls]
    assert names.index("patch_domain") < names.index("add_assets_to_data_product")


# Search


class FakeSearch:
    """The search API. It answers with the columns tagged PII.Sensitive, or with the service
    lineage, after some empty answers. It also records the search indexing runs it is asked for.
    """

    def __init__(self, lag: int = 0, calls: list[tuple[str, Any]] | None = None) -> None:
        self.lag = lag
        # The calls of the fake OpenMetadata, so posts are recorded in the same order
        self.calls = calls if calls is not None else []
        self.queries: list[str] = []
        self.posts: list[tuple[str, Any]] = []
        self.client = self

    def get(self, path: str) -> Any:
        self.queries.append(path)
        is_lineage = path.startswith("/lineage/")
        if self.lag:
            self.lag -= 1
            return {"upstreamEdges": {}} if is_lineage else {"hits": {"hits": []}}
        if is_lineage:
            return {
                "upstreamEdges": {
                    "shop--->analytics": service_edge(
                        content.SHOP_SERVICE, content.ANALYTICS_SERVICE
                    )
                }
            }
        names = ["customers.phone", "customers.email"]
        return {"hits": {"hits": [{"_source": {"fullyQualifiedName": n}} for n in names]}}

    def post(self, path: str, json: Any) -> None:
        # The server answers the trigger of an app with an empty body, which the SDK turns into None
        self.posts.append((path, json))
        self.calls.append(("post", path))


def service_edge(source: str, target: str) -> dict[str, Any]:
    """One edge of the service lineage, as the server returns it."""
    return {
        "fromEntity": {"fullyQualifiedName": source, "type": "databaseService"},
        "toEntity": {"fullyQualifiedName": target, "type": "databaseService"},
    }


def test_pii_search_query_asks_the_column_index_for_the_pii_tag() -> None:
    query = catalog.pii_search_query()
    assert query.startswith("/search/query?")
    assert "index=column_search_index" in query
    assert "tags.tagFQN%3A%22PII.Sensitive%22" in query


def test_search_pii_columns_returns_the_columns_in_name_order() -> None:
    search = FakeSearch()
    assert catalog.search_pii_columns(cast(OpenMetadata, search)) == [
        "customers.email",
        "customers.phone",
    ]
    assert len(search.queries) == 1


def test_search_pii_columns_waits_while_the_search_index_catches_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(catalog.time, "sleep", lambda seconds: None)
    search = FakeSearch(lag=2)
    assert catalog.search_pii_columns(cast(OpenMetadata, search)) == [
        "customers.email",
        "customers.phone",
    ]
    assert len(search.queries) == 3


def test_search_pii_columns_gives_up_after_the_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(catalog.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(catalog, "SEARCH_TIMEOUT_SECONDS", 0)
    assert catalog.search_pii_columns(cast(OpenMetadata, FakeSearch(lag=100))) == []


def test_reindex_config_indexes_database_services_and_tables() -> None:
    reindex_config = catalog.reindex_config()
    assert reindex_config == {"entities": ["databaseService", "table"]}
    # The same keys as the configuration of the app in the UI
    SearchIndexingApp.model_validate(reindex_config)


def test_index_service_lineage_triggers_the_search_indexing_of_the_services() -> None:
    search = FakeSearch()
    assert catalog.index_service_lineage(cast(OpenMetadata, search)) == [
        f"{content.SHOP_SERVICE} -> {content.ANALYTICS_SERVICE}"
    ]
    assert search.posts == [("/apps/trigger/SearchIndexingApplication", catalog.reindex_config())]
    assert search.queries == ["/lineage/getPlatformLineage?view=service"]


def test_index_service_lineage_waits_while_the_search_index_catches_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(catalog.time, "sleep", lambda seconds: None)
    search = FakeSearch(lag=2)
    assert catalog.index_service_lineage(cast(OpenMetadata, search)) == [
        f"{content.SHOP_SERVICE} -> {content.ANALYTICS_SERVICE}"
    ]
    assert len(search.posts) == 1
    assert len(search.queries) == 3


def test_index_service_lineage_gives_up_after_the_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(catalog.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(catalog, "SEARCH_TIMEOUT_SECONDS", 0)
    assert catalog.index_service_lineage(cast(OpenMetadata, FakeSearch(lag=100))) == []


def api_error(status_code: int) -> APIError:
    """An APIError with the HTTP status code the SDK attaches to failed requests."""
    return APIError(
        {"code": status_code, "message": f"HTTP {status_code}"},
        SimpleNamespace(response=SimpleNamespace(status_code=status_code)),
    )


def test_index_service_lineage_waits_when_search_indexing_is_already_running(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The server answers 409 Conflict when a search indexing run is already going, for example
    the scheduled one or Run now in the UI. That run also updates the service lineage.
    """
    monkeypatch.setattr(catalog.time, "sleep", lambda seconds: None)
    search = FakeSearch(lag=1)

    def conflict(path: str, json: Any) -> None:
        search.posts.append((path, json))
        raise api_error(409)

    monkeypatch.setattr(search, "post", conflict)
    assert catalog.index_service_lineage(cast(OpenMetadata, search)) == [
        f"{content.SHOP_SERVICE} -> {content.ANALYTICS_SERVICE}"
    ]


def test_index_service_lineage_keeps_other_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    search = FakeSearch()

    def forbidden(path: str, json: Any) -> None:
        raise api_error(403)

    monkeypatch.setattr(search, "post", forbidden)
    with pytest.raises(APIError):
        catalog.index_service_lineage(cast(OpenMetadata, search))


def test_index_service_lineage_warns_when_the_service_lineage_does_not_appear(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(catalog.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(catalog, "SEARCH_TIMEOUT_SECONDS", 0)
    assert catalog.index_service_lineage(cast(OpenMetadata, FakeSearch(lag=100))) == []
    assert capsys.readouterr().out.splitlines() == [
        "Warning: the Service Lineage is not indexed yet. In the UI, go to Settings >"
        " Applications > Search Indexing and click Run now."
    ]


# Version history


def version(number: float, added: tuple[str, ...] = (), updated: tuple[str, ...] = ()) -> str:
    """One version, as the server returns it: a JSON string."""
    return json.dumps(
        {
            "version": number,
            "changeDescription": {
                "fieldsAdded": [{"name": name} for name in added],
                "fieldsUpdated": [{"name": name} for name in updated],
                "fieldsDeleted": [],
            },
        }
    )


def test_version_lines_show_each_version_and_what_changed() -> None:
    versions = [
        version(0.3, added=("columns.email.tags",)),
        version(0.2, updated=("description",)),
        version(0.1),
    ]
    assert catalog.version_lines(versions) == [
        "0.1: created",
        "0.2: changed description",
        "0.3: added columns.email.tags",
    ]


def test_table_versions_reads_the_history_of_the_customers_table(
    fake_om: FakeOpenMetadata, om: OpenMetadata
) -> None:
    assert catalog.table_versions(om) == ["0.1: created", "0.2: changed description"]
    assert fake_om.named("get_list_entity_versions") == [
        uuid.uuid5(uuid.NAMESPACE_URL, content.CUSTOMERS)
    ]


def test_python_dash_m_says_when_openmetadata_cannot_be_reached(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A refused connection is an error message that names the OpenMetadata server."""

    def refused(request, timeout):
        raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))

    monkeypatch.setattr("urllib.request.urlopen", refused)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("openmetadata_hello_world.catalog", run_name="__main__")
    assert exit_info.value.code == 1
    assert (
        f"Error: Cannot reach OpenMetadata at {config.OPENMETADATA_URL}" in capsys.readouterr().err
    )
