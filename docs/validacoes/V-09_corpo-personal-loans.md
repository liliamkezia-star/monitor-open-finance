# V-09 — O corpo de `personal-loans` traz taxas preenchidas, coerentes e que mudam?

- **Status:** Concluída em 2026-12-21: **Reduzir** (68,4% das respostas 200 com taxa válida; critérios fixados em 2026-12-12; 14 ciclos de 14/12 a 20/12)
- **Prioridade:** Média
- **Etapa / marco afetado:** M1 (coletor), ADR-006 (indicadores), M6 (conformidade); possível mudança de rumo depois da v1.0
- **Origem da pendência:** chat de estudo, 11 e 12/12/2026; `docs/dicionario-de-dados.md`, seção 3, linha "O corpo **não** é guardado", e "Riscos", ponto 3 (a conformidade do M6 exige o corpo)

## Pergunta

Em 7 dias de coleta, guardando o corpo de `GET /personal-loans` das 53 URLs do cache:

1. Que fração das respostas 200 traz `interestRates` preenchido e coerente?
2. Em que escala vem a taxa (ex.: 0,02 ou 2,0; ao mês ou ao ano)? Dá para decidir a escala?
3. Que versão as instituições servem de fato, comparada com a declarada no Diretório?
4. O conteúdo de `data` muda entre dias?
5. Quanto ocupa guardar o corpo (por dia, comprimido)?

## Por que importa

- O rumo em estudo troca a manchete de "monitor de disponibilidade" para "confiabilidade dos dados abertos de crédito", mantendo todo o código. Só faz sentido se as taxas vierem preenchidas e legíveis. — **Opinião** (da pessoa desenvolvedora, ainda não decidida)
- Uma página de status gratuita e com tráfego real (Cumbuca, mai/2026) reduz o diferencial da disponibilidade sozinha. — **Não reconferido nesta sessão** (pesquisa do chat de estudo, 11 e 12/12)
- O dicionário diz hoje que o corpo não é guardado. Isso foi decidido por economia e porque a conformidade ficou para o M6. Esta validação dá os números para decidir no ADR (guardar ou não, e como).

## O que já se sabe (antes de coletar)

| Afirmação | Fonte | Rótulo |
|---|---|---|
| Um ciclo real em 2026-12-11T17:45Z teve 53/53 `sucesso`. Somados, os corpos dão 281.414 bytes sem compressão (mínimo 798, mediana 2.217, máximo 39.965). | `data/medicoes/2026-12-11.jsonl`, campos `categoria` e `corpo_bytes` | Evidência (n = 1 ciclo) |
| Nesse ciclo, 45 URLs declaram `1.1.0` e 8 declaram `1.0.1`. | mesmo arquivo, campo `versao_api` | Evidência (n = 1 ciclo) |
| A contradição "Diretório declara 1.1.0 × `openapi` só vai até 1.0.1" **já está registrada**. A 1.1.0 está em repositórios por família (`api-opendata-loans`, tag `1.1.0`, commit `bce8d25`, SHA-256 fixado). | `docs/especificacoes/VERSOES.md`, nota de 2026-10-18 | Fato (2026-10-18) |
| Ainda falta confirmar que esses repositórios são a fonte oficial da 1.1.0. | `VERSOES.md`, `[VALIDAR]` | Pendente |
| O coletor já grava `corpo_bytes` e `corpo_sha256` em cada medição, mas não o corpo. | `coletor/coletor.py`; dicionário, seção 3 | Fato |
| O hash do corpo inteiro pode mudar sem o conteúdo mudar (data e hora dentro do corpo). | dicionário, linha `corpo_sha256` | Hipótese (testada aqui, pergunta 4) |
| Campos de `personal-loans` na 1.0.1: `type`; `interestRates[]` (`referentialRateIndexer`, `rate`, `minimumRate`, `maximumRate`, `applications[]` com 4 faixas, cada uma com `indexer.rate` e `customers.rate`); `fees.services[].prices[]` com 4 itens; `requiredWarranties[]`; `termsConditions` | chat de estudo, a partir de `swagger-apis/opendata-loans/1.0.1.yml` | **Não reconferido nesta sessão**: conferir contra o arquivo fixado e contra a 1.1.0, que é a versão de 45 URLs |
| Portabilidade de crédito via Open Finance (Res. Conjunta CMN/BCB 15/2025) | chat de estudo | `[VALIDAR]` (texto não lido) |

