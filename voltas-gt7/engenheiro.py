"""Engenheiro de corrida: acompanha a telemetria e fala com o piloto em português.

A telemetria não traz dados dos adversários, então ele nunca fala deles.
"""
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from collections import deque

# Limites de temperatura, em graus. Ajuste depois de testar com o jogo.
AGUA_MAX = 110
OLEO_MAX = 130
PNEU_MAX = 110
FOLGA = 8            # só avisa de novo depois de esfriar isto
REPETIR = 60         # ou, continuando quente, depois destes segundos

MODELO = "claude-opus-5-6"
URL_IA = "https://api.anthropic.com/v1/messages"
ESPERA_IA = 12       # segundos; passou disto, vale o texto padrão
INSTRUCAO = (
    "Você é o engenheiro de corrida do piloto e fala com ele pelo rádio, em português do Brasil. "
    "Com os dados da volta, diga em uma ou duas frases curtas, no máximo 30 palavras, o que mais importa e o que "
    "fazer na próxima volta. Use só os dados recebidos. Não há dados de adversários: não fale deles. "
    "O texto vai para um sintetizador de voz: sem símbolos, listas ou formatação.")


def num(v, casas=1):
    return f"{v:.{casas}f}".replace(".", ",")


def voltas_txt(n):
    return "1 volta" if n == 1 else f"{n} voltas"


def tempo_falado(ms):
    minutos, resto = divmod(ms, 60000)
    texto = num(resto / 1000, 3)
    if not minutos:
        return f"{texto} segundos"
    return f"{minutos} minuto{'s' if minutos > 1 else ''} e {texto}"


class Voz(threading.Thread):
    """Fala uma mensagem por vez. As urgentes passam na frente."""
    VALIDADE = 20  # segundos: mensagem comum velha não serve mais

    def __init__(self, ligada=True, comando=None):
        super().__init__(daemon=True)
        self.ligada = ligada
        self.comando = comando or self.achar()
        self.fila = queue.PriorityQueue()
        self.ordem = 0
        self.trava = threading.Lock()
        self.historico = deque(maxlen=30)

    @staticmethod
    def achar():
        if shutil.which("espeak-ng"):
            return ["espeak-ng", "-v", "pt-br", "-s", "165", "--"]
        if shutil.which("spd-say"):
            return ["spd-say", "-w", "-l", "pt-BR", "--"]
        return None

    def dizer(self, texto, urgente=False):
        with self.trava:
            self.ordem += 1
            self.historico.append({"n": self.ordem, "hora": int(time.time()), "texto": texto, "urgente": urgente})
            if self.ligada and self.comando:
                self.fila.put((0 if urgente else 1, self.ordem, time.monotonic(), texto))

    def mensagens(self):
        with self.trava:
            return list(self.historico)[-6:]

    def run(self):
        while True:
            prioridade, _, quando, texto = self.fila.get()
            if not self.ligada or (prioridade and time.monotonic() - quando > self.VALIDADE):
                continue
            try:
                subprocess.run(self.comando + [texto], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=30)
            except (OSError, subprocess.TimeoutExpired) as e:
                print(f"A voz falhou: {e}", file=sys.stderr)


def perguntar_ia(dados, chave):
    """Pede à Claude o comentário da volta. Levanta exceção se não vier um texto aproveitável."""
    corpo = {"model": MODELO, "max_tokens": 4000, "output_config": {"effort": "low"}, "system": INSTRUCAO,
             "fallbacks": "default",
             "messages": [{"role": "user", "content": json.dumps(dados, ensure_ascii=False)}]}
    pedido = urllib.request.Request(URL_IA, json.dumps(corpo).encode(), {
        "content-type": "application/json", "x-api-key": chave, "anthropic-version": "2026-10-21",
        "anthropic-beta": "server-side-fallback-2026-07-01"})
    with urllib.request.urlopen(pedido, timeout=ESPERA_IA) as r:
        resposta = json.load(r)
    if resposta.get("stop_reason") != "end_turn":
        raise ValueError(f"resposta incompleta ({resposta.get('stop_reason')})")
    texto = " ".join("".join(b["text"] for b in resposta["content"] if b.get("type") == "text").split())
    if not texto or len(texto) > 400:
        raise ValueError("resposta vazia ou longa demais")
    return texto


