"""Voltas de outros pilotos, técnica e acesso pelo celular. Rode com: python3 -m unittest -v teste_rivais"""
import http.client
import json
import struct
import time
import unittest

import analise
import importar
import telematos
import treino
from banco import Banco
from f1 import CABECALHO, TradutorF1
from guia import dica
from simulador import Piloto
from telemetria import Separador, ler
from teste_f1 import JogoF1


def voltas(piloto, quantas):
    saida = []
    sep = Separador(saida.append)
    for n in range(1, quantas + 3):
        for d in piloto.volta(n):
            sep.receber(ler(d))
    return saida


class Tecnica(unittest.TestCase):
    def test_trail_braking(self):
        base = {"dif": 0.3, "freada": 0, "vmin_a": 90, "vmin_b": 90, "solta": 0, "retoma": 0}
        self.assertIsNone(dica(base))
        self.assertIn("trail braking", dica({**base, "solta": -20}))
        self.assertIn("solte o freio uns 20", dica({**base, "solta": 20}))
        self.assertIn("acelerador uns 15", dica({**base, "retoma": 15}))
        self.assertIn("freie uns 30", dica({**base, "freada": -30, "solta": -20}))  # o ponto de freada vem primeiro

    def test_comparacao_mede_onde_solta_o_freio(self):
        pista = [(i * 5.0, 0.0) for i in range(201)]             # reta de 1 km, com a curva em 500 m

        def volta(solta):
            m = list(range(0, 1001, 5))
            return {"s": m, "x": m, "z": [0.0] * 201, "t": [x / 30 for x in m], "vel": [60 + abs(x - 500) * 0.3 for x in m], "marcha": [3] * 201,
                    "rpm": [5000] * 201, "acel": [0 if 400 <= x < 520 else 100 for x in m],
                    # O toque leve em 700 m não é a freada da curva.
                    "freio": [80 if 400 <= x < solta else 15 if x == 700 else 0 for x in m]}
        (c,) = analise.comparar(volta(450), volta(490), pista)["curvas"]
        self.assertEqual((c["freada"], c["solta"], c["retoma"]), (0, -40, 0))

    def test_distancia_entre_as_linhas_e_setores(self):
        pista = [(i * 5.0, 0.0) for i in range(301)]             # indo para +x, a direita é +z, como no mapa

        def volta(z, ritmo):
            m = list(range(0, 1501, 5))
            return {"s": m, "x": m, "z": [z] * 301, "t": [x * ritmo for x in m], "vel": [100] * 301, "marcha": [3] * 301,
                    "rpm": [5000] * 301, "acel": [100] * 301, "freio": [0] * 301}
        c = analise.comparar(volta(3.0, 0.02), volta(1.0, 0.03), pista)
        self.assertEqual(set(c["linha"]), {2.0})
        self.assertEqual([(s["inicio"], s["a"], s["b"]) for s in c["setores"]], [(0, 10, 15), (500, 10, 15), (1000, 10, 15)])

    def test_ponta_taco(self):
        d = {"t": [i / 20 for i in range(60)], "marcha": [4] * 20 + [0] * 2 + [3] * 18 + [2] * 20,
             "freio": [80] * 60, "acel": [0] * 60}
        self.assertEqual(analise.reducoes(d), (2, 2))
        d["acel"][21] = 40
        self.assertEqual(analise.reducoes(d), (2, 1))
        self.assertEqual(analise.reducoes({**d, "freio": [0] * 60}), (0, 0))


