# Projeções climáticas exploratórias

## Piloto público NASA

A ficha e o resumo do mapa usam o catálogo nacional NASA quando instalado e, caso contrário, recorrem ao piloto **NASA NEX-GDDP-CMIP6 v2.0** para João Monlevade (`3136207`) e Belo Horizonte (`3106200`). Ambos incluem apenas o cenário **SSP2-4.5**, o período futuro **2041–2060** e a referência histórica **1995–2014** simulada por cada modelo. Outros períodos e cenários não estão cobertos. Os cálculos WorldClim descritos abaixo permanecem disponíveis quando seus arquivos estiverem instalados e não houver resultado NASA para o município.

São usados três modelos, ACCESS-CM2, MIROC6 e MPI-ESM1-2-HR, membro `r1i1p1f1`, extraídos do [catálogo oficial NASA](https://ds.nccs.nasa.gov/thredds/catalog/AMES/NEX/GDDP-CMIP6/catalog.html). O [registro público](https://registry.opendata.aws/nex-gddp-cmip6/) identifica o conjunto como CC0. A referência histórica é **simulada**, não é observação meteorológica; o piloto não representa o clima atual, não estima ENSO, eventos extremos, riscos, probabilidades ou a aparência futura da cidade. Não há validação independente com estações locais nem revisão por especialistas.

Para cada município é usada a célula de 0,25° mais próxima do ponto interior derivado da malha IBGE 2025; o resultado não é a média espacial do município. A temperatura diária `tas` em Kelvin é convertida para °C, calculada a média de cada ano e depois a média dos 20 anos. A precipitação diária `pr` em kg/m²/s é multiplicada por 86.400 para obter mm/dia, somada por ano e depois calculada a média dos 20 totais anuais. O conjunto NASA pode conter dias interpolados ou repetidos para padronização de calendários; não tratá-los como observações. As diferenças de cada modelo usam sua própria simulação histórica. Os cartões agregados são médias aritméticas dos três modelos com pesos iguais, não a previsão mais provável nem um intervalo de confiança.

Os 240 recortes NetCDF anuais são obtidos via serviço oficial NASA THREDDS com uma caixa geográfica que cobre os dois pontos, validados quanto a unidade, dimensões, dias, valores ausentes e célula correspondente. As assinaturas SHA-256 registradas no catálogo identificam os **recortes recebidos**, não são assinaturas oficiais dos arquivos globais. O catálogo registra endereço de origem, data de coleta e versão. Os dados são calculados localmente e o catálogo resumido é incluído na aplicação; não são feitas centenas de consultas à NASA a cada visitante. A expansão exige nova coleta, validação, revisão de cobertura e cuidado com recursos do serviço.

Para reproduzir o piloto, com Python e as dependências do backend instaladas:

```sh
python -m backend.processing.prepare_nasa_projection_pilot --workers 4
```

Os recortes são guardados em cache temporário local; o comando só publica um catálogo quando todos os arquivos forem conferidos. O endpoint é `GET /api/v1/climate/municipalities/{codigo_ibge}/nasa-projection`; um município sem projeção válida retorna indisponível, não valores de uma cidade vizinha.

## Expansão nacional NASA

A coleta nacional foi concluída. Dos 5.571 territórios do catálogo IBGE 2025, 5.560 têm resultados que passaram pelos filtros técnicos e 11 estão indisponíveis. A expansão usa os mesmos três modelos, períodos e cenário do piloto e mantém a célula mais próxima do ponto municipal, não a média de sua área. Pontos que não passam pelos filtros em qualquer mês ou modelo são listados como indisponíveis; não são preenchidos com zero nem por municípios vizinhos.

A cobertura exibida no painel é calculada diretamente do catálogo disponível por `GET /api/v1/climate/nasa-projection/coverage`, independentemente do banco de indicadores. Um território só conta como disponível quando possui os três modelos e valores numéricos completos; registros inválidos e os territórios listados como indisponíveis são contabilizados separadamente. O total é informado apenas no catálogo nacional; no piloto, a cobertura nacional permanece desconhecida. O número se refere somente a projeções NASA, não a observações, eventos ou índices de vulnerabilidade.

Os 11 territórios apresentam, em pelo menos um dia simulado, precipitação acima do limite conservador de 864 mm/dia usado neste processamento. Uma verificação independente de três casos confirmou esses valores nos recortes originais; eles não devem ser tratados automaticamente como observações nem descartados como erro da fonte. Sua interpretação e o limite adotado requerem revisão especializada antes de ampliar a cobertura. Códigos IBGE: 1718501, 1720937, 2205607, 2909406, 3111150, 3152131, 3170479, 5200803, 5207907, 5209903 e 5220686.

Para preparar o catálogo nacional, execute `python -m backend.processing.prepare_nasa_projection_national --workers 2`. São 2.880 recortes mensais nacionais, com cache retomável em `data/processed/nasa_national/`; o processo pode ser demorado e consome tráfego de rede considerável. O cache contém somas mensais e metadados, não os arquivos NetCDF originais, e sua integridade é verificada antes do reuso. Cada recorte é validado por unidade, calendário, coordenadas e valores válidos, e os SHA-256 identificam os recortes recebidos, não assinaturas oficiais da NASA.

O catálogo é gerado em `data/processed/nasa_projection_national.json` após todos os recortes serem coletados e verificados. A conferência técnica verificou a cobertura, os três modelos, as coordenadas e os valores finitos, além de comparar todos os resultados das duas cidades-piloto e 15 extrações anuais independentes em cinco regiões. Essas conferências não constituem validação científica: a comparação com observações e a revisão por especialistas continuam pendentes. Até sua conclusão, os resultados devem ser tratados exclusivamente como exploratórios, não como previsões, alertas ou base única para decisões. O catálogo pode ser instalado em `backend/data/nasa_projection_national.json`; sem ele, a aplicação mantém o piloto de duas cidades.

## Modelo local WorldClim

## O que foi integrado

A ficha municipal consulta automaticamente, ao abrir ou ao mudar período e cenário, a temperatura média anual (BIO1) e a precipitação anual (BIO12) da referência WorldClim 2.1 de **1970–2000**, comparando-as com projeções WorldClim/CMIP6 de **três modelos — ACCESS-CM2, MIROC6 e MPI-ESM1-2-HR — nos cenários SSP1-2.6 e SSP2-4.5 e nos períodos 2021–2040, 2041–2060 e 2061–2080**. Na interface, os períodos são identificados como curto, médio e longo prazo, respectivamente; são rótulos de navegação, não previsão meteorológica. O final do século (2081–2100) não está integrado. O seletor de cidades candidatas é independente do seletor de projeção e continua usando apenas ACCESS-CM2/SSP2-4.5. Os valores são médias de períodos, nunca previsão para um dia ou ano específico.

Os arquivos são globais, em EPSG:4326, resolução de 10 minutos de arco (1/6 de grau, cerca de 18,5 km na direção norte–sul; a dimensão leste–oeste varia com a latitude). A projeção fornecida pelo WorldClim foi reduzida de escala e calibrada com WorldClim 2.1 como referência. Maior resolução de grade não equivale à mesma precisão local. O sistema verifica CRS, resolução, grade, bandas, escala, valores ausentes e assinaturas SHA-256 dos arquivos específicos verificados, calculadas localmente após o download. Essas assinaturas identificam a versão testada, mas não são assinaturas publicadas pelo fornecedor. Uma mudança legítima nos arquivos exigirá nova verificação antes de atualizá-las.

A amostragem usa **um ponto interior da geometria municipal IBGE 2025**, transformado para WGS84, e a célula que contém esse ponto. Não é média da área municipal nem necessariamente representa a sede ou a população. Um município sem célula válida retorna indisponível; não se substitui ausência por zero. O período histórico, com 31 anos, não representa necessariamente o clima atual e não tem a mesma duração dos 20 anos da projeção. Precipitação expressa em mm/ano é uma média climatológica anual, não o total de um ano específico.

**Incerteza e limitações:** a interface mostra os três resultados individualmente, a faixa mínimo–máximo e se todos indicam aumento, redução ou sinais divergentes. Todos os modelos têm o mesmo peso. A faixa **não é intervalo de confiança, distribuição de probabilidades nem prova de que o valor verdadeiro esteja nela**. Três modelos e dois cenários não representam toda a incerteza do CMIP6. O SSP1-2.6 representa emissões mais baixas e o SSP2-4.5, emissões intermediárias; nenhum é previsão garantida das emissões. O cartão do ACCESS-CM2 é apenas o detalhe desse modelo, não uma média do conjunto. As variações são diferenças aritméticas entre futuro e referência, não tendências observadas. Não indicam probabilidade, extremos, risco, condições de bairro ou inundações. A busca de cidades candidatas descrita abaixo é experimental e não reproduz o método de Fitzpatrick e Dunn.

**Rastreabilidade:** a metodologia atual é `geoclima-clima-v2`. Cada resposta expõe a origem, o arquivo, a data de modificação na fonte, a data da cópia local e o SHA-256. Os arquivos históricos são do pacote oficial com `Last-Modified` de 10/09/2019; os arquivos futuros verificados, de 10/05/2023. Esses são metadados da fonte, não necessariamente a data de publicação do modelo ou a data de uma revisão científica. Os 18 arquivos futuros foram obtidos do catálogo oficial e conferidos por integridade e grade. Ausência de qualquer arquivo necessário torna a comparação indisponível; não se preenche um modelo ausente por zero ou estimativa.

**Validação:** a conferência de arquivos e cálculos e o piloto técnico de Belo Horizonte não constituem validação científica. A conciliação com observações recentes, a avaliação por especialistas e a vistoria de campo continuam pendentes. O registro e os resultados do piloto estão em `docs/VALIDACAO_PILOTO.md`.

## Alertas e possíveis medidas

A legenda de cores é ilustrativa e não atribui nível de risco a nenhum município. Amarelo, laranja e vermelho seguem os nomes das categorias do INMET; verde não significa segurança. O app não está integrado a avisos em tempo real e direciona ao [portal oficial de avisos](https://avisos.inmet.gov.br/). Alertas de emergência não podem ser inferidos das médias climáticas futuras.

As opções de arborização, drenagem sustentável, proteção de matas ciliares e preparação comunitária são ideias gerais, não uma avaliação local, nem demonstram declínio ambiental. Sua priorização depende de dados de calor e cobertura de copas, hidrografia e inundação vetoriais, solo com referência espacial confirmada, condições sociais e inspeção de campo. A camada local de vegetação é apenas visual e tem metadados pendentes. Não se deve inferir inundação ou rede viária a partir dos KMZ que contêm imagens.

## Licença e uso responsável

O [WorldClim informa](https://www.worldclim.org/about.html) que seus dados são gratuitos para uso acadêmico e outros usos não comerciais; **redistribuição ou uso comercial exige autorização prévia**. Avalie as condições aplicáveis antes de disponibilizar dados ou resultados em uma aplicação pública ou comercial; procure `info@worldclim.org` em caso de dúvida. A licença de cada modelo CMIP6 também deve ser conferida. Os rasters baixados não são incluídos no Git, na imagem Docker ou no pacote Verdent. A consulta é somente leitura e não baixa arquivos automaticamente.

## Como obter os arquivos manualmente

1. Baixe o [arquivo histórico de variáveis bioclimáticas, 10 minutos](https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_bio.zip) a partir da [página WorldClim 2.1](https://www.worldclim.org/data/worldclim21.html). Extraia `wc2.1_10m_bio_1.tif`, `wc2.1_10m_bio_12.tif` e, para a busca exploratória de análogos, também os TIFFs BIO10, BIO11, BIO16 e BIO17, para `data/raw/worldclim/`.
2. No [catálogo oficial de 10 minutos](https://www.worldclim.org/data/cmip6/cmip6_clim10m.html), baixe os arquivos `wc2.1_10m_bioc_{modelo}_{cenário}_{período}.tif` para os modelos ACCESS-CM2, MIROC6 e MPI-ESM1-2-HR, os cenários ssp126 e ssp245 e os períodos 2021-2040, 2041-2060 e 2061-2080. São 18 arquivos, de aproximadamente 33 MiB cada, além do ZIP histórico. Mantenha os nomes e coloque-os na mesma pasta. As combinações são independentes: uma consulta só usa os três arquivos do cenário e período escolhidos, e falha explicitamente se algum estiver ausente.
3. Instale as dependências de `backend/requirements.txt`, incluindo Rasterio. Mantenha a malha municipal local completa, inclusive `.prj`, em `Dados Geo clima/BR_Municipios_2025/`. Reinicie o backend e abra a ficha municipal: a consulta é automática; escolha o período desejado.
4. Opcionalmente, configure `APP_CLIMATE_DATA_DIR` com o caminho absoluto da pasta dos rasters e `APP_LOCAL_DATA_DIR` com a pasta que contém a malha municipal. Em Docker, monte ambas como volumes somente leitura e aponte as variáveis para os caminhos internos; arquivos locais não entram na imagem automaticamente.

Os downloads feitos para o primeiro teste foram de aproximadamente 48 MiB para o ZIP histórico e 33 MiB para cada raster futuro. Instalações novas ou publicadas não os recebem automaticamente. O acesso à fonte e sua disponibilidade podem mudar. O ZIP verificado teve SHA-256 `00513224583665ec0f2f955a4ec252730c4deb2004cce9e793492a3f26df4dcf`; os hashes dos TIFFs usados estão em `backend/processing/climate_projection.py`.

## Cidades candidatas a análogo climático

A busca experimental compara a projeção futura do ponto municipal com a climatologia histórica 1970–2000 de outros municípios brasileiros, não com observações atuais. Usa quatro variáveis: BIO10 (temperatura do trimestre mais quente), BIO11 (mais frio), BIO16 (precipitação do trimestre mais chuvoso) e BIO17 (mais seco). Cada variável tem o mesmo peso; trimestres de variáveis diferentes podem ocorrer em meses distintos. A diferença entre a projeção e cada candidato é dividida pelo desvio-padrão populacional da variável entre os pontos municipais históricos válidos. A distância é a raiz da média dos quadrados das quatro diferenças padronizadas. Os três menores valores são apresentados, excluindo o município consultado e resolvendo empates pelo código IBGE. Não há ajuste para correlações; algumas variáveis podem reforçar aspectos semelhantes do clima.

A lista é um **ranking relativo, não uma garantia de semelhança**: não há limiar de qualidade validado, e o candidato mais próximo ainda pode ser inadequado. A grade de 10 minutos pode atribuir a mesma célula a vários municípios; a amostra não representa a média municipal nem necessariamente a sede. A busca cobre apenas municípios presentes na malha local, usa um modelo e um cenário e não reproduz a metodologia de Fitzpatrick e Dunn. É necessária validação independente, teste de sensibilidade, comparação de variáveis sazonais mais completas, avaliação de ausência de análogo e análise de múltiplos modelos antes de qualquer conclusão.

Para preparar o catálogo após instalar os arquivos históricos e a malha local:

```sh
python -m backend.processing.prepare_climate_analog
```

O resultado é gravado em `data/processed/climate_analog/catalog.json`; `APP_PROCESSED_DATA_DIR` configura o diretório pai usado pelo servidor. O comando aceita `--local-root`, `--climate-root` e `--output`. Os hashes dos rasters são verificados, a malha é identificada por tamanho/data e o catálogo deve ser refeito se ela mudar. O primeiro processamento desta instalação amostrou 5.571 territórios de nível municipal, incluindo o Distrito Federal e Fernando de Noronha, e não encontrou pontos sem amostra; duas áreas operacionais das lagoas Mirim e dos Patos foram excluídas por não serem municípios. Arquivos processados não são incluídos automaticamente no Git, Docker ou pacote de publicação; confirme também as condições de redistribuição WorldClim. Endpoint: `GET /api/v1/climate/municipalities/{codigo_ibge}/analogs?period=2061-2080`.

## Contexto visual de precipitação

A ficha oferece, sob demanda, uma imagem regional diária [IMERG da NASA GIBS](https://raw.githubusercontent.com/nasa-gibs/worldview/main/config/default/common/config/metadata/layers/multi-mission/imerg/IMERG_Precipitation_Rate.md), centrada no ponto interior municipal, com data escolhida. A imagem é estimativa de taxa de precipitação em mm/h, com grade de aproximadamente 0,1°, não estação, acumulado diário, previsão nem alerta. A fonte pode ter atraso, falha ou ausência em determinada data; uma imagem transparente não demonstra que não choveu. A interface liga ao NASA Worldview para legenda e ao INMET para avisos oficiais. A chamada é direta do navegador à NASA e exige internet; não são extraídos valores numéricos nem estabelecida uma condição atual do município.

## Outras fontes e próximos passos

- Para apresentar as condições atuais em valores numéricos, integrar e validar observações recentes de estações meteorológicas, incluindo fonte, período, localização, cobertura e tratamento de falhas. A imagem regional de satélite não substitui essa integração; a referência de 1970–2000 permanece histórica.
- [NASA NEX-GDDP-CMIP6](https://www.nccs.nasa.gov/data-collections/nex-gddp-cmip6): o catálogo nacional exploratório está integrado conforme descrito acima; validação independente, outros cenários e períodos permanecem pendentes.
- Ampliar para vários modelos, cenários e períodos e comparar a dispersão dos resultados; validar a adequação regional e a disponibilidade de dados em municípios costeiros.
- Para analogias, comparar temperatura mínima, máxima e precipitação por estação, com referência, cenários e modelos compatíveis. Quantificar qualidade da correspondência e situações sem análogo, sem confundir proximidade relativa com equivalência climática.

Referências: [WorldClim CMIP6](https://www.worldclim.org/data/cmip6/cmip6climate.html); [variáveis bioclimáticas](https://www.worldclim.org/data/bioclim.html); [Fick e Hijmans, 2017](https://doi.org/10.1002/joc.5086); [Fitzpatrick e Dunn, 2019](https://doi.org/10.1038/s41467-019-08540-3); [nota técnica NASA NEX-GDDP-CMIP6 v2](https://www.nccs.nasa.gov/wp-content/uploads/2025/06/NEX-GDDP-CMIP6-v2-Tech_Note.pdf).
