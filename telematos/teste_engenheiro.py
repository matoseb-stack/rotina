"""Regras do engenheiro, voz e IA. Rode com: python3 -m unittest -v teste_engenheiro"""
import contextlib
import io
import json
import os
import tempfile
import time
import unittest
from unittest import mock

import engenheiro
import olho
from banco import Banco
from engenheiro import Engenheiro
from voz import Voz
from simulador import Piloto
from telemetria import Pacote, Separador, ler


class Corrida:
    """Avança a telemetria de 1 em 1 segundo."""

    def __init__(self, total=0, combustivel=50.0, **k):
        self.falas = []
        self.eng = Engenheiro(lambda t, u=False, v=0: self.falas.append((t, u)), **k)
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
        self.assertEqual(len(c.falas), 2)
        self.assertIn("Volta reiniciada", str(c.falas[1]))   # o tanque cheio do reinício não é reabastecimento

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

    CURVAS = [{"apice": 300, "dif": 0.02, "vmin_a": 100, "vmin_b": 101, "freada": 0},
              {"apice": 900, "dif": 0.31, "vmin_a": 80, "vmin_b": 90, "freada": -25}]

    def test_resumo_da_volta(self):
        c = Corrida()
        c.eng.volta(1, 76617)
        c.eng.volta(2, 77000, 76617, self.CURVAS)
        c.eng.volta(3, 76000, 76617)
        self.assertEqual(c.textos(), [
            "Volta 1: 1 minuto e 16,617.",
            "Volta 2: 1 minuto e 17,000. 0,383 acima da melhor. Você perdeu mais na curva 2, 0,31. "
            "Freou 25 metros antes.",
            "Volta 3: 1 minuto e 16,000. Boa! Sua melhor volta, 0,617 mais rápido."])

    def esperar(self, c, n=1):
        fim = time.time() + 3
        while len(c.falas) < n and time.time() < fim:
            time.sleep(0.01)
        return c.textos()

    def test_ia_fala_no_lugar_do_padrao_e_falha_volta_ao_padrao(self):
        c = Corrida(ia=lambda d: (f"Curva {d['curvas'][1]['curva']}, freie depois.", {}))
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
        bom = json.dumps({"fala": " Boa\nvolta. ", "dicas": [{"curva": 2, "texto": "freie mais tarde."},
                                                            {"curva": 3, "texto": "x" * 200}]})
        with responder("end_turn", bom) as abrir:
            self.assertEqual(engenheiro.perguntar_ia({"volta": 1}, "k"), ("Boa volta.", {2: "freie mais tarde"}))
        pedido = abrir.call_args[0][0]
        self.assertEqual(pedido.get_header("X-api-key"), "k")
        self.assertEqual(json.loads(pedido.data)["output_config"]["effort"], "low")
        for motivo, texto in (("refusal", bom), ("max_tokens", bom), ("end_turn", "x"), ("end_turn", '{"fala": " ", "dicas": []}')):
            with responder(motivo, texto), self.assertRaises(ValueError):
                engenheiro.perguntar_ia({}, "k")

    def test_voz_uma_por_vez_com_urgente_na_frente(self):
        with tempfile.TemporaryDirectory() as d:
            saida = os.path.join(d, "s")
            v = Voz(comando=["sh", "-c", f'echo "$1" >> {saida}; sleep 0.1', "x"])
            v.dizer("comum 1"), v.dizer("comum 2"), v.dizer("urgente", True)
            v.fila.put((2, 0, 0, time.monotonic() - 60, "velha"))
            v.start()
            time.sleep(0.8)
            with open(saida) as f:
                self.assertEqual(f.read().split("\n")[:-1], ["urgente", "comum 1", "comum 2"])
            v.ligada = False
            v.dizer("calado")
            self.assertEqual(v.mensagens()[-1]["texto"], "calado")


