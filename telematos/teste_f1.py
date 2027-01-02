"""F1 e jogos lidos pela tela. Rode com: python3 -m unittest -v teste_f1"""
import os
import socket
import sqlite3
import struct
import tempfile
import time
import unittest
from unittest import mock

import telematos
from banco import Banco
from engenheiro import Engenheiro
from f1 import CABECALHO, FORMATOS, TradutorF1
from olho import VoltasLidas
from simulador import Piloto
from telemetria import Separador, ler

# Tamanho total de cada pacote na especificação, para conferir as contas por carro.
TAMANHOS = {2023: (1349, 1131, 1306, 1352, 1239), 2024: (1349, 1285, 1350, 1352, 1239),
            2025: (1349, 1285, 1284, 1352, 1239)}


class JogoF1:
    """Monta os pacotes do F1 a partir do piloto de mentira."""

    def __init__(self, ano=2025, total=3, eu=3):
        self.ano, self.fmt, self.total, self.eu = ano, FORMATOS[ano], total, eu
        self.pos = {i: i + 1 for i in range(5)}
        self.box, self.invalida, self.resultado = set(), False, 2
        self.quadro, self.sessao, self.tempo = 0, 7, 0.0
        self.ultimas = dict.fromkeys(range(5), 0)

    def cab(self, tipo):
        return CABECALHO.pack(self.ano, self.ano % 100, 1, 0, 1, tipo, self.sessao, self.tempo, self.quadro,
                              self.quadro, self.eu, 255)

    def inicio(self):
        s = bytearray(700)
        s[3], s[6], s[7] = self.total, self.fmt.corridas[0], 16
        p = bytearray(1 + self.fmt.participante * self.fmt.carros)
        p[0] = 5
        for i, n in enumerate(("NORRIS", "LECLERC", "SAINZ", "Player", "ALBON")):
            o = 1 + i * self.fmt.participante + self.fmt.nome
            p[o:o + len(n)] = n.encode()
        return [self.cab(1) + s, self.cab(4) + p]

    def quadros(self, p, volta=None):
        """Os três pacotes do instante `p` (um Pacote do simulador)."""
        self.quadro += 1
        f = self.fmt
        m, v, c = (bytearray(t * f.carros + 2) for t in (f.movimento, f.volta, f.carro))
        struct.pack_into("<3f", m, self.eu * f.movimento, p.x, 0, p.z)
        struct.pack_into("<HfffBbH", c, self.eu * f.carro, round(p.vel * 3.6), p.acel / 100, 0, p.freio / 100, 0,
                         p.marcha, 9000)
        for i, pos in self.pos.items():
            o = i * f.volta
            struct.pack_into("<I", v, o, self.ultimas[i])
            if self.ano == 2023:
                struct.pack_into("<2H", v, o + 14, 800, 4200)
            else:
                struct.pack_into("<HBHB", v, o + 14, 800, 0, 4200, 1)
            b = o + f.distancia + 12
            v[b], v[b + 1], v[b + 2] = pos, volta or p.volta, i in self.box
            v[b + 5], v[b + 12], v[b + 13] = self.invalida and i == self.eu, 4, self.resultado
        return [self.cab(0) + m, self.cab(2) + v, self.cab(6) + c]


