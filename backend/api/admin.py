from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from backend.api.dependencies import get_collection_manager, require_admin
from backend.schemas import CollectionRunResponse
from backend.services import CollectionManager

router = APIRouter(
    prefix="/admin/collections",
    tags=["administration"],
    dependencies=[Depends(require_admin)],
)


@router.get("")
async def collection_logs(
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[dict[str, Any]]:
    """Sem banco esta rota retorna 503, em vez de fingir histórico vazio."""
    return await manager.logs(limit)


@router.post("/{source}/run", response_model=CollectionRunResponse)
async def run_collection(
    source: str,
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
) -> dict[str, Any]:
    result = await manager.run(source)
    return {
        "source": result.source,
        "status": result.status,
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "records_received": result.records_received,
        "records_persisted": result.records_persisted,
        "persisted": result.records_persisted > 0,
        "message": result.message,
        "details": result.details,
    }
