"""Grade de 15 min (M1, bloco A2.5): roda um ciclo em cada :00, :15, :30 e :45 UTC (ADR-002).

Uso:
    python -m coletor.grade --origem 1   # fica ligado até Ctrl+C

Nunca sobrepõe ciclos nem corre atrás do que perdeu: um horário sem ciclo vira uma linha em
data/lacunas/ (dicionário, seção 2). O tempo com a grade desligada não vira lacuna no M1.
A consulta ao Diretório continua num comando à parte, 1 vez por dia (ADR-004).
"""

import argparse
import json
import socket
import sys
import time
from datetime import timedelta

from coletor import coletor
from coletor.ciclo import CICLO_JA_MEDIDO, rodar_ciclo
from coletor.diretorio import agora_utc

PASSO = timedelta(minutes=15)
# Atraso aceito para começar. Maior que isso, o ciclo seguinte cairia a menos de
# INTERVALO_MINIMO (ciclo.py) deste, porque o ciclo leva ~10 s até a primeira medição.
TOLERANCIA = timedelta(seconds=30)
PASTA_LACUNAS = coletor.RAIZ_REPO / "data" / "lacunas"
LACUNA_ESQUEMA_VERSAO = 1
PORTA_TRAVA = 47600  # + origem; só em 127.0.0.1, ninguém escuta nela


def registrar_lacuna(horario, origem, motivo):
    """Acrescenta uma linha ao arquivo do dia UTC do ciclo que não aconteceu."""
    PASTA_LACUNAS.mkdir(parents=True, exist_ok=True)
    ciclo_utc = coletor.formatar_utc(horario, timespec="seconds")
    with (PASTA_LACUNAS / f"{horario:%Y-%m-%d}.jsonl").open(
            "a", encoding="utf-8", newline="\n") as saida:
        saida.write(json.dumps({
            "esquema_versao": LACUNA_ESQUEMA_VERSAO,
            "ciclo_utc": ciclo_utc,
            "origem": origem,
            "motivo": motivo,
            "detectado_em_utc": coletor.formatar_utc(agora_utc(), timespec="seconds"),
        }) + "\n")
    print(f"lacuna: {ciclo_utc} ({motivo})", file=sys.stderr)


def rodar_grade(rodar, registrar, agora=agora_utc, dormir=time.sleep):
    """Laço sem fim. `rodar()` devolve None se mediu, ou o motivo; `registrar(horario, motivo)`."""
    horario = coletor.ciclo_de(agora()) + PASSO
    while True:
        while (falta := (horario - agora()).total_seconds()) > 0:
            # em pedaços: depois de o computador dormir, o relógio é conferido de novo logo
            dormir(min(falta, 60))

        if agora() - horario > TOLERANCIA:
            registrar(horario, "coletor_parado")
            horario += PASSO
            continue

        motivo = rodar()
        if motivo not in (None, CICLO_JA_MEDIDO):
            registrar(horario, motivo)
        horario += PASSO
        # ADR-002, decisão 3: o ciclo não terminou até o horário do próximo, o próximo não começa
        while horario < agora():
            registrar(horario, "ciclo_anterior_atrasado")
            horario += PASSO


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--origem", type=int, choices=[1, 2, 3], required=True,
                        help="1 = residencial no Brasil, 2 = nuvem no Brasil, 3 = exterior")
    args = parser.parse_args(argv)

    # Duas grades da mesma origem acordariam juntas e dobrariam as requisições. A porta serve
    # de trava: o sistema a solta sozinho quando o processo termina, mesmo numa queda.
    with socket.socket() as trava:
        try:
            trava.bind(("127.0.0.1", PORTA_TRAVA + args.origem))
        except OSError as erro:
            print(f"a grade da origem {args.origem} já está ligada ({erro})", file=sys.stderr)
            return 1

        print("grade ligada; Ctrl+C para parar")
        try:
            rodar_grade(lambda: rodar_ciclo(args.origem),
                        lambda horario, motivo: registrar_lacuna(horario, args.origem, motivo))
        except KeyboardInterrupt:
            print("grade desligada")
    return 0


if __name__ == "__main__":
    sys.exit(main())
