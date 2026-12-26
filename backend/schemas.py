from typing import Any, Literal

from pydantic import BaseModel, Field


class DashboardSummary(BaseModel):
    municipalities_with_data: int | None
    total_municipalities: int | None
    climate_events: int | None
    priority_areas: int | None
    last_update: str | None
    coverage: dict[str, Any]
    sources: dict[str, Any]


class SourcePublic(BaseModel):
    code: str
    name: str
    description: str
    base_url: str | None
    configured: bool
    requires_authorization: bool
    authorization_procedure: str
    status: Literal["connected", "partial", "authorization_required", "untested", "error"]
    last_collection: str | None
    last_error: str | None
    records_received: int | None = None
    records_persisted: int | None = None
    collection_message: str | None = None


class CollectionRunResponse(BaseModel):
    source: str
    status: Literal["success", "partial"]
    started_at: str
    finished_at: str
    records_received: int
    records_persisted: int
    persisted: bool
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
