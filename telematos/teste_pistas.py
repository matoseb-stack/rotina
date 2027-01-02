"""Pistas pelo formato, recordes dos replays e tipo de freada. Rode com: python3 -m unittest -v teste_pistas"""
import os
import socket
import tempfile
import time
import unittest

import analise
import catalogo
import pistas
import telematos
from banco import Banco
from guia import Guia
from recorde import Recordista
from simulador import Piloto, cifrar
from telemetria import QUADROS, ler


def na_pista(nome, desvio=2.0, passo=4):
    """Pontos de uma volta nesta pista, um pouco ao lado da linha conhecida."""
    p = pistas.linha(nome)
    return [(a[0] + (b[0] - a[0]) * k / passo + desvio, a[1] + (b[1] - a[1]) * k / passo - desvio)
            for a, b in zip(p, p[1:] + p[:1]) for k in range(passo)]


def volta_em(nome, **mais):
    am, t = [], 0.0
    for x, z in na_pista(nome):
        am.append((t, x, z, 150.0, 60, 0, 4, 6000, 50.0, None))
        t += 0.12
    return {"amostras": am, "tempo_ms": round(am[-1][0] * 1000), "numero": 1, "carro": 3462, "largada": False, **mais}


def replay(piloto, antes=300, tempo=True, depois=True):
    """Como o GT7 manda o replay da classificação: contador parado em zero e fim em cima da linha."""
    volta = [ler(d)._replace(volta=0, ultima=-1) for d in piloto.volta(1)]
    ms = round((len(volta) - 1) * 1000 / QUADROS)
    todos = volta[-antes - 1:-1] + volta if antes else volta
    pacotes = [p._replace(id=5000 + i) for i, p in enumerate(todos)]
    fim = pacotes[-1]
    if depois:
        pacotes += [fim._replace(id=fim.id + 1 + i, carregando=True, na_pista=False,
                                        ultima=ms if tempo else -1) for i in range(5)]
    return pacotes, ms


