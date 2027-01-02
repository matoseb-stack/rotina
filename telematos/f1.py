"""Recebe a telemetria dos jogos de F1 (formatos UDP de 2023 a 2026).

Diferente do GT7, o jogo envia sozinho, para o IP configurado nele, e inclui todos os carros da pista.
Campos conferidos com os projetos f1-23-udp a f1-26-udp, de github.com/MacManley.
"""
import socket
import struct
import threading
import time
from collections import namedtuple

from telemetria import QUADROS, Pacote

PORTA = 20777
CABECALHO = struct.Struct("<HBBBBBQfIIBB")
MOVIMENTO, SESSAO, VOLTAS, PARTICIPANTES, CARRO, SITUACAO = 0, 1, 2, 4, 6, 7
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


class TradutorF1:
    """Junta os pacotes de cada instante num `Pacote` igual ao do GT7 e acompanha os adversários."""

    def __init__(self, ao_pacote, ao_placar, ao_trocar_sessao):
        self.ao_pacote, self.ao_placar, self.ao_trocar = ao_pacote, ao_placar, ao_trocar_sessao
        self.sessao = None
        self._limpar()

    def _limpar(self):
        self.quadro, self.partes = None, {}
        self.total, self.corrida, self.pausado, self.assistindo = 0, False, False, False
        self.pista = None
        self.formula = 0
        self.nomes = {}
        self.combustivel = 0.0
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
            self.formula = d[o + 8]
            self.pausado, self.assistindo = bool(d[o + 14]), bool(d[o + 15])
        elif tipo == PARTICIPANTES and len(d) >= CABECALHO.size + 1 + fmt.participante * fmt.carros:
            tam = fmt.participante - fmt.nome - {2023: 3, 2024: 5}.get(formato, 18)
            for i in range(min(fmt.carros, d[CABECALHO.size])):
                o = CABECALHO.size + 1 + i * fmt.participante + fmt.nome
                nome = d[o:o + tam].split(b"\0")[0].decode("utf-8", "ignore").strip()
                self.nomes[i] = None if not nome or nome.lower().startswith("player") else nome.title()
        elif tipo == SITUACAO:
            self.combustivel, = struct.unpack_from("<f", d, o + 5)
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
                   f"F{2 if self.formula == 2 else 1} {ano or formato % 100}")
        self.ao_pacote(p)
        if self.corrida and minha.resultado == CORRENDO and not self.pausado and tempo >= self.proximo:
            self._placar(fmt, v, eu, minha, tempo)
        return p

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
    def __init__(self, separador, ao_placar, porta=PORTA):
        super().__init__(daemon=True)
        self.atual, self.recebido_em, self.erro = None, 0.0, None
        self.parar = threading.Event()
        self.tradutor = TradutorF1(separador.receber, ao_placar, separador.descartar)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.5)
        try:
            self.sock.bind(("0.0.0.0", porta))
        except OSError:
            self.erro = f"A porta {porta} está ocupada por outro programa: o F1 não será gravado."
            self.parar.set()

    def recebendo(self):
        return time.monotonic() - self.recebido_em < 3

    def run(self):
        while not self.parar.is_set():
            try:
                dados = self.sock.recv(4096)
            except OSError:  # inclui o tempo esgotado
                continue
            if len(dados) >= 2 and 2018 <= (formato := int.from_bytes(dados[:2], "little")) < 2100:
                self.erro = None if formato in FORMATOS else (
                    f"O F1 está enviando no formato {formato}. Nas opções de telemetria do jogo, escolha de 2023 a 2026.")
            p = self.tradutor.receber(dados)
            if p:
                self.atual, self.recebido_em = p, time.monotonic()
        self.sock.close()
