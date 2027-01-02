"""Tudo o que a telemetria informa, pontos de frenagem e a voz. Rode com: python3 -m unittest -v teste_medidas"""
import io
import math
import os
import socket
import stat
import struct
import tempfile
import time
import unittest
from unittest import mock

import analise
import importar
import telemetria
import treino
import voz
from banco import Banco
from f1 import CABECALHO, TradutorF1
from guia import Guia
from simulador import Piloto, cifrar
from telemetria import MEDIDAS, Pacote, Receptor, Separador, decifrar, ler
from teste_f1 import JogoF1
from teste_rivais import voltas


def volta_feita(freada, ritmo=0.0, mais=None):
    """Reta de 1 km com uma curva lenta em 600 m. `ritmo`: segundos a mais na curva."""
    n = 201
    s = [i * 5.0 for i in range(n)]
    vel = [200 if x < freada else max(80, 200 - (x - freada) * 1.2) if x <= 600 else min(200, 80 + (x - 600) * .5) for x in s]
    t = [0.0]
    for i in range(1, n):
        t.append(t[-1] + 5 / (vel[i] / 3.6) + (ritmo / 100 if 500 <= s[i] < 1000 else 0))
    return {"s": s, "t": t, "vel": vel, "acel": [0 if freada <= x <= 600 else 100 for x in s], "rpm": [5000] * n,
            "freio": [80 if freada <= x < 600 else 0 for x in s], "marcha": [3 if x > freada else 5 for x in s],
            "x": s, "z": [0.0] * n, **(mais or {})}


PISTA = [(i * 5.0, 0.0) for i in range(201)]


class Pacotes(unittest.TestCase):
    def test_todos_os_formatos(self):
        p = Piloto()
        p.pacote(0, 0, 50, 2)
        claro = p.pacote(0.8, 0, 50, 2, acel=0, freio=100)
        for tamanho in (296, 316, 344, 368):
            r = ler(decifrar(cifrar(claro[:tamanho])))
            m = r.mais
            self.assertEqual((r.vel, m.tanque, round(m.vx), m.sugerida, len(m.marchas)), (50, 100, 50, 0, 6))
            self.assertAlmostEqual(m.deslize[0], -0.14, places=3)
            self.assertEqual((m.volante is None, m.abs is None, m.fora is None),
                             (tamanho < 316, tamanho < 344, tamanho < 368))
        self.assertAlmostEqual(m.abs, 45 / 2.55)
        self.assertEqual((m.categoria, m.fora), ("GR3", 0))

    def test_sem_resposta_tenta_formatos_mais_antigos(self):
        """Uma versão do jogo que só conhece o formato A."""
        console = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(console.close)
        console.bind(("127.0.0.1", 0))
        console.settimeout(5)
        r = Receptor(mock.Mock(), console.getsockname()[1], 0)
        r.ip, r.TENTATIVAS = "127.0.0.1", 1
        pedidos = []
        with mock.patch("telemetria.time.monotonic", side_effect=lambda c=iter(range(10 ** 9)): float(next(c))):
            r.sock.settimeout(0.01)
            r.start()
            while b"A" not in pedidos:
                sinal, origem = console.recvfrom(10)
                pedidos.append(sinal)
            claro = Piloto().pacote(1, 2, 30, 1)[:296]
            console.sendto(cifrar(claro), origem)
            fim = time.time() + 3
            while r.atual is None and time.time() < fim:
                time.sleep(0.01)
            r.parar.set()
            r.join(2)
        self.assertEqual(pedidos[:4], [b"C", b"~", b"B", b"A"])
        self.assertEqual(r.atual.vel, 30)

    def test_forca_centripeta(self):
        """Num círculo de 50 m a 20 m/s, a força é v²/r: 8 m/s², para o lado da curva."""
        for lado in (1, -1):
            sep = Separador(None)
            for i in range(30):
                a = lado * 20 / 50 * i / 60
                sep.receber(Pacote(i + 1, 50 * math.sin(a), 0, lado * 50 * (1 - math.cos(a)), 0, 0, 20, 1, 0, True, False, False, 3,
                                   0, 0, 1, 0, 0, 0, (70,) * 4,
                                   mais=telemetria.Mais(vx=20 * math.cos(a), vz=20 * math.sin(a))))
            self.assertAlmostEqual(sep.forca[0], lado * 8 / 9.81, delta=0.01)
            self.assertAlmostEqual(sep.forca[1], 0, delta=0.01)

    def test_guarda_exporta_e_importa(self):
        b = Banco(":memory:")
        self.addCleanup(b.fechar)
        v = voltas(Piloto(), 2)[0]
        ident = b.salvar(v)
        d = b.comparar(ident, ident)["a"]
        self.assertEqual([c for c in MEDIDAS if c not in d], [])
        self.assertGreater(max(map(abs, d["gl"])), 0.8)
        self.assertLess(min(d["gx"]), -0.8)
        am, *_ = importar.ler(b.csv(ident).encode())
        outro = b.salvar({**v, "amostras": am, "piloto": "Ana"})
        self.assertEqual(b.comparar(outro, ident)["a"]["aux"][5:-5], d["aux"][5:-5])
        antiga = b.salvar({**v, "amostras": [a[:9] for a in v["amostras"]], "tempo_ms": v["tempo_ms"] + 1})
        c = b.comparar(antiga, ident)         # voltas de antes destas medidas continuam abrindo
        self.assertNotIn("gl", c["a"])
        self.assertIsNone(c["curvas"][0]["g_a"])

    def test_f1(self):
        jogo, recebidos = JogoF1(2025), []
        t = TradutorF1(recebidos.append, lambda _: True, lambda: None)
        for d in jogo.inicio():
            t.receber(d)
        t.receber(jogo.cab(13) + struct.pack("<20f", *[0.0] * 16, -0.3, -0.2, 0.1, 0.05))
        for d in jogo.quadros(ler(Piloto().pacote(1, 2, 50, 1))):
            t.receber(d)
        m = recebidos[0].mais
        self.assertEqual([round(x, 2) for x in m.deslize], [0.1, 0.05, -0.3, -0.2])
        self.assertEqual((m.fora, m.volante, CABECALHO.size), (0, None, 29))


