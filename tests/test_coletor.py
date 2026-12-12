import gzip
import hashlib
import socket
import ssl
import threading
import time
import unittest
from unittest import mock
from datetime import datetime, timezone
from coletor import coletor

# Endpoint do coletor v1 (A1.4), que deu sucesso nas duas rodadas da V-02
ALVO = {
    "instituicao_id": "9294c0e8-ab01-5614-942d-97f261fe3454",
    "instituicao_nome": "CREFISA S.A. CFI",
    "familia": "opendata-loans",
    "rota": "/personal-loans",
    "url": "https://acp.crefisa.com.br/open-banking/opendata-loans/v1/personal-loans",
    "versao_api": "1.1.0",
}


class TestCategoriaDoStatus(unittest.TestCase):

    def test_fronteiras_5xx(self):
        for status in (500, 503, 599):
            with self.subTest(status=status):
                self.assertEqual(coletor.categoria_do_status(status), "5xx")

    def test_fronteiras_4xx(self):
        for status in (400, 404, 499):
            with self.subTest(status=status):
                self.assertEqual(coletor.categoria_do_status(status), "4xx")

    def test_fronteiras_3xx(self):
        for status in (300, 301, 399):
            with self.subTest(status=status):
                self.assertEqual(coletor.categoria_do_status(status), "3xx")

    def test_rejeita_faixa_1xx(self):
        for status in (100, 199):
            with self.subTest(status=status):
                with self.assertRaises(coletor.RespostaMalformada):
                    coletor.categoria_do_status(status)


class TestSepararResposta(unittest.TestCase):

    def test_caminho_feliz(self):
        bytes_crus = (
            b"HTTP/1.1 200 OK\r\n"
            b"Content-Type: application/json\r\n"
            b"X-Id-Sessao: 12345\r\n"
            b"\r\n"
            b'{"status": "ativo"}'
        )
        status, cabecalhos, corpo = coletor.separar_resposta(bytes_crus)

        self.assertEqual(status, 200)
        self.assertEqual(cabecalhos, {
            "content-type": "application/json",
            "x-id-sessao": "12345"
        })
        self.assertEqual(corpo, b'{"status": "ativo"}')

    def test_excecoes_de_estrutura(self):
        casos = [
            (b"HTTP/1.1 200 OK\r\nSem linha em branco no fim", "separador de cabeçalho ausente"),
            (b"HTTP/2 200 OK\r\n\r\n", "primeira linha não é HTTP/1.x"),
            (b"Bobeira qualquer\r\n\r\n", "primeira linha não é HTTP/1.x"),
            (b"HTTP/1.1\r\n\r\n", "primeira linha não é HTTP/1.x") # Cobre len(partes) < 2
        ]
        for bytes_crus, msg_esperada in casos:
            with self.subTest(bytes_crus=bytes_crus):
                with self.assertRaisesRegex(coletor.RespostaMalformada, msg_esperada):
                    coletor.separar_resposta(bytes_crus)

    def test_status_formato_e_faixa(self):
        # Validação do que saiu do teste 1xx: "20a" e "2000" falham no isdigit/len; "000" e "600" falham na faixa
        casos = [
            (b"HTTP/1.1 20 OK\r\n\r\n", "código de status inválido"),    # Menos de 3 caracteres
            (b"HTTP/1.1 20a OK\r\n\r\n", "código de status inválido"),   # Não numérico
            (b"HTTP/1.1 2000 OK\r\n\r\n", "código de status inválido"),  # Mais de 3 caracteres
            (b"HTTP/1.1 000 OK\r\n\r\n", "status fora da faixa HTTP"),   # isdigit() == True, mas < 100
            (b"HTTP/1.1 600 OK\r\n\r\n", "status fora da faixa HTTP"),   # isdigit() == True, mas > 599
            (b"HTTP/1.1 099 OK\r\n\r\n", "status fora da faixa HTTP")    # isdigit() == True, mas < 100
        ]
        for bytes_crus, msg_esperada in casos:
            with self.subTest(bytes_crus=bytes_crus):
                with self.assertRaisesRegex(coletor.RespostaMalformada, msg_esperada):
                    coletor.separar_resposta(bytes_crus)

    def test_status_nas_bordas_da_faixa(self):
        # Garante que as bordas da faixa de sucesso/validade são aceitas.
        # separar_bloco, porque um 100 sozinho em separar_resposta é "1xx sem resposta final"
        casos = [
            (b"HTTP/1.1 100 Continue\r\n\r\n", 100),
            (b"HTTP/1.1 599 Unknown Error\r\n\r\n", 599)
        ]
        for bytes_crus, status_esperado in casos:
            with self.subTest(status_esperado=status_esperado):
                status, _, _ = coletor.separar_bloco(bytes_crus)
                self.assertEqual(status, status_esperado)

    def test_bordas_cabecalhos_e_corpo(self):
        bytes_crus = (
            b"HTTP/1.1 200 OK\r\n"
            b"CABECALHO-MAIUSCULO: valor\r\n"          # Maiúsculas (deve virar minúscula)
            b"Date: Thu, 01 Jan 2026 12:00:00 GMT\r\n" # Valor com ':' (deve cortar só no primeiro)
            b"LinhaSemDoisPontosIgnorar\r\n"           # Linha sem ':' (deve ser ignorada)
            b"\r\n"
            b"Corpo falso com \r\n\r\n no meio"        # Múltiplos \r\n\r\n (find deve pegar o primeiro)
        )
        status, cabecalhos, corpo = coletor.separar_resposta(bytes_crus)

        # Compara o dicionário inteiro para garantir que chaves inválidas ou lixo não entraram
        self.assertEqual(cabecalhos, {
            "cabecalho-maiusculo": "valor",
            "date": "Thu, 01 Jan 2026 12:00:00 GMT"
        })
        self.assertEqual(corpo, b"Corpo falso com \r\n\r\n no meio")

    def test_pula_respostas_1xx_intermediarias(self):
        # RFC 9110, 15.2: o cliente descarta 1xx antes da resposta final, mesmo sem ter pedido
        casos = [
            b"HTTP/1.1 103 Early Hints\r\nLink: </a>\r\n\r\n",
            b"HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 102 Processing\r\n\r\n",
        ]
        final = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{}"
        for intermediarias in casos:
            with self.subTest(intermediarias=intermediarias):
                status, cabecalhos, corpo = coletor.separar_resposta(intermediarias + final)
                self.assertEqual(status, 200)
                self.assertEqual(cabecalhos, {"content-type": "application/json"})
                self.assertEqual(corpo, b"{}")

    def test_1xx_sem_resposta_final(self):
        casos = [
            # Só o 1xx: a resposta final não chegou (ponto 10 do dicionário)
            (b"HTTP/1.1 103 Early Hints\r\n\r\n", "sem resposta final"),
            # Depois do 1xx vem lixo: cai na validação da resposta seguinte
            (b"HTTP/1.1 103 Early Hints\r\n\r\nlixo", "separador de cabeçalho ausente"),
        ]
        for bytes_crus, msg_esperada in casos:
            with self.subTest(bytes_crus=bytes_crus):
                with self.assertRaisesRegex(coletor.RespostaMalformada, msg_esperada):
                    coletor.separar_resposta(bytes_crus)

    def test_101_nao_e_pulado(self):
        # 101 troca de protocolo: o que vem depois não é HTTP/1.1, então não se lê adiante.
        # O coletor nunca pede Upgrade; montar_registro trata o 101 como malformado.
        status, _, _ = coletor.separar_resposta(b"HTTP/1.1 101 Switching Protocols\r\n\r\n\x81\x00")
        self.assertEqual(status, 101)