class Formato(unittest.TestCase):
    def test_reconhece_cada_pista_no_seu_sentido(self):
        nomes = pistas.nomes()
        self.assertGreaterEqual(len(nomes), 130)
        self.assertLessEqual(set(nomes), set(catalogo.PISTAS))
        for nome in nomes:
            certo = "Circuit de Spa-Francorchamps" if nome == "Spa 24h Layout" else nome   # o mesmo asfalto e a mesma linha
            self.assertEqual(pistas.reconhecer(na_pista(nome)), certo)

    def test_do_grid(self):
        for nome in ("Suzuka Circuit", "Nurburgring Nordschleife", "Tsukuba Circuit"):
            p = na_pista(nome)
            self.assertEqual(pistas.reconhecer(p[-50:] + p, True), nome)

    def test_nao_chuta(self):
        p = na_pista("Suzuka Circuit")
        self.assertIsNone(pistas.reconhecer(p[::-1]))               # não há Suzuka ao contrário
        self.assertIsNone(pistas.reconhecer(p[:len(p) // 2]))
        self.assertIsNone(pistas.reconhecer([(x + 400, z) for x, z in p]))
        self.assertIsNone(pistas.reconhecer(analise.tracado([(0, *q) for q in Piloto().pista])))

    def test_nome_ao_salvar_e_nas_antigas(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = os.path.join(d, "v.db")
            b = Banco(caminho)
            v = b.salvar(volta_em("Suzuka Circuit"))
            p = b.pista_da_volta(v)
            self.assertEqual(b.listar()["pistas"][p], "Suzuka Circuit")
            b.nomear("pista", p, "Minha Suzuka")
            b.salvar(volta_em("Suzuka Circuit"))
            self.assertEqual(b.nomes(p, 3462)[0], "Minha Suzuka")    # o nome que você escreveu vale mais
            with b.con:
                b.con.execute("UPDATE pista SET nome=NULL")          # como uma versão antiga deixava
            b.fechar()
            b = Banco(caminho)
            self.assertEqual(b.nomes(p, 3462)[0], "Suzuka Circuit")
            b.fechar()


class Recorde(unittest.TestCase):
    def gravar(self, pacotes):
        saida = []
        r = Recordista(saida.append)
        for p in pacotes:
            r.receber(p)
        return r, saida

    def test_replay_da_classificacao(self):
        for antes in (300, 0):
            pacotes, ms = replay(Piloto(), antes)
            r, saida = self.gravar(pacotes)
            self.assertEqual(len(saida), 1, antes)
            self.assertEqual(saida[0]["tempo_ms"], ms)
            self.assertAlmostEqual(saida[0]["amostras"][-1][0], ms / 1000, 2)
            self.assertLess(saida[0]["amostras"][0][0], 0.05)
            self.assertTrue(r.pronto)

    def test_replay_cortado_nao_vira_volta(self):
        pacotes, _ = replay(Piloto(), 0)
        fim = len(pacotes) // 2
        r, saida = self.gravar(pacotes[:fim] + pacotes[-5:])
        r.parar()
        self.assertEqual(saida, [])

    def test_sem_tempo_oficial_usa_a_linha_da_pista(self):
        p = Piloto()
        denso = na_pista("Tsukuba Circuit", 0, 10)
        p.pista = denso + denso[:1]
        pacotes, ms = replay(p, tempo=False)
        _, saida = self.gravar(pacotes)
        self.assertEqual(len(saida), 1)
        self.assertLess(abs(saida[0]["tempo_ms"] - ms), 100)

    def test_no_programa(self):
        app = telematos.App(Banco(":memory:"), mudo=True, porta_f1=0, porta_ps5=1, porta_local=0)
        try:
            app.definir_recorde(True, "Ana")
            self.assertTrue(app.estado()["gravando"])
            pacotes, ms = replay(Piloto())
            for p in pacotes:
                app.ponte.receber(p)
            self.assertFalse(app.estado()["gravando"])          # desligou sozinho
            self.assertIn("Ana", app.estado()["recorde"]["texto"])
            v, = app.banco.listar("gt7")["voltas"]
            self.assertEqual((v["piloto"], v["tempo_ms"]), ("Ana", ms))
            r, _ = app.recomendar(v["pista"], v["carro"])        # antes mesmo da sua primeira volta
            self.assertTrue(r["frenagens"])
            self.assertEqual(r["ref"], v["id"])
            self.assertEqual({f["de"] for f in r["frenagens"]}, {"Ana"})
            self.assertTrue(app.engenheiro.guia.alvos)
            app.definir_recorde(True)
            app.definir_recorde(False)
            self.assertIn("erro", app.estado()["recorde"])
        finally:
            app.fechar()
            app.gt7.parar.set()
            app.f1.parar.set()


class Pausa(unittest.TestCase):
    def test_para_de_pedir_e_de_ouvir_o_ps5(self):
        ps5 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        ps5.bind(("127.0.0.1", 0))
        ps5.settimeout(3)
        app = telematos.App(Banco(":memory:"), mudo=True, porta_f1=0, porta_ps5=ps5.getsockname()[1], porta_local=0)
        try:
            app.gt7.ip = "127.0.0.1"
            quem = ps5.recvfrom(99)[1]
            d = next(Piloto().volta(1))
            ps5.sendto(cifrar(bytes(d)), quem)
            self.espera(app.gt7.recebendo)
            app.definir_pausa(True)
            self.assertTrue(app.estado()["pausado"])
            self.assertFalse(app.estado()["recebendo"])
            self.assertFalse(app.correndo())
            time.sleep(0.7)
            ps5.setblocking(False)
            with self.assertRaises(BlockingIOError):
                while True:
                    ps5.recv(99)
            time.sleep(1.3)
            self.assertRaises(BlockingIOError, ps5.recv, 99)      # nenhum pedido novo
            ps5.settimeout(3)
            app.definir_pausa(False)
            ps5.recv(99)
            ps5.sendto(cifrar(bytes(d)), quem)
            self.espera(app.gt7.recebendo)
        finally:
            app.fechar()
            app.gt7.parar.set()
            app.f1.parar.set()
            ps5.close()

    def espera(self, pronto):
        fim = time.time() + 3
        while not pronto() and time.time() < fim:
            time.sleep(0.02)
        self.assertTrue(pronto())


class TipoDeFreada(unittest.TestCase):
    def volta(self, pedal, lateral):
        """Um quilômetro com uma freada de 400 a 500 m."""
        s = list(range(0, 1000, 5))
        vel = [200 if x < 400 else 200 - (x - 400) * 1.0 if x < 500 else 100 + (x - 500) * 0.2 for x in s]
        return {"s": s, "t": [x / 50 for x in s], "vel": vel, "marcha": [3] * len(s),
                "freio": [pedal if 400 <= x < 490 else 0 for x in s],
                "gl": [lateral if 400 <= x < 600 else 0 for x in s]}

    def um(self, *a):
        curvas = [{"inicio": 200, "apice": 500, "fim": 800}]
        return analise.frenagens([{"de": "volta 1", "minha": True, "dados": self.volta(*a)}], curvas)[0]

    def test_forca_e_direcao(self):
        f = self.um(100, 0.1)
        self.assertEqual((f["forca"], f["reto"], f["arrasta"]), ("forte", True, False))
        self.assertIn("freie forte em linha reta, 100 metros", Guia._instrucao(f, None))
        f = self.um(30, 1.2)
        self.assertEqual((f["forca"], f["reto"]), ("leve", False))
        self.assertIn("freie leve já virando", Guia._instrucao(f, None))

    def test_com_recorde(self):
        rapida = self.volta(100, 0.1)
        rapida["t"] = [t * 0.9 for t in rapida["t"]]
        f, = analise.frenagens([{"de": "volta 1", "minha": True, "dados": self.volta(30, 1.2)},
                                {"de": "Ana", "minha": False, "dados": rapida}],
                               [{"inicio": 200, "apice": 500, "fim": 800}])
        self.assertEqual((f["de"], f["forca"], f["rival"]["forca"]), ("Ana", "forte", "forte"))


if __name__ == "__main__":
    unittest.main()