**Inferência:** só com o que já existe, a pergunta 5 está quase respondida. Duas coletas por dia dão cerca de 560 KB por dia sem compressão, ou cerca de 4 MB em 7 dias. Com gzip, deve ficar bem menos (não medido).

## Como verificar

### Coleta: nenhuma requisição a mais

- **Proposta:** o corpo vem **da mesma requisição do ciclo**. Uma opção nova no ciclo (`--guardar-corpo`, nome a decidir) grava o corpo de cada medição 2xx num arquivo separado das medições.
  - Arquivo por ciclo: `data/validacoes/V-09/AAAA-MM-DDTHHMMSSZ.jsonl.gz`, com o início do ciclo em UTC, fora do git (`data/` já está no `.gitignore`).
  - Uma linha por medição que tem corpo (registro com `corpo_sha256`, de qualquer status): `ciclo_utc`, `origem`, `url`, `corpo_sha256` (o mesmo do registro de medição, para ligar os dois) e `corpo_b64`.
  - `corpo_b64` é o corpo **depois** do `chunked` e do gzip, em base64. O base64 guarda os bytes como vieram, mesmo fora de UTF-8, o que responde ao ponto 12 do dicionário.
  - Comando: `python -m coletor.ciclo --origem 1 --guardar-corpo`. Sem a opção, o ciclo não muda.
  - Cada ciclo grava o próprio arquivo, e um arquivo que já existe nunca é sobrescrito. Um ciclo interrompido perde os corpos daquele ciclo, mas não as medições nem os outros ciclos. Até 2026-12-12 os ciclos acrescentavam ao arquivo do dia, e um ciclo interrompido deixava ilegível para o `gzip.open` tudo o que viesse depois dele (**Fato**, reproduzido em 2026-12-12 na auditoria do código); a mudança é anterior ao início da coleta.
- **Por quê:** guardar o corpo não exige requisição nova. A taxa por endpoint continua a do ADR-002 (1 requisição por ciclo, sem retentativa), com o mesmo `User-Agent` e o mesmo tratamento de 429. — **Inferência**
- **Frequência:** 2 ciclos por dia, rodados à mão (ex.: um de manhã e um à noite, horário de Brasília), durante 7 dias, num total de 14 ciclos. Os dias e horários sem coleta ficam registrados como lacuna.
- **Antes do primeiro ciclo:** atualizar o cache do Diretório (`python -m coletor.diretorio`; o cache é de 02/11).
- **`Accept-Encoding: identity` continua** (dicionário, ponto 9). A compressão é só no disco, feita pelo `gzip` da biblioteca padrão. Não depende do A2.3.
  - Sinergia com o A2.3: os corpos guardados mostram se alguma instituição manda gzip mesmo com `identity`, que é o caso do A2.3.
- **Paginação:** **não seguir** `links.next` nesta validação. Cada página a mais seria uma requisição fora do ADR-002.
  - Só registrar quantas respostas indicam mais de uma página (`links.next` ou `meta.totalPages`, nomes a conferir na especificação).
  - Se houver, seguir a paginação vira decisão de ADR.

### O que olhar (análise depois dos 7 dias)