class Frear(unittest.TestCase):
    def setUp(self):
        self.ref = volta_feita(500)
        self.curvas = analise.guia(self.ref, PISTA)["curvas"]

    def melhor(self, *outras):
        todas = [{"de": "volta 1", "minha": True, "dados": self.ref}] + [
            {"de": de, "minha": minha, "dados": d} for de, minha, d in outras]
        return analise.frenagens(todas, self.curvas)

    def test_escolhe_a_passagem_mais_rapida(self):
        f, = self.melhor(("volta 2", True, volta_feita(480)), ("Ana", False, volta_feita(520, ritmo=-0.5)),
                         ("volta 3", True, volta_feita(530, ritmo=3)))    # freou tarde demais e perdeu a saída
        self.assertEqual((f["curva"], f["s"], f["de"], f["antes"], f["marcha"]), (1, 520, "Ana", 85, 3))
        self.assertEqual(f["voce"], round((500 + 480 + 530) / 3 - 520))
        self.assertGreater(f["ganho"], 0)

    def test_fala_antes_e_manda_frear_na_hora(self):
        ref = {**analise.guia(self.ref, PISTA), "carro": 1, "largada": False, "frenagens": self.melhor()}
        base = dict(id=0, y=0, z=0, rpm=0, combustivel=1, volta=1, ultima=0, na_pista=True, pausado=False, carregando=False,
                    marcha=5, acel=100, carro=1, total=0, agua=0, oleo=0, pneus=(0,) * 4, vel=200 / 3.6)

        def andar(frear, freio=0, dicas=()):
            g, ditas, avisos = Guia(ref, dicas), [], []
            g.frear = frear
            for i in range(600):
                x = i * 200 / 3.6 / 60
                p = Pacote(x=x, freio=freio, **base)
                if fala := g.passo(i / 60, p):
                    ditas.append((x, fala))
                if g.hora_de_frear(p):
                    avisos.append(x)
            return ditas, avisos
        ditas, avisos = andar("tudo")
        self.assertEqual(ditas[0][1], "Curva 1: freie forte, 105 metros antes do ápice, terceira marcha.")
        self.assertEqual(len(avisos), 1)
        self.assertAlmostEqual(500 - avisos[0], 0.5 * 200 / 3.6, delta=2)    # meio segundo antes
        self.assertEqual(andar("tudo", freio=50)[1], [])                     # ele já está freando
        self.assertEqual([len(x) for x in andar("nada")], [0, 0])
        self.assertEqual([len(x) for x in andar("hora")], [0, 1])
        apice = ref["curvas"][0]["apice"]
        self.assertIn("freie mais tarde, 105 metros", andar("tudo", dicas=[(apice, "freie uns 20 metros mais tarde")])[0][0][1])
        self.assertIn("leve mais", andar("tudo", dicas=[(apice, "leve mais velocidade até o ápice")])[0][0][1])


