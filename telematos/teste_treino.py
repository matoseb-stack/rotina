"""Recomendações e abas. Rode com: python3 -m unittest -v teste_treino"""
import io
import json
import time
import unittest
import urllib.error
from unittest import mock

import telematos
import treino
from banco import Banco
from simulador import Piloto
from telemetria import Separador, ler

PAGINA = {"type": "web_search_tool_result", "content": [
    {"type": "web_search_result", "url": "https://guia.exemplo/monza", "title": "Guia de Monza"},
    {"type": "web_search_result", "url": "javascript:alert(1)", "title": "ruim"}]}


def resposta(motivo, *blocos):
    return io.BytesIO(json.dumps({"stop_reason": motivo, "content": blocos}).encode())


def final(fontes):
    r = {"recomendacoes": [{"titulo": "Freie antes", "texto": "Na primeira chicane.", "fontes": fontes}]}
    return {"type": "text", "text": json.dumps(r)}


class Internet(unittest.TestCase):
    def pedir(self, *respostas):
        with mock.patch("treino.urllib.request.urlopen", side_effect=respostas) as u:
            return treino.da_internet({"pista": "Monza"}, "chave"), [json.loads(c.args[0].data) for c in u.call_args_list]

    def test_so_cita_paginas_encontradas(self):
        (r,), pedidos = self.pedir(resposta("pause_turn", PAGINA), resposta("end_turn", final(
            ["https://guia.exemplo/monza", "https://inventada.exemplo", "javascript:alert(1)"])))
        self.assertEqual(r["fontes"], [{"url": "https://guia.exemplo/monza", "titulo": "Guia de Monza"}])
        self.assertEqual(pedidos[1]["messages"][1], {"role": "assistant", "content": [PAGINA]})
        self.assertEqual(pedidos[0]["tools"][0]["max_uses"], treino.BUSCAS)

    def test_falhas(self):
        erro = {"type": "web_search_tool_result", "content": {"type": "web_search_tool_result_error"}}
        for r in (resposta("end_turn", erro, final([])), resposta("refusal"), resposta("max_tokens", PAGINA)):
            with self.assertRaises(ValueError):
                self.pedir(r)
        e = urllib.error.HTTPError("u", 401, "", {}, io.BytesIO(b"{}"))
        self.assertIn("chave", treino.explicar(e))
        self.assertIn("internet", treino.explicar(OSError()))


class Tempos(unittest.TestCase):
    def test_ler(self):
        self.assertEqual([treino.ler_tempo(t) for t in ("1:45,327", "1:45.3", " 59.99 ")], [105327, 105300, 59990])
        for ruim in ("", "1:75,0", "abc", "5,0", "1:45"):
            with self.assertRaises(ValueError):
                treino.ler_tempo(ruim)
        self.assertEqual(treino.relogio(65007), "1:05,007")

    def test_regularidade(self):
        self.assertEqual(treino.dos_tempos([]), [])
        self.assertIn("repita", treino.dos_tempos([95000, 94000, 90000])[0])
        self.assertIn("regular", treino.dos_tempos([90100, 90200, 90000])[0])


