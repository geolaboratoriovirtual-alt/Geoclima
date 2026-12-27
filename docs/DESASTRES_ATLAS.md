# Histórico de desastres — Atlas Digital

O GEO CLIMA integrou inicialmente registros municipais da aba **Atlas Valores Originais** de `BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.xlsx`, fornecido localmente a partir do [Atlas Digital de Desastres no Brasil](https://atlasdigital.mdr.gov.br/paginas/downloads.xhtml). A atualização utiliza o CSV oficial correspondente; são usados apenas campos de identificação, datas, situação e classificação, sem cálculo de danos ou valores monetários. A aba de valores corrigidos não é adicionada, evitando duplicar registros.

A extração guarda o SHA-256 do arquivo original no catálogo, além do total de linhas aceitas e retidas. O código IBGE precisa existir na malha municipal de 2025 usada pelo aplicativo. O importador verifica datas do evento e do registro, período do evento entre 1991 e 2025, situação `Registro` ou `Reconhecido`, presença de tipo e grupo, formato do protocolo, data válida no protocolo, correspondência do protocolo com UF, código IBGE e COBRADE e ausência de protocolos repetidos. Linhas que não passam nas verificações ficam fora da consulta e precisam de revisão. Os totais por motivo podem se sobrepor. Não se presume que a data no protocolo seja igual à data do evento ou do registro.

O arquivo de logs de correções fornecido acompanha a revisão, mas suas alterações não são reaplicadas automaticamente: a base já é uma versão consolidada e seria necessário verificar cada correção e sua aplicação antes de qualquer alteração. A retenção não demonstra que o registro original esteja errado. A conferência técnica não equivale à validação independente do Atlas ou de cada evento.

Cada linha consultável é um **registro**, não necessariamente um desastre único. `Reconhecido` e `Registro` são situações reproduzidas da fonte, sem classificar automaticamente todos os registros como reconhecimentos federais. O catálogo inclui tipologias não climáticas. Ausência de registros não demonstra ausência de desastres; registros históricos não são medições de chuva, alertas, previsões ou índices de risco.

Para reconstruir localmente com os arquivos necessários:

```powershell
python -m backend.processing.prepare_disaster_atlas 'Dados Geo clima\BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.xlsx'
```

A saída compactada, `backend/data/disaster_atlas_1991_2025.json.gz`, é incluída no aplicativo e não depende de banco de dados. Os arquivos Excel originais permanecem fora do repositório. As consultas são `GET /api/v1/climate/disasters/summary` e `GET /api/v1/climate/municipalities/{codigo_ibge}/disasters`, com filtros `start_year`, `end_year`, `disaster_type`, `page` e `page_size`.

## Atualização automática e limites

O fluxo `.github/workflows/update-disaster-atlas.yml` verifica semanalmente o recurso CSV oficial da edição 1991–2025 v1.1, podendo também ser executado manualmente no GitHub Actions. O importador limita o download, verifica metadados, cabeçalho, período, linhas, consistência dos registros e mudanças anormais nos totais. Em caso de falha não substitui o catálogo anterior; mudanças aprovadas são registradas com hash e commit. O histórico e as falhas ficam na execução do Actions. A atualização no site depende de Actions habilitado com permissão de escrita e do deploy automático do Render após o push; ambos devem ser conferidos na configuração real. Agendamentos podem atrasar ou ser desabilitados por inatividade.

O processo acompanha **somente a edição e o endereço atualmente aprovados**. Não descobre automaticamente publicações novas, nem amplia o período para além de 2025. Mudanças de edição, local, esquema ou período exigem revisão e adaptação antes de sua inclusão. Verificar alterações no arquivo não significa que existam dados novos.

## Conferência independente: situação

A conferência dos campos contra a planilha e o CSV do Atlas verifica a transcrição, não valida os eventos de forma independente. O [Decreto estadual de Minas Gerais de 10/01/2023](https://www.almg.gov.br/legislacao-mineira/texto/DNE/11/2023) inclui João Monlevade entre municípios atingidos por chuvas desde 1º de janeiro de 2023; ele fornece contexto documental, mas cita formulários S2ID e não prova independentemente o protocolo ou a data de um registro específico. O [relato de 16/01/2023 sobre danos em uma via](https://www.itatiaia.com.br/brasil/sudeste/mg/cratera-em-rua-de-joao-monlevade-e-tampada-cinco-dias-apos-engolir-carro) oferece contexto externo de chuva na cidade em data próxima, não uma correspondência comprovada com o evento de 08/01.

Como primeira conferência meteorológica externa, foi consultado o [arquivo histórico de 2023 do INMET](https://portal.inmet.gov.br/uploads/dadoshistoricos/2023.zip), estação automática **Timóteo A511**, latitude −19,57388888 e longitude −42,62249999, aproximadamente 63 km do ponto usado como referência para João Monlevade. No CSV da estação, o registro de 08/01/2023 às 06:00 UTC informa precipitação horária de **30,6 mm**; a medição é em Timóteo, não em João Monlevade. Ela fornece evidência independente de chuva regional no período do registro do Atlas, mas não confirma a quantidade de chuva no município, o protocolo, danos ou a ocorrência específica. Não se deve extrapolar a medição para todo o município nem usá-la como validação científica conclusiva.

A validação independente mais ampla permanece pendente. É necessário obter séries históricas verificáveis de estações INMET ou CEMADEN mais próximas, identificar distância, intervalo, qualidade e cobertura, e comparar casos selecionados com documentos locais independentes. Uma estação mede chuva num ponto e não confirma sozinha um desastre ou todos os seus efeitos; ausência de medição não prova ausência de evento.