class Engenheiro:
    def __init__(self, dizer, ia=None, duracao_min=0):
        self.dizer = dizer
        self.ia = ia                    # função que recebe os dados da volta e devolve o texto
        self.duracao_min = duracao_min  # corrida por tempo: o jogo não informa, o piloto digita
        self.ia_falhou = False
        self.quentes = {}
        self.ant = None
        self._nova_corrida()

    def _nova_corrida(self):
        self.tempo = 0.0           # segundos desde o começo da volta 1, sem as pausas
        self.inicio_volta = None   # (tempo, combustível) ao cruzar a linha
        self.consumos = deque(maxlen=3)
        self.tempos = deque(maxlen=3)
        self.reabasteceu = False
        self.avisou_falta = self.avisou_box = self.avisou_ultima = False

    # ---------- a cada pacote ----------

    def receber(self, p):
        ant, self.ant = self.ant, p
        if p.pausado or p.carregando or not p.na_pista:
            return
        if ant is None or p.volta < ant.volta or p.carro != ant.carro or (p.volta == 1 and ant.volta < 1):
            self._nova_corrida()
            if p.volta >= 1 and ant is not None and ant.volta < 1:
                self.inicio_volta = (0.0, p.combustivel)
        elif p.id > ant.id:
            if not ant.pausado:
                self.tempo += min(1.0, (p.id - ant.id) / 60)
            if p.combustivel > ant.combustivel + 0.05:
                self.reabasteceu = True
            elif self.reabasteceu and p.vel > 15:
                self._reabastecido(p)
            if p.volta == ant.volta + 1:
                self._cruzou_a_linha(p)
        self._temperaturas(p)

    def _media(self):
        return sum(self.consumos) / len(self.consumos) if self.consumos else 0.0

    def autonomia(self, p):
        """Voltas que o combustível permite, ou None se não há consumo medido."""
        m = self._media()
        return p.combustivel / m if m > 0.05 else None

    def restantes(self, p):
        """Voltas que faltam, contando a que está começando. None: não dá para saber."""
        if p.total > 0:
            return max(0, p.total - p.volta + 1)
        if self.duracao_min and self.tempos:
            return max(0, math.ceil((self.duracao_min * 60 - self.tempo) / (sum(self.tempos) / len(self.tempos))))
        return None

    def _cruzou_a_linha(self, p):
        if self.inicio_volta:
            t, c = self.inicio_volta
            self.tempos.append(self.tempo - t)
            if not self.reabasteceu and c >= p.combustivel:
                self.consumos.append(c - p.combustivel)
        self.inicio_volta = (self.tempo, p.combustivel)
        self._combustivel(p)

    def _combustivel(self, p):
        faltam, da = self.restantes(p), self.autonomia(p)
        if faltam == 0:
            return
        if faltam == 1 and not self.avisou_ultima:
            self.avisou_ultima = True
            if da is not None and da < 1:
                self.dizer("Última volta. O combustível está no limite, economize.", True)
            else:
                self.dizer("Última volta.", True)
        if da is None or faltam == 1:
            return
        if da < 1.3:
            if not self.avisou_box:
                self.avisou_box = True
                self.dizer("Combustível acabando. Entre no box nesta volta.", True)
        elif faltam is not None and da < faltam and not self.avisou_falta:
            self.avisou_falta = True
            self.dizer(f"Faltam {voltas_txt(faltam)} e o combustível dá para {num(da)}. "
                       + ("Economize." if faltam - da < 0.5 else "Vai precisar parar."), True)

    def _reabastecido(self, p):
        self.reabasteceu = False
        self.inicio_volta = None  # o consumo desta volta não vale
        self.avisou_falta = self.avisou_box = False
        da, faltam = self.autonomia(p), self.restantes(p)
        if da is None:
            return
        if faltam is not None and da >= faltam:
            self.dizer("Reabastecido. O combustível dá até o fim.")
        else:
            self.dizer(f"Reabastecido. Dá para {num(da)} voltas.")

    def _temperaturas(self, p):
        for nome, valor, limite, texto in (
                ("agua", p.agua, AGUA_MAX, "Água do motor quente: {} graus."),
                ("oleo", p.oleo, OLEO_MAX, "Óleo do motor quente: {} graus."),
                ("pneus", max(p.pneus), PNEU_MAX, "Pneus quentes: {} graus. Alivie nas curvas.")):
            agora = time.monotonic()
            if valor > limite and agora - self.quentes.get(nome, -math.inf) > REPETIR:
                self.quentes[nome] = agora
                self.dizer(texto.format(round(valor)), True)
            elif valor < limite - FOLGA:
                self.quentes.pop(nome, None)

    # ---------- a cada volta salva ----------

    def volta(self, numero, tempo_ms, melhor_ms=None, curvas=()):
        """`melhor_ms`: melhor volta anterior. `curvas`: comparação com ela, vinda da análise."""
        dif = None if melhor_ms is None else (tempo_ms - melhor_ms) / 1000
        pior = max(enumerate(curvas, 1), key=lambda c: c[1]["dif"], default=None)
        pior = pior if pior and pior[1]["dif"] >= 0.05 else None
        texto = f"Volta {numero}: {tempo_falado(tempo_ms)}."
        if dif is not None:
            if dif < 0:
                texto += f" Melhor volta, {num(-dif, 3)} mais rápido."
            elif dif > 0:
                texto += f" {num(dif, 3)} acima da melhor."
            else:
                texto += " Igual à melhor."
        if pior:
            n, c = pior
            texto += f" Você perdeu mais na curva {n}, {num(c['dif'], 2)}."
            if c["freada"] is not None and c["freada"] <= -10:
                texto += f" Freou {-c['freada']} metros antes."
            elif c["vmin_a"] < c["vmin_b"] - 2:
                texto += f" Passou {round(c['vmin_b'] - c['vmin_a'])} por hora mais lento."
        if not self.ia:
            self.dizer(texto)
            return
        p = self.ant
        da, faltam = (self.autonomia(p), self.restantes(p)) if p else (None, None)
        dados = {"volta": numero, "tempo": tempo_falado(tempo_ms), "diferenca_para_a_melhor_s": dif,
                 "combustivel_da_para_voltas": None if da is None else round(da, 1), "voltas_restantes": faltam,
                 "curvas": [{"curva": n, "diferenca_s": c["dif"], "minima_kmh": c["vmin_a"],
                             "minima_na_melhor_kmh": c["vmin_b"], "freada_m_depois_da_melhor": c["freada"]}
                            for n, c in enumerate(curvas, 1)]}
        threading.Thread(target=self._comentar, args=(dados, texto), daemon=True).start()

    def _comentar(self, dados, padrao):
        try:
            self.dizer(self.ia(dados))
            self.ia_falhou = False
        except Exception as e:  # rede, limite, recusa: o rádio não pode ficar mudo
            self.ia_falhou = True
            print(f"A IA falhou, usando o texto padrão: {type(e).__name__}: {e}", file=sys.stderr)
            self.dizer(padrao)


def ia_do_ambiente():
    chave = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    return (lambda dados: perguntar_ia(dados, chave)) if chave else None
