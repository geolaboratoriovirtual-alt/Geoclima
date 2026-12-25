import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend import __version__
from backend.api.router import api_router
from backend.config import Settings, get_settings
from backend.database import Database
from backend.errors import BackendError
from backend.services import CollectionManager, CollectionScheduler

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    configuration = settings or get_settings()
    database = Database(configuration)
    collections = CollectionManager(configuration, database)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await database.start()
        scheduler = CollectionScheduler(configuration, collections)
        app.state.scheduler = scheduler
        if configuration.scheduler_enabled:
            scheduler.start()
            logger.info("Agendador interno iniciado")
        try:
            yield
        finally:
            await scheduler.stop()
            await database.close()

    application = FastAPI(
        title=configuration.app_name,
        version=__version__,
        description=(
            "Backend com dados territoriais oficiais do IBGE, rastreabilidade de fontes e "
            "ausência explícita de dados. Não gera indicadores ou coletas simuladas."
        ),
        lifespan=lifespan,
    )
    application.state.settings = configuration
    application.state.database = database
    application.state.collections = collections
    application.state.scheduler = None
    application.add_middleware(
        CORSMiddleware,
        allow_origins=configuration.cors_origin_list,
        allow_credentials="*" not in configuration.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(GZipMiddleware, minimum_size=500)

    @application.exception_handler(BackendError)
    async def backend_error_handler(request: Request, exc: BackendError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
            headers=headers,
        )

    @application.get("/health", tags=["system"])
    async def health() -> dict:
        database_health = await database.health()
        return {
            "status": "degraded" if database_health["status"] == "error" else "ok",
            "service": configuration.app_name,
            "version": __version__,
            "database": database_health,
            "scheduler_enabled": configuration.scheduler_enabled,
        }

    application.include_router(api_router)

    frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    production = configuration.environment.lower() in {"production", "prod"}
    index_file = frontend_dist / "index.html"
    serve_frontend = production and index_file.is_file()
    if serve_frontend and (frontend_dist / "assets").is_dir():
        application.mount(
            "/assets",
            StaticFiles(directory=frontend_dist / "assets"),
            name="frontend-assets",
        )

    @application.get("/", include_in_schema=False)
    async def root():
        if serve_frontend:
            return FileResponse(index_file)
        return {
            "service": configuration.app_name,
            "version": __version__,
            "status": "ok",
            "docs": "/docs",
            "health": "/health",
            "api": "/api/v1",
        }

    @application.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        is_api = full_path == "api" or full_path.startswith("api/")
        if serve_frontend and not is_api and full_path != "health":
            candidate = (frontend_dist / full_path).resolve()
            if candidate.is_file() and candidate.is_relative_to(frontend_dist):
                return FileResponse(candidate)
            if Path(full_path).suffix:
                return JSONResponse(status_code=404, content={"detail": "Recurso estático não encontrado.", "code": "not_found"})
            return FileResponse(index_file)
        return JSONResponse(status_code=404, content={"detail": "Rota não encontrada.", "code": "not_found"})

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=app.state.settings.port)
