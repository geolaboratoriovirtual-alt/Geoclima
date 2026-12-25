from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Response

from backend.api.dependencies import get_database
from backend.database import Database
from backend.repository import Repository

router = APIRouter(prefix="/sbn", tags=["nature-based solutions"])


@router.get("/opportunities/{ibge_id}")
async def opportunities(
    response: Response,
    database: Annotated[Database, Depends(get_database)],
    ibge_id: Annotated[str, Path(pattern=r"^[0-9]{7}$")],
) -> list[dict[str, Any]]:
    if not database.configured:
        response.headers["X-Data-Availability"] = "database-not-configured"
        return []
    async with database.session() as session:
        return await Repository(session).sbn_opportunities(ibge_id)