class TestDecodificarChunked(unittest.TestCase):

    def test_caminho_feliz(self):
        casos = [
            (b"4\r\nWiki\r\n0\r\n\r\n", b"Wiki"),                                # Único pedaço
            (b"4\r\nWiki\r\n5\r\npedia\r\n0\r\n\r\n", b"Wikipedia"),             # Múltiplos pedaços
            (b"0\r\n\r\n", b"")                                                  # Corpo vazio
        ]
        for corpo_cru, esperado in casos:
            with self.subTest(corpo_cru=corpo_cru):
                self.assertEqual(coletor.decodificar_chunked(corpo_cru), esperado)

    def test_tamanho_em_hexadecimal(self):
        # Garante que as letras a-f e A-F são avaliadas na base 16 (10 bytes)
        self.assertEqual(coletor.decodificar_chunked(b"a\r\n0123456789\r\n0\r\n\r\n"), b"0123456789")
        self.assertEqual(coletor.decodificar_chunked(b"A\r\n0123456789\r\n0\r\n\r\n"), b"0123456789")

    def test_extensao_de_chunk_ignorada(self):
        # A presença de ';' e parâmetros na mesma linha do tamanho não deve quebrar o parse
        corpo_cru = b"4;nome=valor;outro_parametro\r\nWiki\r\n0\r\n\r\n"
        self.assertEqual(coletor.decodificar_chunked(corpo_cru), b"Wiki")

    def test_excecoes_de_estrutura(self):
        casos = [
            # 1. Não acha o próximo \r\n do loop (ex: a conexão caiu antes de enviar o 0 final)
            (b"4\r\nWiki\r\n", "chunked sem o pedaço final de tamanho 0"),

            # 2. O tamanho declarado não é um hexadecimal válido
            (b"G\r\nWiki\r\n0\r\n\r\n", "tamanho de pedaço inválido"),

            # 3. Dados a menos: declara 5, mas envia 4 bytes.
            # O código vai procurar o \r\n 5 bytes depois e achar um pedaço do '0\r\n'
            (b"5\r\nWiki\r\n0\r\n\r\n", "pedaço truncado ou sem CRLF no fim"),

            # 4. Dados a mais: declara 3, mas envia 4 bytes.
            # O código vai procurar o \r\n 3 bytes depois e trombar na letra 'i'
            (b"3\r\nWiki\r\n0\r\n\r\n", "pedaço truncado ou sem CRLF no fim")
        ]
        for corpo_cru, msg_esperada in casos:
            with self.subTest(corpo_cru=corpo_cru):
                with self.assertRaisesRegex(coletor.CorpoInvalido, msg_esperada):
                    coletor.decodificar_chunked(corpo_cru)

    def test_rejeita_tamanho_fora_da_rfc(self):
        # O int(x, 16) aceita prefixos, sinais e '_' que a RFC 9112 proíbe (1*HEXDIG).
        for tamanho in (b"+a", b"0xa", b"1_0", b"-2"):
            with self.subTest(tamanho=tamanho):
                corpo_cru = tamanho + b"\r\n0123456789\r\n0\r\n\r\n"
                with self.assertRaisesRegex(coletor.CorpoInvalido, "tamanho de pedaço inválido"):
                    coletor.decodificar_chunked(corpo_cru)


