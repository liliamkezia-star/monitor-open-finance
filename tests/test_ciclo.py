import base64
import gzip
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from coletor import ciclo
from coletor.coletor import ciclo_de, formatar_utc

URL_A = "https://a.com.br/open-banking/opendata-loans/v1/personal-loans"
URL_B = "https://b.com.br/open-banking/opendata-loans/v1/personal-loans"
URL_C = "https://c.com.br/open-banking/opendata-loans/v1/personal-loans"
RESPOSTA_200 = b"HTTP/1.1 200 OK\r\n\r\n{}"


def organizacao(org_id, *urls, status="Active", status_recurso="Active"):
    """Uma organização no formato da lista do Diretório, só com os campos que o ciclo lê."""
    return {
        "OrganisationId": org_id,
        "OrganisationName": f"Banco {org_id}",
        "Status": status,
        "AuthorisationServers": [{
            "ApiResources": [{
                "Status": status_recurso,
                "ApiVersion": "1.1.0",
                "ApiDiscoveryEndpoints": [{"ApiEndpoint": url} for url in urls],
            }],
        }],
    }


class TestExtrairAlvos(unittest.TestCase):

    def test_uma_url_por_alvo_em_ordem(self):
        lista = [organizacao("org-c", URL_C), organizacao("org-a", URL_A + "/")]
        alvos = ciclo.extrair_alvos(lista)

        self.assertEqual([alvo["url"] for alvo in alvos], [URL_A, URL_C])  # sem a barra final
        self.assertEqual(alvos[0], {
            "instituicao_id": "org-a", "instituicao_nome": "Banco org-a",
            "familia": "opendata-loans", "rota": "/personal-loans",
            "url": URL_A, "versao_api": "1.1.0",
        })

    def test_url_repetida_mede_uma_vez_com_a_primeira_organizacao(self):
        # Ponto 5: no cache real, uma URL aparece duas vezes na mesma organização
        lista = [organizacao("org-1", URL_A, URL_A), organizacao("org-2", URL_A)]
        alvos = ciclo.extrair_alvos(lista)

        self.assertEqual(len(alvos), 1)
        self.assertEqual(alvos[0]["instituicao_id"], "org-1")

    def test_so_organizacao_e_recurso_ativos(self):
        lista = [
            organizacao("inativa", URL_A, status="Withdrawn"),
            organizacao("recurso-inativo", URL_B, status_recurso="Inactive"),
            organizacao("ativa", URL_C),
        ]
        self.assertEqual([alvo["url"] for alvo in ciclo.extrair_alvos(lista)], [URL_C])

    def test_so_a_rota_e_a_familia_pedidas(self):
        lista = [organizacao(
            "org",
            "https://a.com.br/open-banking/opendata-loans/v1/business-loans",  # outra rota
            "https://a.com.br/open-banking/opendata-outra/v1/personal-loans",  # outra família
            URL_A,
        )]
        self.assertEqual([alvo["url"] for alvo in ciclo.extrair_alvos(lista)], [URL_A])

    def test_itens_fora_do_formato_sao_pulados_sem_derrubar(self):
        # A lista vem da rede: só a raiz e o OrganisationId foram validados (ADR-004)
        boa = organizacao("org", URL_A)
        lista = [
            {"OrganisationId": "x", "Status": "Active", "AuthorisationServers": "texto"},
            {"OrganisationId": "y", "Status": "Active", "AuthorisationServers": [None, 1]},
            {"OrganisationId": "z", "Status": "Active", "AuthorisationServers": [
                {"ApiResources": [{"Status": "Active",
                                   "ApiDiscoveryEndpoints": [{"ApiEndpoint": 42}, "url"]}]}]},
            boa,
        ]
        self.assertEqual([alvo["url"] for alvo in ciclo.extrair_alvos(lista)], [URL_A])


def alvo(url):
    return {"instituicao_id": "org", "instituicao_nome": None, "familia": "opendata-loans",
            "rota": "/personal-loans", "url": url, "versao_api": "1.1.0"}


