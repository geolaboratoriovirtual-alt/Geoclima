import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from backend.catalog import source_catalog
from backend.config import Settings
from backend.connectors.ibge import IBGEConnector
from backend.main import create_app

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=None,
        cache_dir=tmp_path / "cache",
        scheduler_enabled=False,
        admin_api_token="test-secret",
        http_retries=0,
    )


@pytest.fixture
def municipalities() -> list[dict]:
    return load_fixture("ibge_municipalities.json")


@pytest.fixture
def app(settings: Settings, municipalities: list[dict]):
    application = create_app(settings)
    connector = IBGEConnector(
        source_catalog(settings)["ibge"],
        cache_dir=settings.cache_dir,
        retries=0,
    )
    from backend.connectors.ibge import parse_municipalities, parse_regions, parse_states

    regions = parse_regions(load_fixture("ibge_regions.json"))
    states = parse_states(load_fixture("ibge_states.json"))
    parsed_municipalities = parse_municipalities(municipalities)
    geojson = load_fixture("ibge_geojson.json")
    connector.regions = AsyncMock(return_value=regions)
    connector.states = AsyncMock(return_value=states)

    async def get_municipalities(*, state_ibge_id: str | None = None):
        if state_ibge_id is None:
            return parsed_municipalities
        return [item for item in parsed_municipalities if item["state_ibge_id"] == state_ibge_id]

    async def get_municipality(ibge_id: str):
        from backend.errors import ResourceNotFound

        item = next((item for item in parsed_municipalities if item["ibge_id"] == ibge_id), None)
        if item is None:
            raise ResourceNotFound("Município não encontrado no IBGE.")
        return item

    connector.municipalities = AsyncMock(side_effect=get_municipalities)
    connector.municipality = AsyncMock(side_effect=get_municipality)
    connector.states_geojson = AsyncMock(return_value=geojson)
    connector.municipalities_geojson = AsyncMock(return_value=geojson)
    application.state.collections.connectors["ibge"] = connector
    return application


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
