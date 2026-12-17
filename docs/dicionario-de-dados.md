# Dicionário de dados

- **Situação:** esboço v0 (2026-10-29, bloco A1.3). Fica completo no M1 e vira o esquema do Parquet diário no M2 (CLAUDE.md, seção 10).
- **Base:** registro da V-02 (`scripts/v02_rodada.py`), ADR-001 (origem), ADR-002 (ciclos e lacunas), ADR-003 (timeout e fase), "pronto" do M1.

## 1. Registro de uma medição

Uma linha JSON por requisição (JSON Lines, UTF-8, fim de linha LF). Sucesso e falha usam **o mesmo formato**: o que não se aplica fica `null`, e nenhum campo some (tópico 1).

**Chave natural:** (`ciclo_utc`, `origem`, `url`). Pelo ADR-002, há no máximo uma medição por endpoint, por ciclo e por origem, e a unidade é a URL distinta, como na V-02 ("Unidade"). É essa chave que permite a recarga idempotente do M2. Ver o ponto em aberto 5 (URL de mais de uma instituição).

### 1.1 Quando e de onde

| Campo | Tipo | Nulo | Exemplo | Regra / fonte |
|---|---|---|---|---|
| `esquema_versao` | inteiro | não | `2` | Sobe a cada mudança deste formato. `1` até o coletor 0.2.0; `2` a partir do 0.3.0 (campo `content_encoding`, ponto 16) |
| `ciclo_utc` | texto ISO 8601 | não | `"2026-10-30T12:15:00Z"` | Início do ciclo na grade de 15 min (ADR-002) |
| `timestamp_utc` | texto ISO 8601, com ms | não | `"2026-10-30T12:15:03.412Z"` | Momento **antes** da requisição (IN 615, 5.3.2, V) |
| `timestamp_brasilia` | texto ISO 8601, com fuso | não | `"2026-10-30T09:15:03.412-03:00"` | O mesmo instante no horário de Brasília. As faixas de 1 minuto da norma são no horário de Brasília (IN 615, 5.4.2, I, inf. adicionais). Calculado com o fuso `America/Sao_Paulo`, não com −3 fixo. No Windows, o `zoneinfo` precisa do pacote `tzdata` (ver ponto em aberto 6) |
| `origem` | inteiro (1, 2, 3) | não | `1` | 1 residencial no Brasil, 2 nuvem no Brasil, 3 exterior (ADR-001; V-02) |
| `coletor_versao` | texto | não | `"0.3.0+a1b2c3d"` | Versão do coletor e commit curto, para separar séries se o método mudar — **Opinião**. A partir do 0.3.0, termina em `-dirty` quando o pacote `coletor/` tem mudança sem commit, ou quando o `git status` falha (na dúvida, não afirma que o código é o do commit). Mudanças fora de `coletor/` (ex.: `docs/`) não marcam. Sem git, fica só a versão |

### 1.2 O que foi medido

| Campo | Tipo | Nulo | Exemplo | Regra / fonte |
|---|---|---|---|---|
| `instituicao_id` | texto (UUID) | não | `"9294c0e8-…"` | `OrganisationId` do Diretório (identificador estável) |
| `instituicao_nome` | texto | sim | `"CREFISA S.A. CFI"` | `OrganisationName` do Diretório, só para leitura humana |
| `familia` | texto | não | `"opendata-loans"` | Nome da família como no `VERSOES.md` (pasta `swagger-apis/<família>`) |
| `rota` | texto | não | `"/personal-loans"` | Rota do MVP (V-06) |
| `url` | texto | não | `"https://…/opendata-loans/v1/personal-loans"` | URL exata chamada, sem parâmetros |
| `versao_api` | texto | sim | `"1.1.0"` | `ApiVersion` declarada no Diretório (V-02; nota do `VERSOES.md`) |
| `versao_major` | inteiro | sim | `1` | Tirada do caminho da URL (`/v1/`). A norma mede por versão major (IN 615, 5.3.2, I, e 5.4.2, II, inf. adicionais). `null` quando o caminho não tem `/vN/` (ponto 4) |
| `diretorio_etag` | texto | sim | `"\"5f1e…\""` | `ETag` da lista do Diretório usada no ciclo (ADR-002), para auditoria. Com o `consultas.jsonl`, diz a idade da lista usada (ponto 14) |

