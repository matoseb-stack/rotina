"""Recebe a telemetria dos jogos de F1 (formatos UDP de 2023 a 2026).

Diferente do GT7, o jogo envia sozinho, para o IP configurado nele, e inclui todos os carros da pista.
Campos conferidos com os projetos f1-23-udp a f1-26-udp, de github.com/MacManley.
"""
import socket
import struct
import threading
import time
from collections import namedtuple

from telemetria import QUADROS, Mais, Pacote

PORTA = 20777
CABECALHO = struct.Struct("<HBBBBBQfIIBB")
MOVIMENTO, SESSAO, VOLTAS, PARTICIPANTES, CARRO, SITUACAO, MAIS_MOVIMENTO, RELOGIO = 0, 1, 2, 4, 6, 7, 13, 14
ESTAVEL = 1.5        # segundos numa posição para valer: lado a lado ela oscila
CORRENDO, TERMINOU = 2, 3

# Tamanho de cada carro em cada tipo de pacote, por ano do formato.
Formato = namedtuple("Formato", "carros movimento volta distancia participante nome carro situacao corridas")
FORMATOS = {
    2023: Formato(22, 60, 50, 18, 58, 7, 60, 55, (10, 11, 12)),
    2024: Formato(22, 60, 57, 20, 60, 7, 60, 55, (15, 16, 17)),
    2025: Formato(22, 60, 57, 20, 57, 7, 60, 55, (15, 16, 17)),
    2026: Formato(24, 54, 57, 20, 60, 10, 59, 59, (15, 16, 17)),
}
PISTAS = {
    0: "Melbourne", 2: "Xangai", 3: "Bahrein", 4: "Barcelona", 5: "Mônaco", 6: "Montreal", 7: "Silverstone",
    9: "Hungaroring", 10: "Spa", 11: "Monza", 12: "Singapura", 13: "Suzuka", 14: "Abu Dhabi", 15: "Austin",
    16: "Interlagos", 17: "Áustria", 19: "México", 20: "Baku", 26: "Zandvoort", 27: "Ímola", 28: "Portimão",
    29: "Jidá", 30: "Miami", 31: "Las Vegas", 32: "Catar", 39: "Silverstone invertida", 40: "Áustria invertida",
    41: "Zandvoort invertida"}

PNEUS = {16: "Macio", 17: "Médio", 18: "Duro", 7: "Intermediário", 8: "Chuva"}

Volta = namedtuple("Volta", "ultima frente_s lider_s posicao numero box invalida motorista resultado")


def ler_volta(d, fmt, i):
    o = CABECALHO.size + i * fmt.volta
    ultima, = struct.unpack_from("<I", d, o)
    if fmt.distancia == 18:  # 2023: sem a parte dos minutos
        frente, lider = struct.unpack_from("<2H", d, o + 14)
        mf = ml = 0
    else:
        frente, mf, lider, ml = struct.unpack_from("<HBHB", d, o + 14)
    b = o + fmt.distancia + 12
    return Volta(ultima, mf * 60 + frente / 1000, ml * 60 + lider / 1000,
                 d[b], d[b + 1], d[b + 2], bool(d[b + 5]), d[b + 12], d[b + 13])


class Fantasma:
    """Grava a volta do rival no Contra o Relógio. Ele larga junto com você a cada volta."""

    def __init__(self, ao_completar):
        self.ao_completar = ao_completar
        self.oficial = 0         # tempo que o jogo informa para a volta dele
        self.feita = None
        self.meu, self.amostras = None, None

    def receber(self, meu_ms, comprimento, distancia, amostra, resto):
        antes, self.meu = self.meu, meu_ms
        if antes is None or meu_ms < antes:     # começou outra volta
            self.amostras = [] if meu_ms < 200 else None
        am = self.amostras
        if am is None or comprimento < 500 or self.feita == (self.oficial or True):
            return
        t = meu_ms / 1000
        if am and t <= am[-1][0]:
            return
        if distancia < 0 or not (amostra[0] or amostra[1]) or t - (am[-1][0] if am else 0) > 0.5 or (
                not am and distancia > 100):
            self.amostras = None
            return
        fim = bool(am) and (distancia < self.longe - comprimento / 2 or distancia >= comprimento - 1)
        self.longe = distancia
        am.append((t,) + amostra + (0.0,))
        if not fim:
            return
        self.amostras = None
        tempo = self.oficial / 1000 if abs(self.oficial / 1000 - t) < 0.5 else t
        self.feita = self.oficial or True
        self.ao_completar({**resto, "numero": 0, "tempo_ms": round(tempo * 1000), "largada": False,
                           "amostras": [(a[0] * tempo / t,) + a[1:] for a in am]})