class TestExtrairCorpo(unittest.TestCase):

    def test_caminhos_de_sucesso(self):
        # 1. Chunked (ignora Content-Length se presente)
        corpo_chunked = b"4\r\nWiki\r\n0\r\n\r\n"
        self.assertEqual(coletor.extrair_corpo({"transfer-encoding": "chunked"}, corpo_chunked), b"Wiki")

        # 2. Content-Length exato
        self.assertEqual(coletor.extrair_corpo({"content-length": "4"}, b"Wiki"), b"Wiki")

        # 3. Nenhum dos dois (retorna cru)
        self.assertEqual(coletor.extrair_corpo({}, b"Wiki"), b"Wiki")

    def test_chunked_vence_content_length(self):
        # A RFC diz que se ambos vierem, Transfer-Encoding anula o Content-Length
        cabecalhos = {"transfer-encoding": "chunked", "content-length": "999"} # 999 está totalmente errado
        corpo_chunked = b"4\r\nWiki\r\n0\r\n\r\n"
        self.assertEqual(coletor.extrair_corpo(cabecalhos, corpo_chunked), b"Wiki")

    def test_transfer_encoding_multiplo_e_maiusculas(self):
        corpo_chunked = b"4\r\nWiki\r\n0\r\n\r\n"

        # Maiúsculas com espaços extras (normalizados pelo .lower e .strip)
        self.assertEqual(coletor.extrair_corpo({"transfer-encoding": " CHUNKED "}, corpo_chunked), b"Wiki")

        # 'gzip, chunked': o envelope de fora (último) é chunked, então decodifica
        self.assertEqual(coletor.extrair_corpo({"transfer-encoding": "gzip, chunked"}, corpo_chunked), b"Wiki")

        # 'chunked, gzip': o envelope de fora é gzip. Não entra no if do chunked e retorna o corpo cru.
        self.assertEqual(coletor.extrair_corpo({"transfer-encoding": "chunked, gzip"}, b"binario_gzip_falso"), b"binario_gzip_falso")

    def test_excecoes_content_length(self):
        casos = [
            ({"content-length": "abc"}, b"123", "Content-Length inválido"),
            ({"content-length": "5"}, b"1234", "Content-Length declara"), # Corpo menor que o declarado
            ({"content-length": "3"}, b"1234", "Content-Length declara")  # Corpo maior que o declarado
        ]
        for cabecalhos, corpo, msg_esperada in casos:
            with self.subTest(cabecalhos=cabecalhos):
                with self.assertRaisesRegex(coletor.CorpoInvalido, msg_esperada):
                    coletor.extrair_corpo(cabecalhos, corpo)

    def test_content_encoding_sem_diferenciar_maiusculas_nem_espacos(self):
        # separar_bloco já tira os espaços; aqui testa o strip() da própria função
        corpo = b'{"a": 1}'
        for valor in (" x-gzip ", "Gzip", " identity "):
            with self.subTest(valor=valor):
                dados = gzip.compress(corpo) if "gzip" in valor.lower() else corpo
                self.assertEqual(coletor.descomprimir_corpo({"content-encoding": valor}, dados), corpo)

    def test_rejeita_content_length_fora_da_rfc(self):
        # "-1" não é 1*DIGIT. "¹²³" chegam pela rede (bytes 0xB9, 0xB2, 0xB3 em latin-1)
        # e têm isdigit() == True, mas o int() não os aceita.
        for declarado in ("-1", "¹", "²", "³"):
            with self.subTest(declarado=declarado):
                with self.assertRaisesRegex(coletor.CorpoInvalido, "Content-Length inválido"):
                    coletor.extrair_corpo({"content-length": declarado}, b"")


class TestEJson(unittest.TestCase):

    def test_basico_e_vazio(self):
        # Casos óbvios
        self.assertTrue(coletor.e_json(b'{"status": "ativo"}'))
        self.assertFalse(coletor.e_json(b'texto plano sem formato'))
        self.assertFalse(coletor.e_json(b''))  # Vazio lança JSONDecodeError

    def test_codificacao_invalida(self):
        # \x80 não é UTF-8 válido. Lança UnicodeDecodeError.
        # Como UnicodeDecodeError herda de ValueError, o except segura a exceção.
        self.assertFalse(coletor.e_json(b'\x80'))

    def test_tipos_primitivos(self):
        # Primitivos soltos são JSON válido (RFC 8259); se servem ao endpoint é conformidade (A2.3)
        self.assertTrue(coletor.e_json(b'null'))
        self.assertTrue(coletor.e_json(b'1'))
        self.assertTrue(coletor.e_json(b'"texto"'))

    def test_rejeita_constantes_fora_da_rfc(self):
        # O json.loads do Python aceita NaN e Infinity por padrão, mas a RFC 8259 não
        for corpo in (b'NaN', b'Infinity', b'-Infinity', b'[1, NaN]'):
            with self.subTest(corpo=corpo):
                self.assertFalse(coletor.e_json(corpo))

    def test_aninhamento_profundo_nao_derruba(self):
        # Um JSON maliciosamente ou acidentalmente aninhado lança RecursionError, que não é ValueError.
        # O limite real depende da versão do Python (2000 níveis passam no 3.12), daí a folga grande.
        corpo_profundo = b'[' * 100_000 + b']' * 100_000
        self.assertFalse(coletor.e_json(corpo_profundo))


