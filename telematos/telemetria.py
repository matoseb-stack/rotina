"""Recebe a telemetria do Gran Turismo 7 e separa as voltas completas.

Protocolo não oficial. Posições dos campos conferidas com github.com/Bornhall/gt7telemetry e
github.com/jbhoorasingh/gt7-datalogger.
"""
import math
import socket
import struct
import threading
import time
from collections import deque, namedtuple

PORTA_PS5 = 33739
PORTA_LOCAL = 33740
TAMANHO = 296         # o pacote básico; os outros formatos são ele com mais dados no fim
# Formatos, do mais completo para o mais simples. Versões antigas do jogo só conhecem os últimos.
FORMATOS = (b"C", b"~", b"B", b"A")
MAIOR = 368
SEGREDOS = {296: 0xDEADBEAF, 316: 0xDEADBEEF, 344: 0x55FABB4F, 368: 0xDEADBEEF}
MAGICO = 0x47375330
CHAVE = b"Simulator Interface Packet GT7 ver 0.0"[:32]
QUADROS = 60  # pacotes por segundo

Pacote = namedtuple("Pacote", "id x y z rpm combustivel vel volta ultima na_pista pausado carregando "
                              "marcha acel freio carro total agua oleo pneus invalida nome_pista nome_carro mais",
                    defaults=(False, None, None, None))
# O que nem todo jogo ou formato informa. Rodas na ordem: dianteiras e traseiras, esquerda antes da direita.
Mais = namedtuple("Mais", "y vx vz turbo oleo_bar tanque altura deslize suspensao embreagem marchas sugerida vmax "
                          "luz auxilios posicao carros hora volante abs tc torque fora categoria pneus freios",
                  defaults=(None,) * 26)
TCS, ASM, LUZ, FREIO_MAO = 1, 2, 4, 8   # bits de `auxilios`. LUZ: a luz de troca de marcha está piscando
# Medidas guardadas em cada ponto da volta, quando existem (ver Separador._medidas).
MEDIDAS = ("gl", "gx", "volante", "abs", "tc", "desl_d", "desl_t", "susp_d", "susp_t", "turbo", "pneu_d", "pneu_t",
           "fora", "aux", "sug", "alt")


# ---------- Salsa20 ----------

def _bloco(chave, nonce, contador):
    k = struct.unpack("<8I", chave)
    n = struct.unpack("<2I", nonce)
    e = (0x61707865, k[0], k[1], k[2], k[3], 0x3320646E, n[0], n[1],
         contador & 0xFFFFFFFF, contador >> 32, 0x79622D32, k[4], k[5], k[6], k[7], 0x6B206574)
    x = list(e)
    m = 0xFFFFFFFF
    passos = ((0, 4, 8, 12), (5, 9, 13, 1), (10, 14, 2, 6), (15, 3, 7, 11),
              (0, 1, 2, 3), (5, 6, 7, 4), (10, 11, 8, 9), (15, 12, 13, 14))
    for _ in range(10):
        for a, b, c, d in passos:
            t = (x[a] + x[d]) & m
            x[b] ^= ((t << 7) | (t >> 25)) & m
            t = (x[b] + x[a]) & m
            x[c] ^= ((t << 9) | (t >> 23)) & m
            t = (x[c] + x[b]) & m
            x[d] ^= ((t << 13) | (t >> 19)) & m
            t = (x[d] + x[c]) & m
            x[a] ^= ((t << 18) | (t >> 14)) & m
    return struct.pack("<16I", *((a + b) & m for a, b in zip(x, e)))


