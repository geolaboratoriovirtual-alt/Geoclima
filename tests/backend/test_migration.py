import re
from pathlib import Path


def test_initial_migration_contains_every_required_table_and_spatial_indexes():
    migration = (
        Path(__file__).resolve().parents[2] / "database" / "migrations" / "001_initial.sql"
    ).read_text(encoding="utf-8")
    required = {
        "municipality",
        "state",
        "region",
        "data_source",
        "data_collection_log",
        "indicator",
        "indicator_history",
        "climate_events",
        "meteorological_stations",
        "hydrological_stations",
        "sbn_opportunity",
        "vulnerability_index",
        "spatial_analysis",
        "methodological_version",
    }
    tables = set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", migration))
    assert required <= tables
    assert "CREATE EXTENSION IF NOT EXISTS postgis" in migration
    assert "ibge_id CHAR(7)" in migration
    assert "geometry(MultiPolygon, 4326)" in migration
    assert migration.count("USING GIST") >= 9
    assert "methodological_version_id" in migration
    assert "collection_log_id" in migration
    assert "source_id" in migration
