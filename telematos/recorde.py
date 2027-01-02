"""Grava a volta de um replay do GT7, como a do primeiro colocado do contra o relógio.

O jogo não deixa baixar os recordes, mas, ao passar o replay de um deles, manda a telemetria como se alguém estivesse
dirigindo. No replay da classificação o contador de voltas fica parado em zero, e a volta acaba em cima da linha, com o
tempo oficial na tela de carregamento: por isso o Separador, feito para quem dirige, não serve aqui.
"""
import math

import analise
import pistas
from telemetria import QUADROS, Separador

PERTO = 80          # metros entre o começo e o fim da volta
MINIMO, MAXIMO = 20_000, 1_800_000   # ms


class Recordista(Separador):
    def __init__(self, ao_completar):
        super().__init__(ao_completar)
        self.pronto = False
        self.linha = None        # em que amostra o contador de voltas andou

    def descartar(self):
        super().descartar()
        self.linha = None

    def _recomecar(self, p):
        self.rumo.clear()
        self.linha = None
        self.amostras, self.tempo, self.anterior = [], 0.0, None
        if p and not p.carregando:
            self.anterior = p
            self.forca = self._forcas(p) if p.mais else None
            self._guardar(p, 0.0)

    def receber(self, p):
        if self.pronto:
            return
        ant = self.anterior
        if ant is None or self.amostras is None:
            self._recomecar(p)
            return
        if p.id <= ant.id and ant.id - p.id < QUADROS:
            return
        if p.pausado:
            self.anterior = p
            return
        dt = (p.id - ant.id) / QUADROS
        if (p.carregando or p.carro != ant.carro or not 0 < p.id - ant.id <= self.FALHA_MAX
                or math.dist((p.x, p.z), (ant.x, ant.z)) > 20 + 200 * dt):
            # O replay acabou, recomeçou ou mudou de câmera para outro carro.
            self._tentar(ant.carro, p.ultima) or self._tentar(ant.carro, ant.ultima) or self._sem_tempo(ant.carro)
            self._recomecar(p)
            return
        if p.mais:
            self.forca = self._forcas(p)
        self.tempo += dt
        self.anterior = p
        if p.volta != ant.volta:
            self.linha = len(self.amostras)
        self._guardar(p, self.tempo)
        if p.ultima > 0 and p.ultima != ant.ultima:
            self._tentar(p.carro, p.ultima)
        if len(self.amostras) > 45 * 60 * QUADROS:
            del self.amostras[:10 * 60 * QUADROS]
            self.linha = None

    def parar(self):
        """Você desligou a gravação: aproveita a volta que estiver inteira."""
        ant = self.anterior
        if ant and self.amostras and not self.pronto:
            self._tentar(ant.carro, ant.ultima) or self._sem_tempo(ant.carro)

    def _tentar(self, carro, ms):
        """Os últimos `ms` gravados são uma volta inteira? Então é ela."""
        am = self.amostras
        if not am or not MINIMO <= ms <= MAXIMO:
            return False
        fim = self.linha if self.linha is not None and len(am) - self.linha <= self.ESPERA else len(am) - 1
        comeco = next((i for i in range(fim, -1, -1) if am[i][0] <= am[fim][0] - ms / 1000), None)
        if comeco is None:
            # Falta só o primeiro instante: o replay pode começar em cima da linha.
            if am[fim][0] < ms / 1000 - self.TOLERANCIA:
                return False
            comeco = 0
        return self._entregar(carro, am[comeco:fim + 1], ms)

    def _sem_tempo(self, carro):
        """O jogo não deu o tempo: procura quando o carro passou por último no ponto em que parou, na linha."""
        am = self.amostras
        if not am or am[-1][0] < MINIMO / 1000:
            return False
        fim = am[-1][1:3]
        saiu, melhor = False, None
        for i in range(len(am) - 1, -1, -1):
            d = math.dist(am[i][1:3], fim)
            if not saiu:
                saiu = d > 2 * PERTO
            elif d < PERTO:
                if melhor is None or d < melhor[0]:
                    melhor = d, i
            elif melhor:
                break
        if not melhor:
            return False
        volta = am[melhor[1]:]
        nome = pistas.reconhecer(analise.tracado(volta))
        if not nome or math.dist(pistas.linha(nome)[0], fim) > PERTO:
            return False         # parou no meio da volta, ou não dá para saber onde é a linha
        return self._entregar(carro, volta, round((volta[-1][0] - volta[0][0]) * 1000))

    def _entregar(self, carro, am, ms):
        if not MINIMO <= ms <= MAXIMO or len(am) < QUADROS * 5 or am[0][3] < 10:
            return False
        andou = sum(math.dist(a[1:3], b[1:3]) for a, b in zip(am, am[1:]))
        if math.dist(am[0][1:3], am[-1][1:3]) > PERTO or andou < 300:
            return False
        ajuste = ms / 1000 / (am[-1][0] - am[0][0])
        self.pronto = True
        self.ao_completar({"numero": 0, "carro": carro, "tempo_ms": ms, "largada": False, "valida": True,
                           "amostras": [((a[0] - am[0][0]) * ajuste,) + a[1:] for a in am]})
        return True
