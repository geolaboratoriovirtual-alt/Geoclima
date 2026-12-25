import json
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from shapely.geometry import shape

from backend.api.dependencies import get_database
from backend.database import Database
from backend.errors import BackendError, ResourceNotFound
from backend.repository import Repository
from backend.spatial_analysis.moran import run_moran_lisa

router = APIRouter(prefix="/spatial-analysis", tags=["spatial-analysis"])


class MoranRequest(BaseModel):
    state: str = Field(pattern=r"^[A-Za-z]{2}$")
    indicator_code: str = Field(min_length=1, max_length=100)
    methodology_version: str = Field(min_length=1, max_length=50)
    reference_year: int = Field(ge=1900, le=2200)
    contiguity: Literal["queen", "rook"] = "queen"
    permutations: int = Field(default=999, ge=1, le=9999)
    seed: int = Field(default=42, ge=0, le=2147483647)
    alpha: float = Field(default=0.05, gt=0, lt=1)


@router.post("/moran")
async def moran_analysis(
    payload: MoranRequest,
    database: Annotated[Database, Depends(get_database)],
) -> dict:
    async with database.session() as session:
        repository = Repository(session)
        inputs = await repository.spatial_inputs(
            state=payload.state.upper(),
            indicator_code=payload.indicator_code,
            methodology_version=payload.methodology_version,
            reference_year=payload.reference_year,
        )
        if not inputs["rows"]:
            raise ResourceNotFound(
                "Não há municípios para essa combinação de UF, indicador, ano e versão metodológica."
            )
        values = {row["ibge_id"]: row["value"] for row in inputs["rows"]}
        geometries = {
            row["ibge_id"]: shape(json.loads(row["geojson"]))
            for row in inputs["rows"]
            if row["geojson"]
        }
        try:
            results = run_moran_lisa(
                values,
                geometries,
                contiguity=payload.contiguity,
                permutations=payload.permutations,
                seed=payload.seed,
                alpha=payload.alpha,
            )
        except ValueError as exc:
            raise BackendError(str(exc), status_code=422, code="invalid_spatial_analysis") from exc
        except RuntimeError as exc:
            raise BackendError(str(exc), status_code=503, code="spatial_dependencies_unavailable") from exc
        analysis_id = await repository.save_spatial_analysis(
            scope=f"state:{payload.state.upper()}",
            indicator_id=inputs["indicator_id"],
            methodological_version_id=inputs["methodological_version_id"],
            reference_year=payload.reference_year,
            request=payload.model_dump(),
            results=results,
        )
        return {
            "analysis_id": analysis_id,
            "input": {
                "state": payload.state.upper(),
                "indicator_code": payload.indicator_code,
                "methodology_version": payload.methodology_version,
                "reference_year": payload.reference_year,
                "municipalities": len(values),
                "observations": sum(value is not None for value in values.values()),
                "missing_values": sum(value is None for value in values.values()),
            },
            **results,
        }
