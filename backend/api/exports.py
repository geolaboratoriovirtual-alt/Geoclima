import asyncio
import csv
import io
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import JSONResponse, Response

from backend.api.dependencies import get_collection_manager, get_database
from backend.api.territories import _state_or_404
from backend.database import Database
from backend.errors import DataUnavailable, ResourceNotFound
from backend.processing.reports import build_municipal_pdf
from backend.repository import Repository
from backend.services import CollectionManager

router = APIRouter(prefix="/exports", tags=["exports"])


async def _municipality_rows(
    database: Database,
    manager: CollectionManager,
    state: str | None,
) -> list[dict[str, Any]]:
    if database.configured:
        async with database.session() as session:
            total, rows = await Repository(session).municipalities(
                state=state, search=None, page=1, page_size=100000
            )
        if total:
            return rows
    state_record = await _state_or_404(manager, state) if state else None
    return await manager.ibge.municipalities(
        state_ibge_id=state_record["ibge_id"] if state_record else None
    )


@router.get("/municipalities.csv")
async def municipalities_csv(
    database: Annotated[Database, Depends(get_database)],
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    state: Annotated[str | None, Query(pattern=r"^[A-Za-z]{2}$")] = None,
) -> Response:
    rows = await _municipality_rows(database, manager, state.upper() if state else None)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        ["ibge_id", "name", "state", "state_ibge_id", "state_name", "region_id", "region_name", "region_abbreviation"]
    )
    for item in rows:
        region = item.get("region") or {}
        writer.writerow(
            [
                item["ibge_id"],
                item["name"],
                item["state"],
                item["state_ibge_id"],
                item["state_name"],
                region.get("id"),
                region.get("name"),
                region.get("abbreviation"),
            ]
        )
    filename = f"municipios_{state.upper()}.csv" if state else "municipios_br.csv"
    return Response(
        content=output.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/municipalities.geojson")
async def municipalities_geojson(
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    state: Annotated[str, Query(pattern=r"^[A-Za-z]{2}$")],
) -> JSONResponse:
    state_record = await _state_or_404(manager, state)
    return JSONResponse(
        await manager.ibge.municipalities_geojson(state_record["ibge_id"]),
        media_type="application/geo+json",
        headers={"Content-Disposition": f'attachment; filename="municipios_{state.upper()}.geojson"'},
    )


@router.get("/municipalities/{ibge_id}.pdf")
async def municipality_pdf(
    database: Annotated[Database, Depends(get_database)],
    ibge_id: Annotated[str, Path(pattern=r"^[0-9]{7}$")],
) -> Response:
    if not database.configured:
        raise DataUnavailable(
            "PDF não gerado: APP_DATABASE_URL não está configurada e não há indicadores municipais disponíveis.",
            code="pdf_data_unavailable",
        )
    async with database.session() as session:
        repository = Repository(session)
        municipality = await repository.municipality(ibge_id)
        if municipality is None:
            raise ResourceNotFound("Município não cadastrado; o PDF não foi gerado.")
        indicators = await repository.municipality_indicators(ibge_id)
        vulnerability = await repository.municipality_vulnerability(ibge_id)
    if not indicators and vulnerability is None:
        raise DataUnavailable(
            "PDF não gerado: o município não possui indicadores nem índice de vulnerabilidade cadastrados.",
            code="pdf_data_unavailable",
        )
    content = await asyncio.to_thread(build_municipal_pdf, municipality, indicators, vulnerability)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="municipio_{ibge_id}.pdf"'},
    )