def rede_sucesso(inicio):
    return {
        "inicio_utc": inicio, "categoria": None, "fase_falha": None,
        "erro_tipo": None, "erro_detalhe": None,
        "tempo_total_ms": 500.0, "tempo_decorrido_ms": 500.5,
        "tempo_dns_ms": 1.0, "tempo_tcp_ms": 2.0, "tempo_tls_ms": 3.0,
        "tempo_primeiro_byte_ms": 400.0, "tempo_download_ms": 94.0,
    }


class TestMedirCiclo(unittest.TestCase):
    # Campos lidos com registro["campo"], nunca .get(): nome errado tem que quebrar o teste

    INICIO_CICLO = datetime(2026, 12, 11, 12, 14, 30, tzinfo=timezone.utc)

    def rodar(self, alvos, medir, saida_corpos=None):
        self.saida = io.StringIO()
        self.pausas = []
        return ciclo.medir_ciclo(
            alvos, 1, None, "0.2.0+teste", self.INICIO_CICLO, '"etag-1"', self.saida,
            medir=medir, dormir=self.pausas.append, mostrar=lambda texto: None,
            saida_corpos=saida_corpos,
        )

    def test_uma_instituicao_falha_e_as_outras_continuam(self):
        # A falha é um bug que ninguém previu, não uma falha de rede já tratada
        def medir(url, ctx, prazo_s):
            if url == URL_B:
                raise KeyError("campo que não existe")
            return RESPOSTA_200, rede_sucesso(datetime.now(timezone.utc))

        registros = self.rodar([alvo(URL_A), alvo(URL_B), alvo(URL_C)], medir)

        self.assertEqual([r["categoria"] for r in registros],
                         ["sucesso", "erro_coletor", "sucesso"])
        falha = registros[1]
        self.assertEqual(falha["url"], URL_B)
        self.assertEqual(falha["erro_tipo"], "KeyError")
        self.assertIn("campo que não existe", falha["erro_detalhe"])
        self.assertIsNone(falha["status"])
        self.assertIsNone(falha["tempo_total_ms"])
        self.assertIsNotNone(falha["tempo_decorrido_ms"])
        # mesmo formato do sucesso: nenhum campo some (dicionário, seção 1)
        self.assertListEqual(list(falha.keys()), list(registros[0].keys()))

    def test_cada_registro_vira_uma_linha_json(self):
        def medir(url, ctx, prazo_s):
            return None, {**rede_sucesso(datetime.now(timezone.utc)), "categoria": "timeout",
                          "fase_falha": "tcp", "tempo_total_ms": None}

        registros = self.rodar([alvo(URL_A), alvo(URL_B)], medir)

        linhas = self.saida.getvalue().splitlines()
        self.assertEqual([json.loads(linha) for linha in linhas], registros)

    def test_pausa_so_entre_duas_medicoes(self):
        medidas = []

        def medir(url, ctx, prazo_s):
            medidas.append(len(self.pausas))  # quantas pausas já houve antes desta medição
            return RESPOSTA_200, rede_sucesso(datetime.now(timezone.utc))

        self.rodar([alvo(URL_A), alvo(URL_B), alvo(URL_C)], medir)

        self.assertEqual(self.pausas, [ciclo.PAUSA_S, ciclo.PAUSA_S])
        self.assertEqual(medidas, [0, 1, 2])  # nenhuma pausa antes da primeira nem depois da última

    def test_falha_nunca_e_repetida_no_mesmo_ciclo(self):
        # ADR-002, decisão 4: uma tentativa por endpoint, mesmo depois de timeout, 5xx ou 429
        url_d = "https://d.com.br/open-banking/opendata-loans/v1/personal-loans"
        chamadas = []

        def medir(url, ctx, prazo_s):
            chamadas.append(url)
            rede = rede_sucesso(datetime.now(timezone.utc))
            if url == URL_A:
                return None, {**rede, "categoria": "timeout", "fase_falha": "tcp",
                              "tempo_total_ms": None}
            status = {URL_B: b"503", URL_C: b"429", url_d: b"200"}[url]
            return b"HTTP/1.1 " + status + b" X\r\n\r\n{}", rede

        registros = self.rodar([alvo(URL_A), alvo(URL_B), alvo(URL_C), alvo(url_d)], medir)

        self.assertEqual(chamadas, [URL_A, URL_B, URL_C, url_d])
        self.assertEqual([r["status"] for r in registros], [None, 503, 429, 200])

    def test_mesmo_ciclo_utc_mesmo_depois_da_virada(self):
        # O ciclo começou às 12:14:30; a segunda medição já passa das 12:15
        instantes = iter([
            datetime(2026, 12, 11, 12, 14, 59, tzinfo=timezone.utc),
            datetime(2026, 12, 11, 12, 15, 1, tzinfo=timezone.utc),
        ])

        def medir(url, ctx, prazo_s):
            return RESPOSTA_200, rede_sucesso(next(instantes))

        registros = self.rodar([alvo(URL_A), alvo(URL_B)], medir)

        self.assertEqual([r["ciclo_utc"] for r in registros],
                         ["2026-12-11T12:00:00Z", "2026-12-11T12:00:00Z"])
        self.assertEqual(registros[1]["timestamp_utc"], "2026-12-11T12:15:01.000Z")

    def test_etag_da_lista_vai_em_cada_registro(self):
        def medir(url, ctx, prazo_s):
            raise RuntimeError("qualquer")

        registros = self.rodar([alvo(URL_A)], medir)
        self.assertEqual(registros[0]["diretorio_etag"], '"etag-1"')

    def test_url_sem_versao_e_medida_com_versao_major_nulo(self):
        url = "https://a.com.br/open-banking/opendata-loans/personal-loans"

        def medir(url, ctx, prazo_s):
            return RESPOSTA_200, rede_sucesso(datetime.now(timezone.utc))

        registros = self.rodar([alvo(url)], medir)
        self.assertEqual(registros[0]["categoria"], "sucesso")
        self.assertIsNone(registros[0]["versao_major"])

    def test_guardar_corpo_grava_so_quem_tem_corpo_ligado_ao_registro(self):
        # V-09: o corpo vem da mesma requisição; nenhuma chamada a mais
        json_a = b'{"data": [{"type": "EMPRESTIMO_CREDITO_PESSOAL_CONSIGNADO"}]}'
        gz = gzip.compress(json_a)
        respostas = {
            URL_A: b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\n\r\n" + gz,
            URL_B: b'HTTP/1.1 500 Erro\r\n\r\n{"erro": 1}',
        }
        url_d = "https://d.com.br/open-banking/opendata-loans/v1/personal-loans"

        def medir(url, ctx, prazo_s):
            if url == URL_C:
                raise KeyError("bug")  # erro_coletor: sem corpo
            if url == url_d:
                return None, {**rede_sucesso(datetime.now(timezone.utc)), "categoria": "timeout",
                              "fase_falha": "tcp", "tempo_total_ms": None}
            return respostas[url], rede_sucesso(datetime.now(timezone.utc))

        corpos = io.StringIO()
        registros = self.rodar([alvo(URL_A), alvo(URL_B), alvo(URL_C), alvo(url_d)], medir, corpos)

        linhas = [json.loads(linha) for linha in corpos.getvalue().splitlines()]
        self.assertEqual([linha["url"] for linha in linhas], [URL_A, URL_B])
        a = linhas[0]
        self.assertEqual(a["ciclo_utc"], registros[0]["ciclo_utc"])
        self.assertEqual(a["origem"], 1)
        self.assertEqual(a["corpo_sha256"], registros[0]["corpo_sha256"])
        # guarda o corpo descomprimido, byte a byte (base64 não perde um UTF-16, ponto 12)
        self.assertEqual(base64.b64decode(a["corpo_b64"]), json_a)
        self.assertEqual(hashlib.sha256(json_a).hexdigest(), a["corpo_sha256"])
        # as medições continuam as mesmas, com ou sem corpo guardado
        self.assertEqual([r["categoria"] for r in registros],
                         ["sucesso", "5xx", "erro_coletor", "timeout"])

    def test_sem_guardar_corpo_o_registro_nao_muda(self):
        def medir(url, ctx, prazo_s):
            return RESPOSTA_200, rede_sucesso(datetime(2026, 12, 11, 12, 14, 59, tzinfo=timezone.utc))

        com = self.rodar([alvo(URL_A)], medir, io.StringIO())
        sem = self.rodar([alvo(URL_A)], medir)
        self.assertEqual(com, sem)


