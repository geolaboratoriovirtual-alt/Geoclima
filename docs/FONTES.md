# Fontes oficiais e situação das integrações

A situação abaixo descreve a implementação, não uma promessa de disponibilidade contínua das instituições. Cada coleta deve respeitar os termos de uso, licença, limites de requisição e documentação vigente.

| Fonte | Portal | Situação verificada |
|---|---|---|
| IBGE | https://servicodados.ibge.gov.br/ | Localidades e malhas testados com resposta oficial; cache condicional implementado |
| INMET | https://portal.inmet.gov.br/ | Conector configurável; endpoint de produção e procedimento de acesso pendentes |
| ANA | https://www.ana.gov.br/ | Conector configurável; integração de produção não testada |
| INPE | https://terrabrasilis.dpi.inpe.br/ | Estrutura preparada; credenciais/endpoint específico não validados |
| MapBiomas | https://mapbiomas.org/ | Estrutura preparada; acesso e coleções não configurados |
| CEMADEN | https://www.cemaden.gov.br/ | Estrutura preparada; autorização e disponibilidade pendentes |
| SGB | https://www.sgb.gov.br/ | Estrutura preparada; serviços e autorização pendentes |
| Prefeituras/Defesas Civis | Portais municipais | Esquema previsto; nenhuma ingestão municipal declarada como conectada |

## IBGE

Endpoints usados:

- `GET /api/v1/localidades/regioes`
- `GET /api/v1/localidades/estados`
- `GET /api/v1/localidades/municipios`
- `GET /api/v3/malhas/estados?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=UF`
- `GET /api/v3/malhas/estados/{uf}/malhas?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=municipio`

O painel informa 5.570 municípios e o Distrito Federal, totalizando 5.571 recortes no catálogo municipal. Essa contagem não deve ser apresentada como “5.571 municípios” sem a ressalva do DF.

A consulta à API de Agregados para população do Censo 2022 falhou durante a verificação desta versão. O sistema preservou a população como ausente.

## Procedimento para habilitar outras fontes

1. Confirmar o endpoint oficial, formato, licença e frequência de publicação.
2. Obter credenciamento ou chave quando exigido pela instituição.
3. Configurar `APP_FONTE_BASE_URL` e `APP_FONTE_TOKEN` no servidor, nunca no frontend.
4. Implementar parser de período, unidades, validação e vínculo ao código IBGE.
5. Criar testes com fixture oficial e uma prova de leitura autorizada.
6. Persistir originais, logs e indicadores com período e metodologia.
7. Somente então habilitar a frequência do agendador e alterar o estado operacional.

## Histórico e compatibilidade

O banco aceita séries desde 2000 quando disponíveis, mas isso não presume cobertura desde esse ano. Cada observação mantém ano, fonte e versão metodológica. Séries com unidades, fontes ou versões distintas não são agregadas automaticamente. Não há interpolação nem preenchimento de anos ausentes.

## LGPD e dados sensíveis

Dados territoriais agregados não dispensam governança. Ocorrências de Defesa Civil, pontos de risco ou infraestrutura podem conter dados pessoais ou informação sensível. Antes da ingestão, definir base legal, minimização, controle de acesso, retenção e anonimização quando aplicável.
