from typing import Annotated, Any

from fastapi import APIRouter, Depends

from backend import __version__
from backend.api.dependencies import get_collection_manager, get_database
from backend.database import Database
from backend.indicators.composite import normalized_weights
from backend.processing.climate_projection import MODELS, PERIODS, SCENARIOS
from backend.processing.sbn import SBN_CAVEAT
from backend.repository import Repository
from backend.schemas import DashboardSummary, SourcePublic
from backend.services import CollectionManager

router = APIRouter(tags=["observatory"])


@router.get("/dashboard/summary", response_model=DashboardSummary)
async def dashboard_summary(
    database: Annotated[Database, Depends(get_database)],
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
) -> dict[str, Any]:
    if not database.configured:
        return {
            "municipalities_with_data": None,
            "total_municipalities": None,
            "climate_events": None,
            "priority_areas": None,
            "last_update": None,
            "coverage": {
                "status": "database_not_configured",
                "ratio": None,
                "municipalities_without_data": None,
                "message": "Configure APP_DATABASE_URL e aplique a migração para calcular cobertura; nenhum total foi estimado.",
            },
            "sources": {
                "registered": len(manager.connectors),
                "status": "collection_history_unavailable_without_database",
            },
        }
    async with database.session() as session:
        return await Repository(session).dashboard()


@router.get("/sources", response_model=list[SourcePublic])
async def sources(
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
) -> list[dict[str, Any]]:
    return await manager.public_sources()


@router.get("/methodology")
async def methodology(
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    database: Annotated[Database, Depends(get_database)],
) -> dict[str, Any]:
    gaps = []
    if not database.configured:
        gaps.append("Banco não configurado: indicadores, eventos, índices, oportunidades e histórico de coletas estão indisponíveis.")
    for code, connector in manager.connectors.items():
        if code != "ibge" and not connector.definition.configured:
            gaps.append(f"{code}: endpoint oficial não configurado; status {connector.status}, sem coleta simulada.")
    gaps.append('Observações meteorológicas recentes e avaliação por especialistas não estão integradas; a validação científica do piloto de Belo Horizonte não foi concluída.')
    return {
        "version": __version__,
        "conceptual_model": {
            "objective": "Vulnerabilidade climática municipal como combinação transparente de ameaça, exposição, sensibilidade e capacidade adaptativa.",
            "formula": "IV = wT*T + wE*E + wS*S + wCA*(1-CA)",
            "dimensions": {
                "threat": "Intensidade/frequência dos perigos; maior valor indica maior risco.",
                "exposure": "Pessoas, infraestrutura e ativos expostos; maior valor indica maior risco.",
                "sensitivity": "Condições que aumentam suscetibilidade; maior valor indica maior risco.",
                "adaptive_capacity": "Recursos e capacidades de adaptação; maior valor indica maior capacidade e reduz IV por complemento.",
            },
            "weights": normalized_weights(manager.settings.index_weights),
            "missing_values": "Não há imputação nem média parcial: qualquer dimensão ausente resulta em índice composto NULL.",
        },
        "normalization": {
            "method": "min-max por indicador, calculada somente com valores finitos observados ou limites metodológicos versionados",
            "range": [0, 1],
            "direction": "higher_is_risk controla inversão; capacidade adaptativa é complementada apenas no índice final",
            "null_policy": "None permanece None; NaN/infinito são rejeitados; série constante não tem escala definida e retorna None",
            "clipping": "Valores fora de limites metodológicos explícitos são limitados a [0,1] por padrão e a configuração deve ser versionada",
        },
        "sensitivity_analysis": {
            "method": "Perturbação determinística de um peso por vez (±10% por padrão) e renormalização proporcional dos demais",
            "randomness": False,
        },
        "spatial_analysis": {
            "methods": ["Moran Global", "LISA"],
            "weights": "Contiguidade Queen ou Rook via libpysal, padronizada por linha (transform='R'); ausências excluídas antes da matriz",
            "inference": "Permutações com semente registrada; p_sim local corrigido por Benjamini-Hochberg (FDR)",
            "caution": "Ilhas são reportadas; geometria, escala, MAUP e estrutura de vizinhança precisam ser avaliadas na interpretação.",
        },
        "sbn": {
            "approach": "Triagem por regras explícitas, com valores observados, limiares, critérios atendidos e escore determinístico",
            "caveat": SBN_CAVEAT,
        },
        "priority_areas": {"rule": "Municípios com índice composto >= 0,6 na versão corrente do painel", "null_is_zero": False},
        "climate_projections": {"source": "WorldClim 2.1 / CMIP6", "reference": "1970–2000", "models": list(MODELS), "periods": list(PERIODS), "scenarios": SCENARIOS, "methodology_version": "geoclima-clima-v2", "uncertainty": "Mínimo e máximo entre modelos com pesos iguais, sem atribuição de probabilidade.", "spatial_method": "Uma célula de 10 minutos em ponto interior municipal; não é média municipal.", "validation": "Conferência técnica de arquivos e cálculos; conciliação com observações e especialistas pendente."},
        "information_categories": {"observations": "Imagens de satélite e, quando disponíveis, observações; não são alertas.", "projections": "Médias climáticas futuras; não recebem cores de alerta INMET.", "official_alerts": "Consulta ao portal INMET; o aplicativo não recebe avisos oficiais em tempo real.", "territorial_investigation": "Solo, vegetação e registros de setores orientam investigação; não substituem vistoria ou engenharia."},
        "gaps": gaps,
    }
