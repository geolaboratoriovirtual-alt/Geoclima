from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração exclusivamente por ambiente; segredos nunca são expostos pela API."""

    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Observatório de Vulnerabilidades e Resiliência Climática"
    environment: str = "development"
    database_url: str | None = None
    port: int = Field(default=8000, validation_alias=AliasChoices("PORT", "APP_PORT"))
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    admin_api_token: str | None = Field(
        default=None,
        repr=False,
        validation_alias=AliasChoices("ADMIN_API_TOKEN", "APP_ADMIN_API_TOKEN"),
    )
    cache_dir: Path = Path(__file__).resolve().parent / ".cache"
    local_data_dir: Path = Path(__file__).resolve().parent.parent / "Dados Geo clima"
    climate_data_dir: Path = Path(__file__).resolve().parent.parent / "data" / "raw" / "worldclim"
    processed_data_dir: Path = Path(__file__).resolve().parent.parent / "data" / "processed"
    ibge_cache_ttl_seconds: int = 86400
    http_timeout_seconds: float = 30.0
    http_retries: int = 2
    scheduler_enabled: bool = False
    scheduler_run_on_startup: bool = False
    scheduler_frequencies_seconds: dict[str, int] = {
        "ibge": 86400,
        "inmet": 3600,
        "ana": 86400,
        "inpe": 3600,
        "mapbiomas": 604800,
        "cemaden": 3600,
        "sgb": 604800,
    }
    index_weights: dict[str, float] = {
        "threat": 0.25,
        "exposure": 0.25,
        "sensitivity": 0.25,
        "adaptive_capacity": 0.25,
    }
    connector_auth: dict[str, dict[str, str]] = {}
    openmeteo_base_url: str = "https://api.open-meteo.com/v1/forecast"
    openmeteo_archive_url: str = "https://archive-api.open-meteo.com/v1/archive"
    nasa_power_base_url: str = "https://power.larc.nasa.gov/api/temporal/daily/point"

    inmet_url: str | None = None
    inmet_token: str | None = Field(default=None, repr=False)
    ana_url: str | None = None
    ana_token: str | None = Field(default=None, repr=False)
    inpe_url: str | None = None
    inpe_token: str | None = Field(default=None, repr=False)
    mapbiomas_url: str | None = None
    mapbiomas_token: str | None = Field(default=None, repr=False)
    cemaden_url: str | None = None
    cemaden_token: str | None = Field(default=None, repr=False)
    sgb_url: str | None = None
    sgb_token: str | None = Field(default=None, repr=False)

    @field_validator("database_url", mode="before")
    @classmethod
    def empty_database_url_is_not_configured(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def source_url(self, source: str) -> str | None:
        return getattr(self, f"{source}_url", None)

    def source_token(self, source: str) -> str | None:
        return getattr(self, f"{source}_token", None)


@lru_cache
def get_settings() -> Settings:
    return Settings()