class NaPista(unittest.TestCase):
    def test_posicao_so_fala_quando_muda_e_confirma_salto(self):
        c = Corrida()
        for pos in (8, 8, None, 7, 9, 2, 9, 2, 2, 1):
            c.eng.leitura({"posicao": pos})
        self.assertEqual(c.textos(), [
            "Você está em oitavo.", "Você ganhou uma posição. Agora em sétimo.",
            "Você perdeu 2 posições. Agora em nono.", "Você ganhou 7 posições. Agora em segundo.",
            "Você assumiu a liderança! Que corrida!"])

    def test_lider_e_volta_anterior_no_resumo(self):
        c = Corrida()
        c.eng.leitura({"posicao": 3, "lider_s": 5.0})
        c.eng.volta(1, 77000)
        c.eng.leitura({"posicao": 3, "lider_s": 4.2})
        c.eng.volta(2, 76800, 76000, anterior_ms=77000)
        c.eng.leitura({"posicao": 3, "lider_s": None})
        c.eng.volta(3, 76800)
        self.assertEqual(c.textos()[1:], [
            "Volta 1: 1 minuto e 17,000. Líder a 5,0 segundos.",
            "Volta 2: 1 minuto e 16,800. 0,800 acima da melhor. 0,200 melhor que a anterior. "
            "Líder a 4,2 segundos, 0,8 mais perto.",
            "Volta 3: 1 minuto e 16,800."])

    def test_curva_a_curva_bate_com_a_analise(self):
        """Dirige voltas inteiras e confere o que foi dito contra a comparação feita depois."""
        with tempfile.TemporaryDirectory() as d:
            banco, falas, comparou = Banco(os.path.join(d, "v.db")), [], []
            eng = Engenheiro(lambda t, u=False, v=0: falas.append(t))

            def completa(v):
                ident = banco.salvar(v)
                melhor = banco.melhor_antes(ident)
                curvas = banco.comparar(ident, melhor[0])["curvas"] if melhor else ()
                comparou.append((list(falas), curvas))
                falas.clear()
                eng.volta(v["numero"], v["tempo_ms"], melhor and melhor[1], curvas, ref=banco.guia(ident))
                falas.clear()
            sep, piloto = Separador(completa), Piloto()
            for n in range(1, 6):
                for dados in piloto.volta(n):
                    p = ler(dados)
                    eng.receber(p)
                    sep.receber(p)
            banco.fechar()
        vistas = 0
        for ditas, curvas in comparou[1:]:
            for f in ditas:
                n = int(f.split(":")[0].split()[1])
                if "perdeu" in f or "ganhou" in f:
                    valor = float(f.split("perdeu " if "perdeu" in f else "ganhou ")[1].split(". ")[0].rstrip(".")
                                  .replace(",", ".")) * (1 if "perdeu" in f else -1)
                    self.assertAlmostEqual(valor, curvas[n - 1]["dif"], delta=0.3, msg=f)  # é dito antes do fim da reta
                    vistas += 1
        self.assertGreater(vistas, 3)
        self.assertTrue(any("freie" in f or "leve" in f for ditas, _ in comparou for f in ditas))

    def test_fora_da_pista_cala(self):
        ref = {"carro": 1, "largada": False, "pista": [(i * 5.0, 0.0) for i in range(200)], "s": [0, 995],
               "t": [0, 20], "curvas": [{"inicio": 0, "apice": 300, "fim": 500, "vmin": 80, "freada": 250}]}
        g = engenheiro.Guia(ref)
        p = Corrida()
        base = dict(id=0, y=0, rpm=0, combustivel=1, volta=1, ultima=0, na_pista=True, pausado=False, carregando=False,
                    marcha=3, acel=0, freio=0, carro=1, total=0, agua=0, oleo=0, pneus=(0,) * 4, vel=50)
        g.passo(1, Pacote(x=50, z=500, **base))
        self.assertTrue(g.perdido)
        self.assertIsNone(g.passo(30, Pacote(x=600, z=0, **base)))