def salsa20(dados, chave, nonce, blocos=None):
    """Cifra ou decifra. Com `blocos`, processa só esses blocos de 64 bytes (o resto fica como está)."""
    saida = bytearray(dados)
    for i in blocos if blocos is not None else range((len(dados) + 63) // 64):
        parte = dados[i * 64:i * 64 + 64]
        fluxo = _bloco(chave, nonce, i)[:len(parte)]
        saida[i * 64:i * 64 + 64] = (int.from_bytes(parte, "little")
                                     ^ int.from_bytes(fluxo, "little")).to_bytes(len(parte), "little")
    return bytes(saida)


def nonce_do_pacote(dados):
    iv1 = int.from_bytes(dados[0x40:0x44], "little")
    return struct.pack("<2I", iv1 ^ SEGREDOS.get(len(dados), 0xDEADBEEF), iv1)


def decifrar(dados):
    """Devolve o pacote decifrado, ou None se não for telemetria do GT7."""
    if len(dados) < TAMANHO:
        return None
    claro = salsa20(dados[:MAIOR], CHAVE, nonce_do_pacote(dados))
    return claro if int.from_bytes(claro[:4], "little") == MAGICO else None


def ler(d):
    x, y, z = struct.unpack_from("<3f", d, 0x04)
    rpm, = struct.unpack_from("<f", d, 0x3C)
    combustivel, = struct.unpack_from("<f", d, 0x44)
    vel, = struct.unpack_from("<f", d, 0x4C)
    agua, oleo = struct.unpack_from("<2f", d, 0x58)
    pneus = struct.unpack_from("<4f", d, 0x60)
    ident, volta, total = struct.unpack_from("<i2h", d, 0x70)
    ultima, = struct.unpack_from("<i", d, 0x7C)
    sinais = d[0x8E]
    carro, = struct.unpack_from("<i", d, 0x124)
    return Pacote(ident, x, y, z, rpm, combustivel, vel, volta, ultima,
                  bool(sinais & 1), bool(sinais & 2), bool(sinais & 4),
                  d[0x90] & 15, d[0x91] / 2.55, d[0x92] / 2.55, carro, total, agua, oleo, pneus, mais=_ler_mais(d, y, vel))


def _ler_mais(d, y, vel):
    vx, _, vz = struct.unpack_from("<3f", d, 0x10)
    altura, = struct.unpack_from("<f", d, 0x38)
    tanque, = struct.unpack_from("<f", d, 0x48)
    turbo, oleo_bar = struct.unpack_from("<2f", d, 0x50)
    hora, posicao, carros, luz, _, vmax, sinais = struct.unpack_from("<i2h2HhH", d, 0x80)
    rodas = struct.unpack_from("<12f", d, 0xA4)     # rotação, raio e suspensão
    embreagem, = struct.unpack_from("<f", d, 0xF4)
    auxilios = (TCS * bool(sinais & 0x800) | ASM * bool(sinais & 0x400) | LUZ * bool(sinais & 0x20)
                | FREIO_MAO * bool(sinais & 0x40))
    deslize = tuple(abs(rodas[i]) * rodas[i + 4] / vel - 1 for i in range(4)) if vel > 5 else (0.0,) * 4
    sugerida = d[0x90] >> 4
    saida = {"y": y, "vx": vx, "vz": vz, "turbo": turbo - 1, "oleo_bar": oleo_bar, "tanque": tanque, "altura": altura,
             "deslize": deslize, "suspensao": rodas[8:], "embreagem": embreagem,
             "marchas": tuple(m for m in struct.unpack_from("<8f", d, 0x104) if m > 0),
             "sugerida": sugerida if 0 < sugerida < 15 else 0, "vmax": vmax, "luz": luz, "auxilios": auxilios,
             "posicao": posicao, "carros": carros, "hora": hora, "pneus": struct.unpack_from("<4f", d, 0x60)}
    if len(d) >= 316:
        volante, = struct.unpack_from("<f", d, 0x128)
        saida["volante"] = -math.degrees(volante)   # o jogo manda positivo para a esquerda
    if len(d) >= 344:
        # Pedal que o piloto deu menos o que o carro usou: o que o ABS e o controle de tração tiraram.
        saida.update(tc=max(0, d[0x91] - d[0x13C]) / 2.55, abs=max(0, d[0x92] - d[0x13D]) / 2.55,
                     torque=struct.unpack_from("<f", d, 0x154)[0])
    if len(d) >= 368:
        saida.update(fora=sum(c in b"DGS" for c in d[0x158:0x15C]),
                     categoria=d[0x16C:0x170].split(b"\0")[0].decode("ascii", "ignore"))
    return Mais(**saida)


# ---------- separação das voltas ----------

class Separador:
    """Recebe pacotes em ordem e chama `ao_completar(volta)` a cada volta inteira e confiável."""

    FALHA_MAX = QUADROS // 2  # perda de mais de meio segundo estraga a volta
    ESPERA = 30               # pacotes de espera pelo tempo oficial da volta
    TOLERANCIA = 0.5          # diferença aceita entre o tempo medido e o oficial (s)
    PERTO = 80                # metros entre o começo e o fim de uma volta inteira
    GUARDAR = 45 * 60 * QUADROS

    def __init__(self, ao_completar):
        self.ao_completar = ao_completar
        self.anterior = None
        self.amostras = None     # None: esperando uma volta começar
        self.tempo = 0.0
        self.solta = False       # a gravação não começou na linha: no grid, num reinício ou no meio da pista
        self.valida = True
        self.pendente = None
        self.rumo = deque(maxlen=7)
        self.forca = None        # (lateral, longitudinal) em G, para a página

    def descartar(self):
        self.anterior = self.amostras = self.pendente = None
        self.rumo.clear()
        self.forca = None

    def receber(self, p):
        ant = self.anterior
        if ant and p.id <= ant.id:
            if ant.id - p.id < QUADROS:
                return           # pacote repetido ou fora de ordem
            self.descartar()     # o jogo reiniciou a contagem
            ant = None
        if p.carregando or not p.na_pista:
            # A última volta da corrida pode terminar junto com a saída da pista.
            self._fechar_pendente(p)
            self.descartar()
            return
        self._fechar_pendente(p)
        self.anterior = p
        if p.mais:
            self.forca = self._forcas(p)
        if ant is None or p.volta < ant.volta:
            self._comecar_solta(p)
            return
        dt = (p.id - ant.id) / QUADROS
        if p.id - ant.id > self.FALHA_MAX and not ant.pausado or math.dist((p.x, p.z), (ant.x, ant.z)) > 20 + 200 * min(dt, 0.5):
            # Perdeu pacotes, ou o carro reapareceu em outro ponto: o que veio antes não faz parte da mesma volta.
            self.amostras = None
            self.rumo.clear()
        if p.carro != ant.carro or p.volta > ant.volta + 1:
            self.amostras = self.pendente = None
        if p.pausado or ant.pausado:
            if p.volta != ant.volta:
                self.amostras = None
            return
        # Depois de um reinício, o contador do jogo pode não andar na linha: o tempo novo mostra que a volta acabou.
        sem_contar = self.solta and self.amostras and p.volta == ant.volta >= 1 and p.ultima > 0 and p.ultima != ant.ultima
        if p.volta == ant.volta + 1 or sem_contar:
            if self.amostras:
                self._guardar(p, self.tempo + dt)
                self.pendente = {"numero": ant.volta, "carro": p.carro, "amostras": self.amostras, "solta": self.solta,
                                 "tempo": self.tempo + dt, "ultima_antes": ant.ultima, "limite": p.id + self.ESPERA,
                                 "valida": self.valida, "nome_pista": p.nome_pista, "nome_carro": p.nome_carro}
            self.amostras, self.tempo, self.valida, self.solta = [], 0.0, not p.invalida, bool(sem_contar)
            self._guardar(p, 0.0)
        elif self.amostras is not None:
            self.tempo += dt
            self.valida = self.valida and not p.invalida
            self._guardar(p, self.tempo)
            if self.solta and len(self.amostras) > self.GUARDAR:
                del self.amostras[:self.GUARDAR // 4]
        else:
            self._comecar_solta(p)

    def _comecar_solta(self, p):
        """Começa a gravar de onde o carro está: no grid, num reinício já na pista ou no meio da volta.

        O tempo oficial diz depois se há uma volta inteira aí (ver _recortar); se não houver, nada é salvo."""
        self.amostras = None
        if not p.pausado:
            self.amostras, self.tempo, self.valida, self.solta = [], 0.0, not p.invalida, True
            self._guardar(p, 0.0)

    def _recortar(self, v, oficial):
        """Os últimos `oficial` segundos, se forem uma volta inteira; senão, None."""
        amostras, sobra = v["amostras"], v["tempo"] - oficial
        if sobra < -self.TOLERANCIA:
            return None
        if sobra > 0:
            # Do último ponto antes de o cronômetro andar em diante.
            corte = next((i for i in range(len(amostras) - 1, -1, -1) if amostras[i][0] <= sobra), 0)
            amostras = [(a[0] - amostras[corte][0],) + a[1:] for a in amostras[corte:]]
        a, b = amostras[0], amostras[-1]
        if a[3] < 10:            # parado: só a primeira volta começa assim, no grid
            return amostras if v["numero"] == 1 else None
        return amostras if math.dist(a[1:3], b[1:3]) <= self.PERTO else None

    def _guardar(self, p, t):
        self.amostras.append((t, p.x, p.z, p.vel * 3.6, p.acel, p.freio, p.marcha, p.rpm, p.combustivel, self._medidas(p)))

    def _forcas(self, p):
        """Forças em G pela mudança da velocidade num décimo de segundo. Lateral: + para a direita (a força centrípeta
        da curva). Longitudinal: + acelerando, − freando."""
        vx, vz = p.mais.vx, p.mais.vz
        self.rumo.append((p.id, vx, vz))
        antes, ax, az = self.rumo[0]
        dt, v, va = (p.id - antes) / QUADROS, math.hypot(vx, vz), math.hypot(ax, az)
        if p.pausado or not 0.04 < dt < 0.3 or min(v, va) < 3:
            return 0.0, 0.0
        giro = math.atan2(ax * vz - az * vx, ax * vx + az * vz)
        lateral, longe = v * giro / dt / 9.81, (v - va) / dt / 9.81
        # Batida ou carro reposto na pista, não pneu.
        return (lateral, longe) if abs(lateral) < 8 and abs(longe) < 8 else (0.0, 0.0)

    def _medidas(self, p):
        """Na ordem de MEDIDAS; None no que este jogo não informa."""
        m = p.mais
        if not m:
            return None

        def eixo(rodas, conta, escala=1):
            return (None, None) if rodas is None else (conta(rodas[:2]) * escala, conta(rodas[2:]) * escala)

        def media(r):
            return sum(r) / 2

        return (*self.forca, m.volante, m.abs, m.tc, *eixo(m.deslize, lambda r: max(r, key=abs), 100),
                *eixo(m.suspensao, media, 1000), m.turbo, *eixo(m.pneus, media), m.fora, m.auxilios, m.sugerida, m.y)

    def _fechar_pendente(self, p):
        v = self.pendente
        if not v:
            return
        saindo = p.carregando or not p.na_pista
        if p.ultima == v["ultima_antes"] and p.id < v["limite"] and not saindo:
            return               # o tempo oficial ainda não chegou
        self.pendente = None
        oficial = p.ultima / 1000
        if v["numero"] < 1 or oficial <= 0:
            return
        amostras = v["amostras"]
        if v["solta"]:
            amostras = None if p.ultima == v["ultima_antes"] else self._recortar(v, oficial)
            if not amostras:
                return
            v = {**v, "tempo": oficial}
        sobra = v["tempo"] - oficial
        largada = amostras[0][3] < 10  # começou parado, não lançado
        if abs(sobra) > self.TOLERANCIA:
            return
        if len(amostras) < QUADROS * 5:
            return
        ajuste = oficial / amostras[-1][0]
        self.ao_completar({"numero": v["numero"], "carro": v["carro"], "tempo_ms": p.ultima, "largada": largada,
                           "valida": v["valida"], "nome_pista": v["nome_pista"], "nome_carro": v["nome_carro"],
                           "amostras": [(a[0] * ajuste,) + a[1:] for a in amostras]})


# ---------- rede ----------

class Receptor(threading.Thread):
    """Pede a telemetria ao PS5 uma vez por segundo e entrega os pacotes ao separador."""
    TENTATIVAS = 3

    def __init__(self, separador, porta_ps5=PORTA_PS5, porta_local=PORTA_LOCAL):
        super().__init__(daemon=True)
        self.separador = separador
        self.porta_ps5 = porta_ps5
        self.ip = None
        self.erro = None
        self.atual = None
        self.recebido_em = 0.0
        self.pausado = False     # não pede nem aceita telemetria
        self.formato = 0         # qual de FORMATOS está sendo pedido
        self.parar = threading.Event()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.5)
        try:
            self.sock.bind(("0.0.0.0", porta_local))
        except OSError:
            self.sock.close()
            raise

    def recebendo(self):
        return not self.pausado and time.monotonic() - self.recebido_em < 3

    def run(self):
        proximo = 0.0
        ip, pedidos = None, 0    # pedidos sem resposta neste formato
        while not self.parar.is_set():
            alvo = None if self.pausado else self.ip
            if ip != alvo:
                ip, proximo = alvo, 0.0
                self.formato = pedidos = 0
                self.separador.descartar()
            agora = time.monotonic()
            if ip and agora >= proximo:
                proximo = agora + 1
                if pedidos >= self.TENTATIVAS:   # não respondeu: pode ser uma versão antiga do jogo
                    self.formato, pedidos = (self.formato + 1) % len(FORMATOS), 0
                pedidos += 1
                try:
                    self.sock.sendto(FORMATOS[self.formato], (ip, self.porta_ps5))
                    self.erro = None
                except OSError as e:
                    self.erro = f"Não consegui falar com {ip}: {e.strerror or e}"
            try:
                dados, origem = self.sock.recvfrom(4096)
            except OSError:  # inclui o tempo esgotado
                continue
            if origem[0] != ip:
                continue
            claro = decifrar(dados)
            if claro:
                pedidos = -60    # este formato funciona: não troca numa pausa curta
                self.atual = ler(claro)
                self.recebido_em = time.monotonic()
                self.separador.receber(self.atual)
        self.sock.close()
