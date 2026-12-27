# Observatório Inteligente de Vulnerabilidades e Resiliência Climática do Brasil

Primeira versão funcional de uma plataforma científica para consulta territorial, diagnóstico de vulnerabilidade, triagem de soluções baseadas na natureza (SbN), estatística espacial e gestão de coletas oficiais.

**Princípio de integridade:** dados ausentes aparecem como `null` ou “—”, nunca como zero. O sistema não apresenta dados demonstrativos como oficiais nem declara fontes conectadas sem resposta válida.

## O que está funcionando

- Interface React/TypeScript responsiva, navegação móvel e PWA instalável.
- Busca de municípios por nome ou código IBGE, incluindo o Distrito Federal no recorte municipal oficial; a seleção no mapa apresenta um resumo do cenário climático quando os dados estão instalados.
- Mapa MapLibre com os 27 estados e malha municipal carregada somente após seleção da UF.
- Consulta opcional aos dados locais fornecidos: população, área, densidade derivada e recorte visual de vegetação e uso.
- Projeção climática exploratória com NASA NEX-GDDP-CMIP6 para João Monlevade e Belo Horizonte (piloto SSP2-4.5, 2041–2060), além do modelo WorldClim local quando instalado; dados, métodos e limitações em [Projeções climáticas](docs/PROJECOES_CLIMATICAS.md).
- Resumos dos setores de risco do arquivo local, quando preparados; cobertura parcial e limitações em [Dados locais](docs/DADOS_LOCAIS.md).
- Fichas territoriais rastreáveis, comparação de até quatro municípios e comparação da composição territorial dos estados.
- FastAPI com paginação, compressão, cache HTTP e fallback explícito quando o PostGIS não está configurado.
- Migração PostgreSQL/PostGIS com índices espaciais, histórico de indicadores, fontes, coletas, eventos, estações, SbN e versões metodológicas.
- Conector IBGE real para localidades e malhas GeoJSON, com cache condicional, hash, retries e controle de duplicidade.
- Coletores iniciais INMET, Open-Meteo e NASA POWER, com produtos, testes e limitações em [Integrações meteorológicas](docs/INTEGRACOES_METEOROLOGICAS.md). ANA, INPE, MapBiomas, CEMADEN e SGB mantêm estruturas com integração específica pendente.
- Normalização min-max, índice composto de quatro dimensões e análise determinística de sensibilidade.
- Motor de triagem SbN explicável e motor Moran Global/LISA com `libpysal`/`esda`, semente, permutações e Benjamini-Hochberg.
- API de Moran/LISA que só calcula uma combinação exata de UF, indicador, ano e versão metodológica persistida; parâmetros e resultados são gravados no banco.
- Exportações CSV e GeoJSON reais; PDF municipal somente quando há indicadores persistidos.
- Central administrativa protegida por Bearer token, sem armazenar o token no navegador.

## Limites desta versão

- Busca experimental de cidades candidatas a análogos climáticos com variáveis sazonais, sem validação independente nem limiar de qualidade; múltiplos modelos e cenários ainda não estão integrados. O piloto climático não estima extremos ou risco.
- A previsão/estações INMET e os produtos de Open-Meteo e NASA POWER foram implementados em caráter inicial; somente Open-Meteo e NASA POWER responderam à coleta direta neste ambiente. As demais fontes continuam pendentes de validação e integração específica.
- A API de Agregados do IBGE estava indisponível durante a verificação de população; nenhuma população foi preenchida manualmente.
- Sem PostGIS e sem dados persistidos, indicadores, eventos, vulnerabilidade, SbN, Moran/LISA e PDF retornam vazio, 404, 409 ou 503 explicativo.
- O mapa usa GeoJSON oficial simplificado sob demanda. Tiles vetoriais/PMTiles são uma otimização posterior, não uma funcionalidade declarada como pronta.
- O esquema prevê metadados e referências para COG; o armazenamento de rasters nacionais ainda não foi populado.
- Testes em aparelhos físicos de baixo custo e uma instância PostGIS real continuam necessários antes da aceitação operacional nacional.

## Estrutura

```text
frontend/                 React, Vite, Tailwind, MapLibre, Recharts e PWA
backend/
  api/                    Rotas REST e dependências
  connectors/             Coletores independentes e cliente HTTP/cache
  indicators/             Normalização, índice, sensibilidade e SbN
  processing/             Processamento geográfico
  spatial_analysis/       Moran Global, LISA e multiplicidade
database/migrations/      Esquema PostGIS inicial
tests/backend/            Testes de API, conectores e cálculos
data/raw/                 Originais, ignorados pelo Git
data/processed/           Versões processadas, ignoradas pelo Git
storage/rasters/          COGs locais/volume, ignorados pelo Git
storage/backups/          Backups locais, ignorados pelo Git
docker/                   Extensões de implantação
docs/                     Arquitetura, fontes e verificação
```

## Execução local sem Docker

Requisitos: Python 3.12+, Node.js 22+ e acesso à internet para o IBGE.

