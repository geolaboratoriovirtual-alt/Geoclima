import math
from dataclasses import dataclass
from typing import Mapping

DIMENSIONS = ("threat", "exposure", "sensitivity", "adaptive_capacity")
DEFAULT_WEIGHTS = {dimension: 0.25 for dimension in DIMENSIONS}


@dataclass(frozen=True)
class CompositeResult:
    score: float | None
    weights: dict[str, float]
    contributions: dict[str, float | None]
    missing_dimensions: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "weights": self.weights,
            "contributions": self.contributions,
            "missing_dimensions": list(self.missing_dimensions),
            "formula": "IV = wT*T + wE*E + wS*S + wCA*(1-CA)",
        }


def normalized_weights(weights: Mapping[str, float] | None = None) -> dict[str, float]:
    candidate = dict(DEFAULT_WEIGHTS if weights is None else weights)
    if set(candidate) != set(DIMENSIONS):
        raise ValueError(f"Os pesos devem conter exatamente: {', '.join(DIMENSIONS)}")
    for dimension, value in candidate.items():
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"Peso inválido para {dimension}: use número finito não negativo.")
    total = sum(candidate.values())
    if total <= 0:
        raise ValueError("A soma dos pesos deve ser positiva.")
    return {dimension: candidate[dimension] / total for dimension in DIMENSIONS}


def composite_index(
    *,
    threat: float | None,
    exposure: float | None,
    sensitivity: float | None,
    adaptive_capacity: float | None,
    weights: Mapping[str, float] | None = None,
) -> CompositeResult:
    """Combina dimensões normalizadas, sem média parcial nem substituição de ausências.

    Capacidade adaptativa entra em direção natural (maior = mais capacidade) e é
    complementada (1-CA) na vulnerabilidade. Qualquer componente ausente torna IV=None.
    """
    dimensions = {
        "threat": threat,
        "exposure": exposure,
        "sensitivity": sensitivity,
        "adaptive_capacity": adaptive_capacity,
    }
    for name, value in dimensions.items():
        if value is not None and (not math.isfinite(value) or not 0 <= value <= 1):
            raise ValueError(f"{name} deve estar em [0, 1] ou ser None.")
    normalized = normalized_weights(weights)
    missing = tuple(name for name in DIMENSIONS if dimensions[name] is None)
    risk_values = {
        "threat": threat,
        "exposure": exposure,
        "sensitivity": sensitivity,
        "adaptive_capacity": None if adaptive_capacity is None else 1.0 - adaptive_capacity,
    }
    contributions = {
        name: None if risk_values[name] is None else normalized[name] * risk_values[name]
        for name in DIMENSIONS
    }
    score = None if missing else sum(contributions[name] for name in DIMENSIONS if contributions[name] is not None)
    return CompositeResult(score, normalized, contributions, missing)


def deterministic_sensitivity_analysis(
    dimensions: Mapping[str, float | None],
    *,
    weights: Mapping[str, float] | None = None,
    perturbation: float = 0.10,
) -> list[dict]:
    """Perturba um peso por vez (±) e renormaliza os demais proporcionalmente."""
    if set(dimensions) != set(DIMENSIONS):
        raise ValueError("As quatro dimensões são obrigatórias na análise de sensibilidade.")
    if not 0 < perturbation < 1:
        raise ValueError("A perturbação deve estar entre 0 e 1.")
    base_weights = normalized_weights(weights)
    if any(weight == 0 for weight in base_weights.values()):
        raise ValueError("A análise de sensibilidade requer pesos estritamente positivos.")
    baseline = composite_index(weights=base_weights, **dimensions).score
    scenarios = [
        {
            "scenario": "baseline",
            "changed_dimension": None,
            "perturbation": 0.0,
            "weights": base_weights,
            "score": baseline,
            "delta": 0.0 if baseline is not None else None,
        }
    ]
    for changed in DIMENSIONS:
        for direction in (-1, 1):
            target = base_weights[changed] * (1 + direction * perturbation)
            remaining = 1.0 - target
            other_total = sum(base_weights[name] for name in DIMENSIONS if name != changed)
            scenario_weights = {
                name: target if name == changed else base_weights[name] * remaining / other_total
                for name in DIMENSIONS
            }
            score = composite_index(weights=scenario_weights, **dimensions).score
            scenarios.append(
                {
                    "scenario": f"{changed}_{'plus' if direction > 0 else 'minus'}_{perturbation:.2f}",
                    "changed_dimension": changed,
                    "perturbation": direction * perturbation,
                    "weights": scenario_weights,
                    "score": score,
                    "delta": None if score is None or baseline is None else score - baseline,
                }
            )
    return scenarios
