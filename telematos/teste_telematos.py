"""Rode com: python3 -m unittest -v (nesta pasta)"""
import json
import os
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import analise
import telemetria
import telematos
from banco import Banco
from simulador import Piloto, cifrar


def correr(pacotes):
    feitas = []
    sep = telemetria.Separador(feitas.append)
    for d in pacotes:
        sep.receber(telemetria.ler(d))
    return feitas


def sequencia(piloto, primeira, quantas, grid=0):
    for n in range(primeira, primeira + quantas):
        yield from piloto.volta(n, grid if n == primeira else 0)
    yield from rabo(piloto, primeira + quantas)


def rabo(piloto, volta):
    """Alguns pacotes depois da chegada, para o tempo oficial ser confirmado."""
    for i in range(40):
        yield piloto.pacote(*piloto.pista[i], 40, volta)


class Protocolo(unittest.TestCase):
    def test_salsa20_vetor_oficial(self):
        fluxo = telemetria.salsa20(bytes(64), bytes([0x80]) + bytes(31), bytes(8))
        self.assertEqual(fluxo.hex().upper()[:64],
                         "E3BE8FDD8BECA2E3EA8EF9475B29A6E7003951E1097A5C38D23B7A5FAD9F6844")

    def test_pacote_ida_e_volta(self):
        claro = Piloto().pacote(10.5, -3.25, 50, 2, acel=100)
        p = telemetria.ler(telemetria.decifrar(cifrar(claro)))
        self.assertEqual((p.x, p.z, p.vel, p.volta, p.acel, p.na_pista, p.carro), (10.5, -3.25, 50, 2, 100, True, 3462))

    def test_lixo_ignorado(self):
        self.assertIsNone(telemetria.decifrar(b"oi"))
        self.assertIsNone(telemetria.decifrar(bytes(296)))


class Separacao(unittest.TestCase):
    def test_largada_e_voltas_seguidas(self):
        v = correr(sequencia(Piloto(), 1, 3, grid=4))
        self.assertEqual([x["numero"] for x in v], [1, 2, 3])
        self.assertEqual([x["largada"] for x in v], [True, False, False])
        for x in v:
            self.assertAlmostEqual(x["amostras"][-1][0] * 1000, x["tempo_ms"], places=3)

    def test_entrar_no_meio_nao_grava_a_primeira(self):
        todos = list(sequencia(Piloto(), 2, 2))
        self.assertEqual([x["numero"] for x in correr(todos[1500:])], [3])

    def test_reinicio_descarta_so_a_volta_em_andamento(self):
        p = Piloto()
        primeira = list(p.volta(1, grid=2))
        meio = list(p.volta(2))[:1500]
        p.ultima = -1
        v = correr(primeira + meio + list(sequencia(p, 1, 1, grid=2)))
        self.assertEqual([x["numero"] for x in v], [1, 1])

    def test_perda_de_rede_descarta_a_volta(self):
        p = Piloto()
        a, b = list(p.volta(1, grid=2)), list(p.volta(2))
        v = correr(a + b[:1000] + b[1060:] + list(rabo(p, 3)))
        self.assertEqual([x["numero"] for x in v], [1])

    def test_perda_pequena_e_fora_de_ordem_aceitas(self):
        p = Piloto()
        a, b = list(p.volta(1, grid=2)), list(p.volta(2))
        b[500], b[501] = b[501], b[500]
        del b[800:805]
        self.assertEqual(len(correr(a + b + list(rabo(p, 3)))), 2)

    def test_pausa_nao_conta(self):
        p = Piloto()
        a, saida = list(p.volta(1, grid=2)), []
        for i, d in enumerate(p.volta(2)):
            saida.append(d)
            if i == 1000:
                x = telemetria.ler(d)
                saida += [p.pacote(x.x, x.z, x.vel, 2, sinais=3) for _ in range(600)]
        v = correr(a + saida + list(rabo(p, 3)))
        self.assertEqual([x["numero"] for x in v], [1, 2])

    def test_tempo_oficial_atrasado(self):
        p = Piloto()
        a, antes = list(p.volta(1, grid=2)), p.ultima
        b = list(p.volta(2))
        certo, p.ultima = p.ultima, antes
        atraso = [p.pacote(*p.pista[i], 40, 3) for i in range(5)]
        p.ultima = certo
        b[-1] = b[-1][:0x7C] + antes.to_bytes(4, "little") + b[-1][0x80:]
        v = correr(a + b + atraso + list(rabo(p, 3)))
        self.assertEqual([x["tempo_ms"] for x in v], [antes, certo])

    def test_fim_da_corrida_sai_da_pista(self):
        p = Piloto()
        v = correr(list(p.volta(1, grid=2)) + [p.pacote(0, 0, 0, 2, sinais=0)])
        self.assertEqual(len(v), 1)


