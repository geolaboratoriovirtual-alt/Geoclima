import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

import httpx

from backend.errors import (
    ExternalServiceUnavailable,
    ResourceNotFound,
    SourceAuthorizationRequired,
    SourceNotConfigured,
)

SourceStatus = Literal["connected", "partial", "authorization_required", "untested", "error"]


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class SourceDefinition:
    code: str
    name: str
    description: str
    base_url: str | None
    configured: bool
    requires_authorization: bool
    authorization_procedure: str
    auth_header: str = "Authorization"
    auth_scheme: str = "Bearer"


@dataclass
class CollectionResult:
    source: str
    status: Literal["success", "partial"]
    started_at: datetime
    finished_at: datetime
    records_received: int
    records_persisted: int = 0
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    payload: Any = field(default=None, repr=False)


class BaseConnector(ABC):
    def __init__(
        self,
        definition: SourceDefinition,
        *,
        timeout: float = 30.0,
        retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.definition = definition
        self.timeout = timeout
        self.retries = max(0, retries)
        self.transport = transport
        self.status: SourceStatus = "untested"
        self.last_collection: datetime | None = None
        self.last_error: str | None = None
        self.logger = logging.getLogger(f"geoclima.connector.{definition.code}")

    def public_metadata(self) -> dict[str, Any]:
        return {
            "code": self.definition.code,
            "name": self.definition.name,
            "description": self.definition.description,
            "base_url": self.definition.base_url,
            "configured": self.definition.configured,
            "requires_authorization": self.definition.requires_authorization,
            "authorization_procedure": self.definition.authorization_procedure,
            "status": self.status,
            "last_collection": self.last_collection.isoformat() if self.last_collection else None,
            "last_error": self.last_error,
        }

    def _success(self, when: datetime | None = None) -> None:
        self.status = "connected"
        self.last_collection = when or utcnow()
        self.last_error = None

    def _failure(self, message: str, status: SourceStatus = "error") -> None:
        self.status = status
        self.last_error = message

    async def _request(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        allow_not_modified: bool = False,
    ) -> httpx.Response:
        last_message = "Falha não especificada"
        for attempt in range(self.retries + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(self.timeout),
                    follow_redirects=True,
                    transport=self.transport,
                ) as client:
                    response = await client.get(url, headers=headers)
                if allow_not_modified and response.status_code == 304:
                    return response
                if response.status_code == 404:
                    raise ResourceNotFound("O serviço oficial não encontrou o recurso solicitado.")
                if response.status_code in {401, 403}:
                    message = "A fonte recusou a autenticação/autorização."
                    self._failure(message, "authorization_required")
                    raise SourceAuthorizationRequired(
                        f"{message} {self.definition.authorization_procedure}"
                    )
                if response.status_code == 429 or response.status_code >= 500:
                    last_message = f"A fonte respondeu HTTP {response.status_code}."
                    if attempt < self.retries:
                        await asyncio.sleep(0.25 * (2**attempt))
                        continue
                    self._failure(last_message)
                    raise ExternalServiceUnavailable(
                        f"{self.definition.name} indisponível: {last_message}"
                    )
                if response.status_code >= 400:
                    last_message = f"A fonte rejeitou a requisição com HTTP {response.status_code}."
                    self._failure(last_message)
                    raise ExternalServiceUnavailable(
                        f"{self.definition.name}: {last_message}"
                    )
                return response
            except httpx.RequestError as exc:
                last_message = f"Falha de rede: {type(exc).__name__}."
                if attempt < self.retries:
                    await asyncio.sleep(0.25 * (2**attempt))
                    continue
                self._failure(last_message)
                self.logger.warning("Falha de rede em %s: %s", self.definition.code, type(exc).__name__)
                raise ExternalServiceUnavailable(
                    f"{self.definition.name} indisponível por falha de rede; nenhum dado foi inventado."
                ) from exc
        raise ExternalServiceUnavailable(last_message)

    @abstractmethod
    async def collect(self) -> CollectionResult:
        raise NotImplementedError


class ConfiguredHTTPConnector(BaseConnector):
    """Conector HTTP real, deliberadamente sem importador quando o produto não foi confirmado."""

    def __init__(self, *args: Any, endpoint: str | None = None, token: str | None = None, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.endpoint = endpoint
        self.token = token
        if self.definition.requires_authorization and not self.token:
            self.status = "authorization_required"

    async def collect(self) -> CollectionResult:
        started = utcnow()
        if self.definition.requires_authorization and not self.token:
            message = (
                f"Credencial ausente para {self.definition.name}. "
                f"{self.definition.authorization_procedure}"
            )
            self._failure(message, "authorization_required")
            raise SourceAuthorizationRequired(message)
        if not self.endpoint:
            message = (
                f"Endpoint oficial não confirmado/configurado para {self.definition.name}. "
                f"{self.definition.authorization_procedure}"
            )
            self._failure(
                message,
                "authorization_required" if self.definition.requires_authorization else "untested",
            )
            raise SourceNotConfigured(message)
        headers = {"Accept": "application/json"}
        if self.token:
            credentials = f"{self.definition.auth_scheme} {self.token}".strip()
            headers[self.definition.auth_header] = credentials
        response = await self._request(self.endpoint, headers=headers)
        try:
            payload = response.json()
        except ValueError as exc:
            self._failure("A resposta não é JSON válido.")
            raise ExternalServiceUnavailable(
                f"{self.definition.name} respondeu, mas não em JSON; a coleta não foi registrada como sucesso."
            ) from exc
        if isinstance(payload, list):
            received = len(payload)
        elif isinstance(payload, dict):
            received = 1
        else:
            received = 0
        finished = utcnow()
        self._success(finished)
        return CollectionResult(
            source=self.definition.code,
            status="partial",
            started_at=started,
            finished_at=finished,
            records_received=received,
            records_persisted=0,
            message=(
                "Resposta real obtida e validada como JSON. Nenhum registro foi persistido: "
                "o importador específico e o esquema do produto precisam ser confirmados."
            ),
            details={"response_type": type(payload).__name__, "import_configured": False},
            payload=payload,
        )
