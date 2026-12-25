import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from backend.errors import DataUnavailable

logger = logging.getLogger(__name__)
RISK_SUMMARY = Path('risco/municipal_summary.json')


@lru_cache(maxsize=4)
def _read_summary(path: str, size: int, modified_ns: int) -> dict[str, Any]:
    del size, modified_ns
    with open(path, encoding='utf-8') as file:
        data = json.load(file)
    if data.get('schema_version') != 1 or not isinstance(data.get('municipalities'), dict) or not isinstance(data.get('metadata'), dict):
        raise ValueError('Formato do resumo de setores incompatível.')
    return data


def municipality_risk(processed_root: Path, local_root: Path, ibge_id: str) -> dict[str, Any]:
    path = processed_root / RISK_SUMMARY
    try:
        stat = path.stat()
        data = _read_summary(str(path), stat.st_size, stat.st_mtime_ns)
        metadata = data['metadata']
        record = data['municipalities'].get(ibge_id)
        if record is not None and (not isinstance(record, dict) or not isinstance(record.get('sector_count'), int)):
            raise ValueError('Resumo municipal inválido.')
        source = local_root / 'risco.gdb'
        source_status = 'not_available'
        if source.is_dir():
            current = [{'file': item.name, 'bytes': item.stat().st_size, 'modified_ns': item.stat().st_mtime_ns} for item in sorted(source.iterdir()) if item.is_file() and not item.name.endswith('.lock')]
            source_status = 'unchanged' if current == metadata.get('source_manifest') else 'changed'
        return {
            'source_status': source_status,
            'ibge_id': ibge_id,
            'available': record is not None,
            'record': record,
            'metadata': metadata,
            'notice': 'Setores registrados no arquivo local; cobertura parcial, datas distintas e procedência/licença ainda não confirmadas. A ausência de registros não significa ausência de risco. Não é alerta em tempo real nem classificação do município inteiro.',
        }
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        logger.warning('Resumo local de setores de risco indisponível: %s', exc)
        raise DataUnavailable('Resumo de setores de risco ausente ou inválido. É necessário processar o arquivo risco.gdb; consulte a documentação de dados locais.') from exc
