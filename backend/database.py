import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings
from backend.errors import DatabaseUnavailable

logger = logging.getLogger(__name__)


def async_database_url(url: str) -> str:
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    return url


class Database:
    """Banco opcional: ausência de configuração nunca é convertida em dados vazios falsos."""

    def __init__(self, settings: Settings):
        self.configured = bool(settings.database_url)
        self._url = async_database_url(settings.database_url) if settings.database_url else None
        self.engine: AsyncEngine | None = None
        self._sessions: async_sessionmaker[AsyncSession] | None = None

    async def start(self) -> None:
        if not self._url:
            logger.warning("APP_DATABASE_URL não configurada; consultas dependentes de banco retornarão 503")
            return
        self.engine = create_async_engine(self._url, pool_pre_ping=True)
        self._sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def close(self) -> None:
        if self.engine:
            await self.engine.dispose()

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        if not self.configured:
            raise DatabaseUnavailable(
                "Banco não configurado. Defina APP_DATABASE_URL e aplique database/migrations/001_initial.sql.",
                code="database_not_configured",
            )
        if not self._sessions:
            raise DatabaseUnavailable("Banco configurado, mas não inicializado.")
        session = self._sessions()
        try:
            yield session
            await session.commit()
        except (SQLAlchemyError, OSError, TimeoutError) as exc:
            await session.rollback()
            logger.exception("Falha de acesso ao PostgreSQL")
            raise DatabaseUnavailable("Não foi possível acessar o PostgreSQL/PostGIS.") from exc
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

    async def health(self) -> dict[str, str | bool | None]:
        if not self.configured:
            return {"configured": False, "status": "not_configured"}
        if not self.engine:
            return {"configured": True, "status": "not_initialized"}
        try:
            async with self.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            return {"configured": True, "status": "connected"}
        except Exception:
            logger.exception("Health check do banco falhou")
            return {"configured": True, "status": "error"}