class Armazenamento(unittest.TestCase):
    def setUp(self):
        self.b = Banco(":memory:")
        self.addCleanup(self.b.fechar)

    def salvar(self, piloto, n=2, **k):
        ids = [self.b.salvar(v) for v in correr(sequencia(piloto, 1, n, **k))]
        return ids

    def pistas(self):
        return [v["pista"] for v in reversed(self.b.listar()["voltas"])]

    def test_reconhece_a_mesma_pista_e_separa_outras(self):
        self.salvar(Piloto(), grid=2)
        self.salvar(Piloto(sorte=9, carro=5), grid=2)
        self.salvar(Piloto(semente=2), grid=2)
        self.salvar(Piloto(sentido=-1), grid=2)
        self.assertEqual(self.pistas(), [1, 1, 1, 1, 2, 2, 3, 3])

    def test_grid_antes_da_linha(self):
        p = Piloto()
        normal = p.pista
        p.pista = normal[-120:-1] + normal  # larga 240 m antes da linha
        largada = list(p.volta(1, grid=2))
        p.pista = normal
        for v in correr(largada + list(sequencia(p, 2, 2))):
            self.b.salvar(v)
        self.assertEqual(self.pistas(), [1, 1, 1])
        c = self.b.comparar(3, 2)
        self.assertLess(abs(c["comprimento"] - (len(normal) - 1) * 2), 10)
        # A volta de largada foi realinhada: as curvas caem no mesmo lugar.
        c = self.b.comparar(1, 3)
        picos = [analise.curvas(c[k]["vel"])[-1] for k in "ab"]
        self.assertLess(abs(c["s"][picos[0]] - c["s"][picos[1]]), 30)

    def test_diferenca_fecha_com_os_tempos(self):
        ids = self.salvar(Piloto(), 4, grid=2)
        t = {v["id"]: v["tempo_ms"] for v in self.b.listar()["voltas"]}
        for a, b in ((ids[1], ids[2]), (ids[3], ids[1])):
            c = self.b.comparar(a, b)
            real = (t[a] - t[b]) / 1000
            self.assertAlmostEqual(c["dif"][-1], real, delta=0.002)
            self.assertAlmostEqual(sum(k["dif"] for k in c["curvas"]), real, delta=0.02)
            self.assertGreater(len(c["curvas"]), 5)
        self.assertEqual(set(self.b.comparar(ids[1], ids[1])["dif"]), {0})

    def test_fica_no_disco(self):
        with tempfile.TemporaryDirectory() as d:
            b = Banco(os.path.join(d, "x", "v.db"))
            for v in correr(sequencia(Piloto(), 1, 1, grid=2)):
                b.salvar(v)
            b.nomear("pista", 1, "Interlagos")
            b.fechar()
            b = Banco(os.path.join(d, "x", "v.db"))
            l = b.listar()
            b.fechar()
        self.assertEqual((len(l["voltas"]), l["pistas"][1]), (1, "Interlagos"))