class TestTempo(unittest.TestCase):

    def test_ciclo_de_bordas(self):
        casos = [
            # Início exato do bloco
            (datetime(2026, 10, 31, 12, 0, 0, 0, tzinfo=timezone.utc),
             datetime(2026, 10, 31, 12, 0, 0, 0, tzinfo=timezone.utc)),

            # Fim extremo do primeiro bloco (não avança a hora)
            (datetime(2026, 10, 31, 12, 14, 59, 999999, tzinfo=timezone.utc),
             datetime(2026, 10, 31, 12, 0, 0, 0, tzinfo=timezone.utc)),

            # Início exato do segundo bloco
            (datetime(2026, 10, 31, 12, 15, 0, 0, tzinfo=timezone.utc),
             datetime(2026, 10, 31, 12, 15, 0, 0, tzinfo=timezone.utc)),

            # Último bloco da hora
            (datetime(2026, 10, 31, 12, 45, 0, 0, tzinfo=timezone.utc),
             datetime(2026, 10, 31, 12, 45, 0, 0, tzinfo=timezone.utc)),

            # Fim extremo do último bloco da hora
            (datetime(2026, 10, 31, 12, 59, 59, 999999, tzinfo=timezone.utc),
             datetime(2026, 10, 31, 12, 45, 0, 0, tzinfo=timezone.utc))
        ]

        for instante, inicio_esperado in casos:
            with self.subTest(instante=instante):
                self.assertEqual(coletor.ciclo_de(instante), inicio_esperado)

    def test_ciclo_de_virada_de_dia(self):
        # Garante que os últimos microssegundos do ano ficam no último bloco do ano,
        # sem alterar dia, mês ou ano acidentalmente.
        instante = datetime(2026, 12, 31, 23, 59, 59, 999999, tzinfo=timezone.utc)
        esperado = datetime(2026, 12, 31, 23, 45, 0, 0, tzinfo=timezone.utc)

        self.assertEqual(coletor.ciclo_de(instante), esperado)

    def test_formatar_utc_truncamento(self):
        # 999999 microssegundos. Se isoformat() arredondasse para cima, isso viraria 12:15:00.
        # Mas em Python, isoformat trunca.
        instante = datetime(2026, 10, 31, 12, 14, 59, 999999, tzinfo=timezone.utc)

        # Teste timespec = milliseconds (Padrão)
        str_ms = coletor.formatar_utc(instante)
        self.assertEqual(str_ms, "2026-10-31T12:14:59.999Z")

        # Teste timespec = seconds
        str_sec = coletor.formatar_utc(instante, timespec="seconds")
        self.assertEqual(str_sec, "2026-10-31T12:14:59Z")

    def test_ciclo_utc_composto(self):
        # Como o registro monta o ciclo_utc; comparar texto confere também o "Z"
        instante = datetime(2026, 10, 31, 12, 14, 59, 999999, tzinfo=timezone.utc)
        self.assertEqual(coletor.formatar_utc(coletor.ciclo_de(instante), timespec="seconds"),
                         "2026-10-31T12:00:00Z")


class TestVersaoMajorDe(unittest.TestCase):

    def test_caminho_feliz(self):
        casos = [
            ("https://api.crefisa.com.br/opendata-loans/v1/personal-loans", 1),
            ("https://api.banco.com.br/open-banking/v12/recurso", 12),
            ("https://api.banco.com.br/open-banking/v01/recurso", 1)  # O int("01") resolve o zero à esquerda
        ]
        for url, versao_esperada in casos:
            with self.subTest(url=url):
                self.assertEqual(coletor.versao_major_de(url), versao_esperada)

    def test_sem_versao_no_caminho_da_none(self):
        # Desde o A2.2 a URL vem do Diretório: sem /vN/ a medição acontece com versao_major nulo
        casos = [
            "https://api.banco.com.br/opendata-loans/personal-loans",  # Sem versão
            "https://api.banco.com.br/opendata-loans/v1",              # Sem a barra no final (a regex exige /vN/)
            "https://api.banco.com.br/personal-loans?x=/v1/",          # /vN/ só na query
            "https://api.banco.com.br/open-banking/v٣/recurso",   # dígito não ASCII ("٣")
        ]
        for url in casos:
            with self.subTest(url=url):
                self.assertIsNone(coletor.versao_major_de(url))


class TestMedirRequisicaoSemRede(unittest.TestCase):
    # Casos que terminam antes de qualquer pacote sair da máquina

    def test_host_malformado_vira_falha_conexao_na_fase_dns(self):
        # Rótulo vazio: o codec idna lança UnicodeError, que antes escapava sem registro
        resposta, rede = coletor.medir_requisicao("https://a..b.com.br/v1/x", ctx=None)
        self.assertIsNone(resposta)
        self.assertEqual(rede["categoria"], "falha_conexao")
        self.assertEqual(rede["fase_falha"], "dns")
        self.assertEqual(rede["erro_tipo"], "UnicodeError")
        self.assertIsNotNone(rede["tempo_decorrido_ms"])

    def test_url_sem_https_ou_sem_host_e_recusada(self):
        # Sem host, o getaddrinfo(None) resolveria a própria máquina
        for url in ("http://banco.com.br/v1/x", "https:///v1/x"):
            with self.subTest(url=url):
                with self.assertRaisesRegex(ValueError, "não é https com host"):
                    coletor.medir_requisicao(url, ctx=None)


class CtxSemTls:
    """Faz o papel do contexto TLS: devolve o próprio socket, sem cifrar, ou lança `erro`."""

    def __init__(self, erro=None):
        self.erro = erro

    def wrap_socket(self, sock, server_hostname):
        if self.erro:
            raise self.erro
        return sock


