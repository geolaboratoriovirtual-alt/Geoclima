import asyncio
import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from backend.connectors.base import BaseConnector, CollectionResult, SourceDefinition, utcnow
from backend.errors import ExternalServiceUnavailable, InvalidExternalData


def _region(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    try:
        return {
            "id": int(raw["id"]),
            "name": str(raw["nome"]),
            "abbreviation": str(raw["sigla"]),
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Região IBGE malformada") from exc


def parse_regions(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise ValueError("A resposta de regiões do IBGE não é uma lista")
    regions = [_region(item) for item in payload]
    return sorted((item for item in regions if item is not None), key=lambda item: item["id"])


def parse_states(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise ValueError("A resposta de estados do IBGE não é uma lista")
    states: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict):
            raise ValueError("Estado IBGE malformado")
        try:
            states.append(
                {
                    "ibge_id": str(int(item["id"])).zfill(2),
                    "name": str(item["nome"]),
                    "abbreviation": str(item["sigla"]).upper(),
                    "region": _region(item["regiao"]),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Estado IBGE sem código, nome, sigla ou região") from exc
    return sorted(states, key=lambda item: item["name"])


def _state_from_municipality(item: dict[str, Any]) -> dict[str, Any]:
    micro = item.get("microrregiao") or {}
    meso = micro.get("mesorregiao") or {}
    state = meso.get("UF")
    if not state:
        immediate = item.get("regiao-imediata") or {}
        intermediate = immediate.get("regiao-intermediaria") or {}
        state = intermediate.get("UF")
    if not isinstance(state, dict):
        raise ValueError("Município IBGE sem unidade federativa")
    return {
        "ibge_id": str(int(state["id"])).zfill(2),
        "name": str(state["nome"]),
        "abbreviation": str(state["sigla"]).upper(),
        "region": _region(state.get("regiao")),
    }


def parse_municipalities(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise ValueError("A resposta de municípios do IBGE não é uma lista")
    municipalities: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict):
            raise ValueError("Município IBGE malformado")
        try:
            state = _state_from_municipality(item)
            ibge_id = str(int(item["id"])).zfill(7)
            if len(ibge_id) != 7:
                raise ValueError("Código municipal fora do padrão IBGE")
            municipalities.append(
                {
                    "ibge_id": ibge_id,
                    "name": str(item["nome"]),
                    "state": state["abbreviation"],
                    "state_ibge_id": state["ibge_id"],
                    "state_name": state["name"],
                    "region": state["region"],
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Município IBGE sem código, nome ou hierarquia estadual") from exc
    return sorted(municipalities, key=lambda item: (item["name"], item["ibge_id"]))


class IBGEConnector(BaseConnector):
    LOCALITIES = "https://servicodados.ibge.gov.br/api/v1/localidades"
    MESHES = "https://servicodados.ibge.gov.br/api/v3/malhas"

    def __init__(
        self,
        definition: SourceDefinition,
        *,
        cache_dir: Path,
        cache_ttl_seconds: int = 86400,
        timeout: float = 30.0,
        retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        super().__init__(definition, timeout=timeout, retries=retries, transport=transport)
        self.cache_dir = Path(cache_dir) / "ibge"
        self.cache_ttl_seconds = max(0, cache_ttl_seconds)
        self._cache_lock = asyncio.Lock()

    def _paths(self, url: str) -> tuple[Path, Path]:
        key = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self.cache_dir / f"{key}.json", self.cache_dir / f"{key}.meta.json"

    def _read_cache(self, url: str) -> tuple[Any, dict[str, Any]] | None:
        data_path, metadata_path = self._paths(url)
        try:
            payload = json.loads(data_path.read_text(encoding="utf-8"))
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            body_hash = hashlib.sha256(data_path.read_bytes()).hexdigest()
            if metadata.get("sha256") != body_hash:
                raise ValueError("hash do cache divergente")
            return payload, metadata
        except (OSError, ValueError, json.JSONDecodeError):
            return None

    def _write_cache(self, url: str, response: httpx.Response) -> dict[str, Any]:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        data_path, metadata_path = self._paths(url)
        payload = response.json()
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        metadata = {
            "url": url,
            "sha256": hashlib.sha256(body).hexdigest(),
            "etag": response.headers.get("etag"),
            "last_modified": response.headers.get("last-modified"),
            "fetched_at": utcnow().isoformat(),
            "stored_at_epoch": time.time(),
        }
        temporary = data_path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_bytes(body)
        temporary.replace(data_path)
        temporary = metadata_path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps(metadata, ensure_ascii=False), encoding="utf-8")
        temporary.replace(metadata_path)
        return metadata

    @staticmethod
    def _touch_cache(url: str, metadata: dict[str, Any]) -> None:
        metadata["stored_at_epoch"] = time.time()
        metadata["validated_at"] = utcnow().isoformat()

    def _save_metadata(self, url: str, metadata: dict[str, Any]) -> None:
        _, path = self._paths(url)
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps(metadata, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)

    async def _get_json(self, url: str) -> Any:
        async with self._cache_lock:
            cached = self._read_cache(url)
            if cached:
                payload, metadata = cached
                age = time.time() - float(metadata.get("stored_at_epoch", 0))
                if age <= self.cache_ttl_seconds:
                    fetched_at = metadata.get("fetched_at")
                    try:
                        when = datetime.fromisoformat(fetched_at) if fetched_at else None
                    except ValueError:
                        when = None
                    self._success(when)
                    return payload
            headers = {"Accept": "application/geo+json, application/json"}
            if cached:
                _, metadata = cached
                if metadata.get("etag"):
                    headers["If-None-Match"] = metadata["etag"]
                if metadata.get("last_modified"):
                    headers["If-Modified-Since"] = metadata["last_modified"]
            try:
                response = await self._request(url, headers=headers, allow_not_modified=True)
                if response.status_code == 304:
                    if not cached:
                        raise InvalidExternalData("IBGE respondeu 304 sem representação em cache.")
                    payload, metadata = cached
                    self._touch_cache(url, metadata)
                    self._save_metadata(url, metadata)
                else:
                    payload = response.json()
                    metadata = self._write_cache(url, response)
            except ValueError as exc:
                self._failure("Resposta JSON inválida.")
                raise InvalidExternalData("O IBGE retornou JSON inválido.") from exc
            self._success()
            return payload

    async def regions(self) -> list[dict[str, Any]]:
        try:
            return parse_regions(await self._get_json(f"{self.LOCALITIES}/regioes"))
        except ValueError as exc:
            raise InvalidExternalData(f"Falha ao interpretar regiões do IBGE: {exc}") from exc

    async def states(self) -> list[dict[str, Any]]:
        try:
            return parse_states(await self._get_json(f"{self.LOCALITIES}/estados?orderBy=nome"))
        except ValueError as exc:
            raise InvalidExternalData(f"Falha ao interpretar estados do IBGE: {exc}") from exc

    async def state_by_uf(self, uf: str) -> dict[str, Any] | None:
        normalized = uf.strip().upper()
        return next((state for state in await self.states() if state["abbreviation"] == normalized), None)

    async def municipalities(self, *, state_ibge_id: str | None = None) -> list[dict[str, Any]]:
        if state_ibge_id:
            url = f"{self.LOCALITIES}/estados/{state_ibge_id}/municipios?orderBy=nome"
        else:
            url = f"{self.LOCALITIES}/municipios?orderBy=nome"
        try:
            return parse_municipalities(await self._get_json(url))
        except ValueError as exc:
            raise InvalidExternalData(f"Falha ao interpretar municípios do IBGE: {exc}") from exc

    async def municipality(self, ibge_id: str) -> dict[str, Any]:
        payload = await self._get_json(f"{self.LOCALITIES}/municipios/{ibge_id}")
        try:
            return parse_municipalities([payload])[0]
        except (ValueError, IndexError) as exc:
            raise InvalidExternalData(f"Falha ao interpretar o município {ibge_id} do IBGE.") from exc

    async def states_geojson(self) -> dict[str, Any]:
        query = urlencode(
            {
                "formato": "application/vnd.geo+json",
                "qualidade": "minima",
                "intrarregiao": "UF",
            }
        )
        return self._validate_geojson(await self._get_json(f"{self.MESHES}/paises/BR?{query}"))

    async def municipalities_geojson(self, state_ibge_id: str) -> dict[str, Any]:
        query = urlencode(
            {
                "formato": "application/vnd.geo+json",
                "qualidade": "minima",
                "intrarregiao": "municipio",
            }
        )
        return self._validate_geojson(
            await self._get_json(f"{self.MESHES}/estados/{state_ibge_id}?{query}")
        )

    @staticmethod
    def _validate_geojson(payload: Any) -> dict[str, Any]:
        if (
            not isinstance(payload, dict)
            or payload.get("type") != "FeatureCollection"
            or not isinstance(payload.get("features"), list)
        ):
            raise InvalidExternalData("A malha oficial não retornou um GeoJSON FeatureCollection válido.")
        return payload

    async def collect(self) -> CollectionResult:
        started = utcnow()
        regions = await self.regions()
        states = await self.states()
        municipalities = await self.municipalities()
        finished = utcnow()
        self._success(finished)
        return CollectionResult(
            source="ibge",
            status="success",
            started_at=started,
            finished_at=finished,
            records_received=len(regions) + len(states) + len(municipalities),
            records_persisted=0,
            message="Localidades oficiais obtidas/validadas no IBGE e mantidas em cache com hash e ETag.",
            details={
                "regions": len(regions),
                "states": len(states),
                "municipalities": len(municipalities),
            },
            payload={"regions": regions, "states": states, "municipalities": municipalities},
        )