| Pergunta | Medida | Observação |
|---|---|---|
| 1 | % de URLs com 200 que têm pelo menos um item de `data[]` com `interestRates` não vazio, por dia | Contar à parte o "200 com `data` vazio" |
| 1 | Coerência: `minimumRate` ≤ `maximumRate`; 4 faixas em `applications`; soma de `customers.rate` perto de 100% | As regras exatas vêm da especificação, conferida antes da análise |
| 2 | Distribuição de `rate` por URL (faixa de valores) e se dá para separar 0,02 de 2,0 | O que `rate` significa (unidade e período) tem de sair do texto da especificação, não de suposição |
| 3 | Versão no caminho (`/vN/`) e no Diretório × campos presentes no corpo; conformidade básica com o esquema da versão declarada | Conformidade "básica" = campos obrigatórios e tipos. A validação completa é o M6. |
| 4 | Mudança de hash de `data` **normalizado** entre dias (sem `meta` e `links`), por URL | Testa a Hipótese do dicionário. O hash do corpo inteiro também é mostrado, para comparar. |
| 5 | Bytes por dia, com e sem gzip | |
| — | Corpos que não são UTF-8 (ex.: UTF-16) e respostas com `content_encoding` preenchido | Respondem ao ponto 12 e ao ponto 16 do dicionário (A2.3) |

Toda tabela de resultado mostra origem (1, residencial), período, número de ciclos e de URLs (CLAUDE.md, seção 4).

### O que NÃO fazer

- Nenhuma requisição além do ciclo; nenhuma paginação; nenhuma retentativa.
- Não publicar corpos nem trechos deles no repositório. Só números agregados entram em `docs/`.
- Não comparar instituições com linguagem de juízo ("cobra caro", "errou"). Usar "do ponto de vista deste monitor" e "indício de" (CLAUDE.md, seção 4).

## Critérios de decisão (fixados em 2026-12-12, antes da coleta)

Decididos pela pessoa desenvolvedora em 2026-12-12, antes do primeiro ciclo. **Não mudam depois de ver os dados.**

**Unidade de contagem:** URL com resposta 200 em cada ciclo, não instituição. Uma organização pode ter mais de uma URL.

**Taxa válida:** a URL tem pelo menos um item de `data[]` com `interestRates` não vazio, e esse item passa nas regras de coerência da pergunta 1 (ex.: `minimumRate` ≤ `maximumRate`). As regras exatas saem da especificação da versão declarada, conferida **antes** da análise. Uma taxa preenchida que não passa nessas regras não conta.

**Medida que decide:** % de URLs com resposta 200 que têm taxa válida, somando os 14 ciclos.

| Resultado | Condição | O que acontece |
|---|---|---|
| **Seguir** | ≥ 70% | O rumo "confiabilidade dos dados de crédito" vai para um ADR. Guardar o corpo entra no coletor. O M6 ganha as regras de negócio. |
| **Reduzir** | ≥ 40% e < 70% | Sem manchete nova. O M6 publica a taxa de preenchimento e de coerência como achado. Histórico de taxas (SCD2) e cruzamento com o Copom ficam fora. |
| **Cortar** | < 40% | Segue o plano da v1.0 como está. O resultado fica registrado como achado ("indício de dados de taxa pouco preenchidos"). |

**Só observação, sem entrar na decisão:**
- **Estabilidade:** o resultado se repete dia a dia? Mostrar o % por dia.
- **Escala:** em quantas URLs dá para decidir a escala da taxa?
- **SCD2 e frescor:** se `data` não mudar em ≥ 90% das URLs nos 7 dias, o histórico de taxas fica para depois, e o frescor (há quanto tempo o dado não muda) vira o achado. Uma semana pode ser curta demais para concluir isso.
- **Tamanho:** bem abaixo de 1 GB por ano por família, com gzip, guardar não é problema. Se passar disso, o ADR decide guardar só `data` normalizado ou uma amostra.

### Régua da taxa válida (fixada em 2026-12-21, antes de abrir os corpos)