class SocketQueNaoConecta:
    """Socket cujo connect estoura o timeout, como faria o settimeout de um socket real."""

    def __init__(self, *argumentos):
        self.timeouts = []

    def __enter__(self):
        return self

    def __exit__(self, *argumentos):
        return False

    def settimeout(self, segundos):
        self.timeouts.append(segundos)

    def connect(self, endereco):
        raise TimeoutError("timed out")


class TestMedirRequisicaoPrazo(unittest.TestCase):
    # ADR-003, testes do M1: um prazo total, com a fase em que ele acabou.
    # O servidor fica em 127.0.0.1 e o TLS é trocado por CtxSemTls: nada sai da máquina.
    PRAZO = 0.5

    def servidor(self, responder):
        """Atende 1 conexão: lê o pedido e chama responder(conexao, fim). Devolve a URL."""
        escuta = socket.create_server(("127.0.0.1", 0))
        escuta.settimeout(5)  # não prende o teste se ninguém conectar
        fim = threading.Event()

        def atender():
            try:
                conexao, _ = escuta.accept()
                with conexao:
                    pedido = b""
                    while b"\r\n\r\n" not in pedido:
                        pedaco = conexao.recv(4096)
                        if not pedaco:
                            return
                        pedido += pedaco
                    responder(conexao, fim)
            except OSError:  # o cliente desistiu e fechou
                pass

        thread = threading.Thread(target=atender, daemon=True)
        thread.start()
        # ordem inversa à do registro: avisa o servidor, fecha a escuta e só então espera
        self.addCleanup(thread.join, 5)
        self.addCleanup(escuta.close)
        self.addCleanup(fim.set)
        porta = escuta.getsockname()[1]
        return f"https://127.0.0.1:{porta}/open-banking/opendata-loans/v1/personal-loans"

    def assert_timeout(self, rede, fase):
        self.assertEqual(rede["categoria"], "timeout")
        self.assertEqual(rede["fase_falha"], fase)
        self.assertEqual(rede["erro_tipo"], "TimeoutError")
        self.assertIsNone(rede["tempo_total_ms"])
        # o prazo é total: termina perto dele, não muito depois
        self.assertLess(rede["tempo_decorrido_ms"], self.PRAZO * 1000 + 1000)

    def test_dns_lento_e_timeout_na_fase_dns(self):
        # getaddrinfo ignora o settimeout; quem corta é o join da thread
        with mock.patch.object(coletor.socket, "getaddrinfo",
                               side_effect=lambda *argumentos: time.sleep(2)):
            resposta, rede = coletor.medir_requisicao("https://banco.invalid/v1/x",
                                                      CtxSemTls(), prazo_s=self.PRAZO)
        self.assertIsNone(resposta)
        self.assert_timeout(rede, "dns")

    def test_conexao_lenta_e_timeout_na_fase_tcp(self):
        sockets = []

        def criar(*argumentos):
            sockets.append(SocketQueNaoConecta())
            return sockets[-1]

        with mock.patch.object(coletor.socket, "socket", side_effect=criar):
            resposta, rede = coletor.medir_requisicao("https://127.0.0.1/v1/x",
                                                      CtxSemTls(), prazo_s=self.PRAZO)
        self.assertIsNone(resposta)
        self.assert_timeout(rede, "tcp")
        self.assertIsNotNone(rede["tempo_dns_ms"])
        # o connect recebeu só o que sobrava do prazo
        self.assertLessEqual(sockets[0].timeouts[-1], self.PRAZO)

    def test_falha_de_tls_e_falha_conexao_na_fase_tls(self):
        url = self.servidor(lambda conexao, fim: fim.wait(5))
        erro = ssl.SSLCertVerificationError("certificado não confere")
        resposta, rede = coletor.medir_requisicao(url, CtxSemTls(erro), prazo_s=self.PRAZO)
        self.assertIsNone(resposta)
        self.assertEqual(rede["categoria"], "falha_conexao")
        self.assertEqual(rede["fase_falha"], "tls")
        self.assertEqual(rede["erro_tipo"], "SSLCertVerificationError")

    def test_primeiro_byte_que_nao_chega_e_timeout_nessa_fase(self):
        url = self.servidor(lambda conexao, fim: fim.wait(5))
        resposta, rede = coletor.medir_requisicao(url, CtxSemTls(), prazo_s=self.PRAZO)
        self.assertIsNone(resposta)
        self.assert_timeout(rede, "primeiro_byte")
        self.assertIsNotNone(rede["tempo_tls_ms"])
        self.assertGreaterEqual(rede["tempo_decorrido_ms"], self.PRAZO * 1000 * 0.9)

    def test_download_lento_estoura_o_prazo_total_sem_nenhuma_espera_longa(self):
        # 1 byte a cada 50 ms: nenhum recv espera o prazo, mas a soma passa dele
        def gotejar(conexao, fim):
            conexao.sendall(b"HTTP/1.1 200 OK\r\n\r\n")
            while not fim.wait(0.05):
                conexao.sendall(b" ")

        resposta, rede = coletor.medir_requisicao(self.servidor(gotejar), CtxSemTls(),
                                                  prazo_s=self.PRAZO)
        self.assertIsNone(resposta)
        self.assert_timeout(rede, "download")

    def test_resposta_completa_preenche_todas_as_fases(self):
        url = self.servidor(lambda conexao, fim: conexao.sendall(
            b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}"))
        resposta, rede = coletor.medir_requisicao(url, CtxSemTls(), prazo_s=self.PRAZO)
        self.assertEqual(resposta, b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}")
        self.assertIsNone(rede["categoria"])
        for campo in ("tempo_total_ms", "tempo_dns_ms", "tempo_tcp_ms", "tempo_tls_ms",
                      "tempo_primeiro_byte_ms", "tempo_download_ms"):
            self.assertIsNotNone(rede[campo], campo)


class TestMontarRegistro(unittest.TestCase):
    # Campos lidos com registro["campo"], nunca .get(): nome errado tem que quebrar o teste

    def setUp(self):
        self.alvo = ALVO
        self.versao = "0.1.0+teste"

    def rede_ok(self, **mudancas):
        base = {
            "inicio_utc": datetime(2026, 10, 31, 12, 14, 59, 999000, tzinfo=timezone.utc),
            "categoria": None, "fase_falha": None, "erro_tipo": None, "erro_detalhe": None,
            "tempo_total_ms": 812.5, "tempo_decorrido_ms": 812.9,
            "tempo_dns_ms": 10.0, "tempo_tcp_ms": 20.0, "tempo_tls_ms": 30.0,
            "tempo_primeiro_byte_ms": 700.0, "tempo_download_ms": 52.5,
        }
        base.update(mudancas)
        return base

    def assert_sem_resposta(self, registro):
        for campo in ("status", "corpo_bytes", "corpo_sha256", "content_type", "content_encoding"):
            with self.subTest(campo=campo):
                self.assertIsNone(registro[campo])

    def test_1_falha_de_rede_timeout(self):
        # Timeout na fase TCP: sem tempo total (ADR-003, decisão 3) e sem as fases seguintes
        rede = self.rede_ok(categoria="timeout", fase_falha="tcp", erro_tipo="TimeoutError",
                            tempo_total_ms=None, tempo_tcp_ms=None, tempo_tls_ms=None,
                            tempo_primeiro_byte_ms=None, tempo_download_ms=None)
        registro = coletor.montar_registro(self.alvo, 1, None, rede, self.versao)

        # Passam intactos
        self.assertEqual(registro["categoria"], "timeout")
        self.assertEqual(registro["fase_falha"], "tcp")
        self.assertEqual(registro["erro_tipo"], "TimeoutError")
        self.assertIsNone(registro["tempo_total_ms"])
        self.assertEqual(registro["tempo_dns_ms"], 10.0)
        # Nunca chegaram a existir
        self.assert_sem_resposta(registro)

    def test_2_bytes_nao_formam_http(self):
        rede = self.rede_ok()
        registro = coletor.montar_registro(self.alvo, 1, b"Lixo puro ou conexao cortada cedo demais", rede, self.versao)

        self.assertEqual(registro["categoria"], "falha_conexao")
        self.assertEqual(registro["fase_falha"], "download")
        self.assertEqual(registro["erro_tipo"], "RespostaMalformada")
        self.assertIsNone(registro["tempo_total_ms"]) # Se não formou HTTP, o tempo total é desconsiderado
        self.assert_sem_resposta(registro)

    def test_3_2xx_content_length_errado(self):
        rede = self.rede_ok()
        resposta = b"HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\n{}"
        registro = coletor.montar_registro(self.alvo, 1, resposta, rede, self.versao)

        self.assertEqual(registro["categoria"], "corpo_invalido")
        self.assertEqual(registro["status"], 200) # O status foi lido perfeitamente
        self.assertEqual(registro["erro_tipo"], "CorpoInvalido")
        self.assertIsNone(registro["corpo_bytes"])  # Corpo inválido não tem tamanho nem hash
        self.assertIsNone(registro["corpo_sha256"])

    def test_4_404_com_corpo_quebrado(self):
        rede = self.rede_ok()
        # Mesmo com Content-Length mentiroso/quebrado, o status do servidor tem prioridade
        resposta = b"HTTP/1.1 404 Not Found\r\nContent-Length: 99\r\n\r\nlixo_truncado"
        registro = coletor.montar_registro(self.alvo, 1, resposta, rede, self.versao)

        self.assertEqual(registro["categoria"], "4xx")
        self.assertEqual(registro["status"], 404)

    def test_5_200_com_json_valido(self):
        rede = self.rede_ok()
        corpo = b'{"status": "ativo"}'
        resposta = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n" + corpo
        registro = coletor.montar_registro(self.alvo, 1, resposta, rede, self.versao)

        self.assertEqual(registro["categoria"], "sucesso")
        self.assertEqual(registro["status"], 200)
        self.assertEqual(registro["content_type"], "application/json")
        self.assertEqual(registro["corpo_bytes"], len(corpo))
        self.assertEqual(registro["corpo_sha256"], hashlib.sha256(corpo).hexdigest())
        self.assertEqual(registro["tempo_total_ms"], 812.5)

    def test_6_200_sem_json(self):
        rede = self.rede_ok()
        resposta = b"HTTP/1.1 200 OK\r\n\r\n<html>Resposta de Proxy Mentirosa</html>"
        registro = coletor.montar_registro(self.alvo, 1, resposta, rede, self.versao)

        # Este é o teste pendente! Protege o comportamento de que 2xx exige JSON válido.
        self.assertEqual(registro["categoria"], "corpo_invalido")

    def test_7_404_com_json_valido(self):
        rede = self.rede_ok()
        corpo = b'{"erro": "Recurso nao encontrado"}'
        resposta = b"HTTP/1.1 404 Not Found\r\n\r\n" + corpo
        registro = coletor.montar_registro(self.alvo, 1, resposta, rede, self.versao)

        # JSON perfeitamente válido não salva um status de erro
        self.assertEqual(registro["categoria"], "4xx")

    def test_8_103_antes_do_200(self):
        # Antes, o 103 era lido como resposta final e um 200 de verdade virava falha_conexao
        rede = self.rede_ok()
        resposta = (b"HTTP/1.1 103 Early Hints\r\nLink: </a>\r\n\r\n"
                    b"HTTP/1.1 200 OK\r\n\r\n{}")
        registro = coletor.montar_registro(self.alvo, 1, resposta, rede, self.versao)

        self.assertEqual(registro["categoria"], "sucesso")
        self.assertEqual(registro["status"], 200)
        self.assertEqual(registro["corpo_bytes"], 2)

    # --- Content-Encoding (A2.3): o servidor pode comprimir mesmo com "identity" ---

    def resposta(self, status, cabecalhos, corpo):
        linhas = [f"HTTP/1.1 {status} X".encode("ascii")]
        linhas += [f"{nome}: {valor}".encode("latin-1") for nome, valor in cabecalhos.items()]
        return b"\r\n".join(linhas) + b"\r\n\r\n" + corpo

    def test_gzip_valido_descomprime_e_hash_e_do_json(self):
        # Dicionário, 1.5: corpo_bytes e corpo_sha256 são do corpo depois de descompactado
        corpo = b'{"data": [{"id": 1}]}'
        gz = gzip.compress(corpo)
        for valor in ("gzip", "GZIP", "x-gzip"):
            with self.subTest(valor=valor):
                resposta = self.resposta(200, {"Content-Encoding": valor,
                                               "Content-Length": len(gz)}, gz)
                registro = coletor.montar_registro(self.alvo, 1, resposta, self.rede_ok(), self.versao)

                self.assertEqual(registro["categoria"], "sucesso")
                self.assertEqual(registro["content_encoding"], valor)
                self.assertEqual(registro["corpo_bytes"], len(corpo))
                self.assertEqual(registro["corpo_sha256"], hashlib.sha256(corpo).hexdigest())

    def test_gzip_dentro_de_chunked_descomprime_depois_de_remontar(self):
        # Ordem do protocolo: primeiro o enquadramento (chunked), depois a codificação (gzip)
        corpo = b'{"ok": true, "itens": [1, 2, 3]}'
        gz = gzip.compress(corpo)
        pedacos = b"".join(f"{len(gz[i:i + 7]):x}\r\n".encode() + gz[i:i + 7] + b"\r\n"
                           for i in range(0, len(gz), 7)) + b"0\r\n\r\n"
        resposta = self.resposta(200, {"Transfer-Encoding": "chunked",
                                       "Content-Encoding": "gzip"}, pedacos)
        registro = coletor.montar_registro(self.alvo, 1, resposta, self.rede_ok(), self.versao)

        self.assertEqual(registro["categoria"], "sucesso")
        self.assertEqual(registro["corpo_bytes"], len(corpo))
        self.assertEqual(registro["corpo_sha256"], hashlib.sha256(corpo).hexdigest())

    def test_gzip_quebrado_em_200_vira_corpo_invalido_com_o_tipo_original(self):
        gz = gzip.compress(b'{"data": "exemplo de corpo"}')
        casos = [
            (b"isso-nao-e-gzip", "(BadGzipFile)"),
            (gz[:-5], "(EOFError)"),                        # truncado
            (gz[:10] + b"\0" * 5 + gz[15:], "(error)"),    # bytes do meio zerados: zlib.error
        ]
        for corpo, tipo in casos:
            with self.subTest(tipo=tipo):
                resposta = self.resposta(200, {"Content-Encoding": "gzip"}, corpo)
                registro = coletor.montar_registro(self.alvo, 1, resposta, self.rede_ok(), self.versao)

                # culpa da resposta (corpo_invalido), não do monitor (erro_coletor)
                self.assertEqual(registro["categoria"], "corpo_invalido")
                self.assertEqual(registro["status"], 200)
                self.assertEqual(registro["content_encoding"], "gzip")
                self.assertEqual(registro["erro_tipo"], "CorpoInvalido")
                self.assertIn(tipo, registro["erro_detalhe"])
                self.assertEqual(registro["tempo_total_ms"], 812.5)

    def test_gzip_quebrado_ou_nao_suportado_em_500_continua_5xx(self):
        for valor in ("gzip", "deflate"):
            with self.subTest(valor=valor):
                resposta = self.resposta(500, {"Content-Encoding": valor}, b"lixo")
                registro = coletor.montar_registro(self.alvo, 1, resposta, self.rede_ok(), self.versao)

                self.assertEqual(registro["categoria"], "5xx")
                self.assertEqual(registro["content_encoding"], valor)
                self.assertEqual(registro["erro_tipo"], "CorpoInvalido")

    def test_gzip_vazio_em_200_vira_corpo_invalido(self):
        # Documenta o comportamento: gzip.decompress(b"") devolve b"" sem erro, e um 2xx
        # sem corpo segue o ponto 13 do dicionário. Se o ponto 13 mudar, este teste avisa.
        resposta = self.resposta(200, {"Content-Encoding": "gzip"}, b"")
        registro = coletor.montar_registro(self.alvo, 1, resposta, self.rede_ok(), self.versao)

        self.assertEqual(registro["categoria"], "corpo_invalido")
        self.assertEqual(registro["corpo_bytes"], 0)
        self.assertIsNone(registro["erro_tipo"])

    def test_limite_do_corpo_vale_com_e_sem_gzip(self):
        corpo = b'{"a":"' + b"x" * 90 + b'"}'  # 98 bytes
        # O mesmo JSON não pode ser sucesso sem compressão e corpo_invalido com gzip
        respostas = {
            "identity": self.resposta(200, {"Content-Length": len(corpo)}, corpo),
            "gzip": self.resposta(200, {"Content-Encoding": "gzip"}, gzip.compress(corpo)),
        }
        # O +1 da leitura separa "exatamente no limite" (aceito) de "1 byte acima" (recusado)
        for limite, categoria in ((len(corpo), "sucesso"), (len(corpo) - 1, "corpo_invalido")):
            for codificacao, resposta in respostas.items():
                with self.subTest(limite=limite, codificacao=codificacao):
                    with mock.patch.object(coletor, "LIMITE_DESCOMPRIMIDO", limite):
                        registro = coletor.montar_registro(self.alvo, 1, resposta,
                                                           self.rede_ok(), self.versao)

                    self.assertEqual(registro["categoria"], categoria)
                    if categoria == "corpo_invalido":
                        self.assertIn("limite", registro["erro_detalhe"])

    def test_sem_content_encoding_ou_identity_passam_direto(self):
        corpo = b'{"ok": true}'
        for cabecalhos, esperado in (({}, None), ({"Content-Encoding": "identity"}, "identity")):
            with self.subTest(esperado=esperado):
                resposta = self.resposta(200, cabecalhos, corpo)
                registro = coletor.montar_registro(self.alvo, 1, resposta, self.rede_ok(), self.versao)

                self.assertEqual(registro["categoria"], "sucesso")
                self.assertEqual(registro["content_encoding"], esperado)
                self.assertEqual(registro["corpo_bytes"], len(corpo))

    def test_content_encoding_nao_suportado_em_200_vira_corpo_invalido(self):
        for valor in ("br", "deflate", "gzip, gzip", "compress"):
            with self.subTest(valor=valor):
                resposta = self.resposta(200, {"Content-Encoding": valor}, b"bytes-quaisquer")
                registro = coletor.montar_registro(self.alvo, 1, resposta, self.rede_ok(), self.versao)

                self.assertEqual(registro["categoria"], "corpo_invalido")
                self.assertEqual(registro["content_encoding"], valor)
                self.assertIn("não suportado", registro["erro_detalhe"])

    def test_formato_e_timestamps(self):
        # 1. Conservação estrutural
        rede_sucesso = self.rede_ok()
        reg_sucesso = coletor.montar_registro(self.alvo, 1, b"HTTP/1.1 200 OK\r\n\r\n{}", rede_sucesso, self.versao)

        rede_timeout = self.rede_ok(categoria="timeout", fase_falha="dns")
        reg_timeout = coletor.montar_registro(self.alvo, 1, None, rede_timeout, self.versao)

        # Independente do fluxo (rede cortada ou sucesso pleno), a estrutura de 30 chaves é imutável
        self.assertEqual(len(reg_sucesso.keys()), 30)
        self.assertEqual(reg_sucesso["esquema_versao"], 2)  # 2: content_encoding (coletor 0.3.0)
        self.assertListEqual(list(reg_sucesso.keys()), list(reg_timeout.keys()))

        # 2. Assertivas de Timestamps
        self.assertEqual(reg_sucesso["ciclo_utc"], "2026-10-31T12:00:00Z")
        self.assertEqual(reg_sucesso["timestamp_utc"], "2026-10-31T12:14:59.999Z")
        # Sem horário de verão, Brasília é estritamente UTC-3 (12 - 3 = 09)
        self.assertEqual(reg_sucesso["timestamp_brasilia"], "2026-10-31T09:14:59.999-03:00")



class TestVersaoDoColetor(unittest.TestCase):
    # Sem git de verdade: subprocess.run devolve respostas prontas, na ordem das chamadas

    def rodar(self, *respostas):
        with mock.patch.object(coletor.subprocess, "run", side_effect=list(respostas)) as run:
            versao = coletor.versao_do_coletor()
        return versao, run

    def git(self, saida="", codigo=0):
        return coletor.subprocess.CompletedProcess(args=[], returncode=codigo, stdout=saida)

    def test_codigo_igual_ao_commit(self):
        versao, run = self.rodar(self.git("abc1234\n"), self.git(""))
        self.assertEqual(versao, f"{coletor.COLETOR_VERSAO}+abc1234")
        # só o pacote coletor/ conta: mudar docs/ não muda o método de medição
        self.assertEqual(run.call_args_list[1].args[0][-2:], ["--", "coletor"])

    def test_mudanca_sem_commit_marca_dirty(self):
        for saida in (" M coletor/coletor.py\n", "?? coletor/novo.py\n"):
            with self.subTest(saida=saida):
                versao, _ = self.rodar(self.git("abc1234\n"), self.git(saida))
                self.assertEqual(versao, f"{coletor.COLETOR_VERSAO}+abc1234-dirty")

    def test_status_que_falha_tambem_marca_dirty(self):
        # Na dúvida, o registro não afirma que o código rodado é o do commit
        versao, _ = self.rodar(self.git("abc1234\n"), self.git("", codigo=128))
        self.assertEqual(versao, f"{coletor.COLETOR_VERSAO}+abc1234-dirty")

    def test_sem_git_fica_so_a_versao(self):
        casos = [
            [self.git("", codigo=128)],              # fora de um repositório
            [FileNotFoundError("git")],              # git não instalado
            [coletor.subprocess.TimeoutExpired("git", 5)],
        ]
        for respostas in casos:
            with self.subTest(primeira=type(respostas[0]).__name__):
                versao, _ = self.rodar(*respostas)
                self.assertEqual(versao, coletor.COLETOR_VERSAO)


if __name__ == "__main__":
    unittest.main()
