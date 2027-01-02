"""Lê a posição e as distâncias na imagem do jogo, que a telemetria não informa.

O tela-ps5 salva uma foto da tela de tempos em tempos; a Claude lê os números escritos nela.
"""
import base64
import json
import os
import sys
import threading
import time

from engenheiro import MODELO, pedir

MODELO_ECONOMICO = "claude-haiku-5-5"
INTERVALO = 8       # segundos entre leituras
VALIDADE = 10       # foto mais velha que isto: a tela foi fechada

INSTRUCAO = (
    "A imagem é a tela do jogo {} durante uma corrida. Leia só o que está escrito na interface do jogo. "
    "Em cada campo que não estiver visível e legível, responda null. Nunca estime nem deduza. "
    "posicao: posição atual do piloto. carros: total de carros. lider_s: distância em segundos para o primeiro "
    "colocado. frente_s: para o carro logo à frente. atras_s: para o carro logo atrás. "
    "volta: número da volta atual. ultima_volta_s: tempo da última volta completada pelo piloto, em segundos, "
    "como 105.327 para 1:45.327; não confunda com a melhor volta nem com a volta em andamento. "
    "Se a imagem for menu, replay ou outro jogo, responda null em tudo.")
INTEIROS, TEMPOS = ("posicao", "carros", "volta"), ("lider_s", "frente_s", "atras_s", "ultima_volta_s")
FORMATO = {"type": "object", "additionalProperties": False, "required": [*INTEIROS, *TEMPOS], "properties": {
    **{c: {"type": ["integer", "null"]} for c in INTEIROS}, **{c: {"type": ["number", "null"]} for c in TEMPOS}}}


def pasta_da_foto():
    base = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache")
    return os.path.join(base, "telematos")


def conferir(d):
    """Fica só com o que faz sentido: um número mal lido não pode virar fala."""
    def bom(v, menor, maior):
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) and menor <= v <= maior else None
    saida = {"carros": bom(d.get("carros"), 1, 40)}
    saida["posicao"] = bom(d.get("posicao"), 1, saida["carros"] or 40)
    saida["volta"] = bom(d.get("volta"), 1, 999)
    saida["ultima_volta_s"] = bom(d.get("ultima_volta_s"), 20, 1800)
    for c in TEMPOS[:3]:
        v = d.get(c)
        saida[c] = bom(abs(v) if isinstance(v, (int, float)) else None, 0, 600)
    return saida


def ler_foto(jpeg, chave, modelo, jogo):
    conteudo = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                             "data": base64.b64encode(jpeg).decode()}},
                {"type": "text", "text": "Leia a interface."}]
    return conferir(json.loads(pedir(chave, INSTRUCAO.format(jogo), conteudo, FORMATO, modelo)))


class Olho(threading.Thread):
    def __init__(self, foto, ler, correndo, entregar, intervalo=INTERVALO):
        super().__init__(daemon=True)
        self.foto, self.ler, self.correndo, self.entregar = foto, ler, correndo, entregar
        self.intervalo = intervalo
        self.aviso = None
        self.falhas = 0
        self.ultima = 0

    def olhar(self):
        """Uma leitura. Devolve quantos segundos esperar até a próxima."""
        if not self.correndo():      # no menu ou em pausa não gasta
            return 1
        try:
            quando = os.stat(self.foto).st_mtime
            if time.time() - quando > VALIDADE:
                raise FileNotFoundError
            if quando == self.ultima:
                return 0.5
            with open(self.foto, "rb") as f:
                jpeg = f.read()
        except OSError:
            self.aviso = "Para saber a posição, abra a tela do PS5 pelo botão desta página."
            return 1
        self.ultima = quando
        try:
            dados = self.ler(jpeg)
        except Exception as e:  # rede, limite, recusa
            self.falhas += 1
            self.aviso = "A IA não conseguiu ler a tela. Tentando de novo."
            print(f"Leitura da tela falhou: {type(e).__name__}: {e}", file=sys.stderr)
            return min(120, self.intervalo * 2 ** min(self.falhas, 4))
        self.falhas, self.aviso = 0, None
        self.entregar(dados)
        if not any(dados.values()):  # menu ou replay: olha com menos frequência
            return max(30, self.intervalo)
        return self.intervalo

    def run(self):
        while True:
            time.sleep(self.olhar())


class VoltasLidas:
    """Descobre as voltas completas pelos tempos lidos na tela, para jogos sem telemetria."""
    PAUSA = 600  # segundos sem volta nova: é outra corrida, não compara com a anterior

    def __init__(self, ao_completar):
        self.ao_completar = ao_completar
        self.candidato = self.aceito = None
        self._nova_corrida()

    def _nova_corrida(self):
        self.tempos, self.numero, self.quando = [], 0, time.monotonic()

    def receber(self, d):
        t, volta = d.get("ultima_volta_s"), d.get("volta")
        if t is None or t == self.aceito:
            self.candidato = None
            return
        if t != self.candidato:      # um número mal lido não se repete na foto seguinte
            self.candidato = t
            return
        self.candidato, self.aceito = None, t
        if time.monotonic() - self.quando > self.PAUSA or (volta and volta - 1 < self.numero):
            self._nova_corrida()
        self.quando = time.monotonic()
        self.numero = volta - 1 if volta and volta > 1 else self.numero + 1
        ms = round(t * 1000)
        melhor, anterior = min(self.tempos, default=None), self.tempos[-1] if self.tempos else None
        self.tempos.append(ms)
        self.ao_completar(self.numero, ms, melhor, anterior)


def leitor(chave, economico):
    modelo = MODELO_ECONOMICO if economico else MODELO
    return lambda jpeg, jogo="Gran Turismo 7": ler_foto(jpeg, chave, modelo, jogo)
