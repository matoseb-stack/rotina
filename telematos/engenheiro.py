"""Engenheiro de corrida: acompanha a telemetria e fala com o piloto em português.

A telemetria não traz dados dos adversários. Posição e distâncias só vêm da imagem do jogo (olho.py);
sem ela, ele não fala do assunto.
"""
import json
import math
import os
import sys
import threading
import time
import urllib.request
from collections import deque

from reinicio import Reinicio
from guia import Guia, dica, motivo, num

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
    "Você é o engenheiro de corrida do piloto e fala com ele pelo rádio, em português do Brasil, com simpatia e calma, "
    "como um amigo experiente: elogie o que foi bom e diga o que melhorar sem dar bronca. "
    "Com os dados da volta, escreva em 'fala' uma ou duas frases curtas, no máximo 30 palavras, com o que mais importa: "
    "a comparação com as voltas anteriores e, se houver dados, a posição e a distância para o líder. "
    "Em 'dicas', escreva para até 4 curvas em que ele mais perdeu o que fazer na próxima volta, no máximo 8 palavras, "
    "sem o número da curva, como 'freie dez metros mais tarde'. freada_m negativa quer dizer que ele freou antes do "
    "ponto da melhor volta. Em 'medidas' vem o que os sensores do carro mostraram, como roda travada: use para explicar o "
    "motivo. Use só os dados recebidos: o que estiver null é desconhecido, não fale dele. "
    "O texto vai para um sintetizador de voz: sem símbolos, listas ou formatação.")
FORMATO = {"type": "object", "additionalProperties": False, "required": ["fala", "dicas"], "properties": {
    "fala": {"type": "string"},
    "dicas": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["curva", "texto"],
        "properties": {"curva": {"type": "integer"}, "texto": {"type": "string"}}}}}}


ORDINAIS = ("primeiro segundo terceiro quarto quinto sexto sétimo oitavo nono décimo "
            "décimo-primeiro décimo-segundo décimo-terceiro décimo-quarto décimo-quinto décimo-sexto "
            "décimo-sétimo décimo-oitavo décimo-nono vigésimo").split()


def ordinal(n):
    return ORDINAIS[n - 1] if n <= len(ORDINAIS) else f"posição {n}"


def voltas_txt(n):
    return "1 volta" if n == 1 else f"{n} voltas"


def tempo_falado(ms):
    minutos, resto = divmod(ms, 60000)
    texto = num(resto / 1000, 3)
    if not minutos:
        return f"{texto} segundos"
    return f"{minutos} minuto{'s' if minutos > 1 else ''} e {texto}"


def pedir(chave, instrucao, conteudo, formato, modelo=MODELO):
    """Chama a Claude e devolve o texto JSON. Levanta exceção se a resposta não veio inteira."""
    corpo = {"model": modelo, "max_tokens": 4000, "system": instrucao,
             "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": formato}},
             "messages": [{"role": "user", "content": conteudo}]}
    cabecalhos = {"content-type": "application/json", "x-api-key": chave, "anthropic-version": "2026-10-21"}
    if modelo == MODELO:  # se este recusar, outro modelo responde
        corpo["fallbacks"] = "default"
        cabecalhos["anthropic-beta"] = "server-side-fallback-2026-07-01"
    pedido = urllib.request.Request(URL_IA, json.dumps(corpo).encode(), cabecalhos)
    with urllib.request.urlopen(pedido, timeout=ESPERA_IA) as r:
        resposta = json.load(r)
    if resposta.get("stop_reason") != "end_turn":
        raise ValueError(f"resposta incompleta ({resposta.get('stop_reason')})")
    return "".join(b["text"] for b in resposta["content"] if b.get("type") == "text")


def perguntar_ia(dados, chave):
    """Comentário da volta e dicas por curva: (fala, {curva: texto})."""
    d = json.loads(pedir(chave, INSTRUCAO, json.dumps(dados, ensure_ascii=False), FORMATO))
    fala = " ".join(d["fala"].split())
    if not fala or len(fala) > 400:
        raise ValueError("resposta vazia ou longa demais")
    dicas = {x["curva"]: " ".join(x["texto"].split()).rstrip(".") for x in d["dicas"]}
    return fala, {n: t for n, t in dicas.items() if 0 < len(t) <= 80}