class TestMainSemLista(unittest.TestCase):

    def rodar_main(self, conteudo_cache):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "participantes.json"
            if conteudo_cache is not None:
                caminho.write_text(conteudo_cache, encoding="utf-8")
            erro = io.StringIO()
            with redirect_stderr(erro):
                codigo = ciclo.main(["--origem", "1"], caminho_cache=caminho)
        return codigo, erro.getvalue()

    def test_sem_cache_sai_com_1_sem_medir(self):
        codigo, erro = self.rodar_main(None)
        self.assertEqual(codigo, 1)
        self.assertIn("o arquivo não existe", erro)

    def test_cache_invalido_sai_com_1_e_diz_o_motivo(self):
        codigo, erro = self.rodar_main('{"etag": null, "validada_em": "ontem", "lista": []}')
        self.assertEqual(codigo, 1)
        self.assertIn("validada_em não é uma data ISO 8601", erro)

    def test_lista_sem_a_rota_sai_com_1(self):
        cache = {"etag": None, "validada_em": "2026-12-11T00:00:00Z",
                 "lista": [organizacao("org", "https://a.com.br/opendata-loans/v1/outra")]}
        codigo, erro = self.rodar_main(json.dumps(cache))
        self.assertEqual(codigo, 1)
        self.assertIn("nenhuma URL", erro)


