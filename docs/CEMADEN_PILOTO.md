# Cemaden: piloto de comparação de precipitação

O piloto é restrito a Belém, Recife, Belo Horizonte, Porto Alegre e Goiânia. Ele preserva os modelos ENSO e as projeções CMIP6 existentes. A consulta do Cemaden é feita por um operador, não por visitantes da página; a aplicação pública apenas lê os resultados já processados. Nenhuma credencial é enviada ao navegador.

**Situação:** a implementação pode ser testada com dados fictícios, mas uma avaliação real exige acesso ao Cemaden e revisão dos dados por pessoa habilitada. A API exige JWT no cabeçalho `token`; o [serviço oficial de autenticação SGAA](https://sgaa.cemaden.gov.br/SGAA/api/ui/) informa que o token tem prazo de validade. Obtenha acesso conforme as orientações oficiais do [Cemaden PED](https://sws.cemaden.gov.br/PED/api/ui/) e configure o token em ambiente seguro como `APP_CEMADEN_TOKEN`; nunca o coloque em código, arquivos versionados, URLs ou mensagens. Renove-o quando expirar. No Verdent, use **My app > Secrets**; no Render, use as variáveis de ambiente protegidas do serviço. Segredos do Verdent não são automaticamente acessíveis ao terminal local.

## 1. Consultar estações

Com a dependência `httpx` instalada, token disponível ao processo e a partir da raiz do projeto:

```text
python -m backend.processing.cemaden_pilot stations --municipality 3106200
```

Esse comando salva o cadastro retornado pelo endpoint oficial `pcds-cadastro/dados-cadastrais`. Um cadastro vazio significa apenas que a consulta não retornou estações naquele momento; não significa ausência de chuva. Confira tipo, funcionamento, localização, períodos ativos e sensores antes de selecionar uma estação. A consulta é restrita ao município escolhido; não há preenchimento com municípios vizinhos.

## 2. Coletar dados brutos para revisão

Depois de conferir o código real da estação no cadastro, substitua `CODIGO_DA_ESTACAO` no comando:

```text
python -m backend.processing.cemaden_pilot raw --municipality 3106200 --station CODIGO_DA_ESTACAO --start 2021-01-01 --end 2021-02-01
```

A ferramenta consulta o sensor 10 de chuva pela API paginada, com no máximo 31 dias entre início e fim, e só grava se todas as páginas puderem ser obtidas. Ajuste as datas e repita com cautela, respeitando os limites da fonte. A documentação informa que a paginação expira em 30 segundos; se falhar, repita a coleta. Confirme com a documentação da fonte o fuso, o significado das datas-limite, a duração dos registros, as possíveis sobreposições e os códigos de qualificação antes de usar as medições. A coleta armazena registros brutos, inclusive suas qualificações, mas **não os soma nem interpreta automaticamente**. Não some acumulados móveis como se fossem medições independentes.

## 3. Revisar e comparar

Um especialista deve transformar os registros em totais mensais em mm, documentar critérios de qualidade, horários, intervalos, duplicatas e lacunas e excluir meses incompletos ou suspeitos. Confirme que a estação, o sensor e o município são os corretos. Para o teste reservado atual, são úteis trimestres completos de 2021 a 2024. Não se deve presumir que dias sem registro foram dias sem chuva.

Forneça um CSV UTF-8 separado por vírgulas, com uma linha por mês completo revisado, identificando a mesma estação em todas as linhas:

```csv
ibge_id,station,month,total_mm,valid_days,expected_days,quality_review
3106200,CODIGO_DA_ESTACAO,2021-01,123.4,31,31,aceito
```

O valor acima é **apenas um exemplo fictício**, não uma medição. `valid_days` e `expected_days` devem ser iguais ao número de dias do mês. Use ponto decimal, chuva não negativa e `quality_review` igual a `aceito`. Meses ausentes ou rejeitados não devem constar no arquivo. O sistema verifica essas declarações, mas não consegue comprovar que a revisão foi realmente feita ou que cada dia está completo.

```text
python -m backend.processing.cemaden_pilot compare --municipality 3106200 --station CODIGO_DA_ESTACAO --csv caminho/meses_revisados.csv --reviewer "Equipe técnica" --method "Descrever aqui a revisão de horários, cobertura, qualidade e lacunas"
```

O programa exige cadastro prévio da estação e uma avaliação ENSO íntegra do mesmo município. Ele compara apenas trimestres com os três meses revisados, a série CHIRPS e resultados retrospectivos de todos os modelos A, B e C, usando os mesmos períodos para cada métrica. Produz MAE e RMSE entre a estação e cada resultado. Sem sobreposição, as métricas são “Não disponível”. A interface informa estação, método declarado, período, número de trimestres e hash do CSV revisado. A cópia do CSV fica no armazenamento processado; não inclua informações pessoais desnecessárias no campo de responsável.

## Limitações importantes

- Uma estação é pontual e a chuva CHIRPS do piloto é média municipal; diferenças espaciais e temporais podem ser grandes. A independência entre as fontes deve ser verificada, pois produtos por satélite podem incorporar estações.
- A série do Cemaden pode ter falhas, horários diversos, mudança de equipamento ou revisões; não se conhece ainda a cobertura real dos municípios-piloto. É necessária revisão de especialistas.
- Os modelos foram ajustados usando CHIRPS, não a estação. A comparação não altera seus cálculos, não corrige viés, não valida de forma definitiva o ENSO e não é previsão de cinco anos, risco ou alerta do Cemaden.
- O arquivo revisado e os hashes são rastros de processamento, não provas de procedência ou qualidade. Alterações no cadastro, na série ENSO, na avaliação ou no CSV invalidam a comparação exibida e exigem processamento novamente.
- Os arquivos ficam em `data/processed/cemaden_pilot`, ignorado pelo Git. No Render ou em qualquer contêiner sem volume persistente eles podem ser perdidos em reinícios ou atualizações; para uso contínuo, configure armazenamento persistente, backup e permissões adequadas. Dados devem ser usados e redistribuídos conforme condições da fonte.
