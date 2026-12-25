# Projeções climáticas exploratórias

## O que foi integrado

A ficha municipal consulta automaticamente ao abrir e ao mudar o período a temperatura média anual (BIO1) e a precipitação anual (BIO12) da referência WorldClim 2.1 de **1970–2000**, comparando-as com projeções WorldClim derivadas de **CMIP6, modelo ACCESS-CM2, cenário SSP2-4.5, períodos 2041–2060 ou 2061–2080**. O ano de 2076, cerca de 50 anos após 2026, está dentro do último período; os valores são médias do período, não uma previsão específica para 2076. A variação é a diferença aritmética entre as duas estimativas, e não uma tendência observada.

Os arquivos são globais, em EPSG:4326, resolução de 10 minutos de arco (1/6 de grau, cerca de 18,5 km na direção norte–sul; a dimensão leste–oeste varia com a latitude). A projeção fornecida pelo WorldClim foi reduzida de escala e calibrada com WorldClim 2.1 como referência. Maior resolução de grade não equivale à mesma precisão local. O sistema verifica CRS, resolução, grade, bandas, escala, valores ausentes e assinaturas SHA-256 dos arquivos específicos verificados, calculadas localmente após o download. Essas assinaturas identificam a versão testada, mas não são assinaturas publicadas pelo fornecedor. Uma mudança legítima nos arquivos exigirá nova verificação antes de atualizá-las.

A amostragem usa **um ponto interior da geometria municipal IBGE 2025**, transformado para WGS84, e a célula que contém esse ponto. Não é média da área municipal nem necessariamente representa a sede ou a população. Um município sem célula válida retorna indisponível; não se substitui ausência por zero. O período histórico, com 31 anos, não representa necessariamente o clima atual e não tem a mesma duração dos 20 anos da projeção. Precipitação expressa em mm/ano é uma média climatológica anual, não o total de um ano específico.

**Limitações:** um único modelo e cenário não expressa a faixa de incerteza entre modelos; não indica probabilidade, extremos, risco, condições de bairro ou projeção de inundações. O produto não é previsão meteorológica. A busca de cidades candidatas descrita abaixo é experimental e não reproduz o método de Fitzpatrick e Dunn.

## Alertas e possíveis medidas

A legenda de cores é ilustrativa e não atribui nível de risco a nenhum município. Amarelo, laranja e vermelho seguem os nomes das categorias do INMET; verde não significa segurança. O app não está integrado a avisos em tempo real e direciona ao [portal oficial de avisos](https://avisos.inmet.gov.br/). Alertas de emergência não podem ser inferidos das médias climáticas futuras.

As opções de arborização, drenagem sustentável, proteção de matas ciliares e preparação comunitária são ideias gerais, não uma avaliação local, nem demonstram declínio ambiental. Sua priorização depende de dados de calor e cobertura de copas, hidrografia e inundação vetoriais, solo com referência espacial confirmada, condições sociais e inspeção de campo. A camada local de vegetação é apenas visual e tem metadados pendentes. Não se deve inferir inundação ou rede viária a partir dos KMZ que contêm imagens.

## Licença e uso responsável

O [WorldClim informa](https://www.worldclim.org/about.html) que seus dados são gratuitos para uso acadêmico e outros usos não comerciais; **redistribuição ou uso comercial exige autorização prévia**. Avalie as condições aplicáveis antes de disponibilizar dados ou resultados em uma aplicação pública ou comercial; procure `info@worldclim.org` em caso de dúvida. A licença de cada modelo CMIP6 também deve ser conferida. Os rasters baixados não são incluídos no Git, na imagem Docker ou no pacote Verdent. A consulta é somente leitura e não baixa arquivos automaticamente.

## Como obter os arquivos manualmente

1. Baixe o [arquivo histórico de variáveis bioclimáticas, 10 minutos](https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_bio.zip) a partir da [página WorldClim 2.1](https://www.worldclim.org/data/worldclim21.html). Extraia `wc2.1_10m_bio_1.tif`, `wc2.1_10m_bio_12.tif` e, para a busca exploratória de análogos, também os TIFFs BIO10, BIO11, BIO16 e BIO17, para `data/raw/worldclim/`.
2. Baixe os GeoTIFFs ACCESS-CM2, SSP245 para [2041–2060](https://geodata.ucdavis.edu/cmip6/10m/ACCESS-CM2/ssp245/wc2.1_10m_bioc_ACCESS-CM2_ssp245_2041-2060.tif) e [2061–2080](https://geodata.ucdavis.edu/cmip6/10m/ACCESS-CM2/ssp245/wc2.1_10m_bioc_ACCESS-CM2_ssp245_2061-2080.tif), listados no [catálogo oficial de 10 minutos](https://www.worldclim.org/data/cmip6/cmip6_clim10m.html), e coloque-os na mesma pasta sem alterar os nomes. Cada período funciona independentemente se seu próprio raster estiver disponível.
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
- [NASA NEX-GDDP-CMIP6](https://www.nccs.nasa.gov/data-collections/nex-gddp-cmip6): cobertura global incluindo o Brasil, resolução de 0,25°, dados diários históricos e futuros, úteis para estudar extremos com metodologia própria. O volume total é grande; usar recortes e conferir modelo, calendário, versão, unidades e condições de cada arquivo. A nota técnica da versão 1 informa CC0 para os produtos NEX desde 2022; confira a licença e citação aplicáveis à versão efetivamente usada. Este conjunto ainda não está integrado.
- Ampliar para vários modelos, cenários e períodos e comparar a dispersão dos resultados; validar a adequação regional e a disponibilidade de dados em municípios costeiros.
- Para analogias, comparar temperatura mínima, máxima e precipitação por estação, com referência, cenários e modelos compatíveis. Quantificar qualidade da correspondência e situações sem análogo, sem confundir proximidade relativa com equivalência climática.

Referências: [WorldClim CMIP6](https://www.worldclim.org/data/cmip6/cmip6climate.html); [variáveis bioclimáticas](https://www.worldclim.org/data/bioclim.html); [Fick e Hijmans, 2017](https://doi.org/10.1002/joc.5086); [Fitzpatrick e Dunn, 2019](https://doi.org/10.1038/s41467-019-08540-3); [nota técnica NASA NEX-GDDP-CMIP6 v2](https://www.nccs.nasa.gov/wp-content/uploads/2025/06/NEX-GDDP-CMIP6-v2-Tech_Note.pdf).
