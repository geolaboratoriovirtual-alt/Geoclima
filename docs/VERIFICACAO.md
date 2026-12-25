# Verificação da primeira versão

## Resultados executados

| Verificação | Resultado |
|---|---|
| `python -m pytest tests/backend -q` | 28 testes aprovados, incluindo APIs, conector IBGE, indicadores e estatística espacial |
| `npm test` | 3 testes aprovados para compatibilidade e lacunas das séries históricas |
| `npm run typecheck` | TypeScript aprovado sem erros |
| `npm run build` | Build de produção concluído |
| `python -m compileall -q backend` | Compilação dos módulos Python concluída |
| `npm audit` | Nenhuma vulnerabilidade reportada no estado verificado das dependências |
| `python tests/e2e_smoke.py` | Fluxo funcional aprovado no Microsoft Edge automatizado |

A regressão final do backend foi repetida após a correção do fallback de arquivos estáticos: **28 testes aprovados**.

## Fluxo verificado no navegador

O smoke test usa o frontend de produção servido pelo FastAPI em `http://127.0.0.1:8000`, Microsoft Edge e WebGL por software. Foram verificados:

- carregamento dos 27 estados e do total de 5.571 registros territoriais de nível municipal, incluindo o Distrito Federal;
- seleção de São Paulo e carregamento sob demanda da malha municipal oficial;
- clique no mapa e abertura da ficha do município `3507506`;
- busca pelo código `3550308` e abertura da ficha de São Paulo;
- renderização das sete rotas exercitadas pelo teste;
- viewport móvel de 390 × 844 pixels sem overflow horizontal;
- proteção da coleta administrativa sem token;
- ausência de erros JavaScript não tratados durante o fluxo.

Para repeti-lo, instale `playwright`, mantenha o backend de produção ativo na porta 8000 e execute `python tests/e2e_smoke.py`. O teste requer o canal Microsoft Edge disponível no ambiente.

## Integração oficial observada

O conector real do IBGE respondeu com 5 regiões, 27 estados e 5.571 registros territoriais de nível municipal, totalizando 5.603 registros recebidos. As malhas territoriais e os identificadores IBGE foram usados no mapa e nas fichas.

A coleta consultou a fonte com sucesso, mas informou zero registros persistidos porque não havia banco configurado. A consulta de população à API de Agregados do IBGE não obteve resposta válida durante a verificação; nenhum valor foi inferido ou preenchido manualmente.

## Atualização: arquivos locais fornecidos

A integração local foi verificada com a planilha de população, a malha municipal e a camada de vegetação fornecidas. Para São Paulo, o recorte visual retornou 71 feições, sem truncamento ou geometria inválida no resultado; a nota da planilha também foi verificada para um município que a contém. A regressão atual passou com 34 testes backend, incluindo seis testes da integração local. O frontend passou nos três testes existentes e na checagem TypeScript.

Um fluxo automatizado no Microsoft Edge verificou a ficha de São Paulo, a ativação da camada visual, a comparação com o Rio de Janeiro e viewport móvel de 390 × 844 pixels, sem overflow horizontal nem erro JavaScript não tratado. O teste usa WebGL por software e não substitui testes em dispositivos físicos. Para repeti-lo, instale `playwright`, execute o backend de produção com os arquivos locais e rode `python tests/e2e_local_data.py`; por padrão usa a porta 8000, configurável por `GEOCLIMA_E2E_URL`. As limitações e os arquivos que não podem ser utilizados analiticamente estão em [DADOS_LOCAIS.md](DADOS_LOCAIS.md).

## Atualização: piloto WorldClim/CMIP6

Foram baixados da fonte WorldClim o histórico bioclimático de 10 minutos e o raster ACCESS-CM2 SSP245 de 2041–2060. Os arquivos reais foram abertos, sua grade e bandas verificadas, e a consulta de São Paulo produziu valores para a célula do ponto representativo. Quatro testes adicionais verificaram bandas, período, ausência de dados, assinatura e grade incompatível. A suíte completa passou com 38 testes backend; os três testes de frontend e o build passaram. A consulta foi verificada no Microsoft Edge em desktop e viewport móvel de 390 × 844, sem overflow horizontal nem erros JavaScript não tratados. Isso não substitui teste em aparelho físico nem validação climatológica independente. Limitações, licença e instruções estão em [PROJECOES_CLIMATICAS.md](PROJECOES_CLIMATICAS.md).

## Atualização: cenário de longo prazo e tela principal

O raster WorldClim ACCESS-CM2 SSP2-4.5 de 2061–2080 foi baixado da fonte, conferido quanto à grade, bandas e assinatura e testado com a consulta real de Belo Horizonte. A seleção dos dois períodos, busca, mapa, orientações e estado não consultado dos alertas foram verificados no Edge em desktop e viewport móvel de 390 × 844, sem overflow ou exceções JavaScript. A suíte passou com 39 testes backend e três testes frontend; o build também passou. A visualização em celular físico e a validação climatológica independente permanecem pendentes. As cores de alerta são apenas uma legenda ilustrativa, não uma integração operacional.

