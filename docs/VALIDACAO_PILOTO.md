# Registro do piloto técnico — Belo Horizonte

## Escopo e estado da validação

Município: **Belo Horizonte (IBGE 3106200)**. A validação técnica local foi executada em **26/12/2026** com a metodologia `geoclima-clima-v2`. Foram verificadas as seis combinações de dois cenários e três períodos, com três modelos por combinação.

**A validação científica não foi concluída.** Este registro confirma a leitura dos arquivos e a consistência dos cálculos da aplicação. Não houve ainda reconciliação com estações meteorológicas, avaliação de especialistas, vistoria ou estudo de engenharia. Os resultados não certificam previsões nem definem risco municipal.

## O que foi conferido

- Os três arquivos futuros necessários a cada combinação, mais BIO1 e BIO12 históricos, passaram por SHA-256, grade, projeção e bandas.
- As seis consultas retornaram três membros e os respectivos mínimos e máximos, recalculados independentemente pelo teste.
- Os três modelos usam a mesma célula de 10 minutos em um ponto interior da geometria municipal IBGE 2025; não é média municipal.
- Um período não integrado foi rejeitado, sem preencher dados.
- A ficha territorial declarou inundação como não disponível e validação de campo como não realizada.

## Resultados técnicos do ponto municipal

Valores são **diferenças para WorldClim 1970–2000**, arredondados a uma casa para temperatura e para precipitação. A faixa é mínimo–máximo entre modelos com o mesmo peso, não intervalo de confiança ou probabilidade.

| Período | Cenário | Faixa de temperatura (°C) | Sinal da temperatura | Faixa de precipitação (mm/ano) | Sinal da precipitação |
|---|---|---:|---|---:|---|
| 2021–2040 | SSP1-2.6 | +0,8 a +1,5 | Todos aumentam | −32,3 a +83,0 | Divergente |
| 2021–2040 | SSP2-4.5 | +0,8 a +1,5 | Todos aumentam | −70,9 a +68,5 | Divergente |
| 2041–2060 | SSP1-2.6 | +1,0 a +2,2 | Todos aumentam | −25,0 a +63,9 | Divergente |
| 2041–2060 | SSP2-4.5 | +1,2 a +2,4 | Todos aumentam | −41,4 a +130,6 | Divergente |
| 2061–2080 | SSP1-2.6 | +1,1 a +2,4 | Todos aumentam | −69,3 a +124,2 | Divergente |
| 2061–2080 | SSP2-4.5 | +1,5 a +3,1 | Todos aumentam | +11,7 a +122,8 | Todos aumentam |

A concordância no sinal da chuva em uma combinação **não** significa certeza de aumento de chuva, frequência de enchentes ou redução de secas. BIO12 é precipitação anual média e não representa extremos. As diferenças entre modelos permanecem apresentadas individualmente na ficha.

## Próxima etapa de validação externa

1. Selecionar estações meteorológicas e séries observadas com documentação, cobertura temporal e tratamento de falhas.
2. Definir previamente variáveis, períodos comuns e métricas de comparação, sem ajustar o resultado para que coincida com as projeções.
3. Comparar observações e referência histórica; registrar vieses e diferenças de escala espacial, sem confundir clima histórico com tempo atual.
4. Solicitar revisão por especialistas em clima, hidrologia e planejamento territorial e registrar divergências não resolvidas.
5. Conferir áreas territoriais apenas como triagem para investigação, com vistoria e estudos técnicos quando necessários.
