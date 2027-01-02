"""Tipo de corrida, freada por conjunto, guias e perguntas. Rode com: python3 -m unittest -v teste_corrida"""
import json
import unittest
from types import SimpleNamespace as N
from unittest import mock

import catalogo
import guias
import olho
import perguntas
import telematos
from banco import BOP, Banco
from guia import Guia
from sessao import Sessao, conferir_diarias, semana
from simulador import Piloto
from teste_rivais import voltas


def pacote(volta=1, total=0, carros=-1, categoria="GR3", **k):
    return N(**{**dict(volta=volta, total=total, na_pista=True, pausado=False, carregando=False,
                       mais=N(carros=carros, categoria=categoria)), **k})


class Tipo(unittest.TestCase):
    def setUp(self):
        self.s = Sessao()
        self.s.diarias = conferir_diarias([{"pista": "Suzuka Circuit", "voltas": 5, "categoria": "Gr.3", "bop": True}, {}])

    def test_pelas_pistas_da_telemetria(self):
        s = self.s
        self.assertEqual(s.qual(), (None, None))
        self.assertTrue(s.receber(pacote()))
        self.assertEqual(s.qual()[0], "solo")
        self.assertFalse(s.receber(pacote(volta=2)))
        s.receber(pacote(volta=-1, na_pista=False))
        s.receber(pacote(volta=0, carros=16))
        s.receber(pacote())                       # corrida por tempo: sem voltas, mas com grid
        self.assertEqual(s.qual()[0], "corrida")

    def test_diaria(self):
        s = self.s
        s.receber(pacote(total=5))
        self.assertEqual(s.qual()[0], "diaria")
        self.assertTrue(s.ajustes_bloqueados())
        s.receber(pacote(volta=2, total=5), "Autodromo Nazionale Monza")     # a pista ficou conhecida e é outra
        self.assertEqual(s.qual()[0], "corrida")
        self.assertFalse(s.ajustes_bloqueados())
        for p in (pacote(total=5, categoria="GR4"), pacote(total=6), pacote(total=5, categoria="")):
            s.receber(p)
            self.assertEqual(s.qual()[0], "corrida")
        s.receber(pacote(total=5, categoria=""), "Suzuka Circuit")
        self.assertEqual(s.qual()[0], "diaria")

    def test_tela_e_escolha_valem_mais(self):
        s = self.s
        s.lida = "lobby"
        s.receber(pacote(total=5))
        self.assertEqual(s.qual(), ("lobby", "lido na tela"))
        s.escolha = "sport"
        self.assertEqual((s.qual()[0], s.ajustes_bloqueados()), ("sport", True))
        s.bop = False
        self.assertFalse(s.ajustes_bloqueados())
        s.escolha = None
        s.receber(pacote(volta=-1, na_pista=False))
        self.assertIsNone(s.lida)                 # a próxima corrida pode ser outra

    def test_entrada(self):
        for ruim in ("x", [1], [{}] * 4, [{"pista": "Monza"}]):
            with self.assertRaises(ValueError):
                conferir_diarias(ruim)
        self.assertEqual(semana(1798416000), semana(1798416000 + 7 * 86400 - 1))     # de segunda, 28/12/2026, a domingo
        self.assertNotEqual(semana(1798416000 - 1), semana(1798416000))
        self.assertEqual(olho.conferir({"modo": "lobby"})["modo"], "lobby")
        self.assertIsNone(olho.conferir({"modo": "inventado"})["modo"])


class Guias(unittest.TestCase):
    def test_nomes_e_fontes(self):
        for nome in guias.pistas():
            self.assertIn(nome, catalogo.PISTAS)
            g = guias.da_pista(nome)
            for i in g["itens"]:
                self.assertTrue(i["onde"] and i["marco"] and g["fontes"][i["fonte"]]["url"].startswith("https://"))
        self.assertIsNone(guias.da_pista("Autumn Ring"))
        self.assertIsNone(guias.da_pista(None))