class Rivais(unittest.TestCase):
    def setUp(self):
        self.app = telematos.App(Banco(":memory:"), porta_ps5=9, porta_local=0, porta_f1=0, mudo=True)
        self.banco = self.app.banco
        self.addCleanup(self.fechar)
        self.minhas = voltas(Piloto(sorte=1), 2)
        for v in self.minhas:
            self.banco.salvar(v)

    def fechar(self):
        self.app.fechar()
        for f in (self.app.gt7, self.app.f1):
            f.parar.set()
            f.join()
        self.banco.fechar()

    def test_csv_de_amigo(self):
        outro = Banco(":memory:")
        v = voltas(Piloto(sorte=9), 1)[0]
        csv = outro.csv(outro.salvar(v)).encode()
        outro.fechar()
        n = self.app.importar("Ana", self.minhas[0]["carro"], csv)
        self.assertEqual(self.app.importar("Ana", self.minhas[0]["carro"], csv), n)     # não repete
        todas = self.banco.listar("gt7")
        self.assertEqual((len(todas["voltas"]), len(set(x["pista"] for x in todas["voltas"]))), (4, 1))
        self.assertLess(abs(next(x for x in todas["voltas"] if x["id"] == n)["tempo_ms"] - v["tempo_ms"]), 3)
        # A volta dela não vira "sua melhor volta".
        melhor = self.banco.para_treino(1, self.minhas[0]["carro"], 8)[0]["tempo_ms"]
        self.assertEqual(melhor, min(x["tempo_ms"] for x in self.minhas))
        r = self.app.recomendar(1, self.minhas[0]["carro"])[0]["rivais"]
        self.assertTrue(r[0].startswith("Ana fez"), r)

    def test_json_dos_outros_programas(self):
        am = self.minhas[0]["amostras"]
        tempo = self.minhas[0]["tempo_ms"]
        trace = {"lap_time_s": tempo / 1000, "car_display": "Supra", "samples": [
            {"t": a[0], "world_x": a[1], "world_z": a[2], "speed_kmh": a[3], "throttle": a[4] / 100, "brake": a[5] / 100,
             "gear": a[6], "rpm": a[7], "car_id": 77} for a in am]}
        col = {c: [a[i] for a in am] for i, c in enumerate(("t", "pos_x", "pos_z", "speed", "throttle", "brake", "gear", "rpm"))}
        dl = {"format": "gt7-datalogger-lap", "version": 2, "lap": {"time_ms": tempo, "car_id": 77, "samples": col}}
        for d in (trace, dl):
            lidas, ms, _, carro = importar.ler(json.dumps(d).encode())
            self.assertEqual((ms, carro), (tempo, 77))
            self.assertGreater(max(a[4] for a in lidas), 90)
            self.app.importar("Beto", 0, json.dumps(d).encode())
        self.assertTrue(self.banco.rival(1, 1)["outro_carro"])
        for ruim in (b"", b"oi", b"{}", b"{", b"\xff\xfe", json.dumps({**trace, "incomplete": True}).encode(),
                     json.dumps({**trace, "lap_time_s": 300}).encode(), json.dumps({**trace, "samples": [1]}).encode(),
                     json.dumps({**trace, "samples": trace["samples"][:50]}).encode()):
            with self.assertRaises(ValueError):
                importar.ler(ruim)

    def test_manual_e_tempos_anotados(self):
        carro = self.minhas[0]["carro"]
        self.assertFalse(any("ponta-taco" in x for x in self.app.recomendar(1, carro)[0]["voltas"]))
        self.banco.definir_manual(carro, True)
        self.assertTrue(any("ponta-taco" in x for x in self.app.recomendar(1, carro)[0]["voltas"]))
        self.app.definir_jogo("acc")
        self.app.anotar({"pista": "Spa", "carro": "GT3", "tempo": "2:20,0"})
        self.app.anotar({"pista": "Spa", "carro": "GT3", "tempo": "2:18,5", "piloto": "Ana"})
        r = self.app.recomendar("Spa", "GT3")[0]
        self.assertIn("2:20,000", r["voltas"][0])
        self.assertEqual(r["rivais"], ["Ana fez 2:18,500: 1,500 s mais rápido que a sua melhor volta."])

    def test_celular_so_com_o_codigo(self):
        self.app.definir_celular(True, 0)
        telematos.Pedido.app = self.app
        porta, codigo = self.app.servidor_celular.server_port, self.app.codigo

        def pedir(rota, corpo=None, cookie=None):
            c = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
            c.request("POST" if corpo is not None else "GET", rota, corpo,
                      {"X-Voltas": "1", "Host": "192.168.0.9", **({"Cookie": cookie} if cookie else {})})
            r = c.getresponse()
            saida = r.status, r.read().decode(), r.getheader("Set-Cookie")
            c.close()
            return saida
        self.assertEqual(pedir("/")[0], 403)
        self.assertEqual(pedir("/api/voltas", cookie="telematos=errado")[0], 403)
        st, _, cookie = pedir("/" + codigo)
        self.assertEqual(st, 302)
        cookie = cookie.split(";")[0]
        self.assertEqual(pedir("/", cookie=cookie)[0], 200)
        e = json.loads(pedir("/api/estado", cookie=cookie)[1])
        self.assertEqual((e["remoto"], e["celular"]), (True, None))
        self.assertIn(codigo, pedir("/app.webmanifest", cookie=cookie)[1])
        self.assertEqual(pedir("/api/encerrar", "{}", cookie)[0], 403)
        self.assertEqual(pedir("/api/radio", '{"duracao": 5}', cookie)[0], 200)
        self.app.definir_celular(False)
        self.assertIsNone(self.app.servidor_celular)
        self.assertEqual(self.banco.ajuste("codigo"), "")


