# Dados locais fornecidos

A leitura local é opcional e independente dos indicadores persistidos no PostGIS. Os arquivos originais não são modificados e não são incluídos no Git, na imagem Docker ou no pacote Verdent pelo caminho padrão `Dados Geo clima/`.

## Fontes utilizadas

- `POP2026_20261029.xlsx`, aba `MUNICÍPIOS`: população estimada com data de referência em 1º de julho de 2026. O código municipal é a união dos campos de UF e município; notas da planilha são preservadas e exibidas. A atribuição ao IBGE vem da própria planilha e deve ser confirmada com a publicação original antes de uso oficial.
- `BR_Municipios_2025/BR_Municipios_2025.{shp,shx,dbf,prj}`: código IBGE, área territorial e limite municipal. A área é lida do campo `AREA_KM2`; não é calculada a partir do desenho simplificado.
- `vegetação_area/vege_area.{shp,shx,dbf,prj}`: classes de vegetação e uso. A instituição, ano, escala e licença ainda não foram confirmados. É necessário validar seus metadados antes de qualquer publicação ou uso conclusivo.
- `SHAPE.sigeo.solos.de.acordo.SBCS/solos sbcs ibge.{shp,shx,dbf}`: mapa de solos classificados segundo o Sistema Brasileiro de Classificação de Solos (SBCS), com atributos de símbolo (`SIMBOLO`), classe dominante (`COMP11`) e textura (`TEXTURA`). O DBF usa codificação Latin-1. O arquivo **não** acompanha `.prj`; como as coordenadas estão em graus geográficos abrangendo o Brasil e a origem indicada é o SIGEO/IBGE, o sistema de referência é assumido como SIRGAS 2000 (EPSG:4674) e essa inferência é declarada na resposta da API e na interface. Ano, escala e licença permanecem não verificados e devem ser confirmados junto à publicação original.

A densidade apresentada é a população estimada de 2026 dividida pela área da malha de 2025. É uma medida derivada de fontes com anos diferentes; **não** é a densidade do Censo 2022. Ausências e divergências de UF não são convertidas em zero.

## Catálogo leve de pontos para o piloto

