"""Ciclo de medições (M1, bloco A2.2): mede uma vez cada URL de uma rota, em todas as
instituições da lista do Diretório em cache.

Uso:
    python -m coletor.diretorio          # 1 vez por dia: grava o cache (ADR-004)
    python -m coletor.ciclo --origem 1   # um ciclo
    python -m coletor.ciclo --origem 1 --guardar-corpo   # V-09: também grava os corpos

Cada execução é um ciclo; quem repete a cada 15 min é coletor/grade.py (A2.5).
O ciclo só lê o cache e nunca chama o Diretório (ADR-004, decisão 1).
Sai com 0 se mediu e com 1 se não há o que medir ou se é cedo demais (ADR-002).
"""

import argparse
import base64
import gzip
import json
import sys
import time
from collections import Counter
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone

from coletor import coletor
from coletor.diretorio import ARQUIVO_CACHE, ler_cache

FAMILIA = "opendata-loans"
ROTA = "/personal-loans"
PAUSA_S = 1  # entre duas medições do ciclo (ADR-002, decisão 2)
# 15 min (ADR-002, decisão 1) menos 1 de folga, para o atraso de um agendador não virar recusa
INTERVALO_MINIMO = timedelta(minutes=14)
# Motivos de um ciclo que não aconteceu (dicionário, seção 2). CICLO_JA_MEDIDO não é lacuna.
SEM_LISTA = "diretorio_indisponivel_sem_lista"
INTERVALO_CURTO = "intervalo_minimo"
CICLO_JA_MEDIDO = "ciclo_ja_medido"
# só avisa: a lista velha continua sendo medida (dicionário, ponto 14)
IDADE_AVISO_LISTA = timedelta(days=2)
PASTA_CORPOS = coletor.RAIZ_REPO / "data" / "validacoes" / "V-09"  # fora do git (data/)


def so_objetos(valor):
    """Os itens que são objetos, se `valor` for lista. A lista vem da rede: nada é garantido."""
    if not isinstance(valor, list):
        return []
    return [item for item in valor if isinstance(item, dict)]


def extrair_alvos(lista, familia=FAMILIA, rota=ROTA):
    """Um alvo por URL distinta da rota, só de organizações e recursos ativos (regra da V-02).

    Quando a mesma URL aparece mais de uma vez, fica a primeira (dicionário, ponto 5).
    Ordem por URL, para duas origens seguirem a mesma sequência.
    """
    alvos = {}
    for org in so_objetos(lista):
        if org.get("Status") != "Active":
            continue
        for servidor in so_objetos(org.get("AuthorisationServers")):
            for recurso in so_objetos(servidor.get("ApiResources")):
                if recurso.get("Status") != "Active":
                    continue
                for endpoint in so_objetos(recurso.get("ApiDiscoveryEndpoints")):
                    url = endpoint.get("ApiEndpoint")
                    if not isinstance(url, str):
                        continue
                    url = url.rstrip("/")
                    if f"/{familia}/" in url and url.endswith(rota) and url not in alvos:
                        alvos[url] = {
                            "instituicao_id": org["OrganisationId"],
                            "instituicao_nome": org.get("OrganisationName"),
                            "familia": familia,
                            "rota": rota,
                            "url": url,
                            "versao_api": recurso.get("ApiVersion"),
                        }
    return sorted(alvos.values(), key=lambda alvo: alvo["url"])


def motivo_cedo_demais(pasta, origem, inicio_ciclo):
    """(motivo, detalhe) de por que um ciclo não pode começar, ou None se pode (ADR-002).

    Olha o último ciclo da origem nos arquivos de ontem e de hoje (UTC). O início dele é
    a primeira medição gravada.
    shortcut: dois comandos abertos no mesmo instante passam os dois, porque nenhum gravou
    ainda; trocar por uma trava de arquivo quando um agendador disparar os ciclos (M4).
    """
    ultimo_ciclo, ultimo_inicio = "", None
    for dia in (inicio_ciclo - timedelta(days=1), inicio_ciclo):
        caminho = pasta / f"{dia:%Y-%m-%d}.jsonl"
        if not caminho.exists():
            continue
        with caminho.open(encoding="utf-8", errors="replace") as linhas:
            for linha in linhas:
                try:
                    registro = json.loads(linha)
                except ValueError:  # linha cortada por uma queda no meio da gravação
                    continue
                if registro["origem"] == origem and registro["ciclo_utc"] > ultimo_ciclo:
                    ultimo_ciclo, ultimo_inicio = registro["ciclo_utc"], registro["timestamp_utc"]
    if ultimo_inicio is None:
        return None

    if ultimo_ciclo == coletor.formatar_utc(coletor.ciclo_de(inicio_ciclo), timespec="seconds"):
        # repetiria a chave natural
        return CICLO_JA_MEDIDO, f"o ciclo {ultimo_ciclo} já foi medido"
    if inicio_ciclo - datetime.fromisoformat(ultimo_inicio) < INTERVALO_MINIMO:
        return INTERVALO_CURTO, f"o último ciclo começou em {ultimo_inicio}, há menos de 14 min"
    return None


