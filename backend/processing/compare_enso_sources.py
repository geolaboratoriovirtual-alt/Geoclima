import argparse
import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scipy.io import netcdf_file

from backend.processing.enso_pilot import _month_shift, parse_oni


def compare(local_path: Path, reference_path: Path, tolerance: float = .01) -> dict:
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('A tolerância deve ser finita e não negativa.')
    local_hash = hashlib.sha256(local_path.read_bytes()).hexdigest()
    reference_bytes = reference_path.read_bytes()
    reference = parse_oni(reference_bytes.decode('ascii'))
    pairs = []
    dates = []
    with netcdf_file(str(local_path), mode='r', mmap=False) as dataset:
        if 'time' not in dataset.variables or 'value' not in dataset.variables:
            raise ValueError('O arquivo NetCDF deve conter as variáveis time e value.')
        time = dataset.variables['time']
        value = dataset.variables['value']
        if time.dimensions != ('time',) or value.dimensions != ('time',) or len(time.data) != len(value.data):
            raise ValueError('O NetCDF deve conter uma série temporal unidimensional.')
        units = time._attributes.get('units', b'')
        units = units.decode('ascii') if isinstance(units, bytes) else str(units)
        match = re.fullmatch(r'days since (\d{4})-(\d{1,2})-(\d{1,2})(?: 00:00:0(?:\.0)?)?', units)
        if not match:
            raise ValueError('Unidade de tempo NetCDF não suportada.')
        calendar = time._attributes.get('calendar', b'standard')
        if isinstance(calendar, bytes):
            calendar = calendar.decode('ascii')
        if calendar not in ('standard', 'gregorian', 'proleptic_gregorian'):
            raise ValueError('Calendário NetCDF não suportado.')
        origin = datetime(*(int(part) for part in match.groups()))
        missing = value._attributes.get('_FillValue', value._attributes.get('missing_value', None))
        seen = set()
        for offset, anomaly in zip(time.data, value.data, strict=True):
            if not math.isfinite(float(offset)) or not math.isfinite(float(anomaly)) or (missing is not None and float(anomaly) == float(missing)):
                continue
            center = origin + timedelta(days=float(offset))
            if center.day != 1 or center.hour or center.minute or center.second or center.microsecond:
                raise ValueError('A coordenada temporal deve apontar para o primeiro dia de cada mês central.')
            key = _month_shift(center.year, center.month, 1)
            if key in seen:
                raise ValueError('Mês central duplicado no NetCDF.')
            seen.add(key)
            dates.append(center.date().isoformat())
            if key in reference:
                difference = float(anomaly) - reference[key][1]
                pairs.append((center.date().isoformat(), difference))
        attributes = {key: val.decode('utf-8', errors='replace').strip() if isinstance(val, bytes) else str(val) for key, val in value._attributes.items() if key.startswith('description') or key in ('title', 'long_name')}
    if not pairs:
        raise ValueError('Nenhum período comum entre o NetCDF e a série NOAA.')
    mismatches = [pair for pair in pairs if abs(pair[1]) > tolerance + 1e-6]
    return {'generated_at': datetime.now(timezone.utc).isoformat(), 'local_file': local_path.name, 'local_sha256': local_hash, 'reference_sha256': hashlib.sha256(reference_bytes).hexdigest(), 'local_metadata': attributes, 'local_first_center_month': min(dates), 'local_last_center_month': max(dates), 'local_valid_records': len(dates), 'common_records': len(pairs), 'tolerance_celsius': tolerance, 'different_records': len(mismatches), 'maximum_absolute_difference_celsius': max(abs(pair[1]) for pair in pairs), 'mean_absolute_difference_celsius': sum(abs(pair[1]) for pair in pairs) / len(pairs), 'examples': [{'center_month': date, 'difference_celsius': difference} for date, difference in mismatches[:5]], 'interpretation': 'O NetCDF é comparado pelo mês central da média de três meses. Diferenças não identificam sua causa nem qual série está correta; não foi feita substituição automática. O NetCDF contém anomalias e não fornece a temperatura absoluta usada pelo modelo.'}


def main() -> None:
    parser = argparse.ArgumentParser(description='Comparar o ONI NetCDF local com a série NOAA usada no piloto.')
    parser.add_argument('--netcdf', type=Path, default=Path('Dados Geo clima/oni.nc'))
    parser.add_argument('--reference', type=Path, default=Path('data/processed/enso_pilot/oni.ascii.txt'))
    parser.add_argument('--output', type=Path, default=Path('data/processed/enso_pilot/oni_comparison.json'))
    args = parser.parse_args()
    result = compare(args.netcdf, args.reference)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    print(f"Períodos comuns: {result['common_records']}; diferenças acima da tolerância: {result['different_records']}; diferença máxima: {result['maximum_absolute_difference_celsius']:.2f} °C.")
    print('Comparação registrada. Nenhuma fonte foi substituída.')


if __name__ == '__main__':
    main()