class Conjunto(unittest.TestCase):
    def setUp(self):
        self.b = Banco(":memory:")
        self.addCleanup(self.b.fechar)
        self.v = [{**v, "largada": False} for v in voltas(Piloto(), 6)[1:]]
        self.carro = self.v[0]["carro"]
        self.pista = self.b.pista_da_volta(self.b.salvar({**self.v[0], "tempo_ms": 50000, "modo": "lobby"}))

    def ids(self):
        m, outras, _ = self.b.para_treino(self.pista, self.carro, 8)
        return {m["id"], *(o["id"] for o in outras)}

    def test_cada_conjunto_tem_os_seus_pontos(self):
        self.assertEqual(self.b.conjunto(self.pista, self.carro), {"nome": None, "mesmo": True})
        self.b.salvar_preparo(0, self.carro, "Turbo", {"turbo": "x"})
        self.assertEqual(self.b.conjunto(self.pista, self.carro), {"nome": "Turbo", "mesmo": False})
        self.assertEqual(self.ids(), {1})         # sem volta com o turbo, usa a que existe
        com = [self.b.salvar(self.v[1]), self.b.salvar(self.v[2])]
        self.assertEqual(self.ids(), set(com))
        self.assertEqual(len(self.b.para_frear(self.pista, self.carro, com[0], 4)), 1)
        ref = self.b.guia(com[1])                 # a de 50 s, sem turbo, não é referência
        self.assertTrue(all(f["de"] != f"volta {self.v[0]['numero']}" for f in ref["frenagens"]))
        self.b.ajustes_bloqueados = True
        bop = self.b.salvar(self.v[3])
        self.assertEqual((self.ids(), self.b.conjunto(self.pista, self.carro)["nome"]), ({bop}, "com BoP"))
        marcas = {x["id"]: (x["preparo"], x["modo"]) for x in self.b.listar("gt7")["voltas"]}
        self.assertEqual((marcas[1], marcas[bop]), ((None, "lobby"), (BOP, None)))
        self.assertIn("com BoP", [g[0] for g in self.b.por_preparo(self.pista, self.carro)])

    def test_mais_rapido_freia_antes(self):
        ref = {**self.b.guia(1)}
        g = Guia(ref)
        k, alvo = next(iter(g.alvos.items()))
        g.s = alvo["s"] - 20
        ritmo = 2 * 5 / (g._t(g.s + 5) - g._t(g.s - 5))
        self.assertEqual(g._a_mais(k, alvo, N(vel=ritmo)), 0)
        mais = g._a_mais(k, alvo, N(vel=ritmo + 5))
        self.assertGreater(mais, 3)
        self.assertLess(g._a_mais(k, alvo, N(vel=ritmo - 5)), -3)
        antes = ref["curvas"][k]["apice"] - alvo["s"]
        self.assertAlmostEqual(g._a_mais(k, alvo, N(vel=ritmo + 90)), antes * 0.35, places=3)


class Perguntar(unittest.TestCase):
    def setUp(self):
        self.banco = Banco(":memory:")
        self.app = telematos.App(self.banco, mudo=True, porta_ps5=9, porta_local=0, porta_f1=0)
        self.addCleanup(self.banco.fechar)
        self.addCleanup(self.app.fechar)
        self.p = pacote(volta=3, total=5, pneus=(80, 82, 70, 71), combustivel=10.0, carro=1, nome_carro=None)

    def dizer(self, qual, p=None):
        return perguntas.responder(qual, self.app.engenheiro, p)

    def test_sem_dados_nao_inventa(self):
        for qual, _ in perguntas.PERGUNTAS:
            self.assertTrue(self.app.perguntar(qual))
        self.assertIn("Não estou recebendo", self.dizer("pneus"))
        self.assertIn("não me conta a posição", self.dizer("posicao"))
        self.assertIn("Ainda não medi", self.dizer("combustivel", self.p))
        with self.assertRaises(ValueError):
            self.app.perguntar("xadrez")

    def test_respostas(self):
        e = self.app.engenheiro
        c = {"vmin_a": 90, "vmin_b": 100, "freada": -20, "solta": None, "retoma": None, "apice": 100}
        e.ultima = {"tempo_ms": 91500, "melhor_ms": 90000, "curvas": [{**c, "dif": 0.1}, {**c, "dif": 0.4}, {**c, "dif": 0}]}
        self.assertEqual(self.dizer("melhorar"), "Na curva 2, freie uns 20 metros mais tarde. Na curva 1, freie uns 20 metros mais tarde.")
        self.assertIn("0,40 na curva 2, 0,10 na curva 1. Freou 20 metros antes", self.dizer("perdendo"))
        self.assertIn("1,500 acima", self.dizer("tempo"))
        self.assertIn("Faltam 3 voltas", self.dizer("faltam", self.p))
        e.consumos.append(4.0)
        self.assertIn("não chega", self.dizer("combustivel", self.p))
        self.assertIn("Dianteiros a 81 graus, traseiros a 70", self.dizer("pneus", self.p))
        self.p.pneus = (120, 80, 80, 80)
        self.assertIn("dianteiro esquerdo está quente", self.dizer("pneus", self.p))
        e.posicao, e.tela = 4, {"frente_s": 1.2}
        self.assertEqual(self.dizer("posicao"), "Você está em quarto. O carro da frente está a 1,2.")
        self.app.voz.dizer("Oi.")
        self.assertEqual(self.app.perguntar("repetir"), "Oi.")

    def test_diarias_valem_uma_semana(self):
        self.app.definir_sessao({"diarias": [{"pista": "Suzuka Circuit", "voltas": 5}]})
        self.assertEqual(len(self.app._diarias()), 1)
        with mock.patch("telematos.semana", lambda: "outra"):
            self.assertEqual(self.app._diarias(), [])
        self.app.definir_sessao({"modo": "sport"})
        self.assertTrue(self.banco.ajustes_bloqueados and self.app.estado()["sessao"]["bop"])
        json.dumps(self.app.estado())
        with self.assertRaises(ValueError):
            self.app.definir_sessao({"modo": "x"})


if __name__ == "__main__":
    unittest.main()
