import math
import unicodedata
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import JSONResponse

from backend.api.dependencies import get_collection_manager, get_database
from backend.database import Database
from backend.errors import ResourceNotFound
from backend.repository import Repository
from backend.services import CollectionManager

router = APIRouter(prefix="/territories", tags=["territories"])


def _fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(character for character in decomposed if not unicodedata.combining(character)).casefold()


def _page(items: list[dict[str, Any]], page: int, page_size: int) -> dict[str, Any]:
    total = len(items)
    offset = (page - 1) * page_size
    return {
        "items": items[offset : offset + page_size],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


async def _state_or_404(manager: CollectionManager, uf: str) -> dict[str, Any]:
    state = await manager.ibge.state_by_uf(uf)
    if state is None:
        raise ResourceNotFound(f"Unidade federativa '{uf.upper()}' não encontrada no IBGE.")
    return state


@router.get("/regions")
async def regions(
    database: Annotated[Database, Depends(get_database)],
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
) -> list[dict[str, Any]]:
    if database.configured:
        async with database.session() as session:
            stored = await Repository(session).regions()
        if stored:
            return stored
    return await manager.ibge.regions()


@router.get("/states")
async def states(
    database: Annotated[Database, Depends(get_database)],
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
) -> list[dict[str, Any]]:
    if database.configured:
        async with database.session() as session:
            stored = await Repository(session).states()
        if stored:
            return stored
    return await manager.ibge.states()


@router.get("/municipios")
async def municipalities(
    database: Annotated[Database, Depends(get_database)],
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    state: Annotated[str | None, Query(pattern=r"^[A-Za-z]{2}$")] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=500)] = 50,
) -> dict[str, Any]:
    normalized_state = state.upper() if state else None
    normalized_search = search.strip() if search and search.strip() else None
    if database.configured:
        async with database.session() as session:
            repository = Repository(session)
            total, items = await repository.municipalities(
                state=normalized_state,
                search=normalized_search,
                page=page,
                page_size=page_size,
            )
            if total == 0 and (normalized_state or normalized_search):
                catalog_size, _ = await repository.municipalities(
                    state=None, search=None, page=1, page_size=1
                )
            else:
                catalog_size = total
        if total > 0 or catalog_size > 0:
            return {
                "items": items,
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": math.ceil(total / page_size) if total else 0,
            }
    state_record = await _state_or_404(manager, normalized_state) if normalized_state else None
    items = await manager.ibge.municipalities(
        state_ibge_id=state_record["ibge_id"] if state_record else None
    )
    if normalized_search:
        needle = _fold(normalized_search)
        items = [item for item in items if needle in _fold(item["name"]) or needle in item["ibge_id"]]
    return _page(items, page, page_size)


@router.get("/states/summary")
async def states_summary(
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
) -> list[dict]:
    states = await manager.ibge.states()
    municipalities = await manager.ibge.municipalities()
    counts: dict[str, int] = {}
    for municipality in municipalities:
        abbreviation = municipality["state"]
        counts[abbreviation] = counts.get(abbreviation, 0) + 1
    return [
        {
            **state,
            "municipality_count": counts.get(state["abbreviation"], 0),
            "indicators_available": None,
            "note": "Contagem derivada do catálogo IBGE; não representa cobertura de indicadores.",
        }
        for state in states
    ]


@router.get("/states/geojson")
async def states_geojson(
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
) -> JSONResponse:
    return JSONResponse(
        await manager.ibge.states_geojson(),
        media_type="application/geo+json",
    )


@router.get("/municipalities/geojson")
async def municipalities_geojson(
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    state: Annotated[str, Query(pattern=r"^[A-Za-z]{2}$")],
) -> JSONResponse:
    state_record = await _state_or_404(manager, state)
    return JSONResponse(
        await manager.ibge.municipalities_geojson(state_record["ibge_id"]),
        media_type="application/geo+json",
    )


@router.get("/municipalities/{ibge_id}")
async def municipality_detail(
    database: Annotated[Database, Depends(get_database)],
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    ibge_id: Annotated[str, Path(pattern=r"^[0-9]{7}$")],
) -> dict[str, Any]:
    municipality = None
    if database.configured:
        async with database.session() as session:
            municipality = await Repository(session).municipality(ibge_id)
    territory_source = None
    if municipality is None:
        municipality = await manager.ibge.municipality(ibge_id)
        territory_source = {
            "code": "ibge",
            "name": manager.ibge.definition.name,
            "url": manager.ibge.definition.base_url,
        }
    indicators: list[dict[str, Any]] = []
    vulnerability = None
    if database.configured:
        async with database.session() as session:
            repository = Repository(session)
            indicators = await repository.municipality_indicators(ibge_id)
            vulnerability = await repository.municipality_vulnerability(ibge_id)
    sources = {}
    if territory_source:
        sources["ibge"] = territory_source
    for item in indicators:
        if item.get("source_code"):
            sources[item["source_code"]] = {
                "code": item["source_code"],
                "name": item.get("source_name"),
            }
    return {
        **municipality,
        "indicators": indicators,
        "vulnerability_index": vulnerability,
        "sources": list(sources.values()),
        "data_availability": {
            "territory": True,
            "indicators": bool(indicators),
            "vulnerability_index": vulnerability is not None,
            "status": "partial" if indicators or vulnerability else "territory_only",
            "message": (
                "Indicadores e índice ausentes permanecem vazios/nulos; nenhum valor foi estimado."
                if not indicators and not vulnerability
                else "Somente registros efetivamente cadastrados são apresentados; valores NULL foram preservados."
            ),
        },
    }
