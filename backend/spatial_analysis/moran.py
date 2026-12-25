import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence


@dataclass(frozen=True)
class BHResult:
    adjusted_p_values: tuple[float | None, ...]
    significant: tuple[bool | None, ...]


def benjamini_hochberg(p_values: Sequence[float | None], alpha: float = 0.05) -> BHResult:
    """BH sobre testes válidos; None permanece ausente e não altera o número de testes."""
    if not 0 < alpha < 1:
        raise ValueError("alpha deve estar entre 0 e 1.")
    valid_positions: list[int] = []
    for index, value in enumerate(p_values):
        if value is None:
            continue
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("p-valores devem estar em [0, 1] ou ser None.")
        valid_positions.append(index)
    ordered = sorted(valid_positions, key=lambda index: (p_values[index], index))
    m = len(ordered)
    adjusted: list[float | None] = [None] * len(p_values)
    previous = 1.0
    for rank_index in range(m - 1, -1, -1):
        position = ordered[rank_index]
        rank = rank_index + 1
        value = min(previous, float(p_values[position]) * m / rank, 1.0)
        adjusted[position] = value
        previous = value
    return BHResult(
        tuple(adjusted),
        tuple(None if p_values[i] is None else bool(adjusted[i] <= alpha) for i in range(len(p_values))),
    )


def run_moran_lisa(
    values: Mapping[str, float | None],
    geometries: Mapping[str, Any],
    *,
    contiguity: str = "queen",
    permutations: int = 999,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Moran Global/LISA com vizinhança Queen ou Rook, linha padronizada (W transform='R').

    Municípios sem valor são excluídos antes de construir a matriz; não há imputação.
    Geometrias devem ser Shapely em CRS com coordenadas geográficas coerentes. Ilhas
    permanecem com pesos zero e são reportadas. BH corrige os p_sim locais válidos.
    As dependências geo são importadas somente nesta função, mantendo testes puros leves.
    """
    if contiguity not in {"queen", "rook"}:
        raise ValueError("contiguity deve ser 'queen' ou 'rook'.")
    if permutations < 1:
        raise ValueError("permutations deve ser positivo para inferência por simulação.")
    ids = sorted(key for key, value in values.items() if value is not None)
    if len(ids) < 3:
        raise ValueError("São necessárias ao menos três observações não nulas.")
    if any(key not in geometries for key in ids):
        raise ValueError("Toda observação não nula precisa de geometria.")
    try:
        import numpy as np
        from esda.moran import Moran, Moran_Local
        from libpysal.weights import Queen, Rook
    except ImportError as exc:
        raise RuntimeError(
            "Análise espacial requer numpy, libpysal e esda; instale backend/requirements.txt."
        ) from exc

    array = np.asarray([float(values[key]) for key in ids], dtype=float)
    if not np.isfinite(array).all():
        raise ValueError("Valores não finitos devem ser representados como None.")
    shapes = [geometries[key] for key in ids]
    weight_class = Queen if contiguity == "queen" else Rook
    matrix = weight_class.from_iterable(shapes, ids=ids, silence_warnings=True)
    matrix.transform = "R"
    np.random.seed(seed)
    global_moran = Moran(array, matrix, permutations=permutations)
    local = Moran_Local(array, matrix, permutations=permutations, seed=seed, n_jobs=1)
    correction = benjamini_hochberg([float(value) for value in local.p_sim], alpha)
    cluster_labels = {1: "HH", 2: "LH", 3: "LL", 4: "HL"}
    local_results = []
    for index, key in enumerate(ids):
        significant = correction.significant[index]
        local_results.append(
            {
                "id": key,
                "local_i": float(local.Is[index]),
                "cluster": cluster_labels.get(int(local.q[index]), "unknown") if significant else "not_significant",
                "cluster_code": int(local.q[index]),
                "p_sim": float(local.p_sim[index]),
                "p_adjusted_bh": correction.adjusted_p_values[index],
                "significant_after_bh": significant,
            }
        )
    return {
        "global": {
            "I": float(global_moran.I),
            "expected_I": float(global_moran.EI),
            "p_sim": float(global_moran.p_sim),
            "z_sim": float(global_moran.z_sim),
        },
        "local": local_results,
        "matrix": {
            "type": f"{contiguity} contiguity",
            "library": "libpysal",
            "row_standardized": True,
            "transform": "R",
            "islands": sorted(str(item) for item in matrix.islands),
            "missing_values_excluded": sorted(key for key, value in values.items() if value is None),
        },
        "inference": {
            "permutations": permutations,
            "random_seed": seed,
            "multiple_testing": "Benjamini-Hochberg FDR",
            "alpha": alpha,
        },
    }
