from datetime import UTC, datetime
from unittest.mock import AsyncMock

from backend.connectors.base import CollectionResult
from backend.errors import ExternalServiceUnavailable

AUTH = {"Authorization": "Bearer test-secret"}


def test_root_health_cors_and_methodology(client):
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["status"] == "ok"
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["database"] == {"configured": False, "status": "not_configured"}
    preflight = client.options(
        "/api/v1/territories/regions",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code == 200
    methodology = client.get("/api/v1/methodology")
    assert methodology.status_code == 200
    assert methodology.json()["conceptual_model"]["formula"].endswith("wCA*(1-CA)")
    assert methodology.json()["normalization"]["null_policy"].startswith("None permanece None")


def test_regions_states_and_municipality_pagination_search(client):
    assert len(client.get("/api/v1/territories/regions").json()) == 2
    states = client.get("/api/v1/territories/states")
    assert states.status_code == 200
    assert {item["abbreviation"] for item in states.json()} == {"SP", "RJ"}
    response = client.get(
        "/api/v1/territories/municipios",
        params={"state": "sp", "search": "aguas", "page": 1, "page_size": 10},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["ibge_id"] == "3500101"
    assert body["items"][0]["state"] == "SP"
    empty = client.get("/api/v1/territories/municipios", params={"search": "nome inexistente"})
    assert empty.json()["items"] == []
    assert empty.json()["total"] == 0
    assert client.get("/api/v1/territories/municipios", params={"state": "XX"}).status_code == 404


def test_municipality_geojson_and_detail_explicitly_have_no_indicators(client):
    geojson = client.get("/api/v1/territories/municipalities/geojson", params={"state": "SP"})
    assert geojson.status_code == 200
    assert geojson.headers["content-type"].startswith("application/geo+json")
    assert geojson.json()["type"] == "FeatureCollection"
    states = client.get("/api/v1/territories/states/geojson")
    assert states.status_code == 200
    detail = client.get("/api/v1/territories/municipalities/3500101")
    assert detail.status_code == 200
    body = detail.json()
    assert body["name"] == "Águas de Lindoia"
    assert body["indicators"] == []
    assert body["vulnerability_index"] is None
    assert body["data_availability"]["status"] == "territory_only"
    assert body["sources"][0]["code"] == "ibge"
    assert client.get("/api/v1/territories/municipalities/9999999").status_code == 404


def test_network_failure_is_503_not_an_empty_success(client, app):
    app.state.collections.ibge.regions = AsyncMock(
        side_effect=ExternalServiceUnavailable("IBGE offline em teste.")
    )
    response = client.get("/api/v1/territories/regions")
    assert response.status_code == 503
    assert response.json()["code"] == "external_service_unavailable"
    assert "offline" in response.json()["detail"]


def test_dashboard_sources_and_sbn_without_database_are_explicit(client):
    summary = client.get("/api/v1/dashboard/summary")
    assert summary.status_code == 200
    body = summary.json()
    assert body["municipalities_with_data"] is None
    assert body["total_municipalities"] is None
    assert body["climate_events"] is None
    assert body["priority_areas"] is None
    assert body["coverage"]["status"] == "database_not_configured"
    sources = client.get("/api/v1/sources")
    assert sources.status_code == 200
    by_code = {item["code"]: item for item in sources.json()}
    assert len(by_code) == 9
    assert by_code["ibge"]["status"] == "untested"
    assert by_code["inmet"]["status"] == "untested"
    assert by_code["open_meteo"]["status"] == "untested"
    assert by_code["nasa_power"]["status"] == "untested"
    assert by_code["inpe"]["status"] == "authorization_required"
    assert "Programa Queimadas" in by_code["inpe"]["authorization_procedure"]
    opportunities = client.get("/api/v1/sbn/opportunities/3500101")
    assert opportunities.status_code == 200
    assert opportunities.json() == []
    assert opportunities.headers["x-data-availability"] == "database-not-configured"


def test_admin_requires_secure_bearer_and_never_fakes_unconfigured_collection(client, app):
    assert client.get("/api/v1/admin/collections").status_code == 401
    assert client.get("/api/v1/admin/collections", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/api/v1/admin/collections", headers=AUTH).status_code == 503
    inmet = client.post("/api/v1/admin/collections/inmet/run", headers=AUTH)
    assert inmet.status_code == 409
    assert inmet.json()["code"] == "source_not_configured"
    inpe = client.post("/api/v1/admin/collections/inpe/run", headers=AUTH)
    assert inpe.status_code == 409
    assert inpe.json()["code"] == "source_authorization_required"

    started = datetime(2026, 1, 1, tzinfo=UTC)
    result = CollectionResult(
        source="ibge",
        status="success",
        started_at=started,
        finished_at=started,
        records_received=3,
        records_persisted=0,
        message="Fixtures reais validadas no teste.",
    )
    app.state.collections.run = AsyncMock(return_value=result)
    response = client.post("/api/v1/admin/collections/ibge/run", headers=AUTH)
    assert response.status_code == 200
    assert response.json()["records_received"] == 3
    assert response.json()["persisted"] is False


def test_real_csv_geojson_export_and_pdf_refusal_without_data(client):
    csv_response = client.get("/api/v1/exports/municipalities.csv", params={"state": "SP"})
    assert csv_response.status_code == 200
    assert csv_response.headers["content-type"].startswith("text/csv")
    text = csv_response.content.decode("utf-8-sig")
    assert "3500101,Águas de Lindoia,SP,35,São Paulo,3,Sudeste,SE" in text
    assert "3304557" not in text
    geojson = client.get("/api/v1/exports/municipalities.geojson", params={"state": "SP"})
    assert geojson.status_code == 200
    assert geojson.headers["content-disposition"].endswith('municipios_SP.geojson"')
    pdf = client.get("/api/v1/exports/municipalities/3500101.pdf")
    assert pdf.status_code == 409
    assert pdf.json()["code"] == "pdf_data_unavailable"