**Fonte:** especificação `opendata-loans` 1.0.1 (repositório `openapi`, commit `9116cf0`) e 1.1.0 (repositório `api-opendata-loans`, commit `bce8d25`), com o SHA-256 conferido contra `docs/especificacoes/VERSOES.md` em 2026-12-21. As duas versões têm o mesmo esquema de `personal-loans`. A única diferença entre os arquivos é o padrão do CNPJ, que na 1.1.0 aceita letras (`^[0-9A-Z]{12}[0-9]{2}$`). — **Fato** (comparação dos dois arquivos, 2026-12-21)

**O que a especificação diz** — **Fato** (mesmos arquivos):
- `data` tem pelo menos 1 item. Cada item exige `interestRates`, com 1 a 20 itens.
- Cada item de `interestRates` exige `referentialRateIndexer`, `rate`, `minimumRate`, `maximumRate` e `applications`. `applications` tem exatamente 4 faixas (`1_FAIXA` a `4_FAIXA`), cada uma com `indexer.rate` (mediana da taxa pré-fixada na faixa) e `customers.rate` (percentual de clientes na faixa).
- Todas as taxas são texto no padrão `^\d{1}\.\d{6}$`, em fração: `0.150000` = 15% e `1.000000` = 100%.
- `minimumRate` e `maximumRate` são a taxa efetiva mínima e máxima "no mês de referência". O texto não diz se a taxa é ao mês ou ao ano.
- Produto só pós-fixado: as 4 faixas trazem `indexer.rate` = `0.000000`, e o texto diz que `customers.rate` deve ser `1.000000`, sem deixar claro se em cada faixa ou no total.

**Regras** — decididas pela pessoa desenvolvedora. Um item de `interestRates` passa quando:
1. **Formato:** `rate`, `minimumRate`, `maximumRate` e todos os `indexer.rate` e `customers.rate` seguem o padrão `^\d{1}\.\d{6}$`.
2. **Ordem:** `minimumRate` ≤ `maximumRate`.
3. **Faixas:** `applications` tem 4 itens, com `1_FAIXA`, `2_FAIXA`, `3_FAIXA` e `4_FAIXA`, uma vez cada.
4. **Clientes:** a soma de `customers.rate` nas 4 faixas fica entre 0,99 e 1,01. Exceção: se as 4 faixas têm `indexer.rate` = `0.000000` (produto só pós-fixado), esta regra não se aplica, porque o texto é ambíguo.
5. **Preenchida:** `maximumRate` > 0. Taxa máxima zero não conta como taxa preenchida.

Um item de `data[]` tem taxa válida quando **todos** os seus itens de `interestRates` passam. A URL tem taxa válida no ciclo quando pelo menos um item de `data[]` tem taxa válida (critério de 2026-12-12).

**Só observação, fora da decisão:** medianas (`indexer.rate`) dentro de [`minimumRate`, `maximumRate`]; medianas crescentes da 1ª à 4ª faixa; respostas com mais de uma página (`meta.totalPages` > 1 ou `links.next` preenchido). A especificação não define essas relações. — **Inferência**

## Impacto no cronograma

- **O M6 já está dentro da v1.0** (CLAUDE.md, seção 10: M6 vem antes do M7 e do M10). O que seria novo está **fora da v1.0** até um ADR: as regras de negócio além do esquema, o SCD2, o cruzamento com o Copom e o histórico do Diretório.
- **Custo da validação:** 1 tarefa pequena de código (a opção no ciclo e testes sem rede), 14 rodadas manuais de cerca de 2 minutos e 1 sessão de análise depois dos 7 dias.
- **Calendário escolhido em 2026-12-12: opção A.**
  - Código depois do A2.3 e antes de 14/12.
  - Coleta de 14/12 a 20/12; análise em 21/12.
  - O M1 deve atrasar cerca de 1 dia (de 18/12 para 19/12). — **Inferência**
  - Descartada: opção B (coleta de 21/12 a 27/12, depois do M1), por cair no Natal, com mais risco de lacuna nas rodadas manuais.