### 1.3 Resultado

| Campo | Tipo | Nulo | Exemplo | Regra / fonte |
|---|---|---|---|---|
| `categoria` | texto (lista fechada) | não | `"sucesso"` | Uma de: `sucesso`, `corpo_invalido`, `3xx`, `4xx`, `5xx`, `timeout`, `falha_conexao`, `erro_coletor`. As seis da V-02 mais `3xx` (seção 4, ponto 7) e `erro_coletor` (ponto 15); o ADR-003 só muda **quando** acontece um `timeout`. `sucesso` = status 2xx com corpo JSON válido; `corpo_invalido` = status 2xx sem JSON válido; `erro_coletor` = erro que o coletor não previu, sem resultado da instituição. **Não** é o indicador: como cada medição conta na disponibilidade (pelo `status`) e na conformidade (pelo corpo) está no ADR-006 |
| `status` | inteiro | sim | `200` | Status HTTP; `null` quando não houve resposta (tópico 1) |
| `fase_falha` | texto (lista fechada) | sim | `"tls"` | Só em `timeout` e `falha_conexao`. Mínimo: `conexao`, `primeiro_byte`, `download`; com medição por fases: `dns`, `tcp`, `tls` no lugar de `conexao` (ADR-003, decisão 3) |
| `erro_tipo` | texto | sim | `"SSLError"` | Nome da exceção (V-02) |
| `erro_detalhe` | texto (até 300 caracteres) | sim | `"CERTIFICATE_VERIFY_FAILED …"` | Mensagem cortada (V-02) |

### 1.4 Tempos

Todos em milissegundos, número decimal. Cada fase é a **duração daquela fase**, não o tempo acumulado (o `curl -w` mostra acumulado; tópico 2).

| Campo | Tipo | Nulo | Regra / fonte |
|---|---|---|---|
| `tempo_total_ms` | decimal | sim | De antes da requisição até o último byte (IN 615, 5.3.2, V). `null` em `timeout` (ADR-003, decisão 3) e em `falha_conexao` (não houve resposta) |
| `tempo_decorrido_ms` | decimal | não | Tempo até a medição terminar, inclusive em falha. Serve para auditar o prazo de 15 s (ADR-003, gatilho "medições acima do prazo") |
| `tempo_dns_ms` | decimal | sim | Resolução do nome |
| `tempo_tcp_ms` | decimal | sim | Conexão TCP |
| `tempo_tls_ms` | decimal | sim | Negociação TLS |
| `tempo_primeiro_byte_ms` | decimal | sim | Do envio da requisição ao primeiro byte da resposta. Tempo do servidor ≈ TTFB − TCP, porque o TCP custa cerca de uma ida e volta (tópico 2) — **Inferência** |
| `tempo_download_ms` | decimal | sim | Do primeiro ao último byte |

As fases ficam `null` quando a forma de medir não as separa (ADR-003) ou quando a medição falhou antes delas.

### 1.5 Corpo da resposta

O corpo **não** é guardado, como na V-02 ("Registro"). Ficam só:

| Campo | Tipo | Nulo | Regra / fonte |
|---|---|---|---|
| `corpo_bytes` | inteiro | sim | Tamanho do corpo **depois** de juntar o `chunked` e de descomprimir o gzip (ponto 16). O hash usa os mesmos bytes |
| `corpo_sha256` | texto (64 hex) | sim | Hash do corpo ("pronto" do M1). Permite ver se a resposta mudou sem guardar o conteúdo. Se o corpo tiver campos que mudam a cada chamada (data e hora, por exemplo), o hash muda sem o conteúdo mudar — **Hipótese**, a conferir no coletor v1 |
| `content_type` | texto | sim | Cabeçalho `Content-Type` |
| `content_encoding` | texto | sim | Cabeçalho `Content-Encoding` como veio; nulo se ausente (ponto 16). Desde o esquema 2 |

