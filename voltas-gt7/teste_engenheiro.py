"""Regras do engenheiro, voz e IA. Rode com: python3 -m unittest -v teste_engenheiro"""
import io
import json
import os
import tempfile
import time
import unittest
from unittest import mock

import engenheiro
from engenheiro import Engenheiro, Voz
from telemetria import Pacote


class Corrida:
    """Avança a telemetria de 1 em 1 segundo."""

    def __init__(self, total=0, combustivel=50.0, **k):
        self.falas = []
        self.eng = Engenheiro(lambda t, u=False: self.falas.append((t, u)), **k)
        self.id, self.total, self.comb = 0, total, combustivel
        self.extra = {}

    def passo(self, volta, segundos=1, **k):
        for _ in range(segundos):
            self.id += 60
            d = dict(id=self.id, x=0, y=0, z=0, rpm=0, combustivel=self.comb, vel=50, volta=volta, ultima=0,
                     na_pista=True, pausado=False, carregando=False, marcha=3, acel=0, freio=0, carro=1,
                     total=self.total, agua=85, oleo=95, pneus=(70,) * 4)
            self.eng.receber(Pacote(**{**d, **k}))

    def volta(self, n, gasto, segundos=60):
        for _ in range(segundos):
            self.passo(n)
            self.comb -= gasto / segundos

    def textos(self):
        return [t for t, _ in self.falas]


class Combustivel(unittest.TestCase):
    def test_por_voltas_falta_box_e_reabastecimento(self):
        c = Corrida(total=10, combustivel=40)
        c.passo(0)
        c.volta(1, 10)
        c.passo(2)
        self.assertEqual(len(c.falas), 1)
        self.assertRegex(c.falas[0][0], "Faltam 9 voltas e o combustível dá para 3,0. Vai precisar parar")
        self.assertTrue(c.falas[0][1])
        c.volta(2, 10), c.volta(3, 10)
        self.assertEqual(len(c.falas), 1)          # não repete
        c.volta(4, 5, 30)
        self.assertIn("Entre no box", c.textos()[-1])
        c.comb = 95
        c.passo(4, vel=0), c.passo(4, 5)
        self.assertEqual(c.textos()[-1], "Reabastecido. O combustível dá até o fim.")
        c.volta(5, 10)
        self.assertAlmostEqual(c.eng._media(), 10, delta=0.5)  # a volta do box não entra na média

    def test_ultima_volta_sem_mandar_para_o_box(self):
        c = Corrida(total=3, combustivel=31)
        c.passo(0)
        for n in (1, 2, 3):
            c.volta(n, 10)
        c.passo(4)
        self.assertEqual(c.textos(), ["Última volta."])

    def test_por_tempo(self):
        c = Corrida(combustivel=100, duracao_min=5)
        c.passo(0)
        for n in range(1, 6):
            c.volta(n, 5)
        c.passo(6)
        self.assertEqual(c.textos(), ["Última volta."])
        curto = Corrida(combustivel=20, duracao_min=10)
        curto.passo(0), curto.volta(1, 5), curto.passo(2)
        self.assertRegex(curto.textos()[0], "Faltam 9 voltas")

    def test_sem_consumo_ou_sem_duracao_fica_quieto(self):
        for c, gasto in ((Corrida(total=5), 0), (Corrida(combustivel=90), 5)):
            c.passo(0)
            for n in (1, 2, 3):
                c.volta(n, gasto)
            self.assertEqual(c.falas, [])

    def test_reinicio_zera_tudo(self):
        c = Corrida(total=10, combustivel=40)
        c.passo(0), c.volta(1, 10), c.passo(2)
        c.comb = 40
        c.passo(0), c.passo(1)
        self.assertEqual((list(c.eng.consumos), c.eng.avisou_falta), ([], False))
        self.assertEqual(len(c.falas), 1)          # o tanque cheio do reinício não é reabastecimento

    def test_pausa_nao_gasta_tempo(self):
        c = Corrida(duracao_min=5)
        c.passo(0), c.passo(1)
        antes = c.eng.tempo
        c.passo(1, 100, pausado=True), c.passo(1)
        self.assertLessEqual(c.eng.tempo - antes, 1)


