"""Voltas reiniciadas, no grid ou já na pista. Rode com: python3 -m unittest -v teste_reinicio"""
import unittest

from banco import Banco
from engenheiro import Engenheiro
from reinicio import Reinicio
from simulador import Piloto
from telemetria import Separador, ler


class Jogo:
    """Passa os pacotes do piloto de mentira pelo gravador e pelo engenheiro, com reinícios."""

    def __init__(self):
        self.banco, self.feitas, self.falas, self.freadas = Banco(":memory:"), [], [], []
        self.eng = Engenheiro(lambda t, u=False, v=0: self.falas.append(t), None, 0, self.freadas.append)
        self.sep, self.piloto, self.id, self.ultima = Separador(self.completa), Piloto(), 0, -1

    def completa(self, v):
        self.feitas.append(v)
        ident = self.banco.salvar(v)
        m = self.banco.melhor_antes(ident)
        self.eng.volta(v["numero"], v["tempo_ms"], m and m[1], (), ref=self.banco.guia(ident))

    def dar(self, p, **mais):
        self.id += 1
        p = p._replace(id=self.id, **mais)
        self.eng.receber(p)
        self.sep.receber(p)

    def volta(self):
        """Os pacotes de uma volta lançada e o tempo dela."""
        pacotes = [ler(d) for d in self.piloto.volta(1)]
        return pacotes, self.piloto.ultima

    def normal(self, n, grid=0):
        """Uma volta com o contador funcionando."""
        for d in self.piloto.volta(n, grid=grid):
            p = ler(d)
            self.dar(p)
        self.dar(p)                          # o pacote seguinte fecha a volta
        self.ultima = p.ultima

    def menu(self, p):
        for _ in range(20):
            self.dar(p, pausado=True)


class Gravador(unittest.TestCase):
    def setUp(self):
        self.j = Jogo()
        self.addCleanup(self.j.banco.fechar)
        self.j.normal(1, grid=2)

    def tentar(self, pacotes, de, ate, **mais):
        for p in pacotes[de:ate]:
            self.j.dar(p, **{"volta": 2, "ultima": self.j.ultima, **mais})

    def test_reinicio_na_pista_antes_da_linha_com_o_contador_parado(self):
        j = self.j
        for vezes in (1, 3):                 # uma vez só, ou várias no mesmo ponto
            antes = len(j.feitas)
            volta, ms = j.volta()
            for _ in range(vezes):
                self.tentar(volta, 0, 1500)
                j.menu(volta[1500]._replace(volta=2, ultima=j.ultima))
                self.tentar(volta, -250, None)    # reaparece andando, uns 200 m antes da linha
            self.tentar(volta, 0, -1)
            j.ultima = ms
            self.tentar(volta, -1, None)          # a linha: só o tempo muda
            self.tentar(volta, 0, 60)
            self.assertEqual([v["tempo_ms"] for v in j.feitas[antes:]], [ms])
            self.assertAlmostEqual(j.feitas[-1]["amostras"][-1][0], ms / 1000, 2)
            self.assertFalse(j.feitas[-1]["largada"])
        self.assertEqual(len(j.banco.listar()["pistas"]), 1)     # e o traçado saiu certo

    def test_volta_ao_grid(self):
        j = self.j
        j.ultima = j.piloto.ultima = -1
        volta, _ = j.volta()
        self.tentar(volta, 0, 900, volta=1, ultima=-1)
        j.piloto.ultima = -1
        j.normal(1, grid=3)
        self.assertEqual([v["largada"] for v in j.feitas], [True, True])

    def test_sem_volta_inteira_nao_grava(self):
        j = self.j
        volta, ms = j.volta()
        self.tentar(volta, 0, 1500)
        self.tentar(volta, 600, -1)               # recomeça no meio da pista, sem menu
        self.tentar(volta, -1, None, ultima=ms, volta=3)
        self.tentar(volta, 0, 60, ultima=ms, volta=3)
        self.assertEqual(len(j.feitas), 1)


