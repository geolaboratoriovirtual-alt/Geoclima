import math
from collections.abc import Sequence


def min_max_normalize(
    values: Sequence[float | int | None],
    *,
    higher_is_risk: bool = True,
    minimum: float | None = None,
    maximum: float | None = None,
    clip: bool = True,
) -> list[float | None]:
    """Normaliza sem imputar: None permanece None e série constante permanece indefinida.

    Limites observados são calculados apenas com valores finitos. Limites metodológicos
    podem ser informados; por padrão, resultados são limitados ao intervalo [0, 1].
    """
    numeric = [float(value) if value is not None else None for value in values]
    for value in numeric:
        if value is not None and not math.isfinite(value):
            raise ValueError("NaN e infinito não são valores válidos; use None para ausência.")
    observed = [value for value in numeric if value is not None]
    lower = minimum if minimum is not None else (min(observed) if observed else None)
    upper = maximum if maximum is not None else (max(observed) if observed else None)
    if lower is not None and not math.isfinite(lower):
        raise ValueError("O limite mínimo deve ser finito.")
    if upper is not None and not math.isfinite(upper):
        raise ValueError("O limite máximo deve ser finito.")
    if lower is not None and upper is not None and upper < lower:
        raise ValueError("O limite máximo deve ser maior ou igual ao mínimo.")
    if lower is None or upper is None or upper == lower:
        return [None for _ in numeric]

    normalized: list[float | None] = []
    denominator = upper - lower
    for value in numeric:
        if value is None:
            normalized.append(None)
            continue
        result = (value - lower) / denominator
        if not higher_is_risk:
            result = 1.0 - result
        if clip:
            result = max(0.0, min(1.0, result))
        normalized.append(result)
    return normalized