class TestMotivoCedoDemais(unittest.TestCase):
    # ADR-002: 1 requisição a cada 15 min por endpoint

    def motivo(self, agora, *inicios, origem=1, lixo=""):
        """Grava um ciclo de 2 medições por início, como o main grava, e pergunta em `agora`."""
        with tempfile.TemporaryDirectory() as pasta:
            for inicio in inicios:
                with (Path(pasta) / f"{inicio:%Y-%m-%d}.jsonl").open("a", encoding="utf-8") as saida:
                    for instante in (inicio, inicio + timedelta(seconds=90)):
                        saida.write(json.dumps({
                            "ciclo_utc": formatar_utc(ciclo_de(inicio), timespec="seconds"),
                            "timestamp_utc": formatar_utc(instante), "origem": 1}) + "\n")
                    saida.write(lixo)
            return ciclo.motivo_cedo_demais(Path(pasta), origem, agora)

    def test_intervalo_conta_do_inicio_do_ultimo_ciclo(self):
        # O caso real de 2026-12-14: 19h06 e 19h18, em blocos diferentes da grade
        inicio = datetime(2026, 12, 14, 22, 6, 23, tzinfo=timezone.utc)
        casos = [
            (timedelta(minutes=12), True),
            (timedelta(minutes=14) - timedelta(seconds=1), True),
            (timedelta(minutes=14), False),
            (timedelta(hours=8), False),
            (timedelta(minutes=-5), True),  # relógio atrasado: na dúvida, não medir
        ]
        for passou, recusa in casos:
            with self.subTest(passou=passou):
                self.assertEqual(self.motivo(inicio + passou, inicio) is not None, recusa)

    def test_mesmo_bloco_da_grade_e_recusado(self):
        # 14 min 20 s depois, mas com o mesmo ciclo_utc: repetiria a chave natural
        inicio = datetime(2026, 12, 14, 22, 0, 10, tzinfo=timezone.utc)
        motivo, detalhe = self.motivo(inicio + timedelta(minutes=14, seconds=20), inicio)
        self.assertEqual(motivo, ciclo.CICLO_JA_MEDIDO)  # na grade, não é lacuna
        self.assertIn("22:00:00Z", detalhe)

    def test_bloco_seguinte_cedo_demais_e_intervalo_curto(self):
        inicio = datetime(2026, 12, 14, 22, 6, 23, tzinfo=timezone.utc)
        motivo, _ = self.motivo(inicio + timedelta(minutes=12), inicio)
        self.assertEqual(motivo, ciclo.INTERVALO_CURTO)  # na grade, é lacuna

    def test_virada_do_dia_olha_o_arquivo_de_ontem(self):
        ontem = datetime(2026, 12, 14, 23, 55, tzinfo=timezone.utc)
        self.assertIsNotNone(self.motivo(ontem + timedelta(minutes=10), ontem))

    def test_vale_o_ciclo_mais_recente(self):
        antigo = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)
        recente = datetime(2026, 12, 14, 22, 0, tzinfo=timezone.utc)
        self.assertIsNotNone(self.motivo(recente + timedelta(minutes=5), antigo, recente))

    def test_primeiro_ciclo_e_outra_origem_podem_rodar(self):
        agora = datetime(2026, 12, 14, 22, 0, tzinfo=timezone.utc)
        self.assertIsNone(self.motivo(agora))
        self.assertIsNone(self.motivo(agora + timedelta(minutes=5), agora, origem=2))

    def test_linha_cortada_por_uma_queda_nao_impede_a_conferencia(self):
        inicio = datetime(2026, 12, 14, 22, 0, tzinfo=timezone.utc)
        self.assertIsNotNone(
            self.motivo(inicio + timedelta(minutes=5), inicio, lixo='{"esquema_versao": 2, "cic'))


