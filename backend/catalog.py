"""Cadastro declarativo das fontes; configuração ausente não vira conexão bem-sucedida."""

from backend.config import Settings
from backend.connectors.base import SourceDefinition


def source_catalog(settings: Settings) -> dict[str, SourceDefinition]:
    specifications = [
        (
            "ibge",
            "IBGE — Localidades e Malhas Territoriais",
            "Regiões, estados, municípios e geometrias oficiais do IBGE.",
            "https://servicodados.ibge.gov.br/api",
            False,
            "Acesso público, sem credencial.",
        ),
        (
            "inmet",
            "INMET — Dados Meteorológicos",
            "Catálogo de estações automáticas e manuais e previsão municipal oficial.",
            "https://apitempo.inmet.gov.br/",
            False,
            "Acesso público aos endpoints verificados. A previsão usa /previsao/{codigo_ibge}; séries de estações devem respeitar os parâmetros do manual vigente.",
        ),
        (
            "open_meteo",
            "Open-Meteo — Previsão e Reanálise",
            "Previsão de sete dias e arquivo histórico por coordenadas, com valores ausentes preservados.",
            "https://open-meteo.com/",
            False,
            "Acesso público conforme os limites e atribuições do serviço. As consultas usam o ponto interior da malha municipal IBGE.",
        ),
        (
            "nasa_power",
            "NASA POWER — Séries Diárias",
            "Temperatura, precipitação, umidade, vento, pressão e radiação em grade por coordenadas.",
            "https://power.larc.nasa.gov/",
            False,
            "Acesso público à API diária; cada resposta mantém parâmetros, unidades e metadados originais.",
        ),
        (
            "ana",
            "ANA — HidroWeb/SNIRH",
            "Estações e dados hidrológicos da Agência Nacional de Águas e Saneamento Básico.",
            "https://www.snirh.gov.br/hidroweb/",
            True,
            "Obter acesso conforme o procedimento vigente do HidroWeb/SNIRH; configurar APP_ANA_URL e APP_ANA_TOKEN.",
        ),
        (
            "inpe",
            "INPE — Programa Queimadas",
            "Focos de queimadas do Programa Queimadas; nenhum foco é inferido ou gerado localmente.",
            "https://terrabrasilis.dpi.inpe.br/queimadas/",
            True,
            "Solicitar acesso/chave ao Programa Queimadas quando exigido pelo endpoint oficial; configurar APP_INPE_URL e APP_INPE_TOKEN. O cabeçalho pode ser ajustado em APP_CONNECTOR_AUTH.",
        ),
        (
            "mapbiomas",
            "MapBiomas",
            "Cobertura e uso da terra; integração depende de produto e endpoint oficial selecionados.",
            "https://brasil.mapbiomas.org/",
            False,
            "Selecionar um produto oficial, verificar sua licença e condições de acesso e configurar APP_MAPBIOMAS_URL.",
        ),
        (
            "cemaden",
            "CEMADEN",
            "Dados de monitoramento de desastres naturais, mediante acesso ao serviço pertinente.",
            "https://www.cemaden.gov.br/",
            True,
            "Solicitar acesso institucional/credencial aplicável e configurar APP_CEMADEN_URL e APP_CEMADEN_TOKEN.",
        ),
        (
            "sgb",
            "SGB — Serviço Geológico do Brasil",
            "Dados geológicos e geotécnicos; endpoint e procedimento precisam ser confirmados por produto.",
            "https://www.sgb.gov.br/",
            False,
            "Selecionar o serviço oficial do SGB, confirmar seus termos de uso e configurar APP_SGB_URL.",
        ),
    ]
    catalog: dict[str, SourceDefinition] = {}
    for code, name, description, base_url, requires_auth, procedure in specifications:
        auth = settings.connector_auth.get(code, {})
        catalog[code] = SourceDefinition(
            code=code,
            name=name,
            description=description,
            base_url=base_url,
            configured=True if code in {"ibge", "inmet", "open_meteo", "nasa_power"} else bool(settings.source_url(code)),
            requires_authorization=requires_auth,
            authorization_procedure=procedure,
            auth_header=auth.get("header", "Authorization"),
            auth_scheme=auth.get("scheme", "Bearer"),
        )
    return catalog
