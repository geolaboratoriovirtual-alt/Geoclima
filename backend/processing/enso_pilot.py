import argparse
import calendar
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from backend.processing.prepare_enso_pilot import PILOTS

SEASONS = ('JFM', 'AMJ', 'JAS', 'OND')
ONI_SEASONS = ('DJF', 'JFM', 'FMA', 'MAM', 'AMJ', 'MJJ', 'JJA', 'JAS', 'ASO', 'SON', 'OND', 'NDJ')
MODELS = ('A', 'B', 'C')
VARIABLES = {'temperature': ('Temperatura média trimestral', '°C'), 'rainfall': ('Precipitação acumulada trimestral', 'mm/trimestre')}


def _month_shift(year: int, month: int, offset: int) -> tuple[int, int]:
    index = year * 12 + month - 1 + offset
    return index // 12, index % 12 + 1


def parse_oni(content: str) -> dict[tuple[int, int], tuple[float, float]]:
    lines = content.splitlines()
    if not lines or lines[0].split() != ['SEAS', 'YR', 'TOTAL', 'ANOM']:
        raise ValueError('Formato do arquivo ONI não reconhecido.')
    records = {}
    for line in lines[1:]:
        parts = line.split()
        if len(parts) != 4 or parts[0] not in ONI_SEASONS:
            raise ValueError('Registro ONI inválido.')
        season, year_text, total_text, anomaly_text = parts
        year = int(year_text)
        month = ONI_SEASONS.index(season) + 2
        if month == 13:
            year, month = year + 1, 1
        key = year, month
        total, anomaly = float(total_text), float(anomaly_text)
        if key in records or not all(math.isfinite(value) for value in (total, anomaly)):
            raise ValueError('Registro ONI duplicado ou não finito.')
        records[key] = (total, anomaly)
    return records


def _quarter(months: dict, year: int, quarter: int, variable: str) -> float | None:
    numbers = []
    days = []
    for month in range(quarter * 3 + 1, quarter * 3 + 4):
        value = months.get(f'{year:04d}-{month:02d}')
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            return None
        if variable == 'rainfall' and value < 0:
            return None
        numbers.append(float(value))
        days.append(calendar.monthrange(year, month)[1])
    return sum(numbers) if variable == 'rainfall' else sum(value * count for value, count in zip(numbers, days, strict=True)) / sum(days)


def _features(index: int, values: dict, oni: dict) -> tuple[list[float], list[float], list[float]] | None:
    year, quarter = divmod(index, 4)
    previous = values.get(index - 2)
    previous_year = values.get(index - 4)
    current = oni.get(_month_shift(year, quarter * 3 + 1, -2))
    delayed = oni.get(_month_shift(year, quarter * 3 + 1, -5))
    if previous is None or previous_year is None or current is None or delayed is None:
        return None
    seasonal = [float(quarter == value) for value in range(1, 4)]
    baseline = seasonal + [previous, previous_year]
    total, anomaly = current
    phase = 1.0 if anomaly >= .5 else -1.0 if anomaly <= -.5 else 0.0
    enso = baseline + [anomaly, delayed[1], total, phase, abs(anomaly)] + [anomaly * item for item in seasonal]
    return baseline, enso, enso + [float(year)]


def _predict(training: list[tuple], features: list[float], model_index: int) -> float:
    design = np.asarray([row[2][model_index] for row in training], dtype=float)
    outcomes = np.asarray([row[1] for row in training], dtype=float)
    average = design.mean(axis=0)
    scale = design.std(axis=0)
    scale[scale < 1e-12] = 1.0
    normalized = (design - average) / scale
    intercept = outcomes.mean()
    weights = np.linalg.solve(normalized.T @ normalized + np.eye(normalized.shape[1]) * 10.0, normalized.T @ (outcomes - intercept))
    return float(intercept + ((np.asarray(features, dtype=float) - average) / scale) @ weights)


