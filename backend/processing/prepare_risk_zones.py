import argparse
import json
import os
import re
import tempfile
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

from backend.processing.risk_zones import RISK_SUMMARY

ROOT = Path(__file__).resolve().parents[2]


def source_manifest(path: Path) -> list[dict]:
    return [{'file': item.name, 'bytes': item.stat().st_size, 'modified_ns': item.stat().st_mtime_ns} for item in sorted(path.iterdir()) if item.is_file() and not item.name.endswith('.lock')]


def text(value: object) -> str | None:
    return str(value).strip() or None if value is not None else None


def prepare(source: Path, output: Path) -> dict:
    try:
        import fiona
    except ImportError as exc:
        raise RuntimeError('Instale Fiona com suporte a OpenFileGDB para preparar o arquivo de risco.') from exc
    manifest = source_manifest(source)
    grouped = {}
    skipped = 0
    with fiona.open(source, layer='RISCO') as collection:
        fields = set(collection.schema['properties'])
        required = {'cd_geocmu', 'data_setor', 'grau_risco', 'grau_vulne', 'orgao_exec'} | {f'tipolo_g{number}' for number in range(1, 6)}
        if not required.issubset(fields) or collection.crs.to_epsg() != 4674:
            raise ValueError('Campos ou sistema de referência da camada de risco não correspondem ao esperado.')
        source_count = len(collection)
        for feature in collection:
            props = feature['properties']
            code = text(props['cd_geocmu'])
            if not code or not re.fullmatch(r'\d{7}', code):
                skipped += 1
                continue
            record = grouped.setdefault(code, {'sector_count': 0, 'hazards': Counter(), 'risk_grades': Counter(), 'vulnerability_grades': Counter(), 'organizations': Counter(), 'dates': [], 'missing_dates': 0})
            record['sector_count'] += 1
            for hazard in {text(props[f'tipolo_g{number}']) for number in range(1, 6)} - {None}:
                record['hazards'][hazard] += 1
            for field, key in [('grau_risco', 'risk_grades'), ('grau_vulne', 'vulnerability_grades'), ('orgao_exec', 'organizations')]:
                record[key][text(props[field]) or 'Não informado'] += 1
            try:
                record['dates'].append(date.fromisoformat(str(props['data_setor'])[:10]).isoformat())
            except (ValueError, TypeError):
                record['missing_dates'] += 1
    if source_manifest(source) != manifest:
        raise RuntimeError('A base mudou durante a leitura; repita o processamento.')
    if sum(record['sector_count'] for record in grouped.values()) + skipped != source_count:
        raise RuntimeError('A quantidade de registros lidos não corresponde ao total da camada.')
    for record in grouped.values():
        dates = record.pop('dates')
        record['earliest_date'] = min(dates) if dates else None
        record['latest_date'] = max(dates) if dates else None
    data = {
        'schema_version': 1,
        'metadata': {
            'source_file': source.name,
            'source_layer': 'RISCO',
            'source_crs': 'EPSG:4674',
            'source_manifest': manifest,
            'processed_at': datetime.now(timezone.utc).isoformat(),
            'source_sector_count': source_count,
            'municipality_count': len(grouped),
            'unassigned_sector_count': skipped,
            'provenance': 'Arquivo fornecido pelo usuário; instituição, versão e licença da base precisam de confirmação.',
        },
        'municipalities': grouped,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=output.parent, delete=False, suffix='.tmp') as file:
            temporary = Path(file.name)
            json.dump(data, file, ensure_ascii=False, separators=(',', ':'))
        os.replace(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return data['metadata']


def main() -> None:
    parser = argparse.ArgumentParser(description='Preparar resumos municipais da base local de setores de risco.')
    parser.add_argument('--source', type=Path, default=ROOT / 'Dados Geo clima' / 'risco.gdb')
    parser.add_argument('--output', type=Path, default=ROOT / 'data' / 'processed' / RISK_SUMMARY)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.output), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
