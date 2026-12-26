# Integrações meteorológicas iniciais

Este incremento acrescenta coletas administrativas limitadas e não representa a conclusão do programa nacional de integrações. O catálogo passa a distinguir fonte não testada, resposta parcial, conexão e erro. Uma resposta válida não garante cobertura nacional, persistência ou qualidade científica.

## Produtos disponíveis

| Fonte | Produto | Endpoint | Natureza |
|---|---|---|---|
| INMET | Estações automáticas e manuais | `https://apitempo.inmet.gov.br/estacoes/T` e `/estacoes/M` | Catálogo de pontos; não inclui séries de observação. |
| INMET | Previsão municipal | `https://apiprevmet3.inmet.gov.br/previsao/{codigo_ibge}` | Previsão oficial, separada de avisos oficiais. |
| Open-Meteo | Previsão de sete dias | `https://api.open-meteo.com/v1/forecast` | Previsão em ponto/célula, não observação. |
| Open-Meteo | Histórico diário | `https://archive-api.open-meteo.com/v1/archive` | Produto histórico em grade/reanálise; o provedor pode combinar modelos. |
| NASA POWER | Histórico diário | `https://power.larc.nasa.gov/api/temporal/daily/point` | Estimativas em grade derivadas de satélites e modelos; não são medições de estação. |

Os dois serviços por coordenadas usam ponto interior da malha municipal IBGE 2025. Quando a malha local completa não está disponível, utilizam o catálogo leve de pontos derivados incluído na aplicação; esse catálogo não substitui os polígonos nem as camadas territoriais. Malha local com referência espacial inválida e pontos ausentes são recusados. O ponto não é necessariamente a sede nem uma média espacial do município. INMET usa o código IBGE, não as coordenadas. João Monlevade possui código **3136207**.

Open-Meteo coleta diariamente máxima, mínima e média de temperatura, precipitação, vento máximo e radiação acumulada. Umidade e pressão horárias da fonte ainda não são coletadas. NASA POWER coleta temperatura, precipitação, umidade, vento, pressão e irradiância, conservando unidades originais como kPa e W/m²; não se deve comparar valores ou agregar séries sem verificar unidade, suporte espacial, método e fuso. Open-Meteo usa fuso local informado na resposta; NASA POWER usa UTC. Para INMET, o período selecionado da previsão é informado; não são inferidos totais ou médias dos demais períodos.

`null`, dias ausentes e valores especiais de preenchimento NASA permanecem ausentes, nunca zero. Um zero efetivamente fornecido é preservado. Coletas históricas aceitam até 367 dias por requisição e exigem data final anterior aos dois últimos dias; os próprios serviços podem ter defasagem maior. Não há preenchimento por municípios vizinhos.

## Como operar

1. Configure o acesso administrativo no servidor com `ADMIN_API_TOKEN` ou `APP_ADMIN_API_TOKEN`, sem colocar o segredo no código ou em mensagens.
2. Na **Central de dados**, informe a credencial e use **Coleta meteorológica por município**. O botão de coleta do INMET na lista consulta o catálogo de estações; previsões e históricos usam o formulário municipal.
3. O resultado mostra quantos dias foram recebidos e quantos valores foram persistidos. Sem banco configurado, a consulta pode retornar dados reais na tela, mas informa zero registros persistidos. Dados não são automaticamente armazenados no navegador.
4. Para armazenar, configure PostgreSQL/PostGIS, aplique `database/migrations/001_initial.sql` e depois `database/migrations/002_weather_observations.sql`, e execute antes a coleta IBGE para cadastrar os municípios. Em bancos existentes, a segunda migração precisa ser aplicada explicitamente; a inicialização automática do Docker só roda em volume novo. Faça backup antes de alterar produção.
5. A ficha municipal lista até 40 valores recentes por fonte/produto da última coleta persistida; a API de leitura retorna os registros disponíveis. Se o banco não estiver configurado, a ficha informa a indisponibilidade.

Cada valor mantém fonte, produto, data, referência temporal, tipo, unidade, qualidade, ponto, suporte espacial e data da coleta; previsões atualizadas substituem o valor anterior para a mesma combinação de fonte, produto, variável, data e modelo. A tabela não é um arquivo de todas as versões históricas de previsões. O histórico registra a execução, mas não preserva as versões anteriores dos valores sobrescritos.

## Verificação e limitações

Em 26/12/2026, os conectores Open-Meteo (previsão e arquivo) e NASA POWER retornaram dados reais para João Monlevade; sem banco configurado, nenhum registro foi persistido. A consulta direta do INMET por este ambiente falhou por rede, embora o serviço tenha respondido através de outro canal de consulta; o funcionamento do conector INMET no servidor de implantação continua pendente. Respostas simuladas são usadas somente nos testes automatizados de interpretação.

Persistência, migração e consulta SQL ainda precisam ser exercitadas em uma instância PostGIS real. Não há coleta horária INMET, alertas ativos, ANA nem agendamento nacional destes produtos nesta etapa. Credenciais, limites, licenças e atribuição devem ser verificados antes do uso: a API pública Open-Meteo tem condições de uso não comercial e pode exigir contrato para uso comercial. Consulte [Open-Meteo](https://open-meteo.com/en/terms), [NASA POWER](https://power.larc.nasa.gov/docs/services/api/) e [INMET](https://portal.inmet.gov.br/manual/).

A malha local e os dados processados são excluídos da publicação padrão. Em implantação com contêiner, configure armazenamento persistente e cópias de segurança para dados que devam sobreviver a reinicializações e atualizações. Um PostgreSQL gerenciado, como o Verdent Supabase se apropriado ao projeto, pode facilitar persistência e backups; confirme rede, suporte PostGIS e política de acesso antes de migrar. A atualização local não publica automaticamente o site já implantado.
