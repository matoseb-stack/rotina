"""Piloto de mentira: gera pacotes iguais aos do GT7, para a demonstração e os testes."""
import math
import random
import struct

from telemetria import CHAVE, MAGICO, MAIOR, QUADROS, nonce_do_pacote, salsa20

CARRO = 3462


def _circuito(semente=0):
    """Pontos a cada 2 metros de um circuito fechado de uns 3,5 km."""
    fino = []
    for i in range(20000):
        a = 2 * math.pi * i / 20000
        r = 430 + 120 * math.sin(2 * a + semente) + 75 * math.sin(3 * a + 1) + 38 * math.cos(7 * a + semente)
        fino.append((r * math.cos(a) * 1.25, r * math.sin(a)))
    fino.append(fino[0])
    pontos, falta = [fino[0]], 2.0
    for (x0, z0), (x1, z1) in zip(fino, fino[1:]):
        d = math.hypot(x1 - x0, z1 - z0)
        if d >= falta:
            f = falta / d
            pontos.append((x0 + (x1 - x0) * f, z0 + (z1 - z0) * f))
            falta += 2.0
        falta -= d
    return pontos


class Piloto:
    def __init__(self, semente=0, sentido=1, sorte=1, carro=CARRO, total=0):
        self.pista = _circuito(semente)[::sentido]
        self.sorte = random.Random(sorte)
        self.carro = carro
        self.total = total
        self.id = 1000
        self.ultima = -1
        self.combustivel = 60.0
        self.antes = None        # (x, z) do pacote anterior

    def _velocidades(self):
        """Velocidade em cada ponto: limite da curva, com freada e retomada possíveis."""
        p, n = self.pista, len(self.pista)
        mao = [self.sorte.uniform(0.90, 1.0) for _ in range(n // 120 + 1)]  # acerto em cada trecho
        v = []
        for i in range(n):
            (ax, az), (bx, bz), (cx, cz) = p[i - 8], p[i], p[(i + 8) % n]
            giro = abs(math.atan2(cz - bz, cx - bx) - math.atan2(bz - az, bx - ax))
            giro = min(giro, 2 * math.pi - giro)
            v.append(min(75.0, math.sqrt(14 * 16 / max(giro, 1e-4))) * mao[i // 120])
        for _ in range(2):
            for i in range(n):
                v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * 6 * 2))
            for i in range(n - 1, -1, -1):
                v[i] = min(v[i], math.sqrt(v[(i + 1) % n] ** 2 + 2 * 13 * 2))
        return v

    def volta(self, numero, grid=0.0):
        """Gera os pacotes claros de uma volta. `grid`: segundos parado antes de largar."""
        v, n = self._velocidades(), len(self.pista)
        for _ in range(int(grid * QUADROS)):
            yield self.pacote(*self.pista[0], 0, numero)
        s, atual, t = 0.0, (1.0 if grid else v[0]), 0
        while True:
            i = int(s / 2)
            alvo = v[min(i, n - 1)]
            nova = min(alvo, atual + 6 / QUADROS)
            acel, freio = (100, 0) if nova > atual else (0, min(100, (atual - nova) * QUADROS * 7))
            if abs(nova - atual) < 0.005:
                acel, freio = 45, 0
            atual = max(nova, 3.0)
            s += atual / QUADROS
            t += 1
            if s >= (n - 1) * 2:
                self.ultima = round(t * 1000 / QUADROS)
                yield self.pacote(*self.pista[-1], atual, numero + 1, acel, freio)
                return
            f = s / 2 - int(s / 2)
            (ax, az), (bx, bz) = self.pista[int(s / 2)], self.pista[int(s / 2) + 1]
            self.combustivel = max(0.0, self.combustivel - acel * 4e-6)
            yield self.pacote(ax + (bx - ax) * f, az + (bz - az) * f, atual, numero, acel, freio)

    def pacote(self, x, z, vel, volta, acel=0, freio=0, sinais=1):
        self.id += 1
        marcha = min(6, 1 + int(vel / 13))
        d = bytearray(MAIOR)
        alto = 12 * math.sin(x / 300)
        struct.pack_into("<I3f", d, 0, MAGICO, x, alto, z)
        ax, az = self.antes or (x, z)
        self.antes = x, z
        dx, dz = x - ax, z - az
        passo = math.hypot(dx, dz)
        if 0 < passo < 5:
            struct.pack_into("<3f", d, 0x10, dx / passo * vel, 0, dz / passo * vel)
        struct.pack_into("<f", d, 0x3C, 2500 + 5500 * ((vel / 13) % 1))
        struct.pack_into("<f", d, 0x44, self.combustivel)
        struct.pack_into("<f", d, 0x48, 100)
        struct.pack_into("<f", d, 0x4C, vel)
        struct.pack_into("<2f", d, 0x50, 1 + acel / 125, 5.2)
        struct.pack_into("<6f", d, 0x58, 85, 95, 75, 75, 72, 72)
        struct.pack_into("<i2h", d, 0x70, self.id, volta, self.total)
        struct.pack_into("<i", d, 0x7C, self.ultima)
        luz = marcha == 6 and vel > 74
        struct.pack_into("<i2h2HhH", d, 0x80, 43_200_000 + self.id * 16, -1, -1, 7600, 8000, 290, sinais | luz << 5)
        d[0x90] = marcha | 15 << 4
        # Pisando fundo no freio a roda da frente gira mais devagar; saindo devagar com tudo, a de trás, mais depressa.
        frente, tras = (0.86 if freio > 88 else 0.97 if freio else 1), (1.14 if acel > 90 and vel < 24 else 1.02 if acel else 1)
        struct.pack_into("<12f", d, 0xA4, *(vel * k / 0.33 for k in (frente, frente, tras, tras)), *(0.33,) * 4,
                         *(0.1 + freio / 8000,) * 2, *(0.1 + acel / 8000,) * 2)
        struct.pack_into("<8f", d, 0x104, 3.2, 2.2, 1.65, 1.3, 1.05, 0.88, 0, 0)
        d[0x91], d[0x92] = round(acel * 2.55), round(freio * 2.55)
        struct.pack_into("<i", d, 0x124, self.carro)
        d[0x13C], d[0x13D] = d[0x91], min(d[0x92], 210)
        d[0x158:0x15C] = b"TTTT"
        d[0x16C:0x170] = b"GR3\0"
        return bytes(d)


def cifrar(claro, iv=0x12345678):
    """Cifra como o PS5: o valor inicial viaja aberto dentro do pacote."""
    base = bytearray(len(claro))
    base[0x40:0x44] = iv.to_bytes(4, "little")
    saida = bytearray(salsa20(claro, CHAVE, nonce_do_pacote(base)))
    saida[0x40:0x44] = iv.to_bytes(4, "little")
    return bytes(saida)