## Atualização: apresentação e consulta automática

A abertura da ficha de Belo Horizonte e a troca dos dois períodos consultaram automaticamente os dados reais no Edge em desktop e viewport móvel de 390 × 844. Foram verificados o resumo do cenário, os avisos de limitação, as referências e a ausência de overflow e erros JavaScript. Uma falha de API simulada também exibiu o erro e permitiu uma nova tentativa bem-sucedida. A suíte passou com 39 testes backend e três frontend; o build passou com aviso de tamanho do pacote do mapa. A verificação móvel continua sendo emulação, não teste em aparelho físico.

## Atualização: mapa e resumo climático

A seleção de Belo Horizonte pela busca apresentou o contorno no mapa e o resumo da projeção de 2061–2080, com acesso à ficha municipal. O fluxo foi verificado no Edge em desktop e viewport móvel de 390 × 844, sem overflow ou erros JavaScript. O build passou com aviso de tamanho do pacote do mapa, junto de 39 testes backend e três testes frontend. Não houve teste em aparelho físico nem implantação remota.

## Atualização: solos SBCS locais

A camada `SHAPE.sigeo.solos.de.acordo.SBCS/solos sbcs ibge.shp` foi processada para a ficha municipal. O endpoint local retorna geometria recortada e simplificada, mais composição percentual por ordem, calculada com área reprojetada a EPSG:5880; para Belo Horizonte, o recorte produziu 5 feições e composição de Argissolos (56,8%), Latossolos (36,0%) e Cambissolos (7,2%). A atribuição de coordenadas é inferida por limites e origem do arquivo, pois o `.prj` não foi fornecido; escala/licença também permanecem sem confirmação. O solo contextualiza a leitura da projeção climática, mas não modifica os valores projetados nem entra em índice de vulnerabilidade.

A suíte backend passou com 44 testes e os três testes frontend passaram; `npm run build` (incluindo typecheck) passou. O e2e no Edge confirmou o painel e a ativação da camada em desktop e em viewport móvel 390 × 844, sem overflow móvel ou erros JavaScript. A composição e o desenho permanecem preliminares; é recomendável obter o `.prj` ou metadados oficiais e confirmar escala/licença antes de uso científico conclusivo ou publicação.

## Atualização: setores de risco, satélite e candidatos climáticos

O resumo da cópia local `risco.gdb` processou 17.918 setores e 1.599 códigos municipais, sem códigos ausentes. A consulta real de Belo Horizonte retornou ausência de setores cadastrados na cópia, não ausência de risco; Tramandaí retornou três setores de inundação, com datas em 13/03/2024. A origem completa, licença e atualidade da base não foram confirmadas.

O catálogo climático amostrou 5.571 territórios de nível municipal, incluindo Distrito Federal e Fernando de Noronha; excluiu duas áreas operacionais não municipais. A consulta de Belo Horizonte para 2061–2080 foi executada com rasters reais, retornando candidatos e distâncias. O ranking de quatro variáveis é exploratório e não tem limiar nem validação científica independente; não descreve o clima atual dos candidatos.

Foram aprovados 48 testes backend e três frontend, compilação Python e build de produção; permanece o aviso de tamanho do pacote do mapa. O Microsoft Edge automatizado verificou em desktop e em viewport móvel 390 × 844 os dois estados da base de risco, a imagem NASA, seleção de períodos climáticos, candidatos e ausência de overflow ou exceções JavaScript. A resposta de imagem NASA foi carregada no teste, sem validar valores de precipitação. Não houve teste em aparelhos físicos, implantação pública, validação de alertas ou observações numéricas de estações.

## Pendências que impedem declarar aceite operacional completo

- Nenhuma instância PostgreSQL/PostGIS real foi disponibilizada para executar a migração, persistir indicadores e validar PDF, SbN e Moran/LISA de ponta a ponta.
- O Docker não estava disponível no ambiente; Dockerfile e Compose foram escritos, mas suas imagens e contêineres não foram construídos ou executados.
- INMET, ANA, INPE, MapBiomas, CEMADEN e SGB possuem estrutura de conector, porém ainda exigem configuração, autorização quando aplicável, parsers específicos e testes contra as fontes reais.
- O teste móvel foi realizado por emulação de viewport no navegador, não em aparelhos Android/iOS físicos nem sob limitação real de CPU, memória ou rede.
- Tiles vetoriais/PMTiles, testes de carga e avaliação de desempenho em escala nacional continuam pendentes.

Essas pendências permanecem explícitas na interface e na documentação. Ausência de dados não é convertida em zero, e integrações não verificadas não são apresentadas como conectadas.
