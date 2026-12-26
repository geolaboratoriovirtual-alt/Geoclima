# Expansão municipal experimental do ENSO

Esta ferramenta prepara avaliações retrospectivas em lotes para os registros municipais da malha IBGE 2025, incluindo o Distrito Federal e Fernando de Noronha; duas áreas de lagoa são excluídas. **Ela não baixa nem cria os dados climáticos nacionais.** Enquanto séries mensais adequadas não forem fornecidas e processadas, os resultados dos demais municípios continuam indisponíveis. A cobertura da malha não equivale à cobertura de dados.

O processamento reaproveita os cálculos A, B e C do [piloto ENSO](PILOTO_ENSO.md). Não modifica as projeções CMIP6 nem fornece previsão para cinco anos, probabilidades ou validação científica. Não se deve interpretar uma avaliação com poucas amostras como prova de ganho do ENSO.

## Entradas necessárias

- Malha municipal local IBGE 2025 em SIRGAS 2000, no caminho usado pelo aplicativo. Os limites atuais são aplicados a toda a série histórica.
- ONI NOAA ASCII e seus metadados com SHA-256, preparados pelo piloto em `data/processed/enso_pilot`. O mesmo ONI é usado nos modelos A, B e C. Revisões históricas do índice continuam sendo uma limitação.
- Rasters mensais locais e metadados verificáveis, por exemplo CHIRPS para chuva e ERA5-Land para temperatura, com cobertura nacional e licença compatível. Os rasters devem ter uma banda, EPSG:4326 ou EPSG:4674, orientação norte–sul e valores já convertidos: **total mensal de chuva em mm** ou **temperatura média mensal em °C**. Conversão de unidades, acumulação diária e controle de qualidade não são realizados automaticamente. São necessários 1981–2024 para o desenho atual; meses não fornecidos permanecem ausentes. Não se deve usar como entrada um raster diário, acumulado anual ou temperatura em kelvin.
- O manifesto abaixo relaciona cada raster ao mês, variável, caminho e SHA-256. Identifique corretamente versão, fonte, licença e data de coleta. Os metadados são fornecidos pelo operador; o hash detecta alteração do arquivo, mas não comprova origem ou qualidade científica. Ambos os blocos de fonte são obrigatórios, mesmo que uma das variáveis ainda não tenha arquivos.

Exemplo estrutural, com hashes ilustrativos que devem ser substituídos pelos hashes reais:

```json
{
  "schema_version": 1,
  "sources": {
    "rainfall": {"name": "CHIRPS", "version": "confirmar", "url": "https://www.chc.ucsb.edu/data/chirps", "retrieved_at": "2026-01-01", "unit": "mm/month"},
    "temperature": {"name": "ERA5-Land", "version": "confirmar", "url": "https://cds.climate.copernicus.eu/", "retrieved_at": "2026-01-01", "unit": "degC"}
  },
  "rasters": [
    {"variable": "rainfall", "month": "1981-01", "path": "chuva_1981_01.tif", "sha256": "SUBSTITUIR_PELO_SHA256_REAL"},
    {"variable": "temperature", "month": "1981-01", "path": "temperatura_1981_01.tif", "sha256": "SUBSTITUIR_PELO_SHA256_REAL"}
  ]
}
```

Os caminhos são relativos à pasta do manifesto, salvo se forem absolutos. Apenas meses entre janeiro de 1981 e dezembro de 2024 são aceitos. Não inclua duas entradas para a mesma variável e mês. Informações inadequadas ou arquivo alterado interrompem o lote antes do processamento.

## Execução e retomada

Na raiz do projeto, com dependências geoespaciais instaladas:

```text
python -m backend.processing.enso_national --manifest caminho/manifesto.json --start 0 --limit 10
python -m backend.processing.enso_national --manifest caminho/manifesto.json --start 10 --limit 10
```

`--start` é o índice de início, baseado em zero, na lista ordenada por código IBGE; `--limit` define o tamanho do lote. A ordem deve ser mantida com a mesma malha. Repita o comando para retomar: resultados completos são reutilizados somente quando a geometria, o manifesto, a série, o ONI e a avaliação guardados conferem. Uma falha individual é registrada em `status.json` e o lote continua. Corrija o problema e repita o lote. Não execute lotes simultâneos no mesmo diretório. Alterar o ONI torna as avaliações anteriores indisponíveis até serem recalculadas.

O cálculo cruza cada célula com a geometria municipal e pondera pela área em EPSG:6933. Se o raster não cobrir o município inteiro, se qualquer célula intersectada estiver ausente ou for inválida, ou se não houver raster para o mês, o mês fica ausente; zero válido de chuva é preservado. A regra estrita pode deixar municípios sem resultado em bordas de costa ou ilhas. Raster em EPSG:4326 é alinhado diretamente à malha 4674; a pequena diferença entre referenciais não é corrigida nessa etapa. Rasters com grades incompatíveis são rejeitados. A resolução original limita a interpretação: média em grade não é medição de cada bairro.

Manifestos, hashes da geometria e dos arquivos, séries, avaliações e situação por município ficam em `data/processed/enso_national`; não entram no Git e precisam de armazenamento persistente para uso no servidor. A API mostra o resultado apenas após conferir hashes da avaliação, série, manifesto e ONI. Isso verifica a integridade das cópias processadas, não a qualidade da fonte nem mudanças posteriores na malha ou nos rasters originais. Para municípios do piloto, o painel usa o resultado do piloto quando o processamento nacional ainda não está disponível.

A implementação é sequencial e pode ser demorada para muitas células e meses; não foi medida sua viabilidade nacional com rasters reais. Antes de executar em escala, obter e verificar as fontes, testar lotes pequenos em regiões distintas e medir tempo, espaço e cobertura. A validação com observações independentes, versões históricas das fontes e especialistas permanece necessária.