- **Código da opção nova no ciclo:** decidido em 2026-12-12 que a pessoa desenvolvedora escreveria; no mesmo dia ela mudou para "o Claude escreve e eu reviso" (CLAUDE.md, seção 6).
- O M2 não é afetado. Os arquivos `.jsonl.gz` são evidência da validação, não o Parquet do M2, e não usam o Tópico 6.
- **Data da v1.0:** 2027-04-17, do replanejamento de 2026-12-11 (decisão da pessoa desenvolvedora em 2026-12-12; `progresso.md` atualizado).

## Riscos e limitações

- A taxa publicada é a **taxa de mercado por faixa**, não uma oferta individual. Nenhum resultado pode sugerir "quanto alguém pagaria". — **Inferência**, a conferir no texto da especificação.
- Comparação entre bancos: só linguagem de observação (CLAUDE.md, seção 4).
- Dados públicos de instituições, sem dados de pessoas. A LGPD não deve se aplicar. — **Inferência**
- 14 ciclos, 1 origem, 7 dias: é uma amostra pequena. Os resultados são Evidência, não Fato.
- As rodadas manuais podem falhar (computador desligado). A lacuna é registrada e nunca preenchida depois.
- A especificação 1.1.0 está em outro repositório, ainda `[VALIDAR]` como fonte oficial. A conformidade básica da pergunta 3 depende disso.

## Execução
- **Data:** de 2026-12-14 a 2026-12-20 (coleta concluída: 14 ciclos).
- **Quem:** ciclos rodados à mão, da origem 1, pela pessoa desenvolvedora ou pelo Claude a pedido dela (indicado por dia); o Claude confere os arquivos.
- **Fonte(s):** `data/medicoes/AAAA-MM-DD.jsonl` e `data/validacoes/V-09/*.jsonl.gz` (fora do git).
- **O que foi feito:** registro por dia (horário de Brasília); cada ciclo conferido: uma linha de corpo por registro com `corpo_sha256`, com o hash igual ao do registro.