class TradutorF1:
    """Junta os pacotes de cada instante num `Pacote` igual ao do GT7 e acompanha os adversários."""

    def __init__(self, ao_pacote, ao_placar, ao_trocar_sessao, ao_rival=None):
        self.ao_rival = ao_rival
        self.ao_pacote, self.ao_placar, self.ao_trocar = ao_pacote, ao_placar, ao_trocar_sessao
        self.sessao = None
        self._limpar()

    def _limpar(self):
        self.quadro, self.partes = None, {}
        self.total, self.corrida, self.pausado, self.assistindo = 0, False, False, False
        self.pista, self.comprimento = None, 0
        self.fantasma = Fantasma(self.ao_rival) if self.ao_rival else None
        self.formula = 0
        self.nomes = {}
        self.vivo, self.proximo_vivo = [], 0.0   # todos os carros, para a página
        self.pneus, self.feitas, self.trechos = {}, {}, {}
        self.combustivel, self.tanque = 0.0, None
        self.deslize = None
        self.antes = None             # posições no último placar entregue
        self.posicao, self.desde = None, 0.0
        self.proximo = 0.0
        self.final = None

    def receber(self, d):
        """Devolve o Pacote quando o instante fica completo; senão, None."""
        if len(d) < CABECALHO.size:
            return None
        formato, ano, _, _, _, tipo, sessao, tempo, quadro, _, eu, _ = CABECALHO.unpack_from(d)
        fmt = FORMATOS.get(formato)
        if not fmt or eu >= fmt.carros:
            return None
        if sessao != self.sessao:
            self.sessao = sessao
            self._limpar()
            self.ao_trocar()
        tamanho = {MOVIMENTO: fmt.movimento, VOLTAS: fmt.volta, CARRO: fmt.carro, SITUACAO: fmt.situacao}.get(tipo)
        if tamanho and len(d) < CABECALHO.size + tamanho * fmt.carros:
            return None
        o = CABECALHO.size + eu * (tamanho or 0)
        if tipo == SESSAO and len(d) >= CABECALHO.size + 16:
            o = CABECALHO.size
            self.corrida = d[o + 6] in fmt.corridas
            self.total = d[o + 3] if self.corrida else 0
            self.pista = PISTAS.get(struct.unpack_from("<b", d, o + 7)[0])
            self.comprimento, = struct.unpack_from("<H", d, o + 4)
            self.formula = d[o + 8]
            self.pausado, self.assistindo = bool(d[o + 14]), bool(d[o + 15])
        elif tipo == PARTICIPANTES and len(d) >= CABECALHO.size + 1 + fmt.participante * fmt.carros:
            tam = fmt.participante - fmt.nome - {2023: 3, 2024: 5}.get(formato, 18)
            for i in range(min(fmt.carros, d[CABECALHO.size])):
                o = CABECALHO.size + 1 + i * fmt.participante + fmt.nome
                nome = d[o:o + tam].split(b"\0")[0].decode("utf-8", "ignore").strip()
                self.nomes[i] = None if not nome or nome.lower().startswith("player") else nome.title()
        elif tipo == RELOGIO and self.fantasma:
            tam = 25 if formato == 2026 else 24     # melhor da sessão, seu recorde e rival, nesta ordem
            if len(d) >= CABECALHO.size + 3 * tam:
                self.fantasma.oficial, = struct.unpack_from("<I", d, CABECALHO.size + 3 * tam - 22)
        elif tipo == SITUACAO:
            self.combustivel, self.tanque = struct.unpack_from("<2f", d, o + 5)
            for i in range(fmt.carros):
                o = CABECALHO.size + i * fmt.situacao
                self.pneus[i] = PNEUS.get(d[o + 26]), d[o + 27]
        elif tipo == MAIS_MOVIMENTO and len(d) >= CABECALHO.size + 80:
            r = struct.unpack_from("<4f", d, CABECALHO.size + 64)
            self.deslize = r[2:] + r[:2]     # o F1 começa pelas rodas de trás
        elif tipo in (MOVIMENTO, VOLTAS, CARRO):
            if quadro != self.quadro:
                self.quadro, self.partes = quadro, {}
            self.partes[tipo] = d
            if len(self.partes) == 3 and not self.assistindo:
                return self._completo(fmt, formato, ano, tempo, eu)
        return None

    def _completo(self, fmt, formato, ano, tempo, eu):
        m, c, v = self.partes[MOVIMENTO], self.partes[CARRO], self.partes[VOLTAS]
        self.partes = {}
        x, y, z = struct.unpack_from("<3f", m, CABECALHO.size + eu * fmt.movimento)
        o = CABECALHO.size + eu * fmt.carro
        vel, acel, _, freio, _, marcha, rpm = struct.unpack_from("<HfffBbH", c, o)
        pneus = tuple(c[o + 34:o + 38])
        vx, _, vz = struct.unpack_from("<3f", m, CABECALHO.size + eu * fmt.movimento + 12)
        freios = struct.unpack_from("<4H", c, o + 22)
        # Superfícies de 3 a 7: pedra, brita, lama, areia e grama.
        fora = sum(3 <= t <= 7 for t in c[o + fmt.carro - 4:o + fmt.carro])
        mais = Mais(y=y, vx=vx, vz=vz, tanque=self.tanque, deslize=self.deslize, fora=fora,
                    pneus=pneus[2:] + pneus[:2], freios=freios[2:] + freios[:2])
        minha = ler_volta(v, fmt, eu)
        numero = minha.numero
        if minha.resultado == CORRENDO:
            self.final = (numero, minha.ultima)
        elif minha.resultado == TERMINOU and self.final == (numero, minha.ultima):
            return None              # cruzou a linha, mas o tempo da última volta ainda não chegou
        elif minha.resultado == TERMINOU and self.final and self.final[0] == numero:
            numero += 1              # bandeirada: o jogo não abre uma volta nova
        p = Pacote(round(tempo * QUADROS), x, y, z, rpm, self.combustivel, vel / 3.6, numero, minha.ultima,
                   minha.motorista != 0 and minha.resultado in (CORRENDO, TERMINOU), self.pausado, False,
                   max(0, marcha), acel * 100, freio * 100, 1_000_000 + (ano or formato % 100) * 100 + self.formula,
                   self.total, 0, 0, pneus, minha.invalida, self.pista,
                   f"F{2 if self.formula == 2 else 1} {ano or formato % 100}", mais)
        self.ao_pacote(p)
        rival = v[CABECALHO.size + fmt.carros * fmt.volta + 1] if len(v) > CABECALHO.size + fmt.carros * fmt.volta + 1 else 255
        if self.fantasma and rival < fmt.carros and rival != eu and not self.corrida and not self.pausado:
            self._rival(fmt, m, c, v, eu, rival, p)
        if not self.pausado and tempo >= self.proximo_vivo:
            self.proximo_vivo = tempo + 0.5
            self._ao_vivo(fmt, m, v, eu)
        if self.corrida and minha.resultado == CORRENDO and not self.pausado and tempo >= self.proximo:
            self._placar(fmt, v, eu, minha, tempo)
        return p

    def _ao_vivo(self, fmt, m, v, eu):
        carros = []
        for i in range(fmt.carros):
            w = ler_volta(v, fmt, i)
            if w.posicao < 1 or w.resultado < CORRENDO:
                continue
            feitas = self.feitas.setdefault(i, [])
            if w.ultima and (not feitas or feitas[-1] != [w.numero - 1, w.ultima]) and w.numero > 1:
                if feitas and feitas[-1][0] == w.numero - 1:
                    feitas[-1][1] = w.ultima     # o tempo oficial chega um pouco depois da virada
                else:
                    feitas.append([w.numero - 1, w.ultima])
            pneu, idade = self.pneus.get(i, (None, 0))
            trechos = self.trechos.setdefault(i, [])
            if not trechos or trechos[-1]["pneu"] != pneu or idade < trechos[-1]["idade"]:
                trechos.append({"pneu": pneu, "de": w.numero, "idade": idade})
            trechos[-1].update(ate=w.numero, idade=idade)
            x, _, z = struct.unpack_from("<3f", m, CABECALHO.size + i * fmt.movimento)
            distancia, = struct.unpack_from("<f", v, CABECALHO.size + i * fmt.volta + fmt.distancia)
            carros.append({"eu": i == eu, "pos": w.posicao, "nome": self.nomes.get(i) or ("Você" if i == eu else f"Carro {i + 1}"),
                           "x": round(x, 1), "z": round(z, 1),
                           "onde": round(distancia / self.comprimento % 1, 4) if self.comprimento else None,
                           "volta": w.numero, "ultima": w.ultima, "melhor": min((t for _, t in feitas), default=0),
                           "lider_s": w.lider_s, "frente_s": w.frente_s, "box": bool(w.box), "pneu": pneu, "idade": idade,
                           "voltas": [list(f) for f in feitas], "trechos": [dict(t) for t in trechos]})
        self.vivo = sorted(carros, key=lambda c: c["pos"])

    def _rival(self, fmt, m, c, v, eu, rival, p):
        meu, = struct.unpack_from("<I", v, CABECALHO.size + eu * fmt.volta + 4)
        distancia, = struct.unpack_from("<f", v, CABECALHO.size + rival * fmt.volta + fmt.distancia)
        x, _, z = struct.unpack_from("<3f", m, CABECALHO.size + rival * fmt.movimento)
        vel, acel, _, freio, _, marcha, rpm = struct.unpack_from("<HfffBbH", c, CABECALHO.size + rival * fmt.carro)
        self.fantasma.receber(meu, self.comprimento, distancia,
                              (x, z, float(vel), acel * 100, freio * 100, max(0, marcha), rpm),
                              {"carro": p.carro, "nome_carro": p.nome_carro, "nome_pista": p.nome_pista,
                               "piloto": self.nomes.get(rival) or "Rival"})

    def _placar(self, fmt, v, eu, minha, tempo):
        if minha.posicao != self.posicao:
            self.posicao, self.desde = minha.posicao, tempo
        if tempo - self.desde < ESTAVEL and self.antes is not None:
            return
        self.proximo = tempo + 1
        todos = {i: w for i in range(fmt.carros) if (w := ler_volta(v, fmt, i)).posicao > 0 and w.resultado >= CORRENDO}
        agora = {i: w.posicao for i, w in todos.items()}
        passei, passaram = [], []
        if self.antes and eu in self.antes:
            for i, pos in agora.items():
                # Quem está no box ou parou não foi ultrapassado na pista.
                if i == eu or i not in self.antes or todos[i].box or minha.box or todos[i].resultado != CORRENDO:
                    continue
                if self.antes[i] < self.antes[eu] and pos > minha.posicao:
                    passei.append(i)
                elif self.antes[i] > self.antes[eu] and pos < minha.posicao:
                    passaram.append(i)
        quem = {w.posicao: i for i, w in todos.items()}
        lider, frente, atras = quem.get(1), quem.get(minha.posicao - 1), quem.get(minha.posicao + 1)
        aceitou = self.ao_placar({
            "posicao": minha.posicao, "carros": len(todos),
            "lider_s": minha.lider_s if minha.posicao > 1 else None,
            "frente_s": minha.frente_s if frente is not None else None,
            "atras_s": todos[atras].frente_s if atras is not None else None,
            "lider_volta_ms": todos[lider].ultima or None if lider not in (None, eu) else None,
            "nome_frente": self.nomes.get(frente), "nome_atras": self.nomes.get(atras),
            "passei": [self.nomes.get(i) for i in passei], "passaram": [self.nomes.get(i) for i in passaram]})
        if aceitou or self.antes is None:
            self.antes = agora


