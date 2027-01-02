"""Pistas, carros, modificações e leitura da tela pela página. Rode com: python3 -m unittest -v teste_garagem"""
import os
import time
import unittest
from unittest import mock

import catalogo
import olho
import telematos
import treino
from banco import Banco
from simulador import Piloto
from teste_rivais import voltas


class Garagem(unittest.TestCase):
    def setUp(self):
        self.b = Banco(":memory:")
        self.addCleanup(self.b.fechar)

    def test_catalogo(self):
        self.assertGreater(len(catalogo.CARROS), 500)
        for nome in ("Suzuka Circuit", "SUGO International Racing Course", "Autumn Ring - Grand Prix Reverse"):
            self.assertIn(nome, catalogo.PISTAS)
        self.assertEqual(len(catalogo.PISTAS), len(set(catalogo.PISTAS)))
        codigos = [c for _, pecas in catalogo.PECAS for c, *_ in pecas]
        self.assertEqual(len(codigos), len(set(codigos)))
        self.assertEqual(catalogo.conferir({"pneu_d": " Corrida: macio ", "pp": "", "inventada": "x"}),
                         {"pneu_d": "Corrida: macio"})

    def test_adicionar_e_remover(self):
        ident, nome = next(iter(catalogo.CARROS.items()))
        self.assertEqual(self.b.adicionar("gt7", "carro", nome.upper()), ident)   # já com o número do jogo
        novo = self.b.adicionar("gt7", "carro", "Carro que saiu ontem")
        self.assertLess(novo, 0)
        self.b.adicionar("acc", "pista", "Monza")
        with self.assertRaises(ValueError):
            self.b.adicionar("acc", "pista", "monza")
        with self.assertRaises(ValueError):
            self.b.adicionar("acc", "pista", "")
        self.assertEqual([x["nome"] for x in self.b.extras("acc")], ["Monza"])
        for x in self.b.extras("gt7"):
            self.assertTrue(self.b.remover(x["id"]))
        self.assertEqual(self.b.listar("gt7")["carros"], {})

    def test_modificacoes_marcam_as_voltas(self):
        v = voltas(Piloto(), 4)
        primeira = self.b.salvar(v[0])
        carro = v[0]["carro"]
        self.assertEqual(self.b.listar("gt7")["carros"][carro], catalogo.carro(carro))
        with self.assertRaises(ValueError):
            self.b.salvar_preparo(0, carro, "Vazio", {})
        turbo = self.b.salvar_preparo(0, carro, "Turbo", {"turbo": "Turbo: alta rotação", "peso": "1200"})
        self.b.salvar({**v[1], "largada": False})
        leve = self.b.salvar_preparo(0, carro, "Leve", {"leve": "Estágio 3"})
        self.b.salvar({**v[2], "largada": False})
        marcas = {x["id"]: x["preparo"] for x in self.b.listar("gt7")["voltas"]}
        self.assertEqual(list(marcas.values()), [leve, turbo, None])
        self.assertEqual(self.b.preparo_em_uso(carro), {"nome": "Leve", "pecas": {"Redução de peso": "Estágio 3"}})
        grupos = self.b.por_preparo(self.b.listar("gt7")["voltas"][0]["pista"], carro)
        self.assertIn("Turbo", treino.dos_preparos(grupos)[0])
        self.assertEqual(treino.dos_preparos(grupos[:1]), [])
        self.b.apagar_preparo(turbo)
        self.assertEqual(len(self.b.listar("gt7")["voltas"]), 3)
        self.b.usar_preparo(carro, 0)
        self.assertIsNone(self.b.preparo_em_uso(carro))
        self.assertTrue(primeira)

    def test_prepara_carro_sem_voltas(self):
        ident = next(iter(catalogo.CARROS))
        self.b.salvar_preparo(0, ident, "Pista", {"pp": "700"})
        self.assertEqual(self.b.preparo_em_uso(ident)["nome"], "Pista")
        self.assertEqual(self.b.listar("gt7")["carros"][ident], catalogo.carro(ident))
        with self.assertRaises(LookupError):
            self.b.salvar_preparo(0, 999_998, "Não existe", {"pp": "700"})

    def test_carro_novo_leva_as_modificacoes_ao_numero_do_jogo(self):
        novo = self.b.adicionar("gt7", "carro", "Carro que saiu ontem")
        self.b.salvar_preparo(0, novo, "Pista", {"pp": "700"})
        v = voltas(Piloto(), 1)[0]
        self.b.salvar({**v, "carro": 999_999})
        self.b.nomear("carro", 999_999, "carro que saiu ontem")
        self.assertEqual(self.b.preparo_em_uso(999_999)["nome"], "Pista")
        self.assertNotIn(novo, self.b.listar("gt7")["carros"])


class VerATela(unittest.TestCase):
    def app(self, **extra):
        b = Banco(":memory:")
        a = telematos.App(b, mudo=True, porta_f1=0, porta_local=0, **extra)
        self.addCleanup(b.fechar)
        self.addCleanup(a.fechar)
        return a

    def test_diz_o_que_falta(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            a = self.app()
            with self.assertRaisesRegex(ValueError, "chave da API"):
                a.definir_olho(True)
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "x"}), mock.patch("telematos.achar_tela", lambda: None):
            a = self.app()
            with self.assertRaisesRegex(ValueError, "instale o tela-ps5"):
                a.definir_olho(True)

    def test_liga_le_e_desliga(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "x"}), \
                mock.patch("telematos.achar_tela", lambda: "/bin/true"), \
                mock.patch("olho.pedir", return_value='{"posicao": 4, "carros": 16, "lider_s": 5.5}') as pedir:
            a = self.app(economica=True)
            self.assertFalse(a.estado()["le_tela"])        # começa sempre desligado
            a.definir_jogo("acc")
            a.definir_olho(True)
            fim = time.monotonic() + 5
            while a.engenheiro.tela.get("posicao") != 4 and time.monotonic() < fim:
                if os.path.exists(a.foto):
                    with open(a.foto, "wb") as f:           # faz o papel do tela-ps5
                        f.write(b"jpeg")
                time.sleep(0.05)
            self.assertEqual(a.engenheiro.tela.get("posicao"), 4)
            self.assertEqual(pedir.call_args[0][4], olho.MODELO_ECONOMICO)
            pasta = os.path.dirname(a.foto)
            a.definir_olho(False)
            self.assertFalse(a.estado()["le_tela"] or os.path.exists(pasta))


if __name__ == "__main__":
    unittest.main()