class FantasmaF1(unittest.TestCase):
    def correr(self, ano, oficial):
        jogo, salvas = JogoF1(ano, total=0, eu=0), []
        f = jogo.fmt
        t = TradutorF1(lambda p: None, lambda d: True, lambda: None, salvas.append)
        s, participantes = jogo.inicio()
        s = bytearray(s)
        s[CABECALHO.size + 6] = 18            # contra o relógio
        rival, eu = voltas(Piloto(sorte=3), 1)[0], [ler(d) for d in Piloto(sorte=8).volta(1)]
        am = rival["amostras"]
        longe, andou = [0.0], 0.0
        for a, b in zip(am, am[1:]):
            andou += ((a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5
            longe.append(andou)
        struct.pack_into("<H", s, CABECALHO.size + 4, int(andou))
        t.receber(bytes(s))
        t.receber(participantes)
        for volta in range(1, 4):
            for i, p in enumerate(eu):
                jogo.tempo += 1 / 60
                if oficial and i == 100:
                    tam = 25 if ano == 2026 else 24
                    d = bytearray(3 * tam)
                    struct.pack_into("<I", d, 3 * tam - 22, rival["tempo_ms"])
                    t.receber(jogo.cab(14) + d)
                m, v, c = map(bytearray, jogo.quadros(p, volta))
                h, k = CABECALHO.size, min(i, len(am) - 1)
                struct.pack_into("<I", v, h + 4, round(i * 1000 / 60))
                struct.pack_into("<3f", m, h + f.movimento, am[k][1], 0, am[k][2])
                struct.pack_into("<HfffBbH", c, h + f.carro, round(am[k][3]), am[k][4] / 100, 0, am[k][5] / 100, 0, am[k][6], 9000)
                struct.pack_into("<f", v, h + f.volta + f.distancia, longe[k])
                v[-2], v[-1] = 255, 1
                for d in (m, v, c):
                    t.receber(bytes(d))
        return rival, salvas

    def test_grava_uma_vez_em_todos_os_anos(self):
        for ano, oficial in ((2023, False), (2025, True), (2026, True)):
            rival, salvas = self.correr(ano, oficial)
            self.assertEqual(len(salvas), 1, ano)
            self.assertEqual(salvas[0]["piloto"], "Leclerc")
            self.assertLess(abs(salvas[0]["tempo_ms"] - rival["tempo_ms"]), 2 if oficial else 60)
            self.assertGreater(len(salvas[0]["amostras"]), 1000)


if __name__ == "__main__":
    unittest.main()