class Engenheiro:
    def __init__(self, dizer, ia=None, duracao_min=0, mandar_frear=None):
        self.dizer = dizer
        self.mandar_frear = mandar_frear or (lambda leve: None)  # diz "Freia!" ou "Freia leve!" na hora
        self.frear = "tudo"             # ver Guia.frear
        self.ia = ia                    # função que recebe os dados da volta e devolve o texto
        self.duracao_min = duracao_min  # corrida por tempo: o jogo não informa, o piloto digita
        self.ia_falhou = False
        self.quentes = {}
        self.guia = None
        self.reabastece = True          # no F1 não há reabastecimento
        self.ao_vivo = True             # comentar curva a curva
        self.ant = None
        self.reinicio = Reinicio()
        self.solta = False              # a volta recomeçou fora da linha: o contador do jogo pode não andar mais
        self.ultima = None              # a última volta salva, para responder às perguntas
        self._nova_corrida()

    def _nova_corrida(self):
        self.tempo = 0.0           # segundos desde o começo da volta 1, sem as pausas
        self.inicio_volta = None   # (tempo, combustível) ao cruzar a linha
        self.consumos = deque(maxlen=3)
        self.tempos = deque(maxlen=3)
        self.reabasteceu = False
        self.avisou_falta = self.avisou_box = self.avisou_ultima = False
        self.t_volta = None        # tempo ao cruzar a linha, para o acompanhamento ao vivo
        self.numero = 0            # quantas voltas o engenheiro viu: a IA não pode trocar dica de outra volta
        self.tela = {}             # última leitura da imagem do jogo
        self.posicao = self.duvida = None
        self.lider_na_linha = None
        self.perto = {}            # carros que já foram avisados por estarem perto
        self.id_guia = None

    # ---------- a cada pacote ----------

    def receber(self, p):
        ant, self.ant = self.ant, p
        vez = self.reinicio.receber(p)
        if p.pausado or p.carregando or not p.na_pista:
            return
        if ant is None or p.volta < ant.volta or p.carro != ant.carro or (p.volta == 1 and ant.volta < 1):
            self._nova_corrida()
            if p.volta >= 1 and ant is not None and ant.volta < 1:
                self.inicio_volta = (0.0, p.combustivel)
            if vez:
                self._recomecou(p, vez)
        elif vez is not None:
            if vez:
                self._nova_corrida()
            self._recomecou(p, vez)
        elif p.id > ant.id:
            if not ant.pausado:
                self.tempo += min(1.0, (p.id - ant.id) / 60)
            if p.combustivel > ant.combustivel + 0.05:
                self.reabasteceu = True
            elif self.reabasteceu and p.vel > 15:
                self._reabastecido(p)
            if p.volta == ant.volta + 1:
                self.solta = False
                self._cruzou_a_linha(p)
            elif self.solta and self.guia and p.carro == self.guia.carro and self.guia.cruzou(p):
                self._cruzou_a_linha(p)
        self._temperaturas(p)
        self._curvas(p)

    def _recomecou(self, p, vez):
        """O carro reapareceu em outro ponto da pista. Retoma as dicas dali, sem comparar com o que ficou para trás."""
        self.solta, self.t_volta, self.id_guia, self.inicio_volta = True, None, None, None
        g = self.guia
        if g and p.carro == g.carro:
            t = g.relocar(p)
            if t is not None:
                self.t_volta = self.tempo - t
        if vez == 1:
            self.dizer("Volta reiniciada. Recomeçando daqui.", False, 5)
        elif vez:
            self.dizer(f"De novo do mesmo ponto: tentativa {vez + 1}.", False, 5)

    def _curvas(self, p):
        g = self.guia
        if not g or not self.ao_vivo or self.t_volta is None or p.carro != g.carro or (
                self.id_guia is not None and 0 <= p.id - self.id_guia < 3):
            return
        self.id_guia = p.id
        g.frear = self.frear
        fala = g.passo(self.tempo - self.t_volta, p)
        if fala:
            self.dizer(fala, False, 3)  # atrasada, já seria sobre outra curva
        forca = g.hora_de_frear(p)
        if forca:
            self.mandar_frear(forca == "leve")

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
        self.t_volta = self.tempo
        if self.guia:
            self.guia.nova_volta()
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
                self.dizer("Combustível acabando. " + ("Entre no box nesta volta." if self.reabastece else "Economize."), True)
        elif faltam is not None and da < faltam and not self.avisou_falta:
            self.avisou_falta = True
            self.dizer(f"Faltam {voltas_txt(faltam)} e o combustível dá para {num(da)}. "
                       + ("Economize." if faltam - da < 0.5 or not self.reabastece else "Vai precisar parar."), True)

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

    # ---------- a cada leitura da tela ----------

    def leitura(self, d):
        """Posição e distâncias, da imagem do jogo ou do F1. O que não é conhecido vem como None.

        Devolve False se a posição nova ainda precisa ser confirmada."""
        self.tela = d
        self._vizinhos(d)
        nova = d.get("posicao")
        if nova is None or nova == self.posicao:
            self.duvida = None
            return True
        antes = self.posicao
        # Um salto grande pode ser leitura errada: espera a próxima foto confirmar.
        if antes is not None and abs(nova - antes) > 2 and self.duvida != nova:
            self.duvida = nova
            return False
        self.posicao, self.duvida = nova, None
        if antes is None:
            self.dizer(f"Você está em {ordinal(nova)}.", False, 8)
        else:
            agora = "Você assumiu a liderança! Que corrida!" if nova == 1 else f"Agora em {ordinal(nova)}."
            nomes = d.get("passei" if nova < antes else "passaram") or []
            if 0 < len(nomes) <= 2 and all(nomes):
                quem = " e ".join(nomes)
                self.dizer((f"Você passou {quem}. " if nova < antes else
                            f"{quem} {'passou' if len(nomes) == 1 else 'passaram'} você. ") + agora, True)
                return True
            if nova == 1:
                self.dizer(agora, True)
                return True
            n = abs(nova - antes)
            quantas = "uma posição" if n == 1 else f"{n} posições"
            self.dizer(f"Você {'ganhou' if nova < antes else 'perdeu'} {quantas}. {agora}", True)
        return True

    def _vizinhos(self, d):
        """Avisa quando um carro chega a menos de 1 segundo. Na primeira volta todos estão juntos: cala."""
        for campo, nome, onde in (("atras_s", "nome_atras", "atrás"), ("frente_s", "nome_frente", "à frente")):
            v = d.get(campo)
            if v is None or not self.numero:
                continue
            if v < 1 and campo not in self.perto:
                self.perto[campo] = True
                self.dizer(f"{d.get(nome) or 'Carro'} {onde}, a {num(v)} segundo.", False, 5)
            elif v > 1.5:
                self.perto.pop(campo, None)

    def _lider(self, tempo_ms):
        """Frase sobre o líder ao fim da volta, e quanto a distância mudou desde a volta passada."""
        agora = self.tela.get("lider_s") if self.posicao != 1 else None
        antes, self.lider_na_linha = self.lider_na_linha, agora
        dele = self.tela.get("lider_volta_ms")
        fez = ""
        if dele and self.posicao != 1:
            v = (tempo_ms - dele) / 1000
            fez = f" A última volta do líder foi {num(abs(v), 3)} mais {'rápida' if v > 0 else 'lenta'} que a sua."
        if agora is None:
            return fez, None
        mudou = None if antes is None else round(agora - antes, 1)
        texto = f" Líder a {num(agora)} segundos"
        if mudou:
            texto += f", {num(abs(mudou))} {'mais longe' if mudou > 0 else 'mais perto'}"
        return texto + "." + fez, mudou

    # ---------- a cada volta salva ----------

    def volta(self, numero, tempo_ms, melhor_ms=None, curvas=(), anterior_ms=None, ref=None, medidas=()):
        """`melhor_ms`: melhor volta anterior. `curvas`: comparação com ela. `anterior_ms`: a volta logo antes.
        `ref`: referência para acompanhar a próxima volta ao vivo.
        `medidas`: frases curtas sobre o que os sensores mostraram, da mais para a menos importante."""
        self.numero += 1
        self.ultima = {"tempo_ms": tempo_ms, "melhor_ms": melhor_ms, "curvas": list(curvas)}
        if ref:
            self.guia = Guia(ref, [(c["apice"], t) for c in curvas if (t := dica(c))])
        dif = None if melhor_ms is None else (tempo_ms - melhor_ms) / 1000
        dif_ant = None if anterior_ms is None else (tempo_ms - anterior_ms) / 1000
        pior = max(enumerate(curvas, 1), key=lambda c: c[1]["dif"], default=None)
        pior = pior if pior and pior[1]["dif"] >= 0.05 else None
        texto = f"Volta {numero}: {tempo_falado(tempo_ms)}."
        if dif is not None:
            if dif < 0:
                texto += f" Boa! Sua melhor volta, {num(-dif, 3)} mais rápido."
            elif dif > 0:
                texto += f" {num(dif, 3)} acima da melhor."
            else:
                texto += " Igual à melhor."
        if dif_ant and anterior_ms != melhor_ms and not (dif and dif < 0):
            texto += f" {num(abs(dif_ant), 3)} {'pior' if dif_ant > 0 else 'melhor'} que a anterior."
        if pior:
            n, c = pior
            causa = motivo(c["freada"], c["vmin_a"], c["vmin_b"])
            texto += f" Você perdeu mais na curva {n}, {num(c['dif'], 2)}." + causa
        if medidas and not (pior and causa):     # um conselho por vez: o rádio precisa ser curto
            texto += " " + medidas[0]
        lider, mudou = self._lider(tempo_ms)
        texto += lider
        if not self.ia:
            self.dizer(texto)
            return
        p = self.ant
        da, faltam = (self.autonomia(p), self.restantes(p)) if p else (None, None)
        dados = {"volta": numero, "tempo": tempo_falado(tempo_ms), "diferenca_para_a_melhor_s": dif,
                 "diferenca_para_a_anterior_s": dif_ant, "posicao": self.posicao, "carros": self.tela.get("carros"),
                 "ultima_volta_do_lider_s": (self.tela.get("lider_volta_ms") or 0) / 1000 or None,
                 "distancia_do_lider_s": self.lider_na_linha, "mudanca_da_distancia_do_lider_s": mudou,
                 "combustivel_da_para_voltas": None if da is None else round(da, 1), "voltas_restantes": faltam,
                 "medidas": list(medidas),
                 "curvas": [{"curva": n, "diferenca_s": c["dif"], "minima_kmh": c["vmin_a"],
                             "minima_na_melhor_kmh": c["vmin_b"], "freada_m": c["freada"]}
                            for n, c in enumerate(curvas, 1)]}
        apices = {n: c["apice"] for n, c in enumerate(curvas, 1)}
        threading.Thread(target=self._comentar, args=(dados, texto, apices, self.numero, self.guia), daemon=True).start()

    def _comentar(self, dados, padrao, apices, numero, guia):
        try:
            fala, dicas = self.ia(dados)
            self.ia_falhou = False
        except Exception as e:  # rede, limite, recusa: o rádio não pode ficar mudo
            self.ia_falhou = True
            print(f"A IA falhou, usando o texto padrão: {type(e).__name__}: {e}", file=sys.stderr)
            fala, dicas = padrao, {}
        self.dizer(fala)
        if dicas and guia and numero == self.numero and guia is self.guia:
            guia.por_distancia([(apices[n], t) for n, t in dicas.items() if n in apices])


def ia_do_ambiente():
    chave = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    return (lambda dados: perguntar_ia(dados, chave)) if chave else None
