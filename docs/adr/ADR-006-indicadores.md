# ADR-006 — Indicadores: disponibilidade pelo status, conformidade pelo corpo

- **Status:** Aceito (pela pessoa desenvolvedora, em 2026-12-14)
- **Data:** 2026-12-14
- **Marco:** M1 (definição); o cálculo é do M5 (disponibilidade e p95) e do M6 (conformidade)
- **Depende de:** ADR-001, ADR-002 e ADR-003 (aceitos). A V-09 (em andamento) informa o M6, mas não bloqueia esta decisão.

## Contexto

O registro de cada medição tem uma `categoria` (dicionário de dados, seção 1.3), mas a categoria **não é** o indicador. Falta dizer como cada medição conta. Vários documentos esperam por isto: o ADR-003 (decisão 6: como o `timeout` entra na disponibilidade e no p95), o dicionário (ponto 13, 2xx sem corpo, e ponto 15, `erro_coletor`) e o `sla.md` (seção 1, "decisão pendente" sobre falhas sem status code). O "pronto" do M1 pede este ADR (CLAUDE.md, seção 10).

O que a norma diz (texto local `docs/normas/in615.txt`, relido em 2026-12-14):

- **Requisição válida:** status 2XX, 5XX, 408 ou 422. **Com sucesso:** 2XX ou 422. **Com erro:** 5XX ou 408. — **Fato** (IN 615, 5.4.1)
- **Disponibilidade pontual** é calculada em faixas de 1 minuto. A faixa abaixo de 95% é "indisponível"; a faixa sem requisição válida é "indefinida" e fica fora do cálculo. A **disponibilidade diária** sai das faixas definidas do dia. A **longa** é a média móvel de 90 dias corridos, só com os dias que puderam ser calculados. — **Fato** (IN 615, 5.4.1)
- As faixas seguem o **horário de Brasília**. A disponibilidade é calculada **por versão major**. Vale o **status reportado pelo consumidor**. — **Fato** (IN 615, 5.4.2, informações adicionais I, II e IV)
- O p95 é **diário** e **por versão major**. Entram "as requisições com todos os códigos de retorno possíveis, com exceção dos associados a limites de tráfego e limites operacionais". O tempo vai de antes da requisição até o último byte. — **Fato** (IN 615, 5.3.2 e informações adicionais I, II e V)
- O índice do p95 é `i95 = 0,95 × n`, arredondado para o inteiro mais próximo. — **Fato** (IN 615, 5.3.1, II)
- Os limites de tráfego respondem com HTTP 429 (5.1.1) e com HTTP 529 (5.1.2). Dados Abertos "não podem ter restrições de limites operacionais". — **Fato** (IN 615, 5.1.1, 5.1.2 e 5.2)
- **A norma não trata a falha sem status code** (timeout do consumidor, DNS, TCP ou TLS): ela não está na lista de requisições válidas. — **Fato** (IN 615, 5.4.1, pela ausência)

O que o monitor tem: 1 requisição a cada 15 minutos por endpoint, de uma origem por vez (ADR-002). Cada faixa medida tem 1 requisição só, então a disponibilidade pontual vale 0% ou 100%, e 1.344 das 1.440 faixas do dia ficam indefinidas. O resultado é uma **estimativa por amostragem**, não a métrica oficial. — **Inferência** (`sla.md`, seção 1)

## Decisão

**1. Dois indicadores separados, que nunca se misturam.** A disponibilidade olha só o status code. A conformidade olha só o corpo das respostas 2xx. Um 200 com JSON quebrado conta como **disponível** e como **não conforme**.

**2. Disponibilidade estimada, regra literal de 5.4.1 aplicada ao campo `status`** (não à `categoria`):

| `status` | Na disponibilidade |
|---|---|
| 2xx ou 422 | válida com sucesso |
| 5xx ou 408 | válida com erro (um 504 do provedor é erro aqui; ADR-003, decisão 4) |
| 3xx, outros 4xx (inclusive 429), nulo | fora do cálculo |

- **Diária:** `medições válidas com sucesso / medições válidas`, por URL (cada URL já tem a sua versão major), por origem e por dia do calendário de Brasília, pelo `timestamp_brasilia` da medição. Uma medição equivale a uma faixa de 1 minuto definida. Um dia sem medição válida é "indefinido" (IN 615, 5.4.2, VIII). — **Inferência** (adaptação de 5.4.1 a 1 requisição por faixa)
- **Longa:** média móvel dos últimos 90 dias corridos, só com os dias calculados, como em 5.4.1. Enquanto a coleta 24/7 tiver menos de 90 dias, o valor sai marcado como **janela parcial** (CLAUDE.md, seção 1).
- Cada valor publicado leva `n` (medições válidas) e o período. O intervalo de confiança e uma cobertura mínima por dia ficam para o M5.

