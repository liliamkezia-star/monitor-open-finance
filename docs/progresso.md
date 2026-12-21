# Progresso

## Situação atual

- **Marco:** M1 — Coletor local, **concluído em 2026-12-18** (M0 concluído em 2026-10-29, PR #7). Próximo: M2 — Armazenamento, a partir de 2027-01-04 (depende do tópico 6).
- **Início do projeto:** 2026-10-12 (decisão da fase 07)
- **Estudo:** 2026-10-12 a 2027-03-27, replanejado em 2026-12-07 depois da pausa (rastreador; endereço em `CLAUDE.local.md`). M1 previsto até 2026-12-16; v1.0 prevista para 2027-04-17 (replanejada em 2026-12-11).
- **Última leitura do rastreador:** 2026-12-14 — tópicos 1 a 4 **dominados** (liberados em 17/10, 18/10, 22/10 e 24/10; revisão de memória em 07/12 com 18/20); tópicos 5 a 13 "não iniciado".
- **M1 até agora:** ADR-002 (frequência), ADR-003 (timeout), ADR-004 (consulta ao Diretório) e ADR-005 (lista que encolhe) aceitos; dicionário de dados v0; comando `python -m coletor.diretorio`; ciclo `python -m coletor.ciclo` (coletor 0.2.0), que mede as 53 URLs de `personal-loans` a partir do cache; 111 testes sem rede. A2.3 (coletor 0.3.0, esquema 2): gzip descomprimido com `content_encoding` registrado, e `coletor_versao` com `-dirty` para código sem commit; 124 testes sem rede. V-09 em andamento (corpo de `personal-loans`, coleta de 14/12 a 20/12), com a opção `--guardar-corpo`. Correções da auditoria (coletor 0.3.1; 133 testes sem rede). ADR-006 (indicadores) aceito. A2.4: o ciclo se recusa a começar a menos de 14 min do anterior. A2.5: grade de 15 min (`python -m coletor.grade`) com registro de lacunas; 150 testes sem rede. Grade testada em 18/12 (13 ciclos seguidos). V-09 concluída em 21/12: **Reduzir** (68,4%). Próximo: M2 a partir de 04/01.

## M0 — checklist do "pronto"

- [x] Estrutura inicial, `CLAUDE.md`, skills, `settings.json` e `PERMISSOES.md` (2026-10-10)
- [x] `docs/normas/`: textos, brutos, hashes, LEIAME com vigência reconfirmada em 2026-10-10
- [x] `docs/normas/sla.md` com todos os números citados e trechos conferidos (2026-10-10)
- [x] `docs/especificacoes/VERSOES.md`: commit fixado e hashes das 3 famílias do MVP (2026-10-10)
- [x] `docs/origem.md`
- [x] **V-01** — plano definido (2026-10-18): Vinhedo; tentativas manuais perto do M3; plano B depois de 14 dias · execução **adiada para perto do M3** (bloqueio declarado)
- [x] **V-03** — termos do Portal e do Diretório; limites por origem (2026-10-16; 3 itens `[VALIDAR]` registrados)
- [x] **V-02** — bloqueio de IP estrangeiro ou de nuvem · origem 1 feita em 2026-10-18 (53/53, com a raiz ICP-Brasil) · origem 2 **adiada para perto do M3**, depende da VM da V-01 (bloqueio declarado); origem 3 opcional
- [x] V-04 — carga em lote no BigQuery (2026-10-18: gratuita pelo pool compartilhado; custo só acima de 10 GiB de armazenamento ou 1 TiB de consultas por mês; reconferir antes do M9)
- [x] V-05 — licença das especificações (2026-10-18: sem licença declarada; YAMLs continuam fora do git)
- [x] V-06 — classe de frequência dos endpoints (2026-10-16, junto com a V-03: as 6 rotas do MVP são "Baixa")
- [x] V-07 — Manual de Escopo de Dados 8.0 (2026-10-18: vigente a partir de 3/11/2026; define os dados obrigatórios, não as instituições; 1 `[VALIDAR]`)
- [x] V-08 — termos do GitHub Actions (herdada; reconferir antes do M7)
- [x] ADR-001 escrito pela pessoa desenvolvedora (mentoria pela skill `adr`) e aceito
- [x] Revisão de todos os arquivos do M0 pela pessoa desenvolvedora (2026-10-29)
- [x] `git init` e primeiro commit, sem segredos, feitos pela pessoa desenvolvedora (`52976fa`, 2026-10-10)

## M1 — checklist do "pronto"

- [x] Coleta local de 1 família (`personal-loans`) em todas as instituições do Diretório que publicam a rota: 53 URLs de 104 organizações (2026-12-18)
- [x] Cada medição grava status, tempo total e as 5 fases, timestamp UTC e Brasília, origem, versão do coletor e da API e hash do corpo (dicionário de dados)
- [x] Respeita o intervalo do ADR-002: recusa a menos de 14 min (A2.4) e grade de 15 min com registro de lacunas (A2.5); grade testada em 2026-12-18 com 13 ciclos seguidos
- [x] ADR-006 dos indicadores aceito (2026-12-14): disponibilidade pelo status (IN 615, 5.4.1) e conformidade pelo corpo
- [x] Testes sem rede cobrem timeout (por fase), erro de TLS, 4xx/5xx e "200 com corpo inválido": 150 testes em `unittest`, escolha da pessoa desenvolvedora (2026-12-12); o pytest roda esses testes sem mudança e entra no CI do M7

## Dependências de estudo por marco

| Marco | Tópicos | Situação em 2026-10-31 |
|---|---|---|
| M0 | — | concluído |
| M1 | 1, 2, 3 | concluído (2026-12-18) |
| M2 | 6 | bloqueado |
| M3 | 4, 5 | bloqueado (4 dominado; 5 não iniciado) |
| M4 | 7 | bloqueado (e condicionado à V-01) |
| M5 | 8, 9 | bloqueado |
| M6 | 10 | bloqueado |
| M7 | 11 | bloqueado |
| M9 | 12 | bloqueado |
| M10 | 13 | bloqueado |

## Entradas para o ADR de frequência do M1

Saídas da V-03 e da V-06, para não se perderem até o M1 (decisão final no ADR):

**Atendidas em 2026-10-29** pelo ADR-002 (frequência, PR #9) e pelo ADR-003 (timeout, PR #10). O p95 de referência continua valendo para o M5. Lista mantida como histórico.

- **APIs das instituições:** 1 requisição a cada 15 min por endpoint, mantida. A margem é de mais de 7.500 vezes sobre qualquer limite publicado (V-03, pergunta 2).
- **Diretório:** consultar 1 vez por dia, de preferência com requisição condicional pelo `ETag`, e manter a última lista válida se ele falhar. O guia do Diretório recomenda "revalidação diária" (V-03, Diretório).
- **Timeout:** a tabela oficial dá 15 s para as rotas do MVP. É uma referência para o timeout do coletor.
- **HTTP 429:** registrar e nunca retentar em rajada.
- **p95 de referência no M5:** 4.000 ms para as 6 rotas (classe Baixa; IN 615, 5.3.2, III).

## Bloqueios e riscos ativos

- V-01: região de origem irreversível (escolha: Vinhedo). "Out of host capacity" pode atrasar o M3 em até 14 dias (gatilho do plano B). VM parada por 7 dias pode ser recuperada pela Oracle; por isso a VM só é criada perto do M3.
- V-02: bloqueio de IP de **nuvem** (não só estrangeiro) é uma Hipótese nova; se confirmada, afeta o coletor 24/7.
- Janela de 90 dias: com a coleta 24/7 prevista para fevereiro de 2027 (a partir de 01/02, depois da pausa de novembro), a janela só completa em maio; a v1.0 declara a janela parcial.
- Fontes oficiais que mudam (termos do Portal, página Referência da wiki): reconferir versão e data antes de publicar resultados.

## Diário

Entradas curtas, mais recente no topo: data · o que foi feito · o que ficou · próximo passo · tópicos usados.

### 2026-12-21
- **Feito:** V-09 concluída. Registro de 19 e 20/12 (14 ciclos no total); especificações 1.0.1 e 1.1.0 de `opendata-loans` baixadas para `data/especificacoes/` (fora do git), com o SHA-256 conferido contra o `VERSOES.md`; régua da taxa válida (5 regras) fixada em commit próprio **antes** de abrir os corpos; script `scripts/v09_analise.py`, que só lê arquivos locais e confere a régua com 10 casos antes de contar. Resultado: 503 de 735 respostas 200 com taxa válida (68,4%), **Reduzir** pelo critério de 12/12. A regra 4 (soma de clientes) responde pela maior parte das falhas; `data` ficou igual em 51 de 53 URLs nos 7 dias; cerca de 12 URLs por ciclo têm mais de uma página, e só a 1ª foi analisada.
- **Correção:** a contagem de ciclos da V-09 estava 1 acima desde a noite de 18/12 ("11 de 14" eram 10); corrigida no diário de 18/12.
- **Decisão:** escolhas da régua pela pessoa desenvolvedora: soma de clientes entre 0,99 e 1,01; item válido só com todas as taxas válidas; taxa máxima zero não conta como preenchida.
- **Autoria:** a pessoa desenvolvedora digitou o registro, a régua e o script, a partir do texto proposto pelo Claude, que escreveu e testou o script antes, aplicou o texto do resultado a pedido dela, rodou ciclos de 19 e 20/12 e conferiu os arquivos.
- **Ficou:** ADR antes do M6 sobre guardar o corpo e seguir a paginação; `[VALIDAR]` do período da taxa e da fonte oficial da 1.1.0.
- **Próximo passo:** M2 a partir de 04/01 (tópico 6).
- **Tópicos usados:** 1 (leitura de JSON, contagem por categoria, `except` estreito) e 3 (casos feitos à mão a partir da régua, antes do código).

### 2026-12-18
- **Feito:** conferência do "pronto" do M1, item por item (checklist acima): **M1 concluído**. Primeiro teste real da grade (`python -m coletor.grade --origem 1`), das 10h15 às 13h30: 13 ciclos de 53 medições, cada um começando até 1,3 s depois do horário, e uma única lacuna, a esperada (`intervalo_minimo` às 10h15, porque o ciclo da V-09 tinha sido às 10h10). Primeiras respostas 5xx vistas pelo monitor: BCO DO NORDESTE DO BRASIL com 500 em 3 ciclos (12h00, 12h15 e 12h45) e ASA SCFI com 503 e página HTML no ciclo da noite; BCO LOSANGO com 400 às 13h30. São indícios de instabilidade do ponto de vista deste monitor, com amostra pequena demais para conclusão. V-09, dia 5: 2 ciclos, 10 de 14 no total.
- **Decisão:** o critério "pytest sem rede" fica cumprido pelos testes em `unittest`: o pytest roda os mesmos testes, e entra no CI do M7.
- **Autoria:** a pessoa desenvolvedora escreveu esta entrada e o checklist do M1, a partir do texto proposto pelo Claude; o Claude rodou os ciclos da V-09 e conferiu os arquivos.
- **Ficou:** V-09, dias 6 e 7 (19 e 20/12); análise da V-09 em 21/12.
- **Próximo passo:** V-09 até 20/12; M2 a partir de 04/01 (tópico 6).
- **Tópicos usados:** 1 e 3 (conferência dos critérios contra o código e os testes).

### 2026-12-17
- **Feito:** A2.5: comando `python -m coletor.grade --origem N`, que roda um ciclo em cada :00, :15, :30 e :45 UTC até o Ctrl+C. Nunca sobrepõe nem recupera: um horário perdido vira lacuna em `data/lacunas/` (`ciclo_anterior_atrasado`, `coletor_parado` com tolerância de 30 s, `diretorio_indisponivel_sem_lista` e o motivo novo `intervalo_minimo`; dicionário, seção 2). Uma segunda grade da mesma origem se recusa a ligar (trava por porta local, conferida com dois processos reais). O miolo do `main` do ciclo virou `rodar_ciclo`, que devolve o motivo de não ter medido. 9 testes novos, com relógio falso; 150 no total. V-09, dia 4: 2 ciclos com as 53 URLs em `sucesso`, 8 de 14 no total.
- **Decisão:** o tempo com a grade desligada não vira lacuna no M1 (decidido pela pessoa desenvolvedora; volta no M4). Tolerância de 30 s, e não 1 min como no plano: o ciclo leva ~10 s até a primeira medição, e com 1 min o ciclo seguinte cairia na recusa de 14 min.
- **Autoria:** o Claude escreveu o código, os testes e esta entrada, e rodou os ciclos de 17/12 a pedido da pessoa desenvolvedora, que revisa antes do commit.
- **Ficou:** rodar a grade de verdade por cerca de 1 hora (4 ciclos), depois da V-09 ou combinada com ela; conferir o "pronto" do M1; V-09, dias 5 a 7; análise da V-09 em 21/12.
- **Próximo passo:** checklist do "pronto" do M1 (18/12).
- **Tópicos usados:** 1 (laço com condição de parada, registro no mesmo formato) e 3 (testes sem rede com relógio falso).

### 2026-12-16
- **Feito:** A2.4: antes de medir, o ciclo confere o último ciclo da mesma origem e sai com 1, sem nenhuma requisição, se o `ciclo_utc` já foi medido ou se passaram menos de 14 min (dicionário, ponto 17). 8 testes novos, um deles para a regra "uma falha nunca é repetida no mesmo ciclo" (ADR-002, decisão 4: timeout, 5xx e 429); 141 no total. V-09, dias 2 e 3: 4 ciclos com corpos conferidos, 6 de 14 no total. O BCO MERCANTIL DO BRASIL voltou a responder na noite de 16/12, depois de 5 ciclos seguidos com falha de certificado vencido; CREFISA com 1 `timeout` na fase `tcp`.
- **Pausa:** 15/12 sem sessão de desenvolvimento, só a coleta da V-09. O A2.4, previsto para 15/12, foi feito em 16/12.
- **Autoria:** o Claude escreveu o código, os testes e esta entrada, e rodou os ciclos de 15 e 16/12 a pedido da pessoa desenvolvedora, que revisa antes do commit.
- **Ficou:** A2.5; V-09, dias 4 a 7; análise da V-09 em 21/12.
- **Próximo passo:** A2.5 (grade de 15 min, ciclo atrasado que não sobrepõe o seguinte e registro de lacunas).
- **Tópicos usados:** 1 (leitura defensiva de arquivo) e 3 (testes sem rede com arquivos temporários).

### 2026-12-14
- **Feito:** ADR-006 aceito (indicadores: disponibilidade pela regra literal da IN 615, 5.4.1, sobre o `status`; `timeout` e `falha_conexao` fora da conta, com a taxa de medições sem resposta publicada ao lado; `erro_coletor` como lacuna; conformidade do M1 = JSON válido entre os 2xx; p95 com o `timeout` ordenado como "acima de 15 s"); dicionário (pontos 3, 13 e 15) e `sla.md` atualizados, com linha nova da IN 615, 5.2 (PR #21). V-09, dia 1: Diretório (106 organizações, 53 URLs) e 2 ciclos com corpos conferidos (52 de 52 hashes em cada); falha de TLS por certificado vencido do BCO MERCANTIL DO BRASIL nos 2 ciclos. Também de 12/12, depois da entrada daquele dia: `--guardar-corpo` (PR #19); auditoria do código com 5 correções (PR #20, coletor 0.3.1): um arquivo de corpos por ciclo (acrescentar ao arquivo do dia deixava ilegível o que viesse depois de um ciclo interrompido), limite de 10 MiB para todo corpo, 6 testes sem rede do prazo por fase (ADR-003), `User-Agent` com a versão, docstring; 133 testes.
- **Desvio:** os 2 ciclos de 14/12 começaram com 12 min de intervalo (19h06 e 19h18): 2 requisições por endpoint em 12 min, acima de 1 a cada 15 min (ADR-002). Registrado na V-09; sem repetição. O A2.5 passa a impedir um ciclo a menos de 15 min do anterior.
- **Autoria:** o Claude escreveu o ADR-006, as correções da auditoria, esta entrada e o registro da V-09; a pessoa desenvolvedora revisou, aceitou o ADR-006 e rodou os ciclos.
- **Ficou:** V-09, dias 2 a 7 (1 ciclo de manhã e 1 à noite); A2.4 e A2.5; análise da V-09 em 21/12.
- **Próximo passo:** A2.4 (15/12).
- **Tópicos usados:** 1 (falha da resposta × falha do monitor) e 3 (testes sem rede com servidor local e dublês).

### 2026-12-12
- **Feito:** V-09 aberta (`docs/validacoes/V-09_corpo-personal-loans.md`): 7 dias guardando o corpo de `personal-loans` para decidir o rumo "confiabilidade dos dados abertos de crédito"; critérios fixados antes da coleta (por URL com 200, taxa preenchida e coerente: seguir ≥ 70%, reduzir 40–70%, cortar < 40%); calendário A (coleta de 14/12 a 20/12; M1 deve atrasar cerca de 1 dia); v1.0 passa a 2027-04-17. A2.3: (1) resposta com gzip apesar do `identity` é descomprimida depois do `chunked`/`Content-Length`, com limite de 10 MiB, e o campo novo `content_encoding` registra o cabeçalho; gzip quebrado ou outra codificação vira `corpo_invalido` em 2xx (dicionário, ponto 16; coletor 0.3.0, esquema 2); (2) 2xx sem corpo: registro sem mudança, contagem para o ADR-006 (ponto 13); (3) JSON fora de UTF-8: mantido, conferir na V-09 (ponto 12); (4) `coletor_versao` termina em `-dirty` quando `coletor/` tem mudança sem commit. 13 testes novos, 124 no total.
- **Autoria:** a pessoa desenvolvedora fez o desenho do gzip nas respostas da mentoria, o código do `descomprimir_corpo` e a primeira versão dos testes; o Claude converteu os testes para `unittest`, escreveu o item 4, o dicionário, a V-09 e esta entrada. Revisão pela pessoa desenvolvedora antes do commit.
- **Ficou:** opção `--guardar-corpo` no ciclo (escrita pela pessoa desenvolvedora, antes de 14/12); atualizar o cache do Diretório e rodar o primeiro ciclo real com o 0.3.0; ADR-006 (inclui 2xx sem corpo e `erro_coletor`).
- **Próximo passo:** `--guardar-corpo`; ADR-006 na segunda (14/12).
- **Tópicos usados:** 1 (exceção pelo nome, falha da resposta × falha do monitor) e 3 (testes sem rede com `mock.patch.object`).

### 2026-12-11
- **Feito:** A2.2 — ciclo de medições (`coletor/ciclo.py`, `python -m coletor.ciclo --origem 1`): lê o cache do Diretório, mede cada URL distinta de `opendata-loans/personal-loans` uma vez (regra da V-02; 53 URLs de 42 organizações no cache de 02/11), em sequência, com pausa de 1 s só entre duas medições, o mesmo `ciclo_utc` para o ciclo inteiro e o `diretorio_etag` preenchido. Pendências da auditoria de 30/10 resolvidas: o `UnicodeError` de host malformado virou `falha_conexao` na fase `dns`, e uma URL sem `/vN/` é medida com `versao_major` nulo (ponto 4). Rede de segurança do laço: um erro inesperado vira a categoria nova `erro_coletor` e as outras instituições continuam (ponto 15). Lista velha no cache: o ciclo mede e avisa acima de 2 dias (ponto 14). Coletor 0.2.0. 16 testes novos, 111 no total, entre eles "uma instituição falha e as outras continuam".
- **Autoria:** o Claude escreveu o código, os testes e o dicionário; a pessoa desenvolvedora decidiu `erro_coletor`, `versao_major` nulo e a regra da lista velha, e revisou e aprovou tudo.
- **Ficou:** rodar um ciclo real (o cache do Diretório é de 2026-11-02; atualizar antes); no ADR-006, decidir que `erro_coletor` não conta nos indicadores; A2.3 (gzip, pontos 12 e 13, `coletor_versao` sem marca de código sem commit).
- **Próximo passo:** A2.3 e ADR-006.
- **Tópicos usados:** 1 (registro no mesmo formato para sucesso e falha; uma falha não para as outras) e 3 (testes sem rede com dublês de `medir`, `dormir` e `mostrar`).

### 2026-12-08
- **Feito:** retomada depois da pausa de 2026-11-03 a 2026-12-06 (férias e processos seletivos). Revisão de memória dos tópicos 1 a 4 no rastreador (07/12, 18/20; ponto fraco reincidente: `assert` comparando o dicionário inteiro com uma string). Releitura do ADR-004, do ADR-005, de `coletor.py` e de `diretorio.py`; 95 testes sem rede verdes. O PR do A2.1 já estava mergeado (#14, 2026-11-02). Cronograma replanejado: M1 até 2026-12-16, estudo até 2027-03-27, v1.0 prevista para 2027-04-10.
- **Autoria:** entrada escrita pelo Claude do chat de estudo, a pedido da pessoa desenvolvedora.
- **Ficou:** A2.2. Pendências da auditoria de 2026-10-30: `UnicodeError` de host malformado e `ValueError` de URL sem `/vN/` escapam sem registro (A2.2); resposta com gzip apesar do `identity` vira `corpo_invalido` falso e `coletor_versao` não marca código sem commit (A2.3). Decidir o que o ciclo faz com uma lista velha no cache (`validada_em`, ADR-004).
- **Próximo passo:** A2.2 — laço pelas 53 URLs a partir do cache, começando pelo teste "uma instituição falha e as outras continuam".
- **Tópicos usados:** nenhum código; revisão dos tópicos 1 a 4.

### 2026-11-02
- **Feito:** A2.1, adiantado em 1 dia — comando separado `python -m coletor.diretorio` (`coletor/diretorio.py`): até 3 tentativas com pausas de 5 s e 10 s, só em falha que pode passar sozinha; cache atômico com lista, `ETag` e `validada_em`; registro em `data/diretorio/consultas.jsonl`. ADR-004 e ADR-005 aceitos. Lista real: sem paginação, 105 organizações; em `personal-loans`, 54 entradas para 53 URLs, nenhuma compartilhada entre organizações, nenhum host só com IPv6 e 40 de 45 hosts com mais de um IPv4 (dicionário, pontos 5 e 8). 53 testes novos, 95 no total. O pente fino achou 2 bugs, corrigidos com um teste que falhava antes: JSON fundo derrubava o comando sem registro ao gravar; corpo fora de UTF-8 era aceito com o texto corrompido. 4 consultas reais ao Diretório para validar (o `304` real funcionou).
- **Autoria:** a pessoa desenvolvedora fez o desenho nas respostas de cada passo, a primeira versão da tentativa e do laço, `TestMotivoListaInvalida` e as decisões. O Claude escreveu as versões corrigidas, o cache, o comando, as outras classes de testes, os ADRs e o pente fino.
- **Revisão:** cache, comando, correções e testes escritos pelo Claude aprovados pela pessoa desenvolvedora (2026-11-02).
- **Ficou:** pontos menores do pente fino (`NaN`, `OrganisationId` só com espaços ou repetido, `304` com outro `ETag`, truncado com `status` nulo, redirecionamentos, tamanho do corpo, temporário órfão); Hipótese do `304` raro (ADR-004).
- **Próximo passo:** PR do A2.1; depois, A2.2.
- **Tópicos usados:** 1 (retentativa, `except` pelo nome, `.get` que esconde erro) e 3 (testes sem rede com injeção).

### 2026-10-31
- **Feito:** A1.5 — testes sem rede do coletor (`tests/test_coletor.py`, `unittest`, 42 testes), escritos pela pessoa desenvolvedora com mentoria; parte das correções nos testes e as correções no coletor foram escritas pelo Claude e revisadas por ela. Os testes acharam **4 bugs**, corrigidos com um teste que falhava antes: tamanho de pedaço `chunked` fora de `1*HEXDIG`; `Content-Length` com `¹²³` derrubava o coletor (`ValueError` sem tratamento); `e_json` aceitava `NaN`/`Infinity` e caía com aninhamento fundo (`RecursionError`); 1xx intermediário (ex.: `103 Early Hints`) fazia um 200 virar `falha_conexao` (achado no pente fino). Coletor 0.1.1. Dicionário: risco do ponto 4 (URLs do Diretório) e pontos 11 a 13. Rastreador relido.
- **Ficou:** pontos 12 (JSON fora de UTF-8) e 13 (2xx sem corpo) do dicionário, para o A2.3; `coletor_versao` não marca quando o código rodado tem mudanças sem commit.
- **Próximo passo:** PR do A1.5; depois, semana A2 do cronograma.
- **Tópicos usados:** 3 (testes; feitos com `unittest`, escolha da pessoa desenvolvedora); 1 (os pontos fracos ".get com padrão esconde erro" e "expectativa errada no teste" apareceram de novo e foram corrigidos na revisão).

### 2026-10-30
- **Feito:** A1.4 — coletor v1 (`coletor/coletor.py`, PR #12): um endpoint fixo (CREFISA, `personal-loans`), `socket` + `ssl` com fases DNS/TCP/TLS/primeiro byte/download, prazo total de 15 s (ADR-003), raiz ICP-Brasil conferida por SHA-256, um JSONL por dia UTC com 29 campos. Escrito pela pessoa desenvolvedora com mentoria; no pente fino pedido por ela, o Claude revisou e reescreveu partes, e ela revisou. `tzdata` no `requirements.txt` (ponto 6). Dicionário: pontos 8 a 10. Conferido rodando: 1 medição com sucesso e timeout forçado com `--prazo 0.05`.
- **Ficou:** testes sem rede (A1.5).
- **Próximo passo:** A1.5.
- **Tópicos usados:** 1 (registro no mesmo formato para sucesso e falha) e 2 (medição por fases com `socket`/`ssl`/`perf_counter`).

### 2026-10-29
- **Feito (tarde):** M1 aberto (PR #8). ADR-002 aceito (PR #9): 15 min por endpoint em grade fixa UTC, chamadas em sequência com pausa de 1 s, sem sobreposição nem retentativa, 429 registrado, Diretório 1 vez por dia com `ETag`. ADR-003 aceito (PR #10): prazo total de 15 s de relógio com a fase registrada; 504 não é timeout; Diretório com 60 s. Dicionário de dados v0 (PR #11), com os pontos 1, 6 e 7 aceitos.
- **Feito (fim do dia):** revisão do M0 concluída pela pessoa desenvolvedora (hashes, trechos e links conferidos); errata do ADR-001 (5.3 → 5.3.2, V); PR #7 mergeado. **M0 concluído.** Rastreador relido: tópicos 1 a 4 dominados, M1 liberado. README com status M1.
- **Próximo passo:** M1 — ADR de frequência (entradas acima) e escolha do modo de código do coletor.
- **Feito:** ADR-001 aceito (PR #6): medir do Brasil, com a origem registrada em cada medição; caminho A → B pelo Parquet diário; GitHub Actions nunca coleta. Pendências da V-01 e da V-02 (origem 2) viraram gatilhos de revisão. Conferência do "pronto" do M0. `.gitattributes` com `*.jsonl text eol=lf`: com `core.autocrlf=true`, a cópia local das evidências da V-02 ganhava CRLF e o SHA-256 deixava de bater com o registrado (o conteúdo no git estava certo).
- **Ficou:** revisão de todos os arquivos do M0 pela pessoa desenvolvedora; reler o rastreador antes de declarar o M1; `[VALIDAR]` da V-03, da V-07, da V-04 (M9) e do `VERSOES.md` (M6).
- **Próximo passo:** revisão final do M0; depois, marco M1 e status do README.
- **Tópicos usados:** nenhum (só documentação).

### 2026-10-18
- **Correção (2026-10-29):** o script local da V-02 e a V-04 foram feitos no mesmo dia, à tarde (PRs #4 e #5). O script foi escrito pelo Claude e revisado pela pessoa desenvolvedora (V-02, "Execução").
- **Feito:** rastreador relido (tópico 1 dominado). V-01, passos 2 e 3: Vinhedo (Opinião), tentativas manuais perto do M3 para evitar a recuperação por ociosidade, plano B depois de 14 dias. V-02 ampliada para 3 origens (residencial, nuvem no Brasil, exterior). V-05 concluída (sem licença declarada). V-07 concluída (IN 759 guardada em `docs/normas/`; vigente a partir de 3/11/2026; define os dados obrigatórios, não as instituições). Rascunhos da mentoria revisados pela pessoa desenvolvedora.
- **Ficou:** V-02 (script local da origem 1), V-04; ADR-001; revisão dos arquivos do M0; `[VALIDAR]` da V-03 e da V-07 (Resolução Conjunta nº 1/2020); passo 4 da V-01 (criar a conta).
- **Próximo passo:** script local da V-02 (origem 1), escrito pela pessoa desenvolvedora com o tópico 1.
- **Tópicos usados:** 1 (desenho do registro e da regra de não retentar na V-02); nenhum código escrito.

### 2026-10-16
- **Feito:** V-03 concluída: termos do Portal (omissos sobre coleta automatizada; reprodução proibida, daí a regra "dado com fonte, sem cópia da página"); Diretório (sem termos para a lista pública, sem `robots.txt`; guia recomenda revalidação diária); limite por origem aplicável a Dados Abertos e a divergência de TPM (500 na tabela × 1.000 na norma) registradas. V-06 concluída junto (6 rotas "Baixa", p95 de 4.000 ms). Política para `robots.txt` aceita. Rastreador relido.
- **Ficou:** V-01, V-02, V-04, V-05 e V-07; ADR-001; revisão dos arquivos do M0; `[VALIDAR]` da V-03 (Res. BCB 294/2023, versão mais nova do guia do Diretório, marcação "aplicável" por endpoint).
- **Próximo passo:** V-01 (guiada, antes de criar a conta); commit das validações pela pessoa desenvolvedora.
- **Tópicos usados:** nenhum (só leitura de documentos; nenhum código).

### 2026-10-10
- **Feito:** base do M0 criada com a mentoria (estrutura, CLAUDE.md, skills, permissões, normas, SLA, especificações, modelos de validação e ADR, origem). Vigência da IN 615 e da IN 706 reconfirmada; textos idênticos aos guardados.
- **Ficou:** V-01 a V-07; ADR-001; revisão e primeiro commit.
- **Próximo passo:** semana de 12/10 — V-01 (guiada) e V-03.
- **Tópicos usados:** nenhum.