def _metrics(rows: list[dict], model: str, variable: str) -> dict:
    if not rows:
        return {'count': 0, 'mae': None, 'rmse': None, 'correlation': None, 'wape_percent': None}
    actual = np.asarray([row['observed'] for row in rows])
    predicted = np.asarray([row['predictions'][model] for row in rows])
    error = predicted - actual
    correlation = None
    if len(rows) >= 3 and actual.std() > 1e-12 and predicted.std() > 1e-12:
        correlation = float(np.corrcoef(actual, predicted)[0, 1])
    total = float(np.abs(actual).sum())
    return {'count': len(rows), 'mae': float(np.abs(error).mean()), 'rmse': float(np.sqrt(np.mean(error ** 2))), 'correlation': correlation, 'wape_percent': float(100 * np.abs(error).sum() / total) if variable == 'rainfall' and total > 1e-12 else None}


def evaluate(series: dict, oni: dict, variable: str) -> dict:
    if variable not in VARIABLES:
        raise ValueError('Variável não suportada.')
    months = series.get(variable)
    if not isinstance(months, dict):
        raise ValueError('Série mensal ausente.')
    values = {year * 4 + quarter: _quarter(months, year, quarter, variable) for year in range(1981, 2025) for quarter in range(4)}
    candidates = []
    for index, observed in values.items():
        features = _features(index, values, oni)
        if observed is not None and features is not None:
            candidates.append((index, observed, features))
    rows = []
    for index, observed, features in candidates:
        year, quarter = divmod(index, 4)
        if not 2001 <= year <= 2024:
            continue
        training_cutoff = min(index - 2, 2021 * 4 - 1) if year >= 2021 else index - 2
        training = [row for row in candidates if row[0] <= training_cutoff]
        if len(training) < 60:
            continue
        predictions = {model: _predict(training, features[model_index], model_index) for model_index, model in enumerate(MODELS)}
        rows.append({'year': year, 'season': SEASONS[quarter], 'observed': observed, 'predictions': predictions, 'training_count': len(training)})
    reports = {}
    for label, selected in (('development', [row for row in rows if row['year'] <= 2020]), ('holdout', [row for row in rows if row['year'] >= 2021])):
        reports[label] = {'period': '2001–2020' if label == 'development' else '2021–2024', 'models': {model: _metrics(selected, model, variable) for model in MODELS}, 'seasons': {season: {model: _metrics([row for row in selected if row['season'] == season], model, variable) for model in MODELS} for season in SEASONS}}
    return {'label': VARIABLES[variable][0], 'unit': VARIABLES[variable][1], 'reports': reports, 'hindcasts': rows}