**3. Falhas sem status ficam fora da disponibilidade e são publicadas ao lado dela.** `timeout` e `falha_conexao` (inclusive a resposta malformada, dicionário, ponto 10) não entram na conta, como manda a regra literal. Cada dia publica também a **taxa de medições sem resposta**: `(timeout + falha_conexao) / (medições da instituição no dia, sem erro_coletor)`, com a fase da falha. O painel mostra os dois números juntos, nunca só a disponibilidade. — **Opinião**

**4. `erro_coletor` não entra em nenhum indicador.** A falha é do monitor, não da instituição. Ela conta como **lacuna da coleta** (CLAUDE.md, seção 10, M4) e aparece no total de lacunas do período. — **Opinião** (proposta do dicionário, ponto 15)

**5. Conformidade estimada (definição do M1, refinada no M6):** `sucesso / (sucesso + corpo_invalido)`, só entre as medições com status 2xx, por URL, origem e dia de Brasília. No M1, "conforme" quer dizer "JSON válido"; no M6, passa a ser "válido contra o schema fixado da versão" (`docs/especificacoes/VERSOES.md`).
- O **2xx sem corpo** (204, ou 200 vazio; dicionário, ponto 13) conta como **não conforme**: um endpoint de Dados Abertos existe para devolver dados. Ele é contado à parte, pelo `erro_tipo` nulo, para não se confundir com um corpo quebrado. — **Opinião**; `[VALIDAR]` no M6 se a especificação prevê 204 nesses endpoints.
- Corpos de 3xx, 4xx e 5xx ficam fora da conformidade no M1.

**6. p95 (quem entra; o cálculo, o intervalo de confiança e o "p95 sem a rede" são do M5):**
- Entram as medições com status e `tempo_total_ms`, de qualquer código, menos 429 e 529 (limites de tráfego; IN 615, 5.3.2, II). Não há código de limite operacional a tirar em Dados Abertos (5.2).
- **O `timeout` entra na contagem `n`, como "acima de 15 s", sem inventar um tempo.** Ele fica no fim da ordenação. Se o índice `i95` cair num `timeout`, o p95 do dia é publicado como **"> 15.000 ms"**. Se cair numa medição com tempo, o valor é exato. Isso segue o ADR-003 (o timeout não é registrado como um tempo de 15 s) e não deixa o p95 parecer melhor do que o consumidor viu. — **Inferência**
- `falha_conexao` fica fora do p95 (não houve resposta para cronometrar) e aparece na taxa da decisão 3.
- O dia do p95 também é o de Brasília. A norma diz "diariamente" sem dizer o fuso em 5.3.2; usar o mesmo da disponibilidade é **Inferência**.

**7. Regras comuns aos dois indicadores:**
- **Nunca misturar origens** (ADR-001): cada número é de uma origem, rotulada.
- **Medições com `coletor_versao` terminando em `-dirty` não entram em resultado publicado.** Elas servem para testar o coletor. — **Opinião**
- **Linguagem:** "estimativa externa", "acima do limite de referência"; nunca "violou" ou "fora do SLA" (CLAUDE.md, seção 4).

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| Um indicador só, `sucesso / total` pela `categoria` | Mistura disponibilidade com qualidade do corpo, e um 200 com JSON quebrado viraria "indisponível". A norma calcula a disponibilidade só pelo status (5.4.1). |
| Contar `timeout` e `falha_conexao` como erro na disponibilidade | Segue o ponto de vista do consumidor, mas a norma não tem esse caso, e uma rede doméstica ruim (origem 1) culparia a instituição (ADR-003, Negativas). A taxa ao lado (decisão 3) mostra o mesmo fato sem inventar uma regra. |
| Tratar o `timeout` do coletor como um 408 | O 408 é uma resposta **do servidor**; o timeout do coletor não é resposta nenhuma. Seria atribuir à instituição um código que ela não mandou. |
| Contar `timeout` e `falha_conexao` só por fora, sem taxa publicada | Uma instituição fora do ar o dia inteiro (DNS sumiu, conexão recusada) teria disponibilidade "indefinida" e pareceria sem problema. |
| Tirar o `timeout` do p95 | Pela regra de 5.3.2, II, entram todos os códigos; tirar as respostas mais lentas puxaria o p95 para baixo justamente nos dias ruins (Inferência). |
| Registrar o `timeout` como 15.000 ms no p95 | Já descartado no ADR-003: inventa um tempo. A posição "acima de 15 s" na ordenação dá o mesmo p95 quando ele é exato e diz "> 15.000 ms" quando não é. |
| Conformidade sobre todas as respostas, inclusive 5xx | Os corpos de erro têm outro formato, e o 5xx já pesa na disponibilidade; contaria a mesma falha duas vezes. |
| Deixar o 2xx sem corpo fora da conformidade | Esconderia um endpoint que responde 200 sem dados, que é o caso que a conformidade existe para mostrar. |

## Consequências