class NoRadio(unittest.TestCase):
    def setUp(self):
        self.j = Jogo()
        self.addCleanup(self.j.banco.fechar)
        for n in (1, 2, 3):
            self.j.normal(n)
        self.pacotes, _ = self.j.volta()
        self.pacotes = [p._replace(volta=4, ultima=self.j.ultima) for p in self.pacotes]

    def andar(self, de, ate):
        for p in self.pacotes[de:ate]:
            self.j.dar(p)

    def test_recomeca_as_dicas_de_onde_caiu(self):
        j = self.j
        self.andar(0, 1000)
        primeira = [f for f in j.falas if f.startswith("Curva") and "freie" in f][-4:]
        for vez in (1, 2):
            j.falas.clear(), j.freadas.clear()
            self.andar(0, 1000)
            self.assertIn({1: "Volta reiniciada", 2: "tentativa 3"}[vez], j.falas[0])
            self.assertTrue([f for f in j.falas if "freie" in f])
            perdas = [f for f in j.falas if "perdeu" in f]
            self.assertFalse([f for f in perdas if float(f.split("perdeu ")[1].split(".")[0].replace(",", ".")) > 3], perdas)
        self.assertTrue(primeira)

    def test_passa_a_linha_mesmo_sem_contador(self):
        self.andar(0, 1200)
        self.j.falas.clear()
        self.andar(-300, None)
        self.assertIn("Volta reiniciada", self.j.falas[0])
        g = self.j.eng.guia
        self.assertGreater(g.i, len(g.ref["pista"]) * 0.85)
        self.andar(0, 300)
        self.assertLess(g.i, len(g.ref["pista"]) * 0.5)
        self.assertLess(abs(self.j.eng.tempo - self.j.eng.t_volta - 5), 0.1)


class SensoCritico(unittest.TestCase):
    def setUp(self):
        self.volta = [ler(d) for d in Piloto().volta(1)]
        self.r, self.id = Reinicio(), 1000

    def dar(self, pacotes, **mais):
        saida, mais = [], {"volta": 1, **mais}
        for p in pacotes:
            self.id += 1
            v = self.r.receber(p._replace(id=self.id, **mais))
            if v is not None:
                saida.append(v)
        return saida

    def test_conta_as_vezes_no_mesmo_ponto(self):
        self.assertEqual(self.dar(self.volta[:1500]), [])
        self.assertEqual(self.dar(self.volta[200:1500]), [1])
        self.assertEqual(self.dar(self.volta[205:1500]), [2])
        self.assertEqual(self.dar(self.volta[900:1500]), [1])       # outro ponto: outra conta
        self.assertEqual(self.dar(self.volta[200:1500]), [3])

    def test_nao_confunde(self):
        v = self.volta
        self.assertEqual(self.dar(v + v + v), [])                    # passar de novo pelos mesmos lugares é dirigir
        self.assertEqual(self.dar(v[:1000]), [])
        self.assertEqual(self.dar(v[970:1000]), [0])                 # saiu da pista e foi reposto logo atrás
        self.assertEqual(self.dar([v[999]] * 50, pausado=True), [])
        self.assertEqual(self.dar(v[1000:1100]), [])                 # pausa comum
        self.id += 120
        self.assertEqual(self.dar(v[1220:1400]), [])                 # a rede falhou por dois segundos

    def test_voltar_no_tempo_do_f1_nao_e_reinicio(self):
        v = self.volta
        self.dar(v[:1500], nome_carro="F1 25")
        self.id -= 700
        self.assertEqual(self.dar(v[800:1000], nome_carro="F1 25"), [0])

    def test_volta_ao_grid_logo_depois_de_largar(self):
        grid = [self.volta[0]._replace(vel=0)] * 30
        self.assertEqual(self.dar(grid + self.volta[:60]), [])
        self.assertEqual(self.dar([self.volta[59]] * 5, pausado=True), [])
        self.assertEqual(self.dar(grid), [1])


if __name__ == "__main__":
    unittest.main()