class F1(unittest.TestCase):
    def montar(self, jogo):
        falas, voltas = [], []
        eng = Engenheiro(lambda t, u=False, v=0: falas.append(t))
        ponte = telematos.Ponte(Separador(voltas.append), eng)
        t = TradutorF1(ponte.receber, eng.leitura, ponte.descartar)
        for d in jogo.inicio():
            t.receber(d)
        return t, eng, falas, voltas

    def test_tamanhos_batem_com_a_especificacao(self):
        for ano, (mov, vol, par, car, sit) in TAMANHOS.items():
            f, h = FORMATOS[ano], CABECALHO.size
            self.assertEqual((h + f.movimento * 22, h + f.volta * 22 + 2, h + 1 + f.participante * 22,
                              h + f.carro * 22 + 3, h + f.situacao * 22), (mov, vol, par, car, sit))

    def test_corrida_inteira_em_todos_os_anos_e_taxas(self):
        for ano, pulo in ((2023, 1), (2024, 2), (2025, 3), (2026, 1)):
            with self.subTest(ano=ano):
                jogo, piloto = JogoF1(ano, total=2), Piloto()
                t, eng, falas, voltas = self.montar(jogo)
                for n in (1, 2):
                    for k, d in enumerate(piloto.volta(n, grid=2 if n == 1 else 0)):
                        p = ler(d)
                        jogo.tempo = p.id / 60
                        jogo.ultimas[3] = max(0, p.ultima)
                        if p.volta == 3:          # bandeirada: a volta não avança
                            jogo.resultado = 3
                        if k % pulo == 0 or p.volta > n:
                            for x in jogo.quadros(p, volta=min(2, p.volta)):
                                t.receber(x)
                for i in range(40):
                    jogo.tempo += 1 / 60
                    for x in jogo.quadros(p, volta=2):
                        t.receber(x)
                self.assertEqual([(v["numero"], v["valida"], v["nome_pista"]) for v in voltas],
                                 [(1, True, "Interlagos"), (2, True, "Interlagos")])
                self.assertEqual(voltas[1]["tempo_ms"], piloto.ultima)
                self.assertEqual(voltas[0]["nome_carro"], f"F1 {ano % 100}")
                self.assertIn("Última volta.", falas)

    def test_ao_vivo_com_todos_os_carros(self):
        jogo = JogoF1()
        t, *_ = self.montar(jogo)
        f = jogo.fmt
        s = bytearray(f.situacao * f.carros)
        s[3 * f.situacao + 26], s[3 * f.situacao + 27] = 17, 4
        t.receber(jogo.cab(7) + s)
        p = ler(next(Piloto().volta(1)))
        jogo.ultimas[0] = 88000
        for volta in (2, 2, 3):
            jogo.tempo += 1
            for x in jogo.quadros(p, volta=volta):
                t.receber(x)
        self.assertEqual([(c["pos"], c["nome"]) for c in t.vivo][:4], [(1, "Norris"), (2, "Leclerc"), (3, "Sainz"), (4, "Você")])
        self.assertEqual((t.vivo[0]["melhor"], t.vivo[3]["pneu"], t.vivo[3]["eu"]), (88000, "Médio", True))
        self.assertEqual(t.vivo[3]["trechos"], [{"pneu": "Médio", "de": 2, "ate": 3, "idade": 4}])

    def correr(self, jogo, t, segundos):
        p = ler(Piloto().pacote(0, 0, 50, 2))
        for _ in range(segundos * 20):
            jogo.tempo += 0.05
            for d in jogo.quadros(p):
                t.receber(d)

    def test_ultrapassagens_com_nome(self):
        jogo = JogoF1()
        t, eng, falas, _ = self.montar(jogo)
        self.correr(jogo, t, 3)
        jogo.pos.update({2: 4, 3: 3})
        self.correr(jogo, t, 1)
        self.assertEqual(falas, ["Você está em quarto."])           # ainda lado a lado
        self.correr(jogo, t, 3)
        self.assertEqual(falas[-1], "Você passou Sainz. Agora em terceiro.")
        jogo.pos.update({2: 3, 3: 4})
        self.correr(jogo, t, 4)
        self.assertEqual(falas[-1], "Sainz passou você. Agora em quarto.")
        jogo.pos.update({0: 4, 1: 1, 2: 2, 3: 3})
        jogo.box.add(0)                                            # líder no box não é ultrapassagem
        self.correr(jogo, t, 4)
        self.assertEqual(falas[-1], "Você ganhou uma posição. Agora em terceiro.")
        self.assertEqual(len(falas), 4)

    def test_lider_e_vizinhos(self):
        jogo = JogoF1()
        jogo.ultimas[0] = 76000
        t, eng, falas, _ = self.montar(jogo)
        self.correr(jogo, t, 3)
        eng.volta(1, 76500)
        self.assertEqual(falas[-1], "Volta 1: 1 minuto e 16,500. Líder a 64,2 segundos. "
                                    "A última volta do líder foi 0,500 mais rápida que a sua.")
        self.correr(jogo, t, 3)
        self.assertEqual(falas[-2:], ["Albon atrás, a 0,8 segundo.", "Sainz à frente, a 0,8 segundo."])

    def test_lixo_na_rede_nao_derruba(self):
        t, *_ = self.montar(JogoF1())
        j = JogoF1()
        for tipo in range(16):
            for n in (0, 5, 29, 40, 1000):
                t.receber((j.cab(tipo) + bytes([255]) * 2000)[:n])

    def test_volta_invalida_nao_vira_referencia(self):
        banco = Banco(":memory:")
        feitas = []
        sep, piloto = Separador(feitas.append), Piloto()
        for n in range(1, 6):
            for d in piloto.volta(n):
                p = ler(d)
                sep.receber(p._replace(invalida=p.volta == 3))
        self.assertEqual([v["valida"] for v in feitas], [True, True, False, True])
        del feitas[0]
        feitas[1]["tempo_ms"] = 1000          # cortou caminho: a mais rápida de todas
        ids = [banco.salvar(v) for v in feitas]
        self.assertEqual(banco.melhor_antes(ids[2])[0], ids[0])
        self.assertGreater(banco.guia(ids[2])["t"][-1], 60)
        banco.fechar()

    def test_pela_rede(self):
        banco = Banco(":memory:")
        app = telematos.App(banco, mudo=True, porta_ps5=9, porta_local=0, porta_f1=0)
        jogo = JogoF1()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            p = ler(Piloto().pacote(0, 0, 50, 2))
            for d in jogo.inicio() + jogo.quadros(p):
                s.sendto(d, ("127.0.0.1", app.f1.sock.getsockname()[1]))
            fim = time.time() + 3
            while not app.f1.recebendo() and time.time() < fim:
                time.sleep(0.02)
            e = app.estado()
            self.assertEqual((e["fonte"], e["vivo"]["vel"], app.engenheiro.reabastece), ("F1", 180, False))
            self.assertFalse(app.correndo())
            s.sendto(struct.pack("<H", 2021) + bytes(50), ("127.0.0.1", app.f1.sock.getsockname()[1]))
            time.sleep(0.2)
            self.assertIn("2021", app.estado()["erro"])
        for f in (app.gt7, app.f1):
            f.parar.set()
            f.join()
        banco.fechar()