class TestMainCedoDemais(unittest.TestCase):

    def test_sai_com_1_sem_medir(self):
        agora = datetime.now(timezone.utc)
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            cache = pasta / "participantes.json"
            cache.write_text(json.dumps({"etag": None, "validada_em": agora.isoformat(),
                                         "lista": [organizacao("org", URL_A)]}), encoding="utf-8")
            (pasta / f"{agora:%Y-%m-%d}.jsonl").write_text(json.dumps({
                "ciclo_utc": formatar_utc(ciclo_de(agora), timespec="seconds"),
                "timestamp_utc": formatar_utc(agora), "origem": 1}) + "\n", encoding="utf-8")
            erro = io.StringIO()
            with mock.patch.object(ciclo.coletor, "PASTA_SAIDA", pasta), \
                    mock.patch.object(ciclo, "medir_ciclo") as medir_ciclo, redirect_stderr(erro):
                codigo = ciclo.main(["--origem", "1"], caminho_cache=cache)

        self.assertEqual(codigo, 1)
        medir_ciclo.assert_not_called()
        self.assertIn("nada foi medido", erro.getvalue())


class TestMainGuardarCorpo(unittest.TestCase):

    def test_cada_ciclo_tem_o_proprio_arquivo_de_corpos(self):
        # Um ciclo interrompido deixa um gzip sem o fim. Antes, o ciclo seguinte acrescentava
        # ao mesmo arquivo do dia, e o gzip.open não lia mais nada depois do ponto quebrado.
        def medir_ciclo(alvos, *argumentos, saida_corpos=None):
            saida_corpos.write('{"corpo_b64": "e30="}\n')
            return [{"categoria": "sucesso"}]

        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            cache = pasta / "participantes.json"
            cache.write_text(json.dumps({
                "etag": None,
                "validada_em": datetime.now(timezone.utc).isoformat(),
                "lista": [organizacao("org", URL_A)],
            }), encoding="utf-8")
            corpos = pasta / "corpos"
            corpos.mkdir()
            # o arquivo do dia, no nome antigo, com um ciclo interrompido (sem o fim do gzip)
            quebrado = corpos / f"{datetime.now(timezone.utc):%Y-%m-%d}.jsonl.gz"
            quebrado.write_bytes(gzip.compress(b'{"x": 1}\n' * 1000)[:-30])

            with mock.patch.object(ciclo, "PASTA_CORPOS", corpos), \
                    mock.patch.object(ciclo.coletor, "PASTA_SAIDA", pasta / "medicoes"), \
                    mock.patch.object(ciclo.coletor, "criar_contexto_tls", lambda *a: None), \
                    mock.patch.object(ciclo.coletor, "versao_do_coletor", lambda: "teste"), \
                    mock.patch.object(ciclo, "medir_ciclo", medir_ciclo), \
                    redirect_stdout(io.StringIO()):
                codigo = ciclo.main(["--origem", "1", "--guardar-corpo"], caminho_cache=cache)

            novos = sorted(set(corpos.iterdir()) - {quebrado})
            self.assertEqual(codigo, 0)
            self.assertEqual(len(novos), 1)
            with gzip.open(novos[0], "rt", encoding="utf-8") as arquivo:
                self.assertEqual(arquivo.read(), '{"corpo_b64": "e30="}\n')


if __name__ == "__main__":
    unittest.main()