- **Positivas:**
  - A disponibilidade segue a regra literal de 5.4.1, e cada exceção tem um rótulo.
  - Falha do monitor (`erro_coletor`), falha sem resposta (`timeout`, `falha_conexao`) e falha da instituição (5xx) ficam separadas.
  - O p95 nunca usa um tempo inventado e não fica melhor do que o consumidor viu.
  - Nada muda no coletor: tudo sai dos campos que o registro já tem (`status`, `categoria`, `erro_tipo`, `tempo_total_ms`, `timestamp_brasilia`, `origem`, `coletor_versao`).
- **Negativas (obrigatório):**
  - **Um endpoint fora do ar sem responder nada fica "indefinido" na disponibilidade.** Só a taxa ao lado mostra o problema. Quem ler só a disponibilidade vai entender errado; por isso o painel não pode mostrar um número sem o outro.
  - **A amostra é pequena.** Com 96 medições por dia, um único 5xx derruba a diária estimada em cerca de 1 ponto percentual. O intervalo de confiança do M5 é obrigatório antes de comparar com 95% (IN 615, 5.4.2, I).
  - **"> 15.000 ms" não é um número.** Médias e gráficos de p95 precisam tratar esse valor à parte (M5).
  - **A conformidade do M1 é fraca.** "JSON válido" não diz se os campos estão certos; isso só vem no M6, e a V-09 pode mudar o foco para a coerência dos dados.
  - **A regra do `-dirty` descarta medições reais** quando o coletor roda com código sem commit. Na coleta 24/7 isso não deve acontecer; se acontecer, vira lacuna.
- **O que muda no projeto (depois de aceito):**
  - `docs/adr/README.md`: ADR-006 no índice; sai a linha "ADRs já previstos" do M1.
  - `docs/dicionario-de-dados.md`: seção 1.3 (`categoria`) aponta para o ADR-006; os pontos 3, 13 e 15 ganham "Decidido".
  - `docs/normas/sla.md`: na seção 1, as "consequências para o método" deixam de ser "decisão pendente" e apontam para o ADR-006; linha nova para a IN 615, 5.2 (Dados Abertos sem limites operacionais).
  - M5: modelos dbt com as regras 2, 3, 4, 6 e 7, com teste de cada linha da tabela da decisão 2. M6: a regra 5 com o schema.

## Gatilho de revisão

- Mudança na IN 615 (5.3, 5.4 ou 5.5) ou nova versão do Manual de APIs (skill `verificacao-normativa`). A vigência foi conferida pela última vez em 2026-10-10; reconferir antes de publicar resultados.
- **Taxa sem resposta alta:** se mais de 5% das medições de uma instituição em 7 dias ficarem sem resposta, investigar antes de publicar (mesmo limiar do ADR-003, **Opinião**).
- Resultado da V-09 (21/12), se mudar o que "conforme" quer dizer.
- Mais de uma origem coletando ao mesmo tempo (M3): rever se os números de origens diferentes devem ser comparados lado a lado.

## Fontes

| Afirmação | Fonte (URL ou arquivo, seção) | Data de acesso | Rótulo |
|---|---|---|---|
| Requisição válida, sucesso e erro; faixas de 1 minuto; diária; longa de 90 dias só com dias calculados | IN 615, 5.4.1 (`docs/normas/in615.txt`; `sla.md`, seção 1) | 2026-12-14 | Fato |
| Horário de Brasília; por versão major; status do consumidor; sem requisição válida → indefinida | IN 615, 5.4.2, inf. adicionais I, II, IV e VIII | 2026-12-14 | Fato |
| p95 diário, por versão major, todos os códigos menos limites de tráfego e operacionais; tempo até o último byte | IN 615, 5.3.2, inf. adicionais I, II e V | 2026-12-14 | Fato |
| Índice `i95 = 0,95 × n`, arredondado | IN 615, 5.3.1, II | 2026-12-14 | Fato |
| 429 (5.1.1) e 529 (5.1.2) são os códigos dos limites de tráfego | IN 615, 5.1.1 e 5.1.2 (`sla.md`, seção 3) | 2026-12-14 | Fato |
| Dados Abertos "não podem ter restrições de limites operacionais" | IN 615, 5.2 (`docs/normas/in615.txt`) | 2026-12-14 | Fato |
| Timeout de 15 s; o timeout não vira tempo de 15 s | IN 615, 5.5; ADR-003, decisões 1 e 3 | 2026-12-14 | Fato |
| Uma medição por faixa estima a disponibilidade diária | `sla.md`, seção 1, "consequências para o método" | 2026-12-14 | Inferência |
| Ordenar o `timeout` como "acima de 15 s" dá o p95 exato ou um limite inferior | Este ADR, decisão 6 | 2026-12-14 | Inferência |
| Vigência da IN 615 | `docs/normas/LEIAME.md`, histórico | 2026-10-10 | Evidência |