class NoApp(unittest.TestCase):
    def setUp(self):
        self.banco = Banco(":memory:")
        with mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "x"}):
            self.app = telematos.App(self.banco, mudo=True, porta_ps5=9, porta_local=0, porta_f1=0)
        self.addCleanup(self.fechar)

    def fechar(self):
        for f in (self.app.gt7, self.app.f1):
            f.parar.set()
            f.join()
        self.banco.fechar()

    def gravar(self, **extra):
        piloto, sep = Piloto(), Separador(self.banco.salvar)
        for n in range(1, 7):
            for d in piloto.volta(n):
                sep.receber(ler(d)._replace(**extra))

    def esperar(self):
        fim = time.time() + 5
        while self.app.busca["buscando"] and time.time() < fim:
            time.sleep(0.01)

    def test_das_voltas_e_abas(self):
        self.gravar()
        self.gravar(carro=1_002_500, nome_carro="F1 25", nome_pista="Monza")
        gt7, f1 = self.banco.listar("gt7")["voltas"], self.banco.listar("f1")["voltas"]
        self.assertEqual(({v["carro"] for v in f1}, len(gt7), len(f1)), ({1_002_500}, 5, 5))
        self.assertEqual(self.banco.listar("acc")["voltas"], [])
        m, _ = self.app.recomendar(gt7[0]["pista"], gt7[0]["carro"])
        self.assertTrue(any(t.startswith("Curva ") and "em média" in t for t in m["voltas"]), m["voltas"])
        self.assertTrue(any("melhores trechos" in t for t in m["voltas"]), m["voltas"])
        self.assertEqual(self.app.recomendar(99, 99)[0]["voltas"], [])
        self.assertIsNone(self.app.recomendar(99, 99)[0]["foto"])
        f = m["foto"]                 # os números do desenho são os mesmos das recomendações e da tabela
        citadas = {int(t.split(":")[0].split()[1]) for t in m["voltas"] if t.startswith("Curva ") and "em média" in t}
        self.assertEqual(citadas, {c["curva"] for c in f["curvas"] if c["pior"]})
        self.assertEqual({x["curva"]: x["s"] for x in m["frenagens"]},
                         {c["curva"]: c["freada"] for c in f["curvas"] if c["freada"] is not None})
        self.assertEqual(len(f["outras"]), 4)
        self.assertLessEqual(f["curvas"][-1]["apice"], (len(f["pontos"]) - 1) * f["passo"])

    def test_busca(self):
        self.gravar()
        v = self.banco.listar()["voltas"][0]
        self.banco.nomear("carro", v["carro"], "Mazda")
        with self.assertRaisesRegex(ValueError, "nome"):
            self.app.buscar(v["pista"], v["carro"])
        self.banco.nomear("pista", v["pista"], "Monza")
        with mock.patch("treino.da_internet", return_value=[{"titulo": "t", "texto": "x", "fontes": []}]) as da:
            self.app.buscar(v["pista"], v["carro"])
            self.esperar()
        self.assertEqual((da.call_args.args[0]["pista"], da.call_args.args[0]["carro"]), ("Monza", "Mazda"))
        self.assertEqual(self.app.recomendar(v["pista"], v["carro"])[0]["internet"]["itens"][0]["titulo"], "t")
        with mock.patch("treino.da_internet", side_effect=OSError), mock.patch("sys.stderr", io.StringIO()):
            self.app.buscar(v["pista"], v["carro"])
            self.esperar()
        self.assertIn("internet", self.app.estado()["busca"]["erro"])
        self.assertTrue(self.app.recomendar(v["pista"], v["carro"])[0]["internet"])  # a busca antiga fica
        self.app.chave = ""
        with self.assertRaisesRegex(ValueError, "chave"):
            self.app.buscar(v["pista"], v["carro"])

    def test_anotar(self):
        with self.assertRaises(ValueError):
            self.app.anotar({"pista": "Spa", "carro": "GT3", "tempo": "2:20,0"})
        self.app.definir_jogo("acc")
        for t in ("2:20,000", "2:19,500"):
            self.app.anotar({"pista": "Spa", "carro": "GT3", "tempo": t})
        with self.assertRaises(ValueError):
            self.app.anotar({"pista": "", "carro": "GT3", "tempo": "2:20,0"})
        l = self.banco.listar_lidas("acc")
        self.assertEqual([(v["pista"], v["tempo_ms"]) for v in l], [("Spa", 139500), ("Spa", 140000)])
        self.assertIn("2:19,500", self.app.recomendar("Spa", "GT3")[0]["voltas"][0])
        self.assertTrue(self.banco.apagar_lida(l[0]["id"]))
        self.app.definir_jogo("ac")
        self.assertEqual(self.app.recomendar("Spa", "GT3")[0]["voltas"], [])


if __name__ == "__main__":
    unittest.main()