def run(root: Path, ibge_id: str, *, national: bool = False) -> dict:
    if not national and ibge_id not in PILOTS:
        raise ValueError('Município não pertence ao piloto.')
    source_path = root / ibge_id / 'series.json'
    oni_path = root / 'oni.ascii.txt'
    metadata_path = root / 'oni_metadata.json'
    series_bytes = source_path.read_bytes()
    oni_bytes = oni_path.read_bytes()
    series = json.loads(series_bytes)
    metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
    if series.get('ibge_id') != ibge_id or metadata.get('sha256') != hashlib.sha256(oni_bytes).hexdigest():
        raise ValueError('Integridade ou município dos dados do piloto não correspondem.')
    oni = parse_oni(oni_bytes.decode('ascii'))
    result = {'schema_version': 1, 'ibge_id': ibge_id, 'municipality': series['municipality'], 'state': series['state'], 'region': series['region'], 'generated_at': datetime.now(timezone.utc).isoformat(), 'series_sha256': hashlib.sha256(series_bytes).hexdigest(), 'oni': metadata, 'sources': series['sources'], 'models': {'A': 'Regressão ridge: estação, trimestre observado com defasagem e mesmo trimestre do ano anterior.', 'B': 'Modelo A + ONI, ONI defasado, temperatura Niño 3.4, intensidade, limiar e interação sazonal.', 'C': 'Modelo B + tendência linear.'}, 'method': {'version': 'enso-piloto-v1', 'horizon': 'trimestre seguinte, na data de início do trimestre', 'training': 'Janela temporal expansiva com no mínimo 60 trimestres; dados de resultado usados no ajuste terminam pelo menos um trimestre antes da emissão.', 'oni_cutoff': 'Última janela de três meses terminada pelo menos dois meses antes do início do trimestre; ONI observado contemporâneo ao alvo não é usado.', 'fit': 'Regressão ridge com penalidade fixa 10, normalização aprendida somente no treinamento e intercepto sem penalização.', 'holdout': '2021–2024; nenhum trimestre do teste é usado no ajuste. Defasagens observadas anteriores podem ser entradas das previsões seguintes.', 'climatology': 'Não calculada nesta etapa.', 'baseline': 'Modelo A é uma nova referência estatística para este piloto, não o modelo CMIP6 existente.'}, 'variables': {variable: evaluate(series, oni, variable) for variable in VARIABLES}, 'limitations': ['Dados retrospectivos possivelmente revisados: não há arquivo de versões em tempo real, portanto a simulação não comprova disponibilidade histórica exata.', 'ONI por limiar instantâneo não equivale à classificação oficial retrospectiva de episódios, que exige persistência.', 'Reanálise e estimativa satelital não substituem observações independentes; comparação com estações INMET e revisão de especialistas estão pendentes.', 'O período de teste tem poucos anos, sobretudo por estação; diferenças de erro não demonstram ganho estatisticamente significativo.', 'Não há previsão anual ou de cinco anos, probabilidades ou intervalos calibrados nesta etapa.', 'A versão do CHIRPS e a disponibilidade temporal histórica precisam de confirmação junto ao serviço ClimateSERV.']}
    try:
        comparison = json.loads((root / 'oni_comparison.json').read_text(encoding='utf-8'))
        if comparison.get('reference_sha256') == hashlib.sha256(oni_bytes).hexdigest():
            result['local_oni_comparison'] = comparison
    except (OSError, ValueError, TypeError):
        pass
    return result


def pilot_result(root: Path, ibge_id: str) -> dict:
    if ibge_id not in PILOTS:
        return {'status': 'outside_pilot', 'message': 'Este município não faz parte dos cinco municípios-piloto ENSO.'}
    name, state, region = PILOTS[ibge_id]
    pending = {'status': 'pending', 'municipality': name, 'state': state, 'region': region, 'message': 'Séries e validação retrospectiva ainda não estão disponíveis neste ambiente.'}
    try:
        result = json.loads((root / ibge_id / 'evaluation.json').read_text(encoding='utf-8'))
        series_hash = hashlib.sha256((root / ibge_id / 'series.json').read_bytes()).hexdigest()
        oni_hash = hashlib.sha256((root / 'oni.ascii.txt').read_bytes()).hexdigest()
        if result.get('schema_version') != 1 or result.get('ibge_id') != ibge_id or result.get('series_sha256') != series_hash or result.get('oni', {}).get('sha256') != oni_hash:
            return pending
        return {'status': 'available', **result}
    except (OSError, ValueError, TypeError, KeyError):
        return pending


def main() -> None:
    parser = argparse.ArgumentParser(description='Executar validação retrospectiva do piloto ENSO.')
    parser.add_argument('--data-dir', type=Path, default=Path('data/processed/enso_pilot'))
    parser.add_argument('--municipality', choices=list(PILOTS), action='append')
    args = parser.parse_args()
    for code in args.municipality or list(PILOTS):
        result = run(args.data_dir, code)
        output = args.data_dir / code / 'evaluation.json'
        temporary = output.with_suffix('.tmp')
        temporary.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8')
        temporary.replace(output)
        print(f"{result['municipality']}: avaliação retrospectiva salva", flush=True)


if __name__ == '__main__':
    main()
