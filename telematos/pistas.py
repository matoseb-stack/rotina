"""Reconhece a pista do GT7 pelo formato do traçado: o jogo informa onde o carro está, mas não o nome da pista.

tracados.json.gz tem a linha de 130 das 133 pistas, um ponto a cada 20 metros, no sentido da volta e a partir da linha
de chegada. Vem do TRACE, de Ransh (github.com/ransh2014/gt7telemtrace), que a montou com o levantamento do GT7
Datalogger (github.com/jbhoorasingh/gt7-datalogger-track-data, domínio público, CC0) e as gravações do gt-telemetry
(github.com/zetetos/gt-telemetry). Em Suzuka East, Fuji Short e Rallycross de Barcelona a gravação não fechava
a volta, e o pedaço que faltava foi ligado em linha reta. Licenças em LICENCAS.txt.
"""
import gzip
import json
import math
import os
from functools import lru_cache
from itertools import accumulate

SOBRA = 0.06        # diferença aceita no comprimento
GRADE = 600         # metros a mais numa volta que começou no grid, antes da linha
MEDIA = 12.0        # distância média até a linha conhecida
LONGE = 30.0        # no máximo 3% dos pontos podem passar disto: uma saída de pista
PONTOS = 200        # quantos pontos da volta são conferidos


@lru_cache(maxsize=1)
def _dados():
    with gzip.open(os.path.join(os.path.dirname(os.path.realpath(__file__)), "tracados.json.gz")) as f:
        return json.load(f)


def nomes():
    return list(_dados())


def linha(nome):
    d = _dados()[nome]
    return list(zip(accumulate(d[::2]), accumulate(d[1::2])))


def _comprimento(p):
    return sum(map(math.dist, p, p[1:]))


def _no_trecho(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dz * dz
    f = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / n)) if n else 0.0
    return math.hypot(p[0] - a[0] - f * dx, p[1] - a[1] - f * dz)


def _encaixe(volta, pista):
    """Distância média da volta até a pista, ou None se não é esta pista neste sentido."""
    n, longe = len(pista), 0
    soma, k, andou = 0.0, None, 0
    pista = pista + pista[:1]
    for i, p in enumerate(volta):
        if k is None:
            candidatos = range(n)
        else:               # segue a pista para a frente, com folga
            candidatos = [(k + d) % n for d in range(-3, 3 * n // len(volta) + 12)]
        d, novo = min((_no_trecho(p, pista[j], pista[j + 1]), j) for j in candidatos)
        if k is not None:
            passo = (novo - k + n // 2) % n - n // 2
            andou += passo
        k = novo
        soma += min(d, 200.0)
        longe += d > LONGE
        if longe > 0.03 * len(volta):
            return None
    media = soma / len(volta)
    return media if media <= MEDIA and andou > 0.85 * n else None


def reconhecer(tracado, largada=False):
    """Nome da pista, como no catálogo, ou None. `tracado`: pontos (x, z) de uma volta inteira, em ordem."""
    if len(tracado) < 20:
        return None
    andou = _comprimento(tracado)
    volta = tracado[::max(1, len(tracado) // PONTOS)]
    achadas = []
    for nome in nomes():
        pista = linha(nome)
        tamanho = _comprimento(pista) + math.dist(pista[0], pista[-1])
        if not -SOBRA * tamanho <= andou - tamanho <= SOBRA * tamanho + (GRADE if largada else 0):
            continue
        if largada:         # o pedaço do grid até a linha não faz parte da volta
            corte = int(max(0.0, andou - tamanho) / andou * len(volta))
            teste = volta[corte:]
        else:
            teste = volta
        media = _encaixe(teste, pista)
        if media is not None:
            # Traçados quase iguais: decide quem tem a linha de chegada e o comprimento mais próximos.
            fim = math.dist(tracado[-1], pista[0])
            achadas.append((media + min(fim, 500) / 25 + abs(andou - tamanho) / tamanho * 100 * (not largada), nome))
    return min(achadas)[1] if achadas else None
