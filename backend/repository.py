from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.connectors.base import CollectionResult, SourceDefinition
from backend.errors import InvalidExternalData


class Repository:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _rows(result: Any) -> list[dict[str, Any]]:
        return [dict(row) for row in result.mappings().all()]

    async def regions(self) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text("SELECT ibge_id AS id, name, abbreviation FROM region ORDER BY ibge_id")
        )
        return self._rows(result)

    async def states(self) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """SELECT s.ibge_id, s.name, s.abbreviation,
                          json_build_object('id', r.ibge_id, 'name', r.name, 'abbreviation', r.abbreviation) AS region
                   FROM state s JOIN region r ON r.ibge_id = s.region_ibge_id
                   ORDER BY s.name"""
            )
        )
        return self._rows(result)

    async def municipalities(
        self,
        *,
        state: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[int, list[dict[str, Any]]]:
        clauses = ["TRUE"]
        params: dict[str, Any] = {
            "limit": page_size,
            "offset": (page - 1) * page_size,
        }
        if state:
            clauses.append("s.abbreviation = :state")
            params["state"] = state.upper()
        if search:
            clauses.append("(m.name ILIKE :search OR m.ibge_id LIKE :code_search)")
            params["search"] = f"%{search.strip()}%"
            params["code_search"] = f"{search.strip()}%"
        where = " AND ".join(clauses)
        base = f"FROM municipality m JOIN state s ON s.ibge_id = m.state_ibge_id JOIN region r ON r.ibge_id = s.region_ibge_id WHERE {where}"
        total = await self.session.scalar(text(f"SELECT COUNT(*) {base}"), params)
        result = await self.session.execute(
            text(
                f"""SELECT m.ibge_id, m.name, s.abbreviation AS state, s.ibge_id AS state_ibge_id,
                           s.name AS state_name,
                           json_build_object('id', r.ibge_id, 'name', r.name, 'abbreviation', r.abbreviation) AS region
                    {base} ORDER BY m.name, m.ibge_id LIMIT :limit OFFSET :offset"""
            ),
            params,
        )
        return int(total or 0), self._rows(result)

    async def municipality(self, ibge_id: str) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """SELECT m.ibge_id, m.name, s.abbreviation AS state, s.ibge_id AS state_ibge_id,
                          s.name AS state_name,
                          json_build_object('id', r.ibge_id, 'name', r.name, 'abbreviation', r.abbreviation) AS region
                   FROM municipality m JOIN state s ON s.ibge_id = m.state_ibge_id
                   JOIN region r ON r.ibge_id = s.region_ibge_id WHERE m.ibge_id = :ibge_id"""
            ),
            {"ibge_id": ibge_id},
        )
        row = result.mappings().first()
        return dict(row) if row else None

    async def dashboard(self) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """WITH municipalities_with_observations AS (
                       SELECT municipality_ibge_id FROM indicator_history
                       UNION
                       SELECT municipality_ibge_id FROM vulnerability_index
                   ), latest_vulnerability AS (
                       SELECT DISTINCT ON (municipality_ibge_id) municipality_ibge_id, overall_score
                       FROM vulnerability_index
                       ORDER BY municipality_ibge_id, reference_year DESC, calculated_at DESC
                   ), latest_source AS (
                       SELECT MAX(finished_at) AS last_update,
                              COUNT(*) FILTER (WHERE status IN ('success', 'partial')) AS successful_collections,
                              COUNT(*) FILTER (WHERE status = 'error') AS failed_collections
                       FROM data_collection_log
                   )
                   SELECT (SELECT COUNT(*) FROM municipalities_with_observations) AS municipalities_with_data,
                          (SELECT COUNT(*) FROM municipality) AS total_municipalities,
                          (SELECT COUNT(*) FROM climate_events) AS climate_events,
                          (SELECT COUNT(*) FROM latest_vulnerability WHERE overall_score >= 0.6) AS priority_areas,
                          (SELECT last_update FROM latest_source) AS last_update,
                          (SELECT successful_collections FROM latest_source) AS successful_collections,
                          (SELECT failed_collections FROM latest_source) AS failed_collections"""
            )
        )
        row = result.mappings().one()
        data = dict(row)
        total = data["total_municipalities"]
        with_data = data["municipalities_with_data"]
        return {
            "municipalities_with_data": with_data,
            "total_municipalities": total,
            "climate_events": data["climate_events"],
            "priority_areas": data["priority_areas"],
            "last_update": data["last_update"].isoformat() if data["last_update"] else None,
            "coverage": {
                "status": "database_connected",
                "ratio": (with_data / total) if total else None,
                "municipalities_without_data": (total - with_data) if total is not None else None,
                "definition": "Municípios com ao menos um histórico de indicador ou índice de vulnerabilidade; valores NULL não são imputados.",
                "priority_threshold": 0.6,
            },
            "sources": {
                "successful_collections": data["successful_collections"],
                "failed_collections": data["failed_collections"],
            },
        }

    async def sources_with_latest_collection(self) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """SELECT ds.code, ds.name, ds.description, ds.base_url,
                          l.status AS collection_status, l.finished_at, l.message AS collection_message,
                          l.records_received, l.records_persisted
                   FROM data_source ds
                   LEFT JOIN LATERAL (
                       SELECT status, finished_at, message, records_received, records_persisted FROM data_collection_log
                       WHERE source_id = ds.id ORDER BY started_at DESC LIMIT 1
                   ) l ON TRUE ORDER BY ds.code"""
            )
        )
        return self._rows(result)

    async def collection_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """SELECT l.id, ds.code AS source, l.status, l.started_at, l.finished_at,
                          l.records_received, l.records_persisted, l.message, l.metadata
                   FROM data_collection_log l JOIN data_source ds ON ds.id = l.source_id
                   ORDER BY l.started_at DESC LIMIT :limit"""
            ),
            {"limit": limit},
        )
        return self._rows(result)

    async def upsert_source(self, definition: SourceDefinition) -> int:
        return int(
            await self.session.scalar(
                text(
                    """INSERT INTO data_source (
                           code, name, description, base_url, configured, requires_authorization, authorization_procedure, updated_at
                       ) VALUES (
                           :code, :name, :description, :base_url, :configured, :requires_authorization, :authorization_procedure, now()
                       )
                       ON CONFLICT (code) DO UPDATE SET
                           name = EXCLUDED.name, description = EXCLUDED.description, base_url = EXCLUDED.base_url,
                           configured = EXCLUDED.configured, requires_authorization = EXCLUDED.requires_authorization,
                           authorization_procedure = EXCLUDED.authorization_procedure, updated_at = now()
                       RETURNING id"""
                ),
                {
                    "code": definition.code,
                    "name": definition.name,
                    "description": definition.description,
                    "base_url": definition.base_url,
                    "configured": definition.configured,
                    "requires_authorization": definition.requires_authorization,
                    "authorization_procedure": definition.authorization_procedure,
                },
            )
        )

    async def start_collection(self, source_id: int, started_at: datetime) -> int:
        return int(
            await self.session.scalar(
                text(
                    """INSERT INTO data_collection_log (source_id, started_at, status)
                       VALUES (:source_id, :started_at, 'running') RETURNING id"""
                ),
                {"source_id": source_id, "started_at": started_at},
            )
        )

    async def finish_collection(
        self,
        log_id: int,
        *,
        status: str,
        finished_at: datetime,
        records_received: int | None,
        records_persisted: int | None,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        import json

        await self.session.execute(
            text(
                """UPDATE data_collection_log SET status = :status, finished_at = :finished_at,
                       records_received = :records_received, records_persisted = :records_persisted,
                       message = :message, metadata = CAST(:details AS jsonb) WHERE id = :log_id"""
            ),
            {
                "log_id": log_id,
                "status": status,
                "finished_at": finished_at,
                "records_received": records_received,
                "records_persisted": records_persisted,
                "message": message,
                "details": json.dumps(details or {}, ensure_ascii=False),
            },
        )

    async def persist_ibge(
        self,
        payload: dict[str, list[dict[str, Any]]],
        *,
        source_id: int,
        collection_log_id: int,
    ) -> int:
        regions = payload["regions"]
        states = payload["states"]
        municipalities = payload["municipalities"]
        if any(item.get("region") is None for item in states):
            raise InvalidExternalData("Não é possível persistir estados sem região IBGE.")
        common = {"source_id": source_id, "collection_log_id": collection_log_id}
        await self.session.execute(
            text(
                """INSERT INTO region (ibge_id, name, abbreviation, source_id, collection_log_id)
                   VALUES (:id, :name, :abbreviation, :source_id, :collection_log_id)
                   ON CONFLICT (ibge_id) DO UPDATE SET name = EXCLUDED.name,
                       abbreviation = EXCLUDED.abbreviation, source_id = EXCLUDED.source_id,
                       collection_log_id = EXCLUDED.collection_log_id, updated_at = now()"""
            ),
            [{**item, **common} for item in regions],
        )
        await self.session.execute(
            text(
                """INSERT INTO state (ibge_id, name, abbreviation, region_ibge_id, source_id, collection_log_id)
                   VALUES (:ibge_id, :name, :abbreviation, :region_ibge_id, :source_id, :collection_log_id)
                   ON CONFLICT (ibge_id) DO UPDATE SET name = EXCLUDED.name,
                       abbreviation = EXCLUDED.abbreviation, region_ibge_id = EXCLUDED.region_ibge_id,
                       source_id = EXCLUDED.source_id, collection_log_id = EXCLUDED.collection_log_id, updated_at = now()"""
            ),
            [
                {
                    "ibge_id": item["ibge_id"],
                    "name": item["name"],
                    "abbreviation": item["abbreviation"],
                    "region_ibge_id": item["region"]["id"],
                    **common,
                }
                for item in states
            ],
        )
        await self.session.execute(
            text(
                """INSERT INTO municipality (ibge_id, name, state_ibge_id, source_id, collection_log_id)
                   VALUES (:ibge_id, :name, :state_ibge_id, :source_id, :collection_log_id)
                   ON CONFLICT (ibge_id) DO UPDATE SET name = EXCLUDED.name,
                       state_ibge_id = EXCLUDED.state_ibge_id, source_id = EXCLUDED.source_id,
                       collection_log_id = EXCLUDED.collection_log_id, updated_at = now()"""
            ),
            [
                {
                    "ibge_id": item["ibge_id"],
                    "name": item["name"],
                    "state_ibge_id": item["state_ibge_id"],
                    **common,
                }
                for item in municipalities
            ],
        )
        return len(regions) + len(states) + len(municipalities)

    async def persist_weather(
        self,
        payload: dict[str, Any],
        *,
        source_id: int,
        collection_log_id: int,
    ) -> int:
        import json

        stations = payload.get('stations', [])
        if stations:
            await self.session.execute(
                text(
                    """INSERT INTO meteorological_stations (
                           code, name, municipality_ibge_id, station_type, operator, elevation_m,
                           active, geom, source_id, collection_log_id, metadata
                       ) VALUES (
                           :code, :name, (SELECT ibge_id FROM municipality WHERE ibge_id = :municipality_ibge_id), :station_type, :operator, :elevation_m,
                           :active, ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
                           :source_id, :collection_log_id, CAST(:metadata AS jsonb)
                       )
                       ON CONFLICT (source_id, code) DO UPDATE SET
                           name = EXCLUDED.name, station_type = EXCLUDED.station_type, operator = EXCLUDED.operator,
                           municipality_ibge_id = EXCLUDED.municipality_ibge_id,
                           elevation_m = EXCLUDED.elevation_m, active = EXCLUDED.active,
                           geom = EXCLUDED.geom, collection_log_id = EXCLUDED.collection_log_id,
                           metadata = EXCLUDED.metadata, updated_at = now()"""
                ),
                [
                    {
                        **station, 'source_id': source_id, 'collection_log_id': collection_log_id,
                        'active': True if str(station.get('status', '')).lower() == 'operante' else None,
                        'metadata': json.dumps({'external_code': station['external_code'], 'state': station.get('state'), 'source_status': station.get('status')}),
                    }
                    for station in stations
                ],
            )
        observations = payload.get('observations', [])
        if observations:
            existing = await self.session.execute(
                text('SELECT 1 FROM municipality WHERE ibge_id = :ibge_id'),
                {'ibge_id': payload['ibge_id']},
            )
            if not existing.scalar_one_or_none():
                from backend.errors import DataUnavailable
                raise DataUnavailable('Município não cadastrado no banco; execute primeiro a coleta IBGE.')
            common_metadata = {
                key: payload.get(key) for key in (
                    'data_kind', 'point_method', 'requested_point', 'returned_point',
                    'spatial_support', 'documentation', 'attribution', 'parameter_metadata',
                ) if payload.get(key) is not None
            }
            await self.session.execute(
                text(
                    """INSERT INTO weather_observation (
                           municipality_ibge_id, source_id, collection_log_id, product, data_kind,
                           station_code, valid_at, time_basis, variable, value, unit, model,
                           spatial_support, quality_flag, metadata
                       )
                       SELECT :ibge_id, :source_id, :collection_log_id, :product, :data_kind,
                           '', CAST(:valid_at AS date), :time_basis, :variable, :value, :unit,
                           :model, :spatial_support, :quality_flag, CAST(:metadata AS jsonb)
                       ON CONFLICT (source_id, municipality_ibge_id, station_code, product, variable, valid_at, model)
                       DO UPDATE SET value = EXCLUDED.value, unit = EXCLUDED.unit,
                           quality_flag = EXCLUDED.quality_flag, metadata = EXCLUDED.metadata,
                           time_basis = EXCLUDED.time_basis, spatial_support = EXCLUDED.spatial_support,
                           collection_log_id = EXCLUDED.collection_log_id, collected_at = now()"""
                ),
                [
                    {
                        **item, 'ibge_id': payload['ibge_id'], 'source_id': source_id,
                        'collection_log_id': collection_log_id, 'data_kind': payload['data_kind'],
                        'model': payload.get('model') or '', 'spatial_support': payload.get('spatial_support') or '',
                        'metadata': json.dumps(common_metadata, ensure_ascii=False),
                    }
                    for item in observations
                ],
            )
        return len(stations) + len(observations)

    async def municipality_weather(self, ibge_id: str, limit: int = 10000) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """SELECT ds.code AS source, ds.name AS source_name, w.product, w.data_kind,
                          w.valid_at, w.time_basis, w.variable, w.value, w.unit, w.model,
                          w.quality_flag, w.spatial_support, w.metadata, w.collected_at
                   FROM weather_observation w
                   JOIN data_source ds ON ds.id = w.source_id
                   WHERE w.municipality_ibge_id = :ibge_id
                     AND w.collection_log_id = (
                         SELECT MAX(recent.collection_log_id) FROM weather_observation recent
                         WHERE recent.municipality_ibge_id = w.municipality_ibge_id
                           AND recent.source_id = w.source_id AND recent.product = w.product
                     )
                   ORDER BY w.valid_at DESC, ds.code, w.product, w.variable
                   LIMIT :limit"""
            ),
            {'ibge_id': ibge_id, 'limit': limit},
        )
        return [dict(row) for row in result.mappings().all()]

    async def municipality_indicators(self, ibge_id: str) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """SELECT DISTINCT ON (i.id) i.code, i.name, i.dimension, i.unit, i.higher_is_risk,
                          h.reference_year, h.value, h.normalized_value, h.quality_flag,
                          h.observed_at, ds.code AS source_code, ds.name AS source_name, mv.version AS methodology_version
                   FROM indicator_history h JOIN indicator i ON i.id = h.indicator_id
                   LEFT JOIN data_source ds ON ds.id = h.source_id
                   JOIN methodological_version mv ON mv.id = h.methodological_version_id
                   WHERE h.municipality_ibge_id = :ibge_id
                   ORDER BY i.id, h.reference_year DESC, h.observed_at DESC NULLS LAST, h.id DESC"""
            ),
            {"ibge_id": ibge_id},
        )
        return self._rows(result)

    async def municipality_vulnerability(self, ibge_id: str) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """SELECT v.reference_year, v.threat_score, v.exposure_score, v.sensitivity_score,
                          v.adaptive_capacity_score, v.overall_score, v.classification, v.weights,
                          v.normalization, v.sensitivity_analysis, v.calculated_at, mv.version AS methodology_version
                   FROM vulnerability_index v JOIN methodological_version mv ON mv.id = v.methodological_version_id
                   WHERE v.municipality_ibge_id = :ibge_id
                   ORDER BY v.reference_year DESC, v.calculated_at DESC LIMIT 1"""
            ),
            {"ibge_id": ibge_id},
        )
        row = result.mappings().first()
        return dict(row) if row else None

    async def spatial_inputs(
        self,
        *,
        state: str,
        indicator_code: str,
        methodology_version: str,
        reference_year: int,
    ) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """SELECT m.ibge_id, h.value, ST_AsGeoJSON(m.geom) AS geojson,
                          i.id AS indicator_id, mv.id AS methodological_version_id
                   FROM municipality m
                   JOIN state s ON s.ibge_id = m.state_ibge_id
                   JOIN indicator i ON i.code = :indicator_code
                   JOIN methodological_version mv ON mv.version = :methodology_version
                   LEFT JOIN indicator_history h ON h.municipality_ibge_id = m.ibge_id
                       AND h.indicator_id = i.id AND h.reference_year = :reference_year
                       AND h.methodological_version_id = mv.id
                   WHERE s.abbreviation = :state ORDER BY m.ibge_id"""
            ),
            {
                "state": state,
                "indicator_code": indicator_code,
                "methodology_version": methodology_version,
                "reference_year": reference_year,
            },
        )
        rows = self._rows(result)
        return {
            "rows": rows,
            "indicator_id": rows[0]["indicator_id"] if rows else None,
            "methodological_version_id": rows[0]["methodological_version_id"] if rows else None,
        }

    async def save_spatial_analysis(
        self,
        *,
        scope: str,
        indicator_id: int,
        methodological_version_id: int,
        reference_year: int,
        request: dict[str, Any],
        results: dict[str, Any],
    ) -> int:
        import json

        return int(await self.session.scalar(
            text(
                """INSERT INTO spatial_analysis (
                       analysis_type, scope, indicator_id, reference_year, weights_definition,
                       parameters, results, random_seed, permutations,
                       multiple_testing_correction, methodological_version_id
                   ) VALUES (
                       'moran_and_lisa', :scope, :indicator_id, :reference_year,
                       CAST(:weights AS jsonb), CAST(:parameters AS jsonb), CAST(:results AS jsonb),
                       :seed, :permutations, 'Benjamini-Hochberg FDR', :methodological_version_id
                   ) RETURNING id"""
            ),
            {
                "scope": scope,
                "indicator_id": indicator_id,
                "reference_year": reference_year,
                "methodological_version_id": methodological_version_id,
                "weights": json.dumps({
                    "type": request["contiguity"],
                    "row_standardized": True,
                    "library": "libpysal",
                }),
                "parameters": json.dumps({"alpha": request["alpha"]}),
                "results": json.dumps(results),
                "seed": request["seed"],
                "permutations": request["permutations"],
            },
        ))

    async def sbn_opportunities(self, ibge_id: str) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """SELECT o.intervention_type, o.title, o.description, o.score, o.matched_criteria,
                          o.assumptions, o.caveat, mv.version AS methodology_version,
                          ds.code AS source_code, ds.name AS source_name
                   FROM sbn_opportunity o
                   LEFT JOIN methodological_version mv ON mv.id = o.methodological_version_id
                   LEFT JOIN data_source ds ON ds.id = o.source_id
                   WHERE o.municipality_ibge_id = :ibge_id ORDER BY o.score DESC NULLS LAST, o.title"""
            ),
            {"ibge_id": ibge_id},
        )
        return self._rows(result)