| Dia | Ciclos (`ciclo_utc`, início em Brasília) | Resultado | Corpos | Observação |
|---|---|---|---|---|
| 14/12 | `22:00Z` (19h06) e `22:15Z` (19h18) | 52 `sucesso` e 1 `falha_conexao` em cada | 52 + 52 linhas, hash conferido em todas; 52 respostas 200 com `interestRates` | **Desvio:** os 2 ciclos tiveram 12 min de intervalo, os dois à noite. Cada endpoint recebeu 2 requisições em 12 min, acima de 1 a cada 15 min (ADR-002); sem repetição. A falha é do BCO MERCANTIL DO BRASIL S.A., fase `tls`, "certificate has expired" nos 2 ciclos (indício de certificado vencido, do ponto de vista deste monitor). Diretório: 200, 106 organizações, 53 URLs da rota. Coletor `0.3.1+6d9e4d8` e `0.3.1+062912c`, sem `-dirty`. |
| 15/12 | `14:00Z` (11h05) e `22:15Z` (19h18) | 52 `sucesso` e 1 `falha_conexao` em cada | 52 + 52 linhas, hash conferido em todas; 52 respostas 200 com `interestRates` em cada | BCO MERCANTIL DO BRASIL S.A., fase `tls`, "certificate has expired" nos 2 ciclos. Diretório: 200, 104 organizações, 53 URLs da rota. Coletor `0.3.1+b2ba66f`. Ciclos rodados pelo Claude, a pedido da pessoa desenvolvedora, no mesmo computador (origem 1). |
| 16/12 | `10:30Z` (7h31) e `22:00Z` (19h04) | manhã: 52 `sucesso` e 1 `falha_conexao`; noite: 52 `sucesso` e 1 `timeout` | 52 + 52 linhas, hash conferido em todas; 52 respostas 200 com `interestRates` em cada | Manhã: BCO MERCANTIL DO BRASIL S.A., mesma falha (5 ciclos seguidos desde 14/12). Noite: o BCO MERCANTIL respondeu com `sucesso`; CREFISA S.A. CFI com `timeout` na fase `tcp`. Diretório: 200, 104 organizações, 53 URLs da rota. Coletor `0.3.1+b2ba66f`. Ciclos rodados pelo Claude, como em 15/12. |
| 17/12 | `13:30Z` (10h41) e `22:15Z` (19h21) | 53 `sucesso` em cada | 53 + 53 linhas, hash conferido em todas; 53 respostas 200 com `interestRates` em cada | Primeiros ciclos da V-09 com as 53 URLs em `sucesso`: o BCO MERCANTIL DO BRASIL e a CREFISA responderam normalmente. Diretório: 200, 104 organizações, 53 URLs da rota. Coletor `0.3.1+d664fba`, já com a recusa do A2.4. Ciclos rodados pelo Claude, a pedido da pessoa desenvolvedora. |
| 18/12 | `13:00Z` (10h10) e `21:00Z` (18h11) | manhã: 53 `sucesso`; noite: 52 `sucesso` e 1 `5xx` | 53 + 53 linhas, hash conferido em todas; 53 e 52 respostas 200 com `interestRates` | Noite: ASA SOCIEDADE DE CREDITO FINANCIAMENTO E INVESTIMENTO S.A. com 503 e corpo HTML de 258.645 bytes, o primeiro 5xx da V-09. Entre os dois ciclos, a grade rodou 13 ciclos sem guardar corpo (A2.5). Diretório (noite): 200, 104 organizações, 53 URLs da rota. Coletor `0.3.1+f46662c`. Ciclos rodados pelo Claude, a pedido da pessoa desenvolvedora. |
| 19/12 | `12:30Z` (9h41) e `23:30Z` (20h43) | 53 `sucesso` em cada | 53 + 53 linhas, hash conferido em todas; 53 respostas 200 com `interestRates` em cada | Diretório: 200, 104 organizações, 53 URLs da rota. Coletor `0.3.1+2e8449e`. Ciclo da manhã rodado pela pessoa desenvolvedora; o da noite, pelo Claude, a pedido dela. |
| 20/12 | `14:15Z` (11h18) e `21:00Z` (18h04) | 53 `sucesso` em cada | 53 + 53 linhas, hash conferido em todas; 53 respostas 200 com `interestRates` em cada | Último dia da coleta: 14 ciclos no total, 2 por dia de 14/12 a 20/12. Diretório: 200, 104 organizações, 53 URLs da rota. Coletor `0.3.1+2e8449e`. Ciclos rodados pelo Claude, a pedido da pessoa desenvolvedora. |

A partir de 15/12: 1 ciclo de manhã e 1 à noite, com horas de intervalo. Os dois ciclos de 14/12 entram na contagem dos critérios, mas quase não mostram mudança ao longo do dia (pergunta 4). — **Opinião**

A pasta `data/validacoes/V-09/` tem também o arquivo `2026-12-12.jsonl.gz`, do teste do código em 12/12, anterior ao protocolo. Ele não entra na análise: os 14 ciclos são os 14 arquivos `AAAA-MM-DDTHHMMSSZ.jsonl.gz` de 14/12 a 20/12. — **Fato**

## Resultado
Origem 1 (residencial), de 14/12 a 20/12/2026, 14 ciclos, 53 URLs, 735 respostas 200. Script: `scripts/v09_analise.py`, que só lê arquivos locais e confere a régua com 10 casos antes de contar. Toda a seção é **Evidência** (n = 14 ciclos, 1 origem), salvo outro rótulo.

**Pergunta 1 — medida que decide:** 503 de 735 respostas 200 com taxa válida, **68,4%**. Por ciclo, de 67,3% a 69,2% (35 ou 36 URLs com taxa válida em cada ciclo). Ficou 1,6 ponto abaixo do limite de 70%, o que equivale a 1 URL a mais em todos os ciclos. O critério foi fixado antes da coleta e vale como está.