def medir_um(alvo, origem, ctx, coletor_versao, inicio_ciclo, diretorio_etag, prazo_s, medir,
             guardar_corpo=False):
    """Mede um alvo e devolve (registro, corpo). Nunca lança Exception.

    Um erro que ninguém previu vira registro `erro_coletor` (dicionário, seção 1.3):
    um bug numa instituição não pode parar a medição das outras.
    `corpo` só vem com `guardar_corpo` (V-09) e quando o registro tem hash; senão, None.
    """
    inicio = datetime.now(timezone.utc)
    t_inicio = time.perf_counter()
    try:
        resposta, rede = medir(alvo["url"], ctx, prazo_s)
        registro = coletor.montar_registro(alvo, origem, resposta, rede, coletor_versao,
                                           inicio_ciclo, diretorio_etag)
        corpo = None
        if guardar_corpo and registro["corpo_sha256"] is not None:
            # mesma extração do montar_registro, sobre os mesmos bytes: o mesmo corpo do hash
            _, cabecalhos, corpo_cru = coletor.separar_resposta(resposta)
            corpo = coletor.extrair_corpo(cabecalhos, corpo_cru)
        return registro, corpo
    # largo de propósito: é a rede de segurança do laço (A2.2)
    except Exception as erro:
        rede = dict.fromkeys((
            "fase_falha", "tempo_total_ms", "tempo_dns_ms", "tempo_tcp_ms",
            "tempo_tls_ms", "tempo_primeiro_byte_ms", "tempo_download_ms",
        ))
        rede.update({
            "inicio_utc": inicio,
            "categoria": "erro_coletor",
            "erro_tipo": type(erro).__name__,
            "erro_detalhe": str(erro)[:300],
            "tempo_decorrido_ms": coletor.ms(t_inicio, time.perf_counter()),
        })
        return coletor.montar_registro(alvo, origem, None, rede, coletor_versao,
                                       inicio_ciclo, diretorio_etag), None


def medir_ciclo(alvos, origem, ctx, coletor_versao, inicio_ciclo, diretorio_etag, saida,
                prazo_s=coletor.PRAZO_S, medir=coletor.medir_requisicao,
                dormir=time.sleep, mostrar=print, saida_corpos=None):
    """Mede os alvos em sequência, com pausa só entre duas medições, e devolve os registros.

    Cada linha é gravada e descarregada assim que fica pronta: se o processo cair no
    meio, o que já foi medido fica no arquivo. `medir`, `dormir` e `mostrar` existem
    para os testes sem rede. Com `saida_corpos` (V-09), cada corpo vai para uma linha
    ligada ao registro por (ciclo_utc, origem, url) e pelo corpo_sha256.
    """
    registros = []
    for posicao, alvo in enumerate(alvos, start=1):
        if posicao > 1:
            dormir(PAUSA_S)
        registro, corpo = medir_um(alvo, origem, ctx, coletor_versao, inicio_ciclo,
                                   diretorio_etag, prazo_s, medir, saida_corpos is not None)
        saida.write(json.dumps(registro, ensure_ascii=False) + "\n")
        saida.flush()
        if corpo is not None:
            # base64: guarda os bytes como vieram, mesmo fora de UTF-8 (dicionário, ponto 12)
            saida_corpos.write(json.dumps({
                "ciclo_utc": registro["ciclo_utc"], "origem": origem, "url": registro["url"],
                "corpo_sha256": registro["corpo_sha256"],
                "corpo_b64": base64.b64encode(corpo).decode("ascii"),
            }) + "\n")
        registros.append(registro)
        mostrar(f"[{posicao}/{len(alvos)}] {registro['categoria']:<14} {alvo['url']}")
    return registros