### 1. Backend

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt
python -m backend.main
```

O backend abre em `http://localhost:8000`. Sem `APP_DATABASE_URL`, somente os recursos com fallback oficial do IBGE ficam disponíveis; dependências de banco retornam 503.

### 2. Frontend em desenvolvimento

Em outro terminal:

```powershell
npm ci
npm run dev
```

Abra `http://localhost:5173`. O Vite encaminha `/api` e `/health` para a porta 8000.

### 3. Mesma origem em produção

```powershell
npm run build
$env:APP_ENVIRONMENT="production"
python -m backend.main
```

O FastAPI serve `frontend/dist` e a API na mesma origem. A porta é controlada por `PORT`.

## PostgreSQL/PostGIS com Docker

1. Copie `.env.example` para `.env`.
2. Substitua senha e token por valores aleatórios longos. Use caracteres hexadecimais para evitar escapes na URL de conexão.
3. Execute:

```bash
docker compose up --build -d
docker compose ps
```

Acesse `http://localhost:8000`. A migração em `database/migrations/001_initial.sql` é executada pelo PostGIS apenas na criação de um volume novo. Alterações futuras devem ser migrações incrementais; não apague volumes de produção para reaplicar o esquema.

Variáveis principais:

| Variável | Finalidade |
|---|---|
| `APP_CACHE_DIR` | Diretório de cache do backend |
| `APP_LOCAL_DATA_DIR` | Pasta opcional de dados locais; padrão `Dados Geo clima` na raiz do projeto |
| `APP_DATABASE_URL` | URL SQLAlchemy `postgresql+psycopg://...` |
| `ADMIN_API_TOKEN` | Protege execução manual e histórico administrativo |
| `APP_CORS_ORIGINS` | Origens separadas por vírgula, sem curinga com credenciais |
| `APP_SCHEDULER_ENABLED` | Liga o agendador em processo; desligado por padrão |
| `APP_SCHEDULER_SOURCES` | Fontes habilitadas no agendador |
| `APP_SCHEDULER_INTERVAL_HOURS_*` | Frequência por conector |
| `APP_*_BASE_URL` / `APP_*_TOKEN` | Endpoint e credencial de cada fonte autorizada |

## Dados locais fornecidos

Quando a pasta `Dados Geo clima` está disponível no servidor, a ficha municipal consulta população estimada de 2026, área da malha de 2025 e densidade derivada. O mapa da ficha permite carregar, sob demanda, um recorte simplificado das classes de vegetação e uso. Os arquivos locais não são automaticamente incorporados a contêineres ou hospedagem e não são importados para o PostGIS. Consulte [dados locais e suas limitações](docs/DADOS_LOCAIS.md) antes de utilizar os resultados.

## Central de dados

A listagem pública de fontes não exige login. Para coletar ou consultar o histórico, informe o token administrativo na tela. Também é possível usar a API:

```bash
curl -X POST http://localhost:8000/api/v1/admin/collections/ibge/run \
  -H "Authorization: Bearer SEU_TOKEN"
```

Sem banco, uma coleta IBGE pode consultar a fonte e o cache, mas a resposta informa `persisted: false`. Não há mensagem de persistência simulada. O agendador em processo é adequado a uma única instância; implantações com múltiplas réplicas devem usar um agendador externo com trava distribuída.

## Testes

```bash
npm run typecheck
npm test
npm run build
python -m pytest tests/backend -q
python -m compileall -q backend
npm audit
```

Para geoprocessamento adicional:

```bash
python -m pip install -r backend/requirements-geospatial.txt
```

O Dockerfile inclui GDAL CLI, Rasterio pode ser instalado com wheels e os bindings `osgeo` devem corresponder à versão do GDAL do sistema operacional.

## Backup e restauração

Com o Compose em execução:

```bash
docker compose exec -T db pg_dump -U geoclima -d geoclima -Fc > storage/backups/geoclima.dump
docker compose exec -T db pg_restore -U geoclima -d geoclima --clean --if-exists < storage/backups/geoclima.dump
```

Teste a restauração em ambiente separado antes de usar em produção. Faça backup também dos volumes de rasters e originais. Não versione dumps, credenciais ou arquivos brutos com dados sensíveis.

## Publicação

`.verdentc.json` define o perfil fullstack; o `Dockerfile` define o build do frontend, a instalação do backend e a execução por `PORT`. Configure segredos no ambiente de hospedagem, nunca no frontend ou no Git. Para uma implantação pública completa, providencie PostgreSQL/PostGIS gerenciado ou o Compose, HTTPS, política de backup e um proxy com limites de taxa.

A documentação técnica está em [docs/ARQUITETURA.md](docs/ARQUITETURA.md), o estado das fontes em [docs/FONTES.md](docs/FONTES.md), os dados fornecidos em [docs/DADOS_LOCAIS.md](docs/DADOS_LOCAIS.md) e os resultados e limites verificados em [docs/VERIFICACAO.md](docs/VERIFICACAO.md).