class Falas(unittest.TestCase):
    def test_temperatura_avisa_uma_vez_e_de_novo_so_se_esfriar(self):
        c = Corrida()
        c.passo(1, 5, agua=120)
        self.assertEqual(c.textos(), ["Água do motor quente: 120 graus."])
        c.passo(1, agua=105), c.passo(1, agua=120)
        self.assertEqual(len(c.falas), 1)
        c.passo(1, agua=90), c.passo(1, agua=120)
        self.assertEqual(len(c.falas), 2)

    CURVAS = [{"dif": 0.02, "vmin_a": 100, "vmin_b": 101, "freada": 0},
              {"dif": 0.31, "vmin_a": 80, "vmin_b": 90, "freada": -25}]

    def test_resumo_da_volta(self):
        c = Corrida()
        c.eng.volta(1, 76617)
        c.eng.volta(2, 77000, 76617, self.CURVAS)
        c.eng.volta(3, 76000, 76617)
        self.assertEqual(c.textos(), [
            "Volta 1: 1 minuto e 16,617.",
            "Volta 2: 1 minuto e 17,000. 0,383 acima da melhor. Você perdeu mais na curva 2, 0,31. "
            "Freou 25 metros antes.",
            "Volta 3: 1 minuto e 16,000. Melhor volta, 0,617 mais rápido."])

    def esperar(self, c, n=1):
        fim = time.time() + 3
        while len(c.falas) < n and time.time() < fim:
            time.sleep(0.01)
        return c.textos()

    def test_ia_fala_no_lugar_do_padrao_e_falha_volta_ao_padrao(self):
        c = Corrida(ia=lambda d: f"Curva {d['curvas'][1]['curva']}, freie depois.")
        c.eng.volta(2, 77000, 76617, self.CURVAS)
        self.assertEqual(self.esperar(c), ["Curva 2, freie depois."])

        def quebrada(_):
            raise OSError("sem rede")
        c = Corrida(ia=quebrada)
        with mock.patch("sys.stderr", io.StringIO()):
            c.eng.volta(1, 76617)
            self.assertEqual(self.esperar(c), ["Volta 1: 1 minuto e 16,617."])
        self.assertTrue(c.eng.ia_falhou)

    def test_pedido_a_ia(self):
        def responder(motivo, texto):
            r = {"stop_reason": motivo, "content": [{"type": "thinking", "thinking": ""},
                                                    {"type": "text", "text": texto}]}
            return mock.patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(r).encode()))
        with responder("end_turn", " Boa\nvolta. ") as abrir:
            self.assertEqual(engenheiro.perguntar_ia({"volta": 1}, "k"), "Boa volta.")
        pedido = abrir.call_args[0][0]
        self.assertEqual(pedido.get_header("X-api-key"), "k")
        self.assertEqual(json.loads(pedido.data)["output_config"], {"effort": "low"})
        for motivo, texto in (("refusal", "x"), ("max_tokens", "x"), ("end_turn", " ")):
            with responder(motivo, texto), self.assertRaises(ValueError):
                engenheiro.perguntar_ia({}, "k")

    def test_voz_uma_por_vez_com_urgente_na_frente(self):
        with tempfile.TemporaryDirectory() as d:
            saida = os.path.join(d, "s")
            v = Voz(comando=["sh", "-c", f'echo "$1" >> {saida}; sleep 0.1', "x"])
            v.dizer("comum 1"), v.dizer("comum 2"), v.dizer("urgente", True)
            v.fila.put((1, 0, time.monotonic() - 60, "velha"))
            v.start()
            time.sleep(0.8)
            with open(saida) as f:
                self.assertEqual(f.read().split("\n")[:-1], ["urgente", "comum 1", "comum 2"])
            v.ligada = False
            v.dizer("calado")
            self.assertEqual(v.mensagens()[-1]["texto"], "calado")


if __name__ == "__main__":
    unittest.main()
