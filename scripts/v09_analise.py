"""V-09: análise dos corpos de personal-loans guardados nos 14 ciclos.

Uso:
    python scripts/v09_analise.py

Só lê arquivos locais (data/); não faz nenhuma requisição.
Régua e critérios: docs/validacoes/V-09_corpo-personal-loans.md
"""

import gzip
import base64
import hashlib
import json
import re
import statistics
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA_CORPOS = RAIZ / "data" / "validacoes" / "V-09"
PASTA_MEDICOES = RAIZ / "data" / "medicoes"
TAXA = re.compile(r"[0-9]\.[0-9]{6}")  # padrão ^\d{1}\.\d{6}$ da especificação (\d só ASCII)
FAIXAS = ["1_FAIXA", "2_FAIXA", "3_FAIXA", "4_FAIXA"]


def pegar(obj, *chaves):
    """obj[ch1][ch2]..., ou None se faltar um nível: a ausência é o que se mede."""
    for chave in chaves:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(chave)
    return obj


def falhas_da_taxa(taxa):
    """Regras 1 a 5 da régua para um item de interestRates. Devolve as que falharam."""
    apps = pegar(taxa, "applications")
    apps = apps if isinstance(apps, list) else []
    indexadores = [pegar(a, "indexer", "rate") for a in apps]
    clientes = [pegar(a, "customers", "rate") for a in apps]
    textos = [pegar(taxa, "rate"), pegar(taxa, "minimumRate"), pegar(taxa, "maximumRate")]
    textos += indexadores + clientes

    falhas = []
    if sorted(str(pegar(a, "interval")) for a in apps) != FAIXAS:
        falhas.append("3_faixas")
    if not all(isinstance(t, str) and TAXA.fullmatch(t) for t in textos):
        return falhas + ["1_formato"]  # sem formato, as regras 2, 4 e 5 não têm conta

    minimo = Decimal(pegar(taxa, "minimumRate"))
    maximo = Decimal(pegar(taxa, "maximumRate"))
    if minimo > maximo:
        falhas.append("2_ordem")
    so_pos_fixado = all(Decimal(i) == 0 for i in indexadores)
    if not so_pos_fixado and not Decimal("0.99") <= sum(map(Decimal, clientes)) <= Decimal("1.01"):
        falhas.append("4_clientes")
    if maximo <= 0:
        falhas.append("5_preenchida")
    return falhas


def item_valido(item):
    """Item de data[] com taxa válida: interestRates não vazio e todas as taxas passam."""
    taxas = pegar(item, "interestRates")
    return isinstance(taxas, list) and len(taxas) > 0 and all(not falhas_da_taxa(t) for t in taxas)


def conferir_regua():
    """Casos feitos à mão a partir da régua; o script para se uma regra estiver errada."""
    def taxa(minimo="0.010000", maximo="0.050000", indexadores=("0.020000",) * 4,
             clientes=("0.250000",) * 4, faixas=FAIXAS):
        return {"rate": "0.000000", "minimumRate": minimo, "maximumRate": maximo,
                "applications": [{"interval": f, "indexer": {"rate": i}, "customers": {"rate": c}}
                                 for f, i, c in zip(faixas, indexadores, clientes)]}

    assert falhas_da_taxa(taxa()) == []
    assert falhas_da_taxa(taxa(maximo="0.05")) == ["1_formato"]
    assert falhas_da_taxa(taxa(minimo="0.060000")) == ["2_ordem"]
    assert falhas_da_taxa(taxa(faixas=["1_FAIXA", "1_FAIXA", "3_FAIXA", "4_FAIXA"])) == ["3_faixas"]
    assert falhas_da_taxa(taxa(clientes=("0.300000",) * 4)) == ["4_clientes"]
    assert falhas_da_taxa(taxa(indexadores=("0.000000",) * 4, clientes=("1.000000",) * 4)) == []
    assert falhas_da_taxa(taxa(minimo="0.000000", maximo="0.000000")) == ["5_preenchida"]
    assert not item_valido({"interestRates": []})
    assert item_valido({"interestRates": [taxa()]})
    assert not item_valido({"interestRates": [taxa(), taxa(minimo="0.060000")]})


def carregar():
    """Medições por (ciclo, URL) e os 14 arquivos de corpos (o teste de 12/12 não tem 'T')."""
    medicoes = {}
    for arquivo in sorted(PASTA_MEDICOES.glob("2026-12-*.jsonl")):
        with arquivo.open(encoding="utf-8") as f:
            for linha in f:
                m = json.loads(linha)
                medicoes[(m["ciclo_utc"], m["url"])] = m
    ciclos = []
    for arquivo in sorted(PASTA_CORPOS.glob("2026-12-*T*Z.jsonl.gz")):
        with gzip.open(arquivo, "rt", encoding="utf-8") as f:
            ciclos.append((arquivo, [json.loads(linha) for linha in f]))
    assert len(ciclos) == 14, f"esperava 14 ciclos, achei {len(ciclos)}"
    return medicoes, ciclos