## 2. Registro de uma lacuna

Pelo ADR-002, um ciclo que não começa (porque o anterior atrasou ou o coletor estava parado) vira lacuna e nunca é preenchido. Fica num arquivo à parte, para não misturar "não medi" com "medi e falhou".

Quem grava é a grade (`python -m coletor.grade --origem N`, a partir do A2.5), em `data/lacunas/AAAA-MM-DD.jsonl`, com o dia UTC do ciclo que não aconteceu. Uma linha JSON por horário perdido, UTF-8, fim de linha LF. Um ciclo rodado à mão (`python -m coletor.ciclo`) nunca grava lacuna. O tempo em que a grade está desligada também não vira lacuna no M1, porque desligar é o normal num computador pessoal; isso volta a ser decidido no M4, com a coleta 24/7. — **Opinião**

| Campo | Tipo | Nulo | Exemplo | Regra |
|---|---|---|---|---|
| `esquema_versao` | inteiro | não | `1` | |
| `ciclo_utc` | texto ISO 8601 | não | `"2026-10-30T12:30:00Z"` | Ciclo que não aconteceu |
| `origem` | inteiro | não | `1` | |
| `motivo` | texto (lista fechada) | não | `"ciclo_anterior_atrasado"` | `ciclo_anterior_atrasado`: o ciclo anterior não terminou até este horário (ADR-002, decisão 3). `coletor_parado`: a grade só acordou mais de 30 s depois do horário (computador dormindo ou travado). `diretorio_indisponivel_sem_lista`: sem lista válida no cache, ou lista sem nenhuma URL da rota. `intervalo_minimo` (A2.5): recusado pela regra do ponto 17, porque o último ciclo começou há menos de 14 min. Um horário que já tem medição (ponto 17) não é lacuna |
| `detectado_em_utc` | texto ISO 8601 | não | `"2026-10-30T12:31:10Z"` | Quando a lacuna foi percebida |

## 3. Registro da consulta ao Diretório

Uma linha por consulta diária (ADR-002), com o `timeout=60` do ADR-003, em `data/diretorio/consultas.jsonl`, gravado pelo comando `python -m coletor.diretorio` (ADR-004).

| Campo | Tipo | Nulo | Regra |
|---|---|---|---|
| `timestamp_utc` | texto ISO 8601 | não | |
| `status` | inteiro | sim | `200`, `304` (lista não mudou) ou outro; `null` sem resposta |
| `etag` | texto | sim | `ETag` recebido |
| `last_modified` | texto | sim | Cabeçalho `Last-Modified` |
| `organizacoes` | inteiro | sim | Quantas organizações vieram na lista |
| `tentativas` | inteiro | não | Quantas tentativas a consulta fez, de 1 a 3 (ADR-004) |
| `usou_lista_anterior` | booleano | não | `true` quando a consulta ou a gravação falhou, ou a lista foi recusada, e o coletor manteve a última lista válida (ADR-002) |
| `erro_tipo` | texto | sim | Por que a consulta falhou (ex.: `StatusInesperado`, `ListaInvalida`, `ListaEncolheu` (ADR-005), `304SemLista`, nome da exceção); `null` sem falha |
| `erro_detalhe` | texto | sim | Detalhe do erro, para leitura humana |
| `problema_cache` | texto | sim | Por que o cache existente não pôde ser lido; `null` quando ele não existe ou está bom |

## 4. Pontos em aberto e decididos