A aplicação inclui um catálogo de pontos interiores calculados a partir da Malha Municipal Digital IBGE 2025, disponível sob licença compatível com CC BY 4.0. A fonte e suas condições constam na [publicação técnica do IBGE](https://biblioteca.ibge.gov.br/visualizacao/livros/liv102268.pdf). Os pontos foram calculados sobre as geometrias originais em SIRGAS 2000 e transformados para WGS84; não são sedes nem médias territoriais. O catálogo inclui 5.571 territórios de nível municipal, incluindo Distrito Federal e Fernando de Noronha; exclui duas áreas operacionais de lagoas. As assinaturas SHA-256 dos quatro arquivos originais acompanham o catálogo.

Quando a malha local completa estiver presente e válida, ela continua tendo prioridade. Caso esteja ausente, o catálogo fornece pontos para a imagem NASA e coletas meteorológicas protegidas. Ele não inclui polígonos, população, solos, vegetação ou rasters, não habilita suas análises e não substitui o banco de dados. Uma malha presente com referência espacial inválida continua sendo recusada. Para regenerar o catálogo após instalar a malha completa, execute `python -m backend.processing.prepare_municipal_points`; confira novamente a versão e as condições da fonte antes de publicá-lo.

## Recorte visual de vegetação

Na ficha municipal, o botão do mapa carrega a camada sob demanda. O backend verifica as projeções SIRGAS 2000 (EPSG:4674), intersecta os polígonos com a malha municipal e transforma o resultado para WGS84. Simplifica a geometria em 0,0002 grau exclusivamente para visualização, com limite de 350 feições e aproximadamente 1 MB de geometria serializada. A interface informa quando feições inválidas foram ignoradas ou o resultado foi limitado. O desenho não deve ser usado para estimar área, cobertura, ausência de vegetação ou prioridade de intervenção.

As cores reproduzem categorias amplas existentes no atributo `leg_sup`: vegetação natural dominante, área antrópica dominante, massa d’água e outras classes. Polígonos de tensão ecológica são agrupados conforme a classe dominante. A ausência de polígono visível não prova ausência de vegetação, sobretudo quando o recorte é parcial.

O processamento é feito no servidor e pode levar alguns segundos na primeira consulta. Para implantação nacional com tráfego simultâneo, devem ser preparados índices espaciais, processamento em lote e tiles vetoriais; o recorte em arquivos locais não substitui essa infraestrutura.

## Solos (SBCS): recorte visual e composição aproximada

O botão "Mostrar solos (SBCS)" no mapa da ficha municipal carrega a camada sob demanda pelo endpoint `GET /api/v1/local-data/municipalities/{codigo_ibge}/soil`. O backend abre o DBF em Latin-1, valida que a extensão do arquivo está em coordenadas geográficas compatíveis (caso contrário a camada é recusada), recorta os polígonos pela malha municipal em EPSG:4674 e transforma o resultado para WGS84. As feições exibidas são simplificadas em 0,0002 grau, com os mesmos limites de 350 feições e ~1 MB da camada de vegetação.

A partir da geometria exata do recorte (antes da simplificação), a resposta também traz uma `composition` por ordem de solo — a primeira palavra da classe dominante `COMP11`, com "Água" quando o símbolo é `AGUA`. Cada entrada informa a participação percentual relativa, calculada com áreas reprojetadas para SIRGAS 2000 / Brazil Polyconic (EPSG:5880), sobre a área mapeada no recorte, e a classe dominante daquela ordem. Essa composição é **aproximada**: a fonte tem escala não confirmada, pode conter lacunas e generalizações, e o datum foi inferido. Ela não substitui levantamento pedológico, boletim técnico ou medida oficial de área, e não entra no cálculo da projeção climática nem de índices.

Na ficha municipal, o painel "Solos do município · SBCS" apresenta a ordem predominante, a composição em barras percentuais e um bloco de contexto pedológico qualitativo (infiltração e retenção de água por textura/ordem) ligado à leitura dos cenários climáticos projetados. Esse contexto é informação geral de ciência do solo, não um resultado calculado para o município, e está rotulado como tal. Referências de aprofundamento citam o manual do Sistema Brasileiro de Classificação de Solos (Embrapa, 5ª ed., 2018) e o manual de descrição e coleta de solo no campo (Embrapa, 2018).

## Inundação, solos e ruas

Na inspeção dos arquivos recebidos:

- `area_inundada.kmz`, `registros_inundacao_municipio.kmz` e `snimd-hidro_suscet_inundacao.kmz` continham imagens WMS inteiramente transparentes, não vetores ou registros analisáveis. `perigo_cheia_100anos.kmz` continha imagem visível de perigo global, mas não valores nem geometria adequados para cálculos municipais. Perigo de cheia de 100 anos não é evento observado nem alerta em tempo real.
- `enderecos.kmz` identifica faces de logradouro do IBGE em uma imagem WMS inteiramente transparente; não foi encontrada uma rede viária vetorial utilizável nesse arquivo. Ruas poderiam apoiar exposição e acesso a serviços ou rotas de emergência quando houver linhas georreferenciadas apropriadas e validação local. Faces de logradouro não são, automaticamente, uma rede navegável.
- `SHAPE.sigeo.solos.de.acordo.SBCS/solos sbcs ibge.shp` não acompanha `.prj`. Apesar de seus limites numéricos serem compatíveis com coordenadas geográficas, o datum foi inferido (SIRGAS 2000) e essa inferência é declarada na API e na interface. Ainda é recomendável obter o `.prj` ou metadados oficiais e confirmar escala e origem. O arquivo `solos5000.mdb` também não foi validado para análise.

Não há cálculo de população exposta, risco, vias interditadas, índice de vulnerabilidade ou recomendação automática de SbN a partir dessas imagens e arquivos incompletos. Essas ausências não significam ausência do fenômeno no município.

## Setores da base local de risco

O arquivo fornecido `risco.gdb`, camada `RISCO`, contém 17.918 setores relacionados a 1.599 códigos municipais nesta cópia. Os atributos incluem tipologias, graus atribuídos aos setores, datas e órgãos executores. Registros incluem referência ao Serviço Geológico do Brasil, mas a procedência completa, versão e licença desta cópia precisam ser confirmadas. As datas dos setores vão de 2010 a 2026; o conjunto não é um monitoramento em tempo real.

Para gerar somente agregados municipais, sem publicar endereços, descrições individuais, intervenções, estimativas de pessoas ou geometrias, instale opcionalmente Fiona com suporte ao driver GDAL OpenFileGDB e execute:

```sh
python -m pip install fiona
python -m backend.processing.prepare_risk_zones
```

O comando aceita `--source` e `--output`, verifica camada, campos, CRS EPSG:4674 e contagem, registra nomes/tamanhos/datas dos arquivos de origem e grava atomicamente `data/processed/risco/municipal_summary.json`. O backend usa `APP_PROCESSED_DATA_DIR` para configurar a pasta processada. Repita o processamento após substituir a base; ele não é agendado. A cópia processada é excluída do Git, Docker e publicação automática e sua redistribuição depende de licença confirmada.

O endpoint `GET /api/v1/local-data/municipalities/{codigo_ibge}/risk` retorna contagens por tipologia e grau, intervalo de datas e órgãos informados; uma tipologia repetida num mesmo setor conta uma vez e um setor pode ter várias tipologias. Um município sem registro não é município sem risco. Arquivo ausente ou inválido retorna 409, não zero. Os dados não classificam o município inteiro, não são alertas, nem asseguram que os setores sejam atuais; confirme com a fonte e a Defesa Civil. A interface não soma pessoas potencialmente expostas porque as estimativas e possíveis sobreposições não foram validadas.

## Configuração e API

Por padrão o backend procura a pasta `Dados Geo clima` na raiz do projeto. Em outro local, configure `APP_LOCAL_DATA_DIR` no ambiente do backend apontando para a pasta que contém os arquivos e subpastas acima. Em contêiner, monte a pasta separadamente como volume somente de leitura e configure a variável com o caminho dentro do contêiner; os dados não são incorporados à imagem. Os arquivos devem estar acessíveis ao usuário que executa o serviço.

- `GET /api/v1/local-data/municipalities/{codigo_ibge}` retorna população, área, densidade derivada, notas e disponibilidade local.
- `GET /api/v1/local-data/municipalities/{codigo_ibge}/vegetation` retorna GeoJSON recortado para visualização. O código deve ter sete dígitos; arquivos ou projeções indisponíveis retornam erro explicativo.
- `GET /api/v1/local-data/municipalities/{codigo_ibge}/soil` retorna GeoJSON de solos recortado (SBCS) com composição percentual aproximada por ordem no `metadata.composition`.

A ficha territorial e o mapa base ainda dependem do catálogo/malhas IBGE configurados no aplicativo. O acesso local não instala uma integração automática com as fontes externas, não importa os dados para o PostGIS e não disponibiliza os arquivos automaticamente em hospedagem remota.
