"""Conectores desacoplados das fontes primárias."""

from backend.connectors.base import (
    BaseConnector,
    CollectionResult,
    ConfiguredHTTPConnector,
    SourceDefinition,
)
from backend.connectors.ibge import IBGEConnector, parse_municipalities, parse_regions, parse_states

__all__ = [
    "BaseConnector",
    "CollectionResult",
    "ConfiguredHTTPConnector",
    "IBGEConnector",
    "SourceDefinition",
    "parse_municipalities",
    "parse_regions",
    "parse_states",
]