def main():
    conferir_regua()
    medicoes, ciclos = carregar()

    por_ciclo = {}                       # ciclo -> [URLs com 200, URLs com taxa válida]
    falhas = Counter()                   # regra -> itens de interestRates que falharam
    outros = Counter()                   # contagens soltas
    hashes_data = defaultdict(set)       # URL -> hashes de data normalizado
    hashes_corpo = defaultdict(set)      # URL -> hashes do corpo inteiro
    versoes = Counter()
    maximos, minimos = [], []
    bytes_dia = defaultdict(lambda: [0, 0])  # dia -> [sem compressão, gzip]

    for arquivo, linhas in ciclos:
        dia = arquivo.name[:10]
        bytes_dia[dia][1] += arquivo.stat().st_size
        for g in linhas:
            m = medicoes[(g["ciclo_utc"], g["url"])]
            corpo = base64.b64decode(g["corpo_b64"])
            assert hashlib.sha256(corpo).hexdigest() == g["corpo_sha256"] == m["corpo_sha256"]
            bytes_dia[dia][0] += len(corpo)
            outros["content_encoding preenchido"] += m["content_encoding"] is not None
            if m["status"] != 200:
                outros["resposta sem 200"] += 1
                continue
            contagem = por_ciclo.setdefault(g["ciclo_utc"], [0, 0])
            contagem[0] += 1
            versoes[(m["versao_api"], re.search(r"/v(\d+)/", g["url"]).group(1))] += 1
            try:
                resposta = json.loads(corpo.decode("utf-8"))
            except UnicodeDecodeError:
                outros["200 fora de UTF-8"] += 1
                continue
            except json.JSONDecodeError:
                outros["200 sem JSON"] += 1
                continue
            hashes_corpo[g["url"]].add(g["corpo_sha256"])
            data = pegar(resposta, "data")
            normalizado = json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")
            hashes_data[g["url"]].add(hashlib.sha256(normalizado).hexdigest())
            if not isinstance(data, list) or not data:
                outros["200 com data vazio ou ausente"] += 1
                continue

            basica = (isinstance(pegar(resposta, "links"), dict)
                      and isinstance(pegar(resposta, "meta", "totalRecords"), int)
                      and isinstance(pegar(resposta, "meta", "totalPages"), int)
                      and all(isinstance(i, dict) and {"type", "interestRates", "requiredWarranties",
                                                       "termsConditions"} <= i.keys() for i in data))
            outros["200 com campos obrigatórios (básica)"] += basica
            total_paginas = pegar(resposta, "meta", "totalPages")
            outros["200 com mais de uma página"] += bool(
                (isinstance(total_paginas, int) and total_paginas > 1) or pegar(resposta, "links", "next"))

            for item in data:
                taxas = pegar(item, "interestRates")
                for taxa in taxas if isinstance(taxas, list) else []:
                    f = falhas_da_taxa(taxa)
                    falhas.update(f)
                    outros["itens de interestRates"] += 1
                    if "1_formato" in f:
                        continue
                    minimos.append(Decimal(taxa["minimumRate"]))
                    maximos.append(Decimal(taxa["maximumRate"]))
                    medianas = [Decimal(a["indexer"]["rate"]) for a in taxa["applications"]]
                    if f or all(x == 0 for x in medianas):
                        continue
                    outros["observação: taxas pré com conta"] += 1
                    outros["observação: medianas em [mínima, máxima]"] += all(
                        minimos[-1] <= x <= maximos[-1] for x in medianas)
                    outros["observação: medianas crescentes"] += medianas == sorted(medianas)
            contagem[1] += any(item_valido(i) for i in data)

    print("Origem 1 (residencial), 14/12 a 20/12/2026, 14 ciclos\n")
    print("Pergunta 1 — URLs com 200 e taxa válida, por ciclo")
    for ciclo, (n200, validas) in sorted(por_ciclo.items()):
        print(f"  {ciclo}  {validas:>2}/{n200}  {100 * validas / n200:5.1f}%")
    n200 = sum(c[0] for c in por_ciclo.values())
    validas = sum(c[1] for c in por_ciclo.values())
    pct = 100 * validas / n200
    decisao = "SEGUIR" if pct >= 70 else "REDUZIR" if pct >= 40 else "CORTAR"
    print(f"  TOTAL  {validas}/{n200}  {pct:.1f}%  -> {decisao} (critério de 12/12)\n")
    print("  Itens de interestRates que falharam, por regra:", dict(sorted(falhas.items())))
    print("\nPergunta 2 — taxas em fração (1.000000 = 100%), itens com formato válido")
    for nome, valores in (("minimumRate", minimos), ("maximumRate", maximos)):
        print(f"  {nome}: mín {min(valores)}  mediana {statistics.median(valores)}  máx {max(valores)}"
              f"  (> 1.000000: {sum(v > 1 for v in valores)} de {len(valores)})")
    print("\nPergunta 3 — (versao_api do Diretório, versão do caminho) nas respostas 200:", dict(versoes))
    print("\nPergunta 4 — URLs com o mesmo conteúdo nos 14 ciclos")
    print(f"  data normalizado igual: {sum(len(h) == 1 for h in hashes_data.values())} de {len(hashes_data)}")
    print(f"  corpo inteiro igual:    {sum(len(h) == 1 for h in hashes_corpo.values())} de {len(hashes_corpo)}")
    print("\nPergunta 5 — bytes por dia (sem compressão / gzip)")
    for dia, (cru, gz) in sorted(bytes_dia.items()):
        print(f"  {dia}  {cru:>9,}  {gz:>9,}")
    print("\nOutras contagens:")
    for nome, valor in sorted(outros.items()):
        print(f"  {nome}: {valor}")


if __name__ == "__main__":
    main()