class DePontaAPonta(unittest.TestCase):
    """PS5 de mentira na rede, recepção, gravação e página."""

    def setUp(self):
        self.ps5 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.ps5.bind(("127.0.0.1", 0))
        self.ps5.settimeout(5)
        self.addCleanup(self.ps5.close)
        self.banco = Banco(":memory:")
        self.banco.definir_ajuste("ip", "127.0.0.1")
        self.app = telematos.App(self.banco, porta_ps5=self.ps5.getsockname()[1], porta_local=0, porta_f1=0, mudo=True)
        telematos.Pedido.app = self.app
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), telematos.Pedido)
        self.base = f"http://127.0.0.1:{self.srv.server_port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        for f in (self.app.gt7, self.app.f1):
            f.parar.set()
            f.join()
        self.banco.fechar()

    def pedir(self, rota, corpo=None, **cab):
        dados = None if corpo is None else json.dumps(corpo).encode()
        r = urllib.request.Request(self.base + rota, dados, cab)
        try:
            with urllib.request.urlopen(r, timeout=5) as x:
                return x.status, x.read().decode()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read().decode()

    def test_tudo(self):
        sinal, quem = self.ps5.recvfrom(10)
        self.assertEqual(sinal, b"C")
        for i, d in enumerate(sequencia(Piloto(), 1, 2, grid=1)):
            self.ps5.sendto(cifrar(d), quem)
            if i % 20 == 0:
                time.sleep(0.008)  # a recepção em Python precisa acompanhar
        fim = time.time() + 10
        while self.app.novas < 2 and time.time() < fim:
            time.sleep(0.05)
        self.assertEqual(len(json.loads(self.pedir("/api/voltas")[1])["voltas"]), 2)
        self.assertEqual(self.pedir("/api/comparar?a=1&b=2")[0], 200)
        falas = []
        while not any(f.startswith("Volta 2:") for f in falas) and time.time() < fim:  # o resumo sai logo depois
            time.sleep(0.05)
            falas = [m["texto"] for m in json.loads(self.pedir("/api/estado")[1])["radio"]["mensagens"]]
        todas = [m["texto"] for m in self.app.voz.historico]
        self.assertTrue(any(f.startswith("Volta 1:") for f in todas) and any(f.startswith("Volta 2:") for f in todas), todas)
        self.assertEqual(self.pedir("/api/comparar?a=1&b=99")[0], 404)
        self.assertEqual(self.pedir("/api/comparar?a=x")[0], 400)
        self.assertTrue(self.pedir("/api/csv?id=1")[1].startswith("tempo_s,distancia_m"))
        self.assertEqual(self.pedir("/")[0], 200)
        ok = {"X-Voltas": "1"}
        self.assertEqual(self.pedir("/api/nomear", {"tipo": "pista", "id": 1, "nome": "Suzuka"}, **ok)[0], 200)
        self.assertEqual(self.pedir("/api/ip", {"ip": "999.1.1.1"}, **ok)[0], 400)
        self.assertEqual(self.pedir("/api/radio", {"duracao": 30, "voz": False}, **ok)[0], 200)
        self.assertEqual(self.pedir("/api/radio", {"duracao": -1}, **ok)[0], 400)
        self.assertEqual(self.banco.ajuste("duracao"), "30")
        vivo = json.loads(self.pedir("/api/aovivo")[1])
        self.assertEqual((vivo["pista"], len(vivo["tracado"]) > 100, vivo["carros"]), (1, True, []))
        self.assertNotIn("tracado", json.loads(self.pedir("/api/aovivo?pista=1")[1]))    # só manda uma vez
        nota = json.loads(self.pedir("/api/nota", {"pista": 1, "s": 250, "texto": " frear aqui "}, **ok)[1])["id"]
        filtro = {"nome": "Rápidas", "campos": {"tmax": "1:30"}, "padrao": True}
        self.assertEqual(self.pedir("/api/filtros", {"filtros": [filtro]}, **ok)[0], 200)
        self.assertEqual(self.pedir("/api/filtros", {"filtros": "x"}, **ok)[0], 400)
        d = json.loads(self.pedir("/api/voltas")[1])
        self.assertEqual(([(n["s"], n["texto"]) for n in d["notas"]], d["filtros"]), ([(250, "frear aqui")], [filtro]))
        self.assertGreater(d["comprimentos"]["1"], 1000)
        self.assertEqual(self.pedir("/api/apagar-nota", {"id": nota}, **ok)[0], 200)
        self.assertEqual(self.pedir("/api/nota", {"pista": 9, "s": 1, "texto": "x"}, **ok)[0], 404)
        self.assertEqual(self.pedir("/api/apagar", {"id": 1})[0], 403)        # sem o cabeçalho do app
        self.assertEqual(self.pedir("/", Host="malicioso.com")[0], 403)
        self.assertEqual(self.pedir("/api/apagar", {"id": 1}, **ok)[0], 200)
        self.assertEqual(len(json.loads(self.pedir("/api/voltas")[1])["voltas"]), 1)


if __name__ == "__main__":
    unittest.main()
