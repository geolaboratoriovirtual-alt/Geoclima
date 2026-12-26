import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from backend.catalog import source_catalog
from backend.config import Settings
from backend.connectors.base import CollectionResult, ConfiguredHTTPConnector
from backend.connectors.ibge import IBGEConnector
from backend.connectors.meteorology import InmetConnector, NasaPowerConnector, OpenMeteoConnector
from backend.database import Database
from backend.errors import (
    BackendError,
    ResourceNotFound,
    SourceAuthorizationRequired,
    SourceNotConfigured,
)
from backend.repository import Repository

logger = logging.getLogger(__name__)


class CollectionManager:
    def __init__(self, settings: Settings, database: Database):
        self.settings = settings
        self.database = database
        definitions = source_catalog(settings)
        self.connectors = {
            "ibge": IBGEConnector(
                definitions["ibge"],
                cache_dir=settings.cache_dir,
                cache_ttl_seconds=settings.ibge_cache_ttl_seconds,
                timeout=settings.http_timeout_seconds,
                retries=settings.http_retries,
            )
        }
        common = {'timeout': settings.http_timeout_seconds, 'retries': settings.http_retries}
        self.connectors.update({
            'inmet': InmetConnector(definitions['inmet'], **common),
            'open_meteo': OpenMeteoConnector(
                definitions['open_meteo'], forecast_url=settings.openmeteo_base_url,
                archive_url=settings.openmeteo_archive_url, **common,
            ),
            'nasa_power': NasaPowerConnector(definitions['nasa_power'], endpoint=settings.nasa_power_base_url, **common),
        })
        for source in ("ana", "inpe", "mapbiomas", "cemaden", "sgb"):
            self.connectors[source] = ConfiguredHTTPConnector(
                definitions[source],
                endpoint=settings.source_url(source),
                token=settings.source_token(source),
                timeout=settings.http_timeout_seconds,
                retries=settings.http_retries,
            )
        self._locks = {source: asyncio.Lock() for source in self.connectors}

    @property
    def ibge(self) -> IBGEConnector:
        return self.connectors["ibge"]  # type: ignore[return-value]

    async def run(self, source: str, request: dict[str, Any] | None = None) -> CollectionResult:
        normalized = source.strip().lower()
        connector = self.connectors.get(normalized)
        if connector is None:
            raise ResourceNotFound(f"Fonte '{normalized}' não cadastrada.")
        if self._locks[normalized].locked():
            raise BackendError(
                f"Já existe uma coleta em execução para {normalized}.",
                status_code=409,
                code="collection_already_running",
            )
        async with self._locks[normalized]:
            return await self._run_locked(normalized, request)

    async def _run_locked(self, source: str, request: dict[str, Any] | None = None) -> CollectionResult:
        connector = self.connectors[source]
        log_id: int | None = None
        source_id: int | None = None
        started = datetime.now(UTC)
        if self.database.configured:
            async with self.database.session() as session:
                repository = Repository(session)
                source_id = await repository.upsert_source(connector.definition)
                log_id = await repository.start_collection(source_id, started)
        try:
            result = await connector.collect(request) if source in {'inmet', 'open_meteo', 'nasa_power'} else await connector.collect()
            connector.status = 'partial' if result.status == 'partial' else 'connected'
            if self.database.configured and log_id is not None and source_id is not None:
                async with self.database.session() as session:
                    repository = Repository(session)
                    if source == "ibge":
                        result.records_persisted = await repository.persist_ibge(
                            result.payload,
                            source_id=source_id,
                            collection_log_id=log_id,
                        )
                        result.message += " Hierarquia territorial persistida por UPSERT; geometrias são mantidas sob demanda no cache IBGE."
                    elif source in {'inmet', 'open_meteo', 'nasa_power'}:
                        result.records_persisted = await repository.persist_weather(
                            result.payload, source_id=source_id, collection_log_id=log_id,
                        )
                        result.message += ' Registros persistidos no PostgreSQL.'
                    await repository.finish_collection(
                        log_id,
                        status=result.status,
                        finished_at=result.finished_at,
                        records_received=result.records_received,
                        records_persisted=result.records_persisted,
                        message=result.message,
                        details=result.details,
                    )
            elif source in {'inmet', 'open_meteo', 'nasa_power'}:
                result.message += ' Banco não configurado; nenhum registro foi persistido.'
            return result
        except Exception as exc:
            failure_status = (
                connector.status
                if isinstance(exc, (SourceNotConfigured, SourceAuthorizationRequired))
                else "error"
            )
            connector._failure(str(exc), failure_status)
            if self.database.configured and log_id is not None:
                try:
                    async with self.database.session() as session:
                        await Repository(session).finish_collection(
                            log_id,
                            status="error",
                            finished_at=datetime.now(UTC),
                            records_received=None,
                            records_persisted=None,
                            message=str(exc)[:4000],
                        )
                except Exception:
                    logger.exception("Não foi possível registrar a falha da coleta %s", source)
            raise

    async def public_sources(self) -> list[dict[str, Any]]:
        database_rows: dict[str, dict[str, Any]] = {}
        if self.database.configured:
            async with self.database.session() as session:
                rows = await Repository(session).sources_with_latest_collection()
                database_rows = {row["code"]: row for row in rows}
        sources = []
        for code, connector in self.connectors.items():
            public = connector.public_metadata()
            row = database_rows.get(code)
            if row:
                if row["collection_status"] in {"success", "partial"}:
                    public["status"] = 'partial' if row['collection_status'] == 'partial' else 'connected'
                elif row["collection_status"] == "error":
                    public["status"] = "error"
                    public["last_error"] = row["collection_message"]
                public['records_received'] = row['records_received']
                public['records_persisted'] = row['records_persisted']
                public['collection_message'] = row['collection_message']
                if row["finished_at"]:
                    public["last_collection"] = row["finished_at"].isoformat()
            sources.append(public)
        return sources

    async def logs(self, limit: int = 100) -> list[dict[str, Any]]:
        async with self.database.session() as session:
            return await Repository(session).collection_logs(limit)


class CollectionScheduler:
    """Agendador asyncio desligável; falhas ficam em log e podem ser executadas manualmente."""

    def __init__(self, settings: Settings, manager: CollectionManager):
        self.settings = settings
        self.manager = manager
        self._tasks: list[asyncio.Task] = []
        self._stopping = False

    def start(self) -> None:
        if self._tasks:
            return
        self._stopping = False
        for source, frequency in self.settings.scheduler_frequencies_seconds.items():
            if source not in self.manager.connectors or frequency <= 0:
                continue
            self._tasks.append(asyncio.create_task(self._loop(source, frequency), name=f"collect-{source}"))

    async def _loop(self, source: str, frequency: int) -> None:
        if self.settings.scheduler_run_on_startup:
            await self._run_configured(source)
        while not self._stopping:
            await asyncio.sleep(frequency)
            if not self._stopping:
                await self._run_configured(source)

    async def _run_configured(self, source: str) -> None:
        if source != "ibge" and not self.settings.source_url(source):
            logger.debug("Agendamento de %s ignorado: endpoint não configurado", source)
            return
        try:
            await self.manager.run(source)
        except Exception:
            logger.exception("Coleta agendada de %s falhou", source)

    async def stop(self) -> None:
        self._stopping = True
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
