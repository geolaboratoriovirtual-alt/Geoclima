import secrets
from typing import Annotated

from fastapi import Depends, Header, Request

from backend.config import Settings
from backend.database import Database
from backend.errors import BackendError
from backend.services import CollectionManager


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_database(request: Request) -> Database:
    return request.app.state.database


def get_collection_manager(request: Request) -> CollectionManager:
    return request.app.state.collections


async def require_admin(
    settings: Annotated[Settings, Depends(get_app_settings)],
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    if not settings.admin_api_token:
        raise BackendError(
            "ADMIN_API_TOKEN/APP_ADMIN_API_TOKEN não configurado; administração desabilitada.",
            status_code=503,
            code="admin_not_configured",
        )
    scheme, separator, credentials = (authorization or "").partition(" ")
    supplied = credentials if separator and scheme.lower() == "bearer" else ""
    if not secrets.compare_digest(supplied.encode("utf-8"), settings.admin_api_token.encode("utf-8")):
        raise BackendError(
            "Credencial administrativa ausente ou inválida.",
            status_code=401,
            code="admin_unauthorized",
        )
