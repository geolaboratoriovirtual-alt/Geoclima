BEGIN;

CREATE TABLE IF NOT EXISTS weather_observation (
    id BIGSERIAL PRIMARY KEY,
    municipality_ibge_id CHAR(7) NOT NULL REFERENCES municipality(ibge_id),
    source_id BIGINT NOT NULL REFERENCES data_source(id),
    collection_log_id BIGINT NOT NULL REFERENCES data_collection_log(id),
    product VARCHAR(60) NOT NULL,
    data_kind VARCHAR(60) NOT NULL,
    station_code VARCHAR(100) NOT NULL DEFAULT '',
    valid_at DATE NOT NULL,
    time_basis TEXT NOT NULL,
    variable VARCHAR(100) NOT NULL,
    value DOUBLE PRECISION,
    unit VARCHAR(100),
    model TEXT NOT NULL DEFAULT '',
    spatial_support TEXT NOT NULL DEFAULT '',
    quality_flag VARCHAR(50) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, municipality_ibge_id, station_code, product, variable, valid_at, model)
);

CREATE INDEX IF NOT EXISTS weather_observation_municipality_date_idx
    ON weather_observation (municipality_ibge_id, valid_at DESC);
CREATE INDEX IF NOT EXISTS weather_observation_source_product_date_idx
    ON weather_observation (source_id, product, valid_at DESC);

COMMIT;
