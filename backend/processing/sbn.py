import math
from dataclasses import dataclass
from typing import Any

SBN_CAVEAT = (
    "Triagem preliminar baseada apenas nos critérios informados; não substitui estudos "
    "técnicos, hidrológicos, ambientais e geotécnicos, licenciamento, análise de risco, "
    "viabilidade fundiária nem participação das comunidades afetadas."
)


@dataclass(frozen=True)
class SbnCriteria:
    flood_events_10y: float | None = None
    urban_imperviousness_percent: float | None = None
    riparian_deforestation_percent: float | None = None
    steep_slope_percent: float | None = None
    degraded_land_percent: float | None = None
    heat_days_per_year: float | None = None
    vegetation_loss_percent: float | None = None


@dataclass(frozen=True)
class SbnOpportunity:
    intervention_type: str
    title: str
    description: str
    score: float
    matched_criteria: tuple[dict[str, Any], ...]
    caveat: str = SBN_CAVEAT

    def to_dict(self) -> dict[str, Any]:
        return {
            "intervention_type": self.intervention_type,
            "title": self.title,
            "description": self.description,
            "score": self.score,
            "matched_criteria": list(self.matched_criteria),
            "caveat": self.caveat,
            "screening_only": True,
        }


def _match(criteria: SbnCriteria, name: str, threshold: float, rationale: str) -> dict[str, Any] | None:
    value = getattr(criteria, name)
    if value is None:
        return None
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} deve ser finito, não negativo ou None.")
    if name.endswith("_percent") and value > 100:
        raise ValueError(f"{name} é uma porcentagem e deve estar entre 0 e 100.")
    if value < threshold:
        return None
    return {
        "criterion": name,
        "observed_value": float(value),
        "threshold": threshold,
        "comparison": ">=",
        "rationale": rationale,
        "severity_ratio_capped": min(float(value) / threshold, 1.0),
    }


def screen_sbn(criteria: SbnCriteria) -> list[SbnOpportunity]:
    """Regras conservadoras: uma solução só é sugerida quando todos os seus critérios existem e disparam."""
    rule_definitions = [
        (
            "riparian_restoration",
            "Restauração de vegetação ripária",
            "Recuperar faixas ciliares degradadas para avaliar redução de escoamento, erosão e assoreamento.",
            (
                ("flood_events_10y", 1.0, "Recorrência de inundações indica necessidade de investigar soluções de retenção e infiltração."),
                ("riparian_deforestation_percent", 20.0, "Perda ripária relevante indica possível área de restauração ecológica."),
            ),
        ),
        (
            "urban_sponging",
            "Jardins de chuva e áreas urbanas esponja",
            "Avaliar microbacias urbanas para retenção e infiltração descentralizada, sem transferir risco a jusante.",
            (
                ("flood_events_10y", 2.0, "Eventos repetidos justificam avaliação hidrológica detalhada de drenagem urbana."),
                ("urban_imperviousness_percent", 40.0, "Alta impermeabilização sugere oportunidade de recuperar infiltração, quando solo e lençol freático permitirem."),
            ),
        ),
        (
            "slope_revegetation",
            "Revegetação de encostas degradadas",
            "Avaliar revegetação com espécies adequadas como complemento, nunca substituto, de obras geotécnicas necessárias.",
            (
                ("steep_slope_percent", 20.0, "Presença de declividades elevadas exige investigação de estabilidade e processos erosivos."),
                ("degraded_land_percent", 20.0, "Cobertura degradada pode indicar áreas candidatas à recuperação de vegetação protetora."),
            ),
        ),
        (
            "urban_green_corridors",
            "Corredores verdes para redução de calor",
            "Avaliar arborização e conectividade ecológica com manejo de longo prazo e distribuição socioespacial equitativa.",
            (
                ("heat_days_per_year", 30.0, "Frequência de dias quentes indica exposição que merece avaliação de conforto térmico."),
                ("vegetation_loss_percent", 10.0, "Perda de vegetação associada ao calor sugere investigar restauração e arborização."),
            ),
        ),
    ]
    opportunities: list[SbnOpportunity] = []
    for intervention, title, description, definitions in rule_definitions:
        matches = tuple(
            match
            for name, threshold, rationale in definitions
            if (match := _match(criteria, name, threshold, rationale)) is not None
        )
        if len(matches) != len(definitions):
            continue
        score = sum(match["severity_ratio_capped"] for match in matches) / len(matches)
        opportunities.append(
            SbnOpportunity(intervention, title, description, round(score, 6), matches)
        )
    return sorted(opportunities, key=lambda item: (-item.score, item.intervention_type))