class Medidas(unittest.TestCase):
    def test_o_que_os_sensores_mostram(self):
        n = 201
        zeros = dict.fromkeys(("desl_d", "desl_t", "fora", "aux"), [0] * n)
        travada = [-20 if 105 <= i < 115 else 0 for i in range(n)]
        d = volta_feita(500, mais={**zeros, "desl_d": travada, "gl": [0.5] * n, "gx": [-1.0] * n, "pneu_d": [90] * n,
                                   "pneu_t": [75] * n})
        curvas = analise.guia(d, PISTA)["curvas"]
        self.assertEqual([set(o) for o in analise.ocorrencias(d, curvas)], [{"curva", "travou_d"}])
        self.assertEqual(treino.medidas_curtas(analise.ocorrencias(d, curvas)), ["Travou a roda da frente na curva 1."])
        v = {"numero": 4, "dados": d}
        itens = treino.das_medidas([v], curvas, {"pecas": {"Balanço de freio": "0"}})
        self.assertIn("balanço de freio um ponto para trás", itens[0])
        self.assertIn("15 graus mais quentes", itens[1])
        self.assertIn("0,50 G para o lado", itens[2])
        self.assertNotIn("No carro", treino.das_medidas([v], curvas)[0])      # não inventa peça que ele não anotou
        limpa = {"numero": 3, "dados": {**d, **zeros}}
        self.assertFalse(any("trava" in i for i in treino.das_medidas([v, limpa, limpa], curvas)))  # uma vez só não conta
        self.assertEqual(analise.ocorrencias(volta_feita(500), curvas), [])

    def test_terra_nao_e_saida_de_pista(self):
        d = volta_feita(500, mais={"desl_d": [0] * 201, "desl_t": [0] * 201, "aux": [0] * 201, "fora": [4] * 201})
        self.assertEqual(analise.ocorrencias(d, analise.guia(d, PISTA)["curvas"]), [])


PIPER_FALSO = """#!/usr/bin/env python3
import json, sys
for linha in sys.stdin:
    d = json.loads(linha)
    if d["text"] == "quebra": sys.exit(1)
    open(d["output_file"], "w").write(d["text"])
    print(d["output_file"], flush=True)
"""


class Falar(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.pasta, self.saida = d.name, os.path.join(d.name, "saida")
        os.mkdir(os.path.join(self.pasta, "piper"))
        for nome in ("faber.onnx", "faber.onnx.json"):
            open(os.path.join(self.pasta, nome), "w").close()
        with open(voz.programa(self.pasta), "w") as f:
            f.write(PIPER_FALSO)
        os.chmod(f.name, stat.S_IRWXU)
        self.tocar = ["sh", "-c", f'cat "$1" >> {self.saida}; echo >> {self.saida}; trap "exit 1" TERM; sleep 0.3 & wait $!', "x"]   # como o aplay: cortado, sai com erro
        with mock.patch("voz.achar_sistema", return_value=["sh", "-c", f'echo "sistema: $1" >> {self.saida}', "x"]):
            self.v = voz.Voz(pasta=self.pasta, tocadores=[self.tocar])
        self.v.start()
        fim = time.time() + 5
        while not self.v.freia and time.time() < fim:
            time.sleep(0.01)
        self.addCleanup(self.v.fechar)

    def ditas(self, n):
        fim = time.time() + 5
        while time.time() < fim:
            if os.path.exists(self.saida):
                with open(self.saida) as f:
                    linhas = f.read().splitlines()
                if len(linhas) >= n:
                    return linhas
            time.sleep(0.02)
        self.fail("a voz não falou")

    def test_freia_na_hora_e_falha_nao_troca_a_voz(self):
        self.assertEqual(self.v.nome, "faber")
        self.v.dizer("frase comum e longa")
        self.ditas(1)
        t = time.time()
        self.v.frear()                                # corta a frase comum
        self.assertEqual(self.ditas(2)[1], "Freia!")
        self.assertLess(time.time() - t, 0.25)
        self.v.dizer("Depois. Fim.")
        self.v.dizer("dica de curva", validade=3)
        ditas = self.ditas(6)
        self.assertEqual(sorted(ditas[2:4]), ["dica de curva", "frase comum e longa"])   # a cortada volta
        self.assertEqual(ditas[4:], ["Depois.", "Fim."])
        self.assertNotIn("Freia!", [m["texto"] for m in self.v.mensagens()])
        with mock.patch("sys.stderr", io.StringIO()):
            self.v.dizer("quebra")
            self.v.dizer("de volta")
            self.assertEqual(self.ditas(7)[6:], ["de volta"])        # o Piper caiu, e a voz continua a natural
            self.v.tocadores.insert(0, ["false"])
            self.v.dizer("outro tocador")
            self.assertEqual(self.ditas(8)[7:], ["outro tocador"])
        self.assertEqual(self.v.nome, "faber")
        self.assertIsNone(self.v.falha)
        self.assertNotIn(voz.SISTEMA, [o["id"] for o in self.v.opcoes()])

    def test_som_para_o_celular(self):
        self.v.ligada = False                          # calado no computador, o celular ainda fala
        self.v.dizer("Volta 2: melhor volta.")
        self.assertEqual(self.v.som(1), b"Volta 2: melhor volta.")
        self.assertEqual(self.v.som(0).decode(), voz.Voz.RADIO)
        with self.assertRaises(LookupError):
            self.v.som(99)

    def test_baixar_recusa_arquivo_trocado(self):
        with mock.patch("urllib.request.urlopen", side_effect=lambda *_, **__: io.BytesIO(b"outra coisa")), \
                mock.patch("platform.machine", return_value="x86_64"), self.assertRaisesRegex(ValueError, "não confere"):
            voz.baixar("cadu", self.pasta)
        self.assertEqual(voz.instaladas(self.pasta), ["faber"])
        with self.assertRaises(ValueError):
            self.v.pedir("../../etc")


if __name__ == "__main__":
    unittest.main()