class Tela(unittest.TestCase):
    def test_leitura_absurda_vira_none(self):
        self.assertEqual(olho.conferir({"posicao": 17, "carros": 16, "lider_s": -4.2, "frente_s": 9999, "atras_s": "1"}),
                         {"posicao": None, "carros": 16, "lider_s": 4.2, "frente_s": None, "atras_s": None,
                          "volta": None, "ultima_volta_s": None, "modo": None})

    def test_pedido_da_foto(self):
        r = {"stop_reason": "end_turn", "content": [{"type": "text", "text": json.dumps(
            {"posicao": 3, "carros": 16, "lider_s": None, "frente_s": None, "atras_s": None})}]}
        for economico in (False, True):
            with mock.patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(r).encode())) as abrir:
                self.assertEqual(olho.leitor("k", economico)(b"jpg")["posicao"], 3)
            corpo = json.loads(abrir.call_args[0][0].data)
            self.assertEqual(("fallbacks" in corpo, corpo["messages"][0]["content"][0]["source"]["data"]),
                             (not economico, "anBn"))

    def test_so_le_correndo_e_com_foto_nova(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("sys.stderr", io.StringIO()):
            foto, lidas, correndo = os.path.join(d, "f.jpg"), [], [False]
            ler_foto = mock.Mock(return_value={"posicao": 2})
            o = olho.Olho(foto, ler_foto, lambda: correndo[0], lidas.append)
            o.olhar()
            self.assertEqual((o.aviso, os.listdir(d)), (None, []))
            correndo[0] = True
            o.olhar()
            self.assertEqual(os.path.getsize(foto), 0)  # o pedido
            o.olhar()
            self.assertIsNone(o.aviso)                  # ainda no prazo
            o.pedido -= olho.ESPERA + 1
            o.olhar()
            self.assertIn("abra a tela", o.aviso)

            def chega():
                with open(foto, "wb") as f:
                    f.write(b"x")
            ler_foto.side_effect = lambda jpeg: self.assertEqual(os.listdir(d), []) or {"posicao": 2}
            chega()
            self.assertEqual(o.olhar(), olho.INTERVALO)
            self.assertEqual((ler_foto.call_count, lidas, o.aviso), (1, [{"posicao": 2}], None))
            o.olhar()
            self.assertEqual(ler_foto.call_count, 1)    # pediu outra, mas não releu a antiga
            ler_foto.side_effect = OSError("sem rede")
            chega()
            self.assertGreater(o.olhar(), olho.INTERVALO)
            self.assertEqual(os.listdir(d), [])         # apagada mesmo com falha
            o.olhar()
            chega()
            correndo[0] = False                         # pausou com uma foto pronta
            o.olhar()
            self.assertEqual(os.listdir(d), [])

    def test_sem_apagar_a_foto_nao_salva(self):
        with tempfile.TemporaryDirectory() as d:
            foto, ler, salvar = os.path.join(d, "f.jpg"), mock.Mock(return_value={"posicao": 2}), mock.Mock()
            salvar.side_effect = lambda _: self.assertEqual(os.listdir(d), [])
            o = olho.Olho(foto, ler, lambda: True, salvar)
            for falha in (True, False):
                o.olhar()
                with open(foto, "wb") as f:
                    f.write(b"x")
                with mock.patch("olho.os.unlink", side_effect=OSError) if falha else contextlib.nullcontext():
                    o.olhar()
                self.assertEqual((ler.called, salvar.called, bool(o.aviso)), (not falha, not falha, falha))

    def test_fotos_so_na_memoria(self):
        pasta = olho.pasta_da_foto()
        self.addCleanup(os.rmdir, pasta)
        with open("/proc/mounts") as f:
            tipo = {l.split()[1]: l.split()[2] for l in f}
        self.assertEqual((tipo["/dev/shm"], os.path.dirname(pasta), os.stat(pasta).st_mode & 0o777),
                         ("tmpfs", "/dev/shm", 0o700))


if __name__ == "__main__":
    unittest.main()