class PelaTela(unittest.TestCase):
    def test_voltas_lidas(self):
        feitas = []
        v = VoltasLidas(lambda *a: feitas.append(a))
        for volta, t in ((2, 105.3), (2, 105.3), (2, 105.3), (2, 165.3), (2, 105.3), (3, 104.9), (3, 104.9), (3, None)):
            v.receber({"volta": volta, "ultima_volta_s": t})
        self.assertEqual(feitas, [(1, 105300, None, None), (2, 104900, 105300, 105300)])
        for _ in range(2):           # a contagem voltou: outra corrida
            v.receber({"volta": 2, "ultima_volta_s": 99.0})
        self.assertEqual(feitas[-1], (1, 99000, None, None))

    def test_acc_no_app(self):
        banco = Banco(":memory:")
        app = telematos.App(banco, mudo=True, porta_ps5=9, porta_local=0, porta_f1=0)
        with self.assertRaises(ValueError):
            app.definir_jogo("outro")
        app.definir_jogo("acc")
        self.assertIn("não envia telemetria", app.estado()["radio"]["aviso"])
        self.assertTrue(app.correndo())
        for _ in range(2):
            app.ao_ler_tela({"posicao": 4, "volta": 2, "ultima_volta_s": 105.327, "lider_s": 3.0})
        self.assertEqual(banco.listar_lidas("acc")[0]["tempo_ms"], 105327)
        self.assertEqual([m["texto"] for m in app.voz.mensagens()],
                         ["Você está em quarto.", "Volta 1: 1 minuto e 45,327. Líder a 3,0 segundos."])
        for f in (app.gt7, app.f1):
            f.parar.set()
            f.join()
        banco.fechar()


class TrocaDeNome(unittest.TestCase):
    def test_traz_as_voltas_antigas(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("telematos.DADOS", d):
            os.makedirs(os.path.join(d, "voltas-gt7"))
            con = sqlite3.connect(os.path.join(d, "voltas-gt7", "voltas.db"))
            con.executescript("""CREATE TABLE volta (id INTEGER PRIMARY KEY, quando INTEGER NOT NULL, pista INTEGER,
              carro INTEGER, numero INTEGER, tempo_ms INTEGER, vmax REAL, gasto REAL, largada INTEGER, dados BLOB);
              INSERT INTO volta VALUES (1,1,1,1,1,90000,200,1,0,x'00');""")
            con.close()
            novo = os.path.join(d, "telematos", "voltas.db")
            for _ in range(2):
                telematos.trazer_voltas_antigas(novo)
                b = Banco(novo)
                self.assertEqual([(v["tempo_ms"], v["valida"]) for v in b.listar()["voltas"]], [(90000, 1)])
                b.fechar()
            self.assertTrue(os.path.exists(os.path.join(d, "voltas-gt7", "voltas.db")))


if __name__ == "__main__":
    unittest.main()