def rodar_ciclo(origem, prazo_s=coletor.PRAZO_S, guardar_corpo=False, caminho_cache=ARQUIVO_CACHE):
    """Roda um ciclo agora. Devolve None se mediu, ou o motivo de não ter medido."""
    cache = ler_cache(caminho_cache)
    if cache["lista"] is None:
        motivo = cache["problema"] or "o arquivo não existe"
        print(f"sem lista válida no cache ({motivo}); rode python -m coletor.diretorio",
              file=sys.stderr)
        return SEM_LISTA

    inicio_ciclo = datetime.now(timezone.utc)
    idade = inicio_ciclo - datetime.fromisoformat(cache["validada_em"])
    if idade > IDADE_AVISO_LISTA:
        print(f"aviso: a lista do Diretório foi validada em {cache['validada_em']}, "
              f"há {idade.days} dias; rode python -m coletor.diretorio", file=sys.stderr)

    alvos = extrair_alvos(cache["lista"])
    if not alvos:
        print(f"nenhuma URL de {FAMILIA}{ROTA} na lista em cache", file=sys.stderr)
        return SEM_LISTA

    recusa = motivo_cedo_demais(coletor.PASTA_SAIDA, origem, inicio_ciclo)
    if recusa:
        motivo, detalhe = recusa
        print(f"cedo demais: {detalhe}; nada foi medido", file=sys.stderr)
        return motivo

    # fora do relógio das medições: carregar as raízes leva alguns milissegundos
    ctx = coletor.criar_contexto_tls(coletor.RAIZ_ICP, coletor.RAIZ_ICP_SHA256)
    coletor_versao = coletor.versao_do_coletor()

    coletor.PASTA_SAIDA.mkdir(parents=True, exist_ok=True)
    caminho = coletor.PASTA_SAIDA / f"{inicio_ciclo:%Y-%m-%d}.jsonl"  # um arquivo por dia UTC
    caminho_corpos = None
    if guardar_corpo:
        PASTA_CORPOS.mkdir(parents=True, exist_ok=True)
        # Um arquivo por ciclo: acrescentar ao arquivo do dia deixava tudo o que viesse
        # depois de um ciclo interrompido ilegível para o gzip.open (membro sem o fim).
        # shortcut: sem flush por linha, um ciclo interrompido perde os corpos daquele
        # ciclo (as medições ficam); rever se a V-09 virar coleta 24/7.
        caminho_corpos = PASTA_CORPOS / f"{inicio_ciclo:%Y-%m-%dT%H%M%SZ}.jsonl.gz"
    # newline="\n": no Windows o modo texto gravaria CRLF (dicionário: fim de linha LF).
    # "xt" nos corpos: nunca sobrescreve nem acrescenta a um arquivo que já existe.
    with caminho.open("a", encoding="utf-8", newline="\n") as saida, (
        gzip.open(caminho_corpos, "xt", encoding="utf-8", newline="\n")
        if caminho_corpos else nullcontext()
    ) as corpos:
        registros = medir_ciclo(alvos, origem, ctx, coletor_versao, inicio_ciclo,
                                cache["etag"], saida, prazo_s, saida_corpos=corpos)

    contagem = Counter(registro["categoria"] for registro in registros)
    print(f"\n{len(registros)} medições -> {caminho}")
    if caminho_corpos is not None:
        print(f"corpos -> {caminho_corpos}")
    for categoria, total in contagem.most_common():
        print(f"{categoria:<14} {total}")
    return None


def main(argv=None, caminho_cache=ARQUIVO_CACHE):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--origem", type=int, choices=[1, 2, 3], required=True,
                        help="1 = residencial no Brasil, 2 = nuvem no Brasil, 3 = exterior")
    parser.add_argument("--prazo", type=float, default=coletor.PRAZO_S,
                        help="prazo total em segundos (só para testar o timeout à mão)")
    parser.add_argument("--guardar-corpo", action="store_true",
                        help="V-09: grava também o corpo de cada resposta em data/validacoes/V-09/")
    args = parser.parse_args(argv)
    motivo = rodar_ciclo(args.origem, args.prazo, args.guardar_corpo, caminho_cache)
    return 0 if motivo is None else 1


if __name__ == "__main__":
    sys.exit(main())