1. **Nova conexão a cada medição?** Com `requests.Session`, uma chamada ao mesmo host reaproveita a conexão (documentação do `requests`, "Keep-Alive" — **Fato**), e então DNS, TCP e TLS não acontecem. Na V-02, 3 dos 45 hosts tinham mais de uma URL, um deles com 4 (**Evidência**). Sem conexão nova, as medições do mesmo host deixam de ser comparáveis entre si. Proposta: **abrir uma conexão nova por medição**. — **Opinião**. **Decidido (2026-10-29): aceito pela pessoa desenvolvedora;** entra no coletor v1 (A1.4).
2. **Arquivo por dia em UTC ou em Brasília?** O dia da norma é o de Brasília (faixas de 00:00 a 23:59, IN 615, 5.4.2, I). Proposta para o M1: um JSONL por dia **UTC**, porque o dia da norma pode ser calculado depois pelo `timestamp_brasilia`. A partição definitiva fica para o M2. — **Opinião**
3. **Validação do corpo para a conformidade (M6)** exige o corpo ou uma validação feita na hora da coleta. Como o corpo não é guardado, isso fica para o ADR dos indicadores (A2.3) e para o M6. **Decidido (2026-12-14, ADR-006, decisão 5):** no M1, "conforme" quer dizer "JSON válido", decidido na hora da coleta (`sucesso` × `corpo_invalido`); a validação contra o schema, e se ela exige guardar o corpo, fica para o M6.
4. **`versao_major` tirada da URL** supõe que todas as URLs tenham `/vN/`. As 53 URLs da V-02 (`/personal-loans`) têm `/v1/` (**Evidência**, conferido em 2026-10-29), mesmo com 45 declarando 1.1.0 e 8 declarando 1.0.1. Para as outras famílias ainda é **Hipótese**. Hoje a URL é fixa no código, e uma URL sem `/vN/` derruba o coletor na primeira medição, o que basta para um erro de configuração. A função também acha `/vN/` na query string e aceita dígitos não ASCII (`\d` casa com `٣`) — **Fato** (testado em 2026-10-31). Quando as URLs vierem do Diretório (ADR-002, decisão 5), `versao_major_de` passa a receber dado da rede: buscar só no caminho (`urlsplit(url).path`), aceitar só `[0-9]` e não derrubar o coletor por uma URL sem `/vN/`. — **Opinião**. **Decidido (2026-12-11): aceito pela pessoa desenvolvedora;** feito no coletor 0.2.0 (A2.2). Uma URL sem `/vN/` no caminho é medida normalmente, com `versao_major = null`, e a análise decide o que fazer com ela. As 53 URLs do cache de 2026-11-02 têm `/v1/` (**Evidência**).
5. **URL de mais de uma instituição.** O ADR-002 define endpoint como "a URL de uma rota, numa versão, de uma instituição", mas a V-02 mediu uma vez por URL distinta e guardou só a primeira organização. Se duas organizações publicarem a mesma URL, medir duas vezes é carga repetida sem ganho. Proposta: medir uma vez e registrar todas as organizações que a publicam (por exemplo, `instituicao_ids` como lista). Ainda não se sabe se isso acontece. — **Hipótese**; conferir na lista do Diretório (A2.1). **Conferido (2026-11-02):** em `personal-loans`, nenhuma das 53 URLs é publicada por mais de uma organização, mas são 54 entradas, porque uma URL aparece duas vezes na mesma organização (**Evidência**). Para o A2.2: uma medição por URL distinta. Para as outras famílias, conferir quando entrarem. **Feito (2026-12-11, A2.2):** o ciclo mede cada URL distinta uma vez e registra a primeira organização que a publica.
6. **Fuso de Brasília no Windows.** Conferido nesta máquina: `ZoneInfo("America/Sao_Paulo")` falha com `ZoneInfoNotFoundError`, porque o Windows não traz a base de fusos e o pacote `tzdata` não está instalado (**Fato**). Proposta: acrescentar `tzdata` ao `requirements.txt` no A1.4. **Decidido (2026-10-29): aceito pela pessoa desenvolvedora;** feito no A1.4 (`tzdata==2026.6`).
7. **Redirecionamentos.** O `requests` segue redirecionamentos por padrão, e aí o `status` registrado seria o da resposta final e o tempo somaria os saltos. A V-02 não registrou nenhum caso. Proposta: **não seguir** (`allow_redirects=False`) e registrar o 3xx como veio, com uma categoria nova `3xx`. Nesse caso, `sucesso` e `corpo_invalido` passam a valer só para 2xx, senão um 3xx sem JSON cairia em `corpo_invalido`. Como o 3xx conta nos indicadores fica para o A2.3. — **Opinião**. **Decidido (2026-10-29): aceito pela pessoa desenvolvedora;** a categoria `3xx` já está na seção 1.3.
8. **Endereço medido: IPv4 e o primeiro que o DNS devolve.** O coletor v1 resolve o nome com `getaddrinfo(..., AF_INET)` e conecta só em `infos[0]`. Um cliente comum tenta os outros endereços se o primeiro falhar e esconde a falha: o `socket.create_connection` faz isso (documentação do `socket` — **Fato**), e o `urllib3`, que o `requests` usa, tem uma função própria que faz o mesmo (**Inferência**, não conferido no código). Medir sempre o primeiro endereço mede um caminho previsível. Custos: um host só com IPv6 vira `falha_conexao` na fase `dns`, e um primeiro IP fora do ar vira falha mesmo com outro IP respondendo. — **Opinião**. **Decidido (2026-10-30): aceito pela pessoa desenvolvedora;** entrou no coletor v1. Rever se aparecer host só com IPv6 na lista do Diretório (A2.1). **Conferido (2026-11-02):** nenhum dos 45 hosts de `personal-loans` é só IPv6, mas 40 deles têm mais de um IPv4, então o custo do "primeiro IP fora do ar" pode aparecer em quase todos (**Evidência**).
9. **Requisição HTTP escrita à mão.** Para separar as fases e controlar o prazo total (ADR-003), o coletor v1 usa `socket` + `ssl` em vez do `requests`. O pedido é `HTTP/1.1` com `Connection: close` e `Accept-Encoding: identity`. Sem esse cabeçalho, o servidor pode comprimir a resposta, porque a ausência de `Accept-Encoding` quer dizer "aceito qualquer codificação" (RFC 9110, 12.5.3 — **Fato**). Um corpo `chunked` é decodificado antes do hash e do teste de JSON. Se vier `Content-Length`, o tamanho recebido é conferido. Redirecionamentos não são seguidos, o que mantém a decisão do ponto 7 sem depender do `allow_redirects`. Custo: o tempo de download é o de um corpo sem compressão, diferente do de um cliente que pede gzip (a V-02 usava o `requests`, que pede). — **Opinião**. **Decidido (2026-10-30): aceito pela pessoa desenvolvedora.**
10. **Resposta que não é HTTP válido** (sem `\r\n\r\n`, primeira linha que não é `HTTP/1.x NNN`, status fora de 100–599 ou status 1xx como resposta final). Sem status, não dá para ser `4xx` nem `5xx`. Regra do coletor v1: `falha_conexao`, `fase_falha = "download"` (os bytes chegaram, mas não serviram), `erro_tipo = "RespostaMalformada"` e `tempo_total_ms = null`. O registro diz **o que** aconteceu, não **de quem** é a culpa: um proxy no caminho, inclusive do lado da origem, também pode produzir isso. Um corpo que não bate com o que os cabeçalhos declaram (`chunked` incompleto, tamanho diferente do `Content-Length`) é `CorpoInvalido`: em 2xx vira `corpo_invalido`; em 3xx, 4xx e 5xx a categoria do status fica, e o motivo vai para `erro_detalhe`. Como esses casos contam nos indicadores fica para o A2.3. — **Opinião**. **Decidido (2026-10-30): aceito pela pessoa desenvolvedora.**
11. **Respostas 1xx antes da resposta final.** O servidor pode mandar uma ou mais respostas 1xx (ex.: `103 Early Hints`) antes da final, e o cliente precisa saber descartá-las mesmo sem ter pedido (RFC 9110, 15.2 — **Fato**). O coletor 0.1.0 lia o 103 como resposta final, e um 200 de verdade virava `falha_conexao` (**Fato**, teste de 2026-10-31). Regra a partir do 0.1.1: descartar os 1xx e ler a resposta seguinte; um 1xx sem nada depois continua no ponto 10; o `101` (troca de protocolo) não é descartado, porque o que vem depois não é HTTP/1.1, e também cai no ponto 10. Limitação conhecida: o `tempo_primeiro_byte_ms` passa a ser o do primeiro byte do 1xx, não o da resposta final (**Fato**, pelo código; `tempo_total_ms` não muda). Hoje isso é raro: o 103 é usado sobretudo por CDNs em páginas HTML (**Inferência**). — **Decidido (2026-10-31): aceito pela pessoa desenvolvedora.**
12. **JSON fora de UTF-8.** O `json.loads` recebe bytes e aceita UTF-16 e UTF-32 (**Fato**, testado em 2026-10-31), mas a RFC 8259 (8.1) exige UTF-8 em JSON trocado entre sistemas. Um 2xx com corpo JSON em UTF-16 sai como `sucesso`. Proposta: manter enquanto nenhum caso aparecer; se aparecer, rejeitar o que não for UTF-8 (`corpo.decode("utf-8")` antes do `json.loads`) e subir a versão do coletor. — **Opinião**. **Decidido (2026-12-12, A2.3): mantido sem mudança no coletor;** conferir nos corpos guardados pela V-09.
13. **2xx sem corpo** (`204 No Content`, ou `200` com corpo vazio) sai como `corpo_invalido`, com `erro_tipo` nulo (**Fato**, testado em 2026-10-31). Segue a definição da seção 1.3 ("2xx sem JSON válido"), mas um 204 não é um corpo quebrado; num endpoint de dados abertos, é uma resposta inesperada (**Opinião**). Como contar esse caso fica para o ADR dos indicadores (A2.3). — **Hipótese** de que seja raro; conferir nas primeiras semanas de coleta. **Decidido (2026-12-12, A2.3): o registro não muda;** como o caso conta nos indicadores vai para o ADR-006. Um gzip vazio cai aqui também (ponto 16). **Decidido (2026-12-14, ADR-006, decisão 5):** conta como disponível (status 2xx) e como **não conforme**, contado à parte pelo `erro_tipo` nulo; `[VALIDAR]` no M6 se a especificação prevê 204.
14. **Lista do Diretório velha no cache.** O ADR-004 deixou para o A2.2 o que o ciclo faz quando o comando do Diretório para de rodar. Regra: o ciclo **mede a lista que tem** e avisa no terminal quando `validada_em` passa de 2 dias. Recusar a lista deixaria de medir instituições que continuam no Diretório por causa de um comando que não rodou; a lista só muda de verdade quando uma instituição entra, sai ou troca de URL (**Opinião**). A idade da lista usada não ganha campo novo: o `diretorio_etag` de cada medição, cruzado com o `consultas.jsonl`, dá a data. Custo: uma URL retirada do Diretório continua sendo medida até a próxima consulta e aparece como falha da instituição (**Inferência**). O aviso vira lacuna ou alerta no M4. — **Decidido (2026-12-11): aceito pela pessoa desenvolvedora.**
15. **Erro que o coletor não previu.** Antes do A2.2, uma exceção fora das tratadas (ex.: `UnicodeError` de host malformado, achado na auditoria de 2026-10-30) derrubava o coletor sem registro, e num laço pararia todas as instituições seguintes. Regra a partir do 0.2.0: cada medição do ciclo roda protegida; um erro inesperado vira registro com `categoria = "erro_coletor"`, `erro_tipo` e `erro_detalhe`, sem status e sem tempos (só `tempo_decorrido_ms`), e o laço segue. A categoria separa "o monitor falhou" de "a instituição falhou". `erro_coletor` não entra em nenhum indicador e conta como lacuna da coleta (**decidido em 2026-12-14, ADR-006, decisão 4**). — **Opinião**. Também caem aqui as URLs que não são `https` com host, recusadas antes de qualquer pacote (sem host, o `getaddrinfo(None)` devolve `127.0.0.1` e mediria a própria máquina — **Fato**, testado em 2026-12-11). O `UnicodeError` em si deixou de ser inesperado: é `falha_conexao` na fase `dns`, porque o nome não pode ser resolvido. — **Decidido (2026-12-11): aceito pela pessoa desenvolvedora.**
16. **Resposta comprimida apesar do `identity`.** O coletor pede `Accept-Encoding: identity` (ponto 9), mas um servidor pode comprimir mesmo assim. Até o 0.2.0, um 200 com `Content-Encoding: gzip` virava `corpo_invalido`: o `e_json` recebia bytes comprimidos, e o hash e o tamanho eram dos bytes comprimidos, contra a regra da seção 1.5 (**Fato**, pelo código). O formato gzip guarda a hora da compressão no cabeçalho (`MTIME`, RFC 1952, 2.3 — **Fato**), então o mesmo JSON comprimido em momentos diferentes daria hashes diferentes. Regra a partir do 0.3.0:
    - `gzip` e `x-gzip`, sem diferenciar maiúsculas e sem espaços nas pontas (RFC 9110, 8.4), são descomprimidos **depois** do `chunked` e da conferência do `Content-Length`, que valem para os bytes trafegados.
    - Limite de 10 MiB para o corpo descomprimido, lido em blocos até o limite + 1 (proteção contra "gzip bomb"; cerca de 250 vezes o maior corpo visto, cerca de 40 KB no ciclo de 2026-12-11). — **Opinião**. A partir do 0.3.1, o mesmo limite vale para o corpo sem compressão: até o 0.3.0, o mesmo JSON de 12 MB seria `sucesso` sem gzip e `corpo_invalido` com gzip (**Fato**, pelo código; achado na auditoria de 2026-12-12).
    - gzip quebrado (`BadGzipFile`, `EOFError`, `zlib.error`), acima do limite ou outra codificação (`br`, `deflate`, `gzip, gzip`…) é `CorpoInvalido`, com o tipo original no `erro_detalhe`: em 2xx vira `corpo_invalido`; em 3xx, 4xx e 5xx a categoria do status fica (ponto 10). Assim a falha é da resposta, não `erro_coletor`. Ficar só com gzip evita dependência nova (Brotli) e cobre o caso mais comum. — **Opinião**; rever se aparecer outra codificação.
    - O campo `content_encoding` registra o cabeçalho como veio, para que "o servidor ignorou o `identity`" fique visível.
    - Limitação conhecida: duas linhas `Content-Encoding` repetidas ficam só com a última; o resultado continua `corpo_invalido`, mas o campo mostra uma codificação só (**Fato**, pelo código). Um gzip vazio (`b""`) não dá erro e segue o ponto 13.

    **Decidido (2026-12-12): desenho e código da pessoa desenvolvedora; testes em `unittest` pelo Claude; coletor 0.3.0, esquema 2.**
17. **Ciclo cedo demais.** Em 2026-12-14, dois ciclos rodados à mão começaram com 12 min de intervalo, acima de 1 requisição a cada 15 min por endpoint (**Fato**, V-09). Caíram em blocos diferentes da grade (`22:00Z` e `22:15Z`), então conferir só o `ciclo_utc` não teria evitado. Regra: antes de medir, o ciclo procura o último ciclo da mesma origem nos arquivos de ontem e de hoje (UTC) e se recusa a começar, com código de saída 1 e nenhuma requisição, se:
    - o `ciclo_utc` já foi medido (repetiria a chave natural da seção 1); ou
    - o último ciclo começou há menos de **14 min**. O minuto a menos é folga para o atraso de um agendador não virar recusa. — **Opinião**

    A recusa à mão não é registrada em arquivo: um comando repetido à mão não é lacuna. Na grade (A2.5), a recusa por menos de 14 min vira lacuna `intervalo_minimo` (seção 2), e a de um horário já medido não vira nada. Limitação conhecida: dois comandos abertos no mesmo instante passam os dois, porque nenhum gravou ainda; a trava fica para o agendador (M4). O registro não muda (esquema 2).