| Regra | Itens de `interestRates` que falharam (14 ciclos) |
|---|---|
| 1 Formato | 0 |
| 2 Ordem | 0 |
| 3 Faixas | 91 |
| 4 Clientes | 404 |
| 5 Preenchida | 266 |

No último ciclo, 17 URLs não têm taxa válida, e a regra 4 aparece em 14 delas. As somas de `customers.rate` que falham ficam abaixo de 1: 12 itens somam exatamente `0.500000` e 5 somam zero. É um indício de leituras diferentes do "percentual de clientes em cada faixa". — **Inferência**

**Pergunta 2 — escala:** a escala é fração (`1.000000` = 100%), pela especificação (**Fato**). Nos 2.663 itens com formato válido, a mediana de `minimumRate` é 1,29% e a de `maximumRate` é 3,82%. Isso sugere taxa ao mês, mas o período não está na especificação. — **Inferência** `[VALIDAR]` Há `maximumRate` = `1.000000` (100%) em 2 hosts.

**Pergunta 3 — versão:** todas as 735 respostas usam `/v1/` no caminho. O Diretório declara 1.1.0 em 623 e 1.0.1 em 112. As 735 têm os campos obrigatórios de `data`, `links`, `meta` e de cada item (conformidade básica). Como as duas versões têm o mesmo esquema de `personal-loans`, a diferença de versão não muda essa conta.

**Pergunta 4 — mudança:** `data` normalizado ficou igual nos 14 ciclos em 51 de 53 URLs (96%). O corpo inteiro ficou igual em 47 de 53. Em 4 URLs o hash do corpo muda sem `data` mudar, o que confirma a Hipótese do dicionário.

**Pergunta 5 — tamanho:** com 2 ciclos por dia, cerca de 560 KB por dia sem compressão e 100 KB com gzip. Em 18/12 foram 820 KB e 321 KB, por causa da página HTML de 258.645 bytes do 503.

**Outras contagens:** nenhuma resposta com `content_encoding` (ponto 16 do dicionário), fora de UTF-8 (ponto 12), sem JSON ou com `data` vazio. 162 das 735 respostas indicam mais de uma página (cerca de 12 URLs por ciclo, metade delas com taxa válida), e **só a 1ª página foi analisada**. Observação fora da decisão: nas 1.999 taxas pré-fixadas que passam na régua, as 4 medianas ficam dentro de [mínima, máxima] em 1.114 (56%) e são crescentes em 1.546 (77%).

## Efeito no projeto
- **Decisão pelo critério de 2026-12-12: Reduzir.** Sem manchete nova: o rumo "confiabilidade dos dados abertos de crédito" não vai para ADR.
- O M6 publica a taxa de preenchimento e de coerência das taxas como achado, com a régua de 2026-12-21.
- O histórico de taxas (SCD2) e o cruzamento com o Copom ficam fora da v1.0. Com `data` igual em 96% das URLs, o frescor (há quanto tempo o dado não muda) é o achado a observar. Uma semana é curta para concluir. — **Opinião**
- Guardar o corpo continua só nas validações. A conformidade do M6 precisa do corpo (dicionário, "Riscos", ponto 3), então um ADR antes do M6 decide como guardar. Com 1 ciclo a cada 15 min e gzip por ciclo, a conta daria cerca de 1,7 GB por ano, acima de 1 GB. Guardar `data` só quando ele muda deve ficar bem abaixo disso. — **Inferência**
- Seguir a paginação (`links.next`) pede requisições além do ADR-002 e é decisão de ADR. Até lá, todo resultado de taxa declara que vê só a 1ª página.
- Pendências: `[VALIDAR]` o período da taxa (ao mês ou ao ano) e a fonte oficial da 1.1.0 (`VERSOES.md`).