class ReceptorF1(threading.Thread):
    def __init__(self, separador, ao_placar, porta=PORTA, ao_rival=None):
        super().__init__(daemon=True)
        self.atual, self.recebido_em, self.erro = None, 0.0, None
        self.pausado, self.descartar = False, separador.descartar
        self.parar = threading.Event()
        self.tradutor = TradutorF1(separador.receber, ao_placar, separador.descartar, ao_rival)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.5)
        try:
            self.sock.bind(("0.0.0.0", porta))
        except OSError:
            self.erro = f"A porta {porta} está ocupada por outro programa: o F1 não será gravado."
            self.parar.set()

    def recebendo(self):
        return not self.pausado and time.monotonic() - self.recebido_em < 3

    def run(self):
        while not self.parar.is_set():
            try:
                dados = self.sock.recv(4096)
            except OSError:  # inclui o tempo esgotado
                continue
            if self.pausado:
                self.descartar()
                continue
            if len(dados) >= 2 and 2018 <= (formato := int.from_bytes(dados[:2], "little")) < 2100:
                self.erro = None if formato in FORMATOS else (
                    f"O F1 está enviando no formato {formato}. Nas opções de telemetria do jogo, escolha de 2023 a 2026.")
            p = self.tradutor.receber(dados)
            if p:
                self.atual, self.recebido_em = p, time.monotonic()
        self.sock.close()
