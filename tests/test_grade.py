import io
import json
import socket
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from coletor import ciclo, grade


def as_(hora, minuto, segundo=0):
    return datetime(2026, 12, 17, hora, minuto, segundo, tzinfo=timezone.utc)


class Fim(Exception):
    """Encerra o laço sem fim da grade."""


class TestRodarGrade(unittest.TestCase):
    # Relógio falso: dormir() adianta a hora, e nenhum teste espera de verdade

    def rodar(self, inicio, *ciclos, acorda_em=None):
        """Liga a grade em `inicio`. Cada item de `ciclos` é (duração, motivo devolvido).

        Com `acorda_em`, o primeiro dormir() só volta nessa hora (o computador dormiu).
        """
        self.agora = inicio
        self.inicios, self.lacunas, self.pausas = [], [], []
        fila = list(ciclos)

        def dormir(segundos):
            self.pausas.append(segundos)
            if acorda_em is not None and len(self.pausas) == 1:
                self.agora = acorda_em
            else:
                self.agora += timedelta(seconds=segundos)

        def rodar():
            if not fila:
                raise Fim
            self.inicios.append(self.agora)
            duracao, motivo = fila.pop(0)
            self.agora += duracao
            return motivo

        with self.assertRaises(Fim):
            grade.rodar_grade(rodar, lambda horario, motivo: self.lacunas.append((horario, motivo)),
                              agora=lambda: self.agora, dormir=dormir)

    def test_um_ciclo_em_cada_horario_da_grade(self):
        dois_min = (timedelta(minutes=2), None)
        self.rodar(as_(12, 7), dois_min, dois_min, dois_min)
        self.assertEqual(self.inicios, [as_(12, 15), as_(12, 30), as_(12, 45)])
        self.assertEqual(self.lacunas, [])
        self.assertLessEqual(max(self.pausas), 60)

    def test_ciclo_atrasado_nao_sobrepoe_nem_recupera_o_seguinte(self):
        # começa 12:15 e termina 12:46: perde 12:30 e 12:45, e só volta às 13:00
        self.rodar(as_(12, 7), (timedelta(minutes=31), None), (timedelta(minutes=2), None))
        self.assertEqual(self.inicios, [as_(12, 15), as_(13, 0)])
        self.assertEqual(self.lacunas, [(as_(12, 30), "ciclo_anterior_atrasado"),
                                        (as_(12, 45), "ciclo_anterior_atrasado")])

    def test_ciclo_que_termina_segundos_depois_do_horario_perde_o_horario(self):
        # dentro da TOLERANCIA, mas a regra do ADR-002 é não começar
        self.rodar(as_(12, 7), (timedelta(minutes=15, seconds=5), None),
                   (timedelta(minutes=2), None))
        self.assertEqual(self.inicios, [as_(12, 15), as_(12, 45)])
        self.assertEqual(self.lacunas, [(as_(12, 30), "ciclo_anterior_atrasado")])

    def test_computador_que_dormiu_registra_cada_horario_perdido(self):
        # acorda às 13:00:20: 12:15, 12:30 e 12:45 perdidos; o das 13:00 ainda cabe na tolerância
        self.rodar(as_(12, 7), (timedelta(minutes=2), None), acorda_em=as_(13, 0, 20))
        self.assertEqual(self.lacunas, [(as_(12, 15), "coletor_parado"),
                                        (as_(12, 30), "coletor_parado"),
                                        (as_(12, 45), "coletor_parado")])
        self.assertEqual(self.inicios, [as_(13, 0, 20)])

    def test_limite_da_tolerancia(self):
        for atraso, mede in ((30, True), (31, False)):
            with self.subTest(atraso=atraso):
                self.rodar(as_(12, 7), (timedelta(minutes=2), None), acorda_em=as_(12, 15, atraso))
                self.assertEqual(self.inicios[0] == as_(12, 15, atraso), mede)
                self.assertEqual(self.lacunas, [] if mede else [(as_(12, 15), "coletor_parado")])

    def test_recusa_do_ciclo_vira_lacuna_menos_quando_o_horario_ja_foi_medido(self):
        nada = timedelta(0)
        self.rodar(as_(12, 7), (nada, "diretorio_indisponivel_sem_lista"),
                   (nada, "intervalo_minimo"), (nada, ciclo.CICLO_JA_MEDIDO))
        self.assertEqual(self.lacunas, [(as_(12, 15), "diretorio_indisponivel_sem_lista"),
                                        (as_(12, 30), "intervalo_minimo")])


class TestRegistrarLacuna(unittest.TestCase):

    def test_formato_do_dicionario_e_arquivo_do_dia_do_ciclo(self):
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta) / "lacunas"
            with mock.patch.object(grade, "PASTA_LACUNAS", pasta), \
                    mock.patch.object(grade, "agora_utc", lambda: as_(13, 0, 20)), \
                    redirect_stderr(io.StringIO()):
                grade.registrar_lacuna(as_(12, 15), 1, "coletor_parado")
                grade.registrar_lacuna(as_(12, 30), 1, "coletor_parado")
            bruto = (pasta / "2026-12-17.jsonl").read_bytes()

        self.assertNotIn(b"\r", bruto)
        linhas = [json.loads(linha) for linha in bruto.splitlines()]
        self.assertEqual(linhas[0], {
            "esquema_versao": 1, "ciclo_utc": "2026-12-17T12:15:00Z", "origem": 1,
            "motivo": "coletor_parado", "detectado_em_utc": "2026-12-17T13:00:20Z"})
        self.assertEqual(linhas[1]["ciclo_utc"], "2026-12-17T12:30:00Z")


class TestMain(unittest.TestCase):

    def test_segunda_grade_da_mesma_origem_se_recusa_a_ligar(self):
        with socket.socket() as primeira:
            primeira.bind(("127.0.0.1", 0))
            porta = primeira.getsockname()[1]
            erro = io.StringIO()
            with mock.patch.object(grade, "PORTA_TRAVA", porta - 1), \
                    mock.patch.object(grade, "rodar_grade") as laco, redirect_stderr(erro):
                codigo = grade.main(["--origem", "1"])
        self.assertEqual(codigo, 1)
        laco.assert_not_called()
        self.assertIn("já está ligada", erro.getvalue())


if __name__ == "__main__":
    unittest.main()
