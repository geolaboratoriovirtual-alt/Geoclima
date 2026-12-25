import asyncio
import json
from pathlib import Path

import httpx
import pytest

from backend.catalog import source_catalog
from backend.connectors.ibge import (
    IBGEConnector,
    parse_municipalities,
    parse_regions,
    parse_states,
)
from backend.errors import ExternalServiceUnavailable

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_ibge_parsers_extract_official_hierarchy_and_fallback():
    regions = parse_regions(fixture("ibge_regions.json"))
    states = parse_states(fixture("ibge_states.json"))
    municipalities = parse_municipalities(fixture("ibge_municipalities.json"))
    assert regions[0] == {"id": 2, "name": "Nordeste", "abbreviation": "NE"}
    assert states[1]["ibge_id"] == "35"
    assert states[1]["region"]["abbreviation"] == "SE"
    assert len(municipalities) == 4
    sao_jose = next(item for item in municipalities if item["ibge_id"] == "3549904")
    assert sao_jose["state"] == "SP"
    assert sao_jose["region"]["id"] == 3
    assert all(len(item["ibge_id"]) == 7 for item in municipalities)


def test_ibge_parser_rejects_municipality_without_state():
    with pytest.raises(ValueError, match="hierarquia estadual"):
        parse_municipalities([{"id": 1234567, "nome": "Sem UF"}])


def test_ibge_disk_cache_avoids_repeat_and_revalidates_etag(settings):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.headers.get("if-none-match") == '"regions-v1"':
            return httpx.Response(304)
        return httpx.Response(
            200,
            json=fixture("ibge_regions.json"),
            headers={"ETag": '"regions-v1"'},
        )

    transport = httpx.MockTransport(handler)

    async def scenario():
        connector = IBGEConnector(
            source_catalog(settings)["ibge"],
            cache_dir=settings.cache_dir,
            cache_ttl_seconds=3600,
            retries=0,
            transport=transport,
        )
        first = await connector.regions()
        second = await connector.regions()
        assert first == second
        assert len(calls) == 1
        revalidating = IBGEConnector(
            source_catalog(settings)["ibge"],
            cache_dir=settings.cache_dir,
            cache_ttl_seconds=0,
            retries=0,
            transport=transport,
        )
        assert await revalidating.regions() == first
        assert len(calls) == 2
        assert calls[-1].headers["if-none-match"] == '"regions-v1"'

    asyncio.run(scenario())


def test_ibge_network_failure_without_cache_is_honest_503_error(settings):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    async def scenario():
        connector = IBGEConnector(
            source_catalog(settings)["ibge"],
            cache_dir=settings.cache_dir / "empty",
            retries=0,
            transport=httpx.MockTransport(handler),
        )
        with pytest.raises(ExternalServiceUnavailable) as error:
            await connector.regions()
        assert error.value.status_code == 503
        assert connector.status == "error"

    asyncio.run(scenario())
