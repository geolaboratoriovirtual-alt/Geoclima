# Piloto ENSO — avaliação retrospectiva

## Situação

Piloto de pesquisa, não previsão operacional nem validação científica concluída. Os municípios foram escolhidos para cobrir as cinco grandes regiões: Belém/PA (1501402), Recife/PE (2611606), Belo Horizonte/MG (3106200), Porto Alegre/RS (4314902) e Goiânia/GO (5208707). A seleção por região administrativa não garante representatividade dos diferentes climas do país.

O módulo existente de projeção WorldClim/CMIP6 e a busca de análogos não foram substituídos nem alterados por este piloto. Existe uma estrutura experimental para [processamento municipal por lotes](EXPANSAO_ENSO.md), dependente de rasters mensais que ainda precisam ser obtidos e validados. Não há produto D novo, previsão de cinco anos, cenários ENSO futuros ou probabilidades calibradas nesta etapa.

## Comparação com estações

Há um [piloto experimental com o Cemaden](CEMADEN_PILOTO.md), que depende de acesso à fonte e revisão das observações antes de produzir resultados reais.

## Dados e escala

- [NOAA/CPC ONI](https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt): média trimestral de temperatura superficial e anomalia de Niño 3.4. A cópia, a data de obtenção e sua assinatura SHA-256 são guardadas. Trata-se da série revisada atualmente disponibilizada; não contém as versões históricas efetivamente disponíveis em cada data de emissão.
- [CHIRPS via ClimateSERV](https://climateserv.servirglobal.net/develop-api), produto 0: média espacial diária calculada pelo serviço com a geometria municipal, somada em cada mês. A versão do CHIRPS, os detalhes de ponderação espacial, revisões e a efetiva disponibilidade histórica precisam de confirmação junto ao provedor. Um mês é ausente se faltar qualquer dia; chuva zero válida não é dado ausente.
- [ERA5-Land via Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api): temperatura média diária das células de 0,1° intersectando o município, ponderada pela área de interseção em EPSG:6933. A consulta solicita `models=era5_land`, `cell_selection=nearest` e `elevation=nan`, para evitar a seleção por relevo e o ajuste de altitude. A célula retornada e a unidade são conferidas. Um dia sem cobertura completa e um mês sem todos os dias permanecem ausentes. A API gratuita possui limites de uso e termos próprios; disponibilidade para uso comercial deve ser verificada.
- Malha municipal IBGE 2025 em SIRGAS 2000. Mudanças históricas de limites municipais não foram reconstruídas. A temperatura é reanálise e a chuva é estimativa em grade, não observação direta independente nem medição precisa de todos os bairros.

A temperatura de Niño 3.4 utilizada é a média de três meses fornecida junto ao ONI, e não uma série diária separada. O sinal por limiar de ±0,5 °C é uma variável numérica instantânea do piloto, **não** uma classificação oficial de episódio; episódios históricos exigem persistência e interpretação atmosférica. A NOAA também utiliza o RONI em seu monitoramento atual, mas ele não foi incorporado neste piloto.

### Arquivo local `oni.nc`

O NetCDF local contém anomalias ONI de médias móveis de três meses, com mês central na coordenada temporal e metadados que indicam NOAA/PSL, CPC e ERSST v6. Ele não contém a temperatura superficial absoluta necessária ao modelo B. A série local e a série ASCII baixada são comparadas por trimestre equivalente; devido a divergências, nenhuma é substituída ou combinada automaticamente. O motivo das diferenças, inclusive possíveis revisões, ainda precisa ser apurado; não se pode concluir apenas pela comparação qual versão está correta.

```text
python -m backend.processing.compare_enso_sources
python -m backend.processing.enso_pilot
```

O resultado informa os hashes das duas fontes, os meses comuns e as diferenças superiores a 0,01 °C. Execute novamente após atualizar qualquer uma das fontes. O arquivo local continua intacto e a avaliação mostra a comparação apenas se o hash da referência corresponder à série usada.

## Modelos e prevenção de vazamento

- **A:** regressão ridge com estação do ano, valor do trimestre com duas defasagens e valor do mesmo trimestre do ano anterior. É uma nova referência estatística, não o CMIP6 existente.
- **B:** A mais ONI, ONI defasado de três meses, temperatura Niño 3.4, limiar de fase, intensidade absoluta e interações do ONI com a estação.
- **C:** B mais tendência linear em anos.

As quatro estações são JFM, AMJ, JAS e OND. O alvo é o trimestre iniciado na data da emissão, não um ano individual ou um horizonte de cinco anos. Para reduzir risco de usar informação ainda não disponível, o ONI mais recente tem janela encerrada pelo menos dois meses antes do início do trimestre, e os trimestres locais usados como entrada e para ajuste têm no mínimo uma estação completa de intervalo. A regressão inclui intercepto e penalidade ridge fixa de 10; centragem e escala são calculadas exclusivamente no treinamento de cada avaliação.

O desenvolvimento retrospectivo cobre 2001–2020, com janela de treinamento expansiva e no mínimo 60 amostras. O teste separado é 2021–2024: suas observações **não entram no ajuste de parâmetros**. Observações de trimestres de teste suficientemente anteriores podem ser usadas como entradas conhecidas ao emitir previsões posteriores. Os três modelos usam exatamente as mesmas amostras válidas para cada variável e trimestre. A referência histórica de climatologia, probabilidades e intervalos ainda não foram implementados.

A defasagem aplicada é uma regra conservadora, não prova de disponibilidade em tempo real. ONI, CHIRPS e ERA5-Land podem ser revisados. Por isso, esta avaliação com os arquivos atuais não substitui testes com arquivos de versões históricas e datas de publicação reais.

## Métricas e interpretação

A API informa MAE, RMSE e correlação por variável, período e estação. Para chuva, também informa WAPE: soma dos erros absolutos dividida pela soma das chuvas observadas, em percentual; se o denominador for zero, o valor é indisponível. Correlação não é calculada com menos de três valores ou variância nula. A tela apresenta a quantidade de trimestres comparados e não escolhe automaticamente um vencedor.

O período reservado contém no máximo 16 trimestres, ou quatro por estação. Amostras ausentes reduzem ainda mais a comparação. Pequenas diferenças em erros **não** demonstram um ganho robusto; a análise deve incluir intervalos de incerteza das diferenças, verificação por região, comparação com climatologia simples e revisão por especialistas. Os modelos podem apresentar previsões de chuva negativas em simulações retrospectivas; elas não são truncadas para não ocultar o comportamento do método e não devem ser usadas como previsão operacional.

## Preparação e reprodução local

As dependências geoespaciais devem estar instaladas e a malha local disponível. Em terminal, a partir da raiz do projeto:

```text
python -m backend.processing.prepare_enso_pilot
python -m backend.processing.enso_pilot
```

A preparação usa serviços externos e pode levar tempo. Para continuar um município já baixado, acrescente `--municipality 3106200`, por exemplo. Os blocos CHIRPS existentes são reutilizados após conferência da geometria. Se a fonte de temperatura estiver indisponível ou limitar consultas, `--rainfall-only` permite calcular apenas chuva, sem preencher temperatura:

```text
python -m backend.processing.prepare_enso_pilot --municipality 1501402 --rainfall-only
python -m backend.processing.enso_pilot --municipality 1501402
```

Arquivos ficam em `data/processed/enso_pilot`, que é ignorado pelo Git. Persistência e fornecimento desses dados no servidor devem ser planejados antes de publicar; recriar um contêiner pode apagá-los. A API só mostra uma avaliação quando as assinaturas da série e do ONI correspondem. Se faltar arquivo ou houver divergência, informa indisponibilidade.

## Etapas indispensáveis antes de considerar o piloto validado

1. Obter observações independentes do INMET com localização de estação, cobertura, controle de qualidade e períodos comuns; verificar dependência entre estações e insumos CHIRPS.
2. Confirmar versão, processamento espacial e disponibilidade histórica do CHIRPS/ClimateSERV e conferir células, elevação e lacunas da temperatura ERA5-Land.
3. Avaliar arquivos reais de versões históricas do ONI e das séries, além de testar sensibilidade às defasagens e critérios de cobertura.
4. Documentar significância e incerteza da diferença de desempenho entre modelos, por região, estação e variável, sem escolher configurações pelo teste reservado.
5. Realizar revisão por especialistas e, somente se os dados sustentarem, propor avaliação de previsões anuais/decadais e uma estratégia de previsão ENSO compatível com o horizonte. Nunca tratar ONI futuro como observação.
