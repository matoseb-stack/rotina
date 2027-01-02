"""Percebe quando o carro reaparece em outro ponto: volta reiniciada, no grid ou já na pista, ou só reposto no traçado."""
import math
from collections import deque

QUADROS = 60
PASSO = 10        # metros entre os pontos guardados do caminho
PERTO = 40        # metros: é o mesmo lugar
CURTO = 150       # metros: voltar menos que isto é ser reposto na pista depois de um erro


class Reinicio:
    def __init__(self):
        self.ult = None
        self._novo_caminho(None)
        self.pontos = []         # [x, z, quantas vezes recomeçou ali]

    def _novo_caminho(self, p):
        self.caminho = deque([(p.x, p.z)] if p else (), maxlen=3000)   # 30 km
        self.comeco = (p.x, p.z) if p else None
        self.menu = False        # passou por pausa, carregamento ou menu desde o último ponto

    def receber(self, p):
        """None: andou normalmente. 0: foi reposto ou voltou no tempo, e a volta continua. 1, 2...: reiniciou a volta,
        pela enésima vez neste ponto."""
        if p.pausado or p.carregando or not p.na_pista:
            self.menu = True
            return None
        ant, self.ult = self.ult, p
        if ant is None or p.carro != ant.carro:
            self._novo_caminho(p)
            self.pontos = []
            return None
        aqui = (p.x, p.z)
        andou = math.dist(aqui, (ant.x, ant.z))
        dt = 0 if self.menu else min(3, max(0, p.id - ant.id) / QUADROS)
        menu, self.menu = self.menu, False
        zerou = p.volta < ant.volta
        if andou <= 5 + 130 * dt and not zerou:
            if math.dist(aqui, self.caminho[-1]) >= PASSO:
                self.caminho.append(aqui)
            return None
        conhecido = next((q for q in self.pontos if math.dist(aqui, q[:2]) <= PERTO), None)
        no_comeco = math.dist(aqui, self.comeco) <= PERTO
        atras = next((i * PASSO for i, q in enumerate(reversed(self.caminho)) if math.dist(aqui, q) <= PERTO), None)
        if not (zerou or conhecido or no_comeco):
            # O F1 tem um botão que volta alguns segundos no tempo: a volta é a mesma.
            voltou_no_tempo = p.nome_carro is not None and p.id < ant.id
            if voltou_no_tempo or (atras is None and not menu) or (atras is not None and atras < CURTO):
                return 0
        if not conhecido:
            conhecido = [*aqui, 0]
            self.pontos = self.pontos[-9:] + [conhecido]
        conhecido[2] += 1
        self._novo_caminho(p)
        return conhecido[2]
