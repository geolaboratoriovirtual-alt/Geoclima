BEGIN;

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS data_source (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    base_url TEXT,
    configured BOOLEAN NOT NULL DEFAULT FALSE,
    requires_authorization BOOLEAN NOT NULL DEFAULT FALSE,
    authorization_procedure TEXT NOT NULL DEFAULT '',
    configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS methodological_version (
    id BIGSERIAL PRIMARY KEY,
    version VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    weights JSONB NOT NULL DEFAULT '{}'::jsonb,
    normalization JSONB NOT NULL DEFAULT '{}'::jsonb,
    parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    valid_from TIMESTAMPTZ NOT NULL DEFAULT now(),
    valid_to TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (valid_to IS NULL OR valid_to >= valid_from)
);

CREATE TABLE IF NOT EXISTS data_collection_log (
    id BIGSERIAL PRIMARY KEY,
    source_id BIGINT NOT NULL REFERENCES data_source(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL CHECK (status IN ('running', 'success', 'partial', 'error')),
    records_received INTEGER,
    records_persisted INTEGER,
    message TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (records_received IS NULL OR records_received >= 0),
    CHECK (records_persisted IS NULL OR records_persisted >= 0),
    CHECK (finished_at IS NULL OR finished_at >= started_at)
);

CREATE TABLE IF NOT EXISTS region (
    ibge_id SMALLINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    abbreviation VARCHAR(2) NOT NULL,
    geom geometry(MultiPolygon, 4326),
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS state (
    ibge_id CHAR(2) PRIMARY KEY CHECK (ibge_id ~ '^[0-9]{2}$'),
    name VARCHAR(100) NOT NULL,
    abbreviation CHAR(2) NOT NULL UNIQUE,
    region_ibge_id SMALLINT NOT NULL REFERENCES region(ibge_id),
    geom geometry(MultiPolygon, 4326),
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS municipality (
    ibge_id CHAR(7) PRIMARY KEY CHECK (ibge_id ~ '^[0-9]{7}$'),
    name VARCHAR(150) NOT NULL,
    state_ibge_id CHAR(2) NOT NULL REFERENCES state(ibge_id),
    geom geometry(MultiPolygon, 4326),
    centroid geometry(Point, 4326),
    area_km2 DOUBLE PRECISION,
    population BIGINT,
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (area_km2 IS NULL OR area_km2 >= 0),
    CHECK (population IS NULL OR population >= 0)
);

CREATE TABLE IF NOT EXISTS indicator (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    dimension VARCHAR(30) NOT NULL CHECK (
        dimension IN ('threat', 'exposure', 'sensitivity', 'adaptive_capacity')
    ),
    unit VARCHAR(50),
    higher_is_risk BOOLEAN NOT NULL DEFAULT TRUE,
    normalization JSONB NOT NULL DEFAULT '{}'::jsonb,
    source_id BIGINT REFERENCES data_source(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS indicator_history (
    id BIGSERIAL PRIMARY KEY,
    municipality_ibge_id CHAR(7) NOT NULL REFERENCES municipality(ibge_id),
    indicator_id BIGINT NOT NULL REFERENCES indicator(id),
    reference_year SMALLINT NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    value DOUBLE PRECISION,
    normalized_value DOUBLE PRECISION,
    quality_flag VARCHAR(50),
    observed_at TIMESTAMPTZ,
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT NOT NULL REFERENCES methodological_version(id),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (normalized_value IS NULL OR normalized_value BETWEEN 0 AND 1),
    UNIQUE (municipality_ibge_id, indicator_id, reference_year, methodological_version_id)
);

CREATE TABLE IF NOT EXISTS climate_events (
    id BIGSERIAL PRIMARY KEY,
    municipality_ibge_id CHAR(7) REFERENCES municipality(ibge_id),
    external_id VARCHAR(255),
    event_type VARCHAR(100) NOT NULL,
    description TEXT,
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    severity VARCHAR(50),
    deaths INTEGER,
    affected_people BIGINT,
    geom geometry(Geometry, 4326),
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (ended_at IS NULL OR ended_at >= started_at),
    CHECK (deaths IS NULL OR deaths >= 0),
    CHECK (affected_people IS NULL OR affected_people >= 0),
    UNIQUE (source_id, external_id)
);

CREATE TABLE IF NOT EXISTS meteorological_stations (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    municipality_ibge_id CHAR(7) REFERENCES municipality(ibge_id),
    station_type VARCHAR(100),
    operator VARCHAR(255),
    elevation_m DOUBLE PRECISION,
    active BOOLEAN,
    geom geometry(Point, 4326) NOT NULL,
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, code)
);

CREATE TABLE IF NOT EXISTS hydrological_stations (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    municipality_ibge_id CHAR(7) REFERENCES municipality(ibge_id),
    river_name VARCHAR(255),
    basin_name VARCHAR(255),
    station_type VARCHAR(100),
    active BOOLEAN,
    geom geometry(Point, 4326) NOT NULL,
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, code)
);

CREATE TABLE IF NOT EXISTS vulnerability_index (
    id BIGSERIAL PRIMARY KEY,
    municipality_ibge_id CHAR(7) NOT NULL REFERENCES municipality(ibge_id),
    reference_year SMALLINT NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    threat_score DOUBLE PRECISION,
    exposure_score DOUBLE PRECISION,
    sensitivity_score DOUBLE PRECISION,
    adaptive_capacity_score DOUBLE PRECISION,
    overall_score DOUBLE PRECISION,
    classification VARCHAR(50),
    weights JSONB NOT NULL,
    normalization JSONB NOT NULL DEFAULT '{}'::jsonb,
    sensitivity_analysis JSONB,
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT NOT NULL REFERENCES methodological_version(id),
    calculated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    CHECK (threat_score IS NULL OR threat_score BETWEEN 0 AND 1),
    CHECK (exposure_score IS NULL OR exposure_score BETWEEN 0 AND 1),
    CHECK (sensitivity_score IS NULL OR sensitivity_score BETWEEN 0 AND 1),
    CHECK (adaptive_capacity_score IS NULL OR adaptive_capacity_score BETWEEN 0 AND 1),
    CHECK (overall_score IS NULL OR overall_score BETWEEN 0 AND 1),
    UNIQUE (municipality_ibge_id, reference_year, methodological_version_id)
);

CREATE TABLE IF NOT EXISTS sbn_opportunity (
    id BIGSERIAL PRIMARY KEY,
    municipality_ibge_id CHAR(7) NOT NULL REFERENCES municipality(ibge_id),
    intervention_type VARCHAR(100) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    score DOUBLE PRECISION,
    matched_criteria JSONB NOT NULL DEFAULT '[]'::jsonb,
    assumptions TEXT NOT NULL DEFAULT '',
    caveat TEXT NOT NULL DEFAULT 'Triagem preliminar: não substitui estudos técnicos, ambientais, hidrológicos, geotécnicos nem consulta às comunidades.',
    geom geometry(Geometry, 4326),
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (score IS NULL OR score BETWEEN 0 AND 1),
    UNIQUE (municipality_ibge_id, intervention_type, title, methodological_version_id)
);

CREATE TABLE IF NOT EXISTS spatial_analysis (
    id BIGSERIAL PRIMARY KEY,
    analysis_type VARCHAR(30) NOT NULL CHECK (analysis_type IN ('global_moran', 'lisa', 'moran_and_lisa')),
    scope VARCHAR(100) NOT NULL,
    municipality_ibge_id CHAR(7) REFERENCES municipality(ibge_id),
    indicator_id BIGINT REFERENCES indicator(id),
    reference_year SMALLINT,
    weights_definition JSONB NOT NULL,
    parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    results JSONB NOT NULL,
    random_seed INTEGER,
    permutations INTEGER CHECK (permutations IS NULL OR permutations >= 0),
    multiple_testing_correction VARCHAR(30),
    geom geometry(Geometry, 4326),
    source_id BIGINT REFERENCES data_source(id),
    collection_log_id BIGINT REFERENCES data_collection_log(id),
    methodological_version_id BIGINT REFERENCES methodological_version(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_region_geom ON region USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_state_geom ON state USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_municipality_geom ON municipality USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_municipality_centroid ON municipality USING GIST (centroid);
CREATE INDEX IF NOT EXISTS idx_climate_events_geom ON climate_events USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_meteorological_stations_geom ON meteorological_stations USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_hydrological_stations_geom ON hydrological_stations USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_sbn_opportunity_geom ON sbn_opportunity USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_spatial_analysis_geom ON spatial_analysis USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_municipality_state ON municipality(state_ibge_id);
CREATE INDEX IF NOT EXISTS idx_municipality_name ON municipality(name);
CREATE INDEX IF NOT EXISTS idx_collection_source_started ON data_collection_log(source_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_history_municipality_year ON indicator_history(municipality_ibge_id, reference_year DESC);
CREATE INDEX IF NOT EXISTS idx_history_indicator_year ON indicator_history(indicator_id, reference_year);
CREATE INDEX IF NOT EXISTS idx_climate_municipality_date ON climate_events(municipality_ibge_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_vulnerability_municipality_year ON vulnerability_index(municipality_ibge_id, reference_year DESC);
CREATE INDEX IF NOT EXISTS idx_vulnerability_priority ON vulnerability_index(overall_score DESC) WHERE overall_score IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_sbn_municipality ON sbn_opportunity(municipality_ibge_id);
CREATE INDEX IF NOT EXISTS idx_spatial_indicator_year ON spatial_analysis(indicator_id, reference_year);

COMMENT ON COLUMN indicator_history.value IS 'NULL representa valor ausente/não coletado; nenhuma imputação automática é aplicada.';
COMMENT ON COLUMN vulnerability_index.overall_score IS 'NULL quando qualquer componente obrigatório está ausente; não equivale a zero.';

INSERT INTO data_source (
    code, name, description, base_url, configured, requires_authorization, authorization_procedure
) VALUES
    ('ibge', 'IBGE — Localidades e Malhas Territoriais', 'Regiões, estados, municípios e geometrias oficiais.', 'https://servicodados.ibge.gov.br/api', TRUE, FALSE, 'Acesso público, sem credencial.'),
    ('inmet', 'INMET — Dados Meteorológicos', 'Integração depende de endpoint oficial confirmado.', 'https://portal.inmet.gov.br/', FALSE, FALSE, 'Confirmar o serviço e configurar APP_INMET_URL.'),
    ('ana', 'ANA — HidroWeb/SNIRH', 'Estações e dados hidrológicos.', 'https://www.snirh.gov.br/hidroweb/', FALSE, TRUE, 'Obter acesso ao HidroWeb/SNIRH e configurar APP_ANA_URL e APP_ANA_TOKEN.'),
    ('inpe', 'INPE — Programa Queimadas', 'Focos de queimadas; coleta depende do programa e credencial quando exigida.', 'https://terrabrasilis.dpi.inpe.br/queimadas/', FALSE, TRUE, 'Solicitar acesso/chave ao Programa Queimadas e configurar APP_INPE_URL e APP_INPE_TOKEN.'),
    ('mapbiomas', 'MapBiomas', 'Cobertura e uso da terra.', 'https://brasil.mapbiomas.org/', FALSE, FALSE, 'Selecionar produto oficial e configurar APP_MAPBIOMAS_URL.'),
    ('cemaden', 'CEMADEN', 'Monitoramento de desastres naturais.', 'https://www.cemaden.gov.br/', FALSE, TRUE, 'Solicitar acesso e configurar APP_CEMADEN_URL e APP_CEMADEN_TOKEN.'),
    ('sgb', 'SGB — Serviço Geológico do Brasil', 'Dados geológicos e geotécnicos.', 'https://www.sgb.gov.br/', FALSE, FALSE, 'Selecionar serviço oficial e configurar APP_SGB_URL.')
ON CONFLICT (code) DO NOTHING;

COMMIT;
