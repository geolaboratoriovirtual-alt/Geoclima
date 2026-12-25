# Arquitetura técnica

## Fluxo de dados

1. O conector consulta a instituição oficial com timeout, retries e User-Agent identificável.
2. ETag/Last-Modified e SHA-256 evitam baixar ou reprocessar conteúdo inalterado.
3. O original e os metadados permanecem no cache/volume; registros processados mantêm origem, coleta e versão.
4. O IBGE fornece o identificador territorial de sete dígitos e as geometrias oficiais.
5. O PostGIS conserva `NULL` para ausência, índices B-tree/GiST e histórico por indicador, ano, fonte e metodologia.
6. O backend executa cálculos pesados. O frontend recebe catálogos paginados e geometrias somente da UF selecionada.
7. O PWA armazena código essencial e um conjunto limitado de geometrias selecionadas; não armazena o banco nacional.

## Modelo conceitual

`IV = 0,25A + 0,25E + 0,25S + 0,25(1−CA)`

Ameaça, exposição, sensibilidade e capacidade adaptativa são dimensões distintas. Capacidade adaptativa é complementada para entrar na direção de vulnerabilidade. Normalização usa min-max em `[0,1]`; séries constantes permanecem indefinidas. Qualquer dimensão ausente torna o índice indisponível. Os pesos iguais são uma parametrização inicial explícita, não um consenso científico.

A análise de sensibilidade perturba cada peso em ±10% e renormaliza os demais proporcionalmente. Resultados devem ser versionados antes de comparação territorial.

## Estatística espacial

A rota `POST /api/v1/spatial-analysis/moran` exige UF, código do indicador, ano, versão, contiguidade, permutações e semente. Geometrias e valores são lidos do PostGIS sem preencher ausências.

- Vizinhança Queen ou Rook, padronizada por linha.
- Moran Global por permutação.
- LISA para alta-alta, baixa-baixa e outliers espaciais.
- Correção Benjamini-Hochberg (FDR), α padrão 0,05.
- Ilhas, parâmetros e resultados gravados em `spatial_analysis`.

Ilhas e unidades sem vizinhos exigem interpretação específica. Escala e MAUP devem acompanhar a discussão dos clusters.

## Soluções baseadas na natureza

O motor determinístico de triagem avalia critérios documentados, limiares, escore e ressalvas. Resultados são preliminares: não substituem vistoria, engenharia, análise fundiária, participação comunitária ou licenciamento. Sem camadas municipais persistidas, a API retorna uma lista vazia e a interface não cria escores.

## Endpoints principais

| Método e rota | Uso |
|---|---|
| `GET /health` | Estado do processo e do banco |
| `GET /api/v1/dashboard/summary` | Indicadores disponíveis; ausências preservadas |
| `GET /api/v1/territories/states` | Catálogo oficial de UFs |
| `GET /api/v1/territories/states/summary` | Composição territorial derivada do IBGE |
| `GET /api/v1/territories/municipios` | Busca paginada por UF, nome ou código |
| `GET /api/v1/territories/municipalities/{ibge}` | Ficha territorial e indicadores persistidos |
| `GET /api/v1/territories/states/geojson` | Malha estadual simplificada |
| `GET /api/v1/territories/municipalities/geojson?state=UF` | Malha municipal sob demanda |
| `GET /api/v1/sources` | Estado real/configurado das fontes |
| `GET /api/v1/methodology` | Modelo, pesos, normalização e lacunas |
| `POST /api/v1/spatial-analysis/moran` | Moran/LISA sobre dados persistidos |
| `GET /api/v1/sbn/opportunities/{ibge}` | Triagens persistidas |
| `GET /api/v1/exports/municipalities.csv` | Catálogo/indicadores em CSV |
| `GET /api/v1/exports/municipalities.geojson?state=UF` | Malha GeoJSON |
| `GET /api/v1/exports/municipalities/{ibge}.pdf` | Relatório se houver indicadores |
| `POST /api/v1/admin/collections/{fonte}/run` | Coleta manual autenticada |
| `GET /api/v1/admin/collections` | Logs administrativos autenticados |

## Rasters e desempenho

Rasters devem ficar fora das tabelas relacionais, preferencialmente como Cloud Optimized GeoTIFF em volume ou object storage; o banco mantém metadados e URI. Exemplo de conversão com GDAL:

```bash
gdal_translate entrada.tif saida_cog.tif -of COG -co COMPRESS=DEFLATE -co BIGTIFF=IF_SAFER
```

O frontend usa lazy loading por rota, separação dos pacotes de mapas/gráficos, cache limitado e carregamento sob demanda. A próxima etapa de escala deve publicar PMTiles/tiles vetoriais e limites por zoom, evitando geometrias nacionais detalhadas em celulares.

## Segurança e governança

- Segredos somente em ambiente/gerenciador de segredos.
- Token administrativo com comparação constante; nenhum token é persistido pelo frontend.
- CORS explícito, validação Pydantic e consultas SQL parametrizadas.
- Produção requer HTTPS, proxy com rate limiting, rotação de token, controle de logs e backups testados.
- Dados municipais agregados são prioritários; dados de ocorrências com pessoas ou localização sensível exigem avaliação de LGPD e política de minimização.
