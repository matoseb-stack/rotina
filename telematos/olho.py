"""Lê a posição e as distâncias na imagem do jogo, que a telemetria não informa.

O TeleMatos pede uma foto ao tela-ps5, a Claude lê os números escritos nela e a foto é apagada.
Ela só passa pela memória RAM: nunca vai para o disco.
"""
import base64
import json
import os
import sys
import tempfile
import threading
import time

from engenheiro import MODELO, pedir

MODELO_ECONOMICO = "claude-haiku-5-5"
INTERVALO = 8       # segundos entre leituras
ESPERA = 5          # sem foto depois disto: a tela está fechada

INSTRUCAO = (
    "A imagem é a tela do jogo {} durante uma corrida. Leia só o que está escrito na interface do jogo. "
    "Em cada campo que não estiver visível e legível, responda null. Nunca estime nem deduza. "
    "posicao: posição atual do piloto. carros: total de carros. lider_s: distância em segundos para o primeiro "
    "colocado. frente_s: para o carro logo à frente. atras_s: para o carro logo atrás. "
    "volta: número da volta atual. ultima_volta_s: tempo da última volta completada pelo piloto, em segundos, "
    "como 105.327 para 1:45.327; não confunda com a melhor volta nem com a volta em andamento. "
    "modo: o tipo de corrida, só se um texto da tela disser: 'lobby' para sala online (lobby, sala, multijogador), 'diaria' "
    "para corrida diária (daily race), 'sport' para o modo Sport ou um campeonato online, 'solo' para contra o relógio. "
    "Se a imagem for menu, replay ou outro jogo, responda null em tudo, menos em modo.")
TIPOS = ("lobby", "diaria", "sport", "solo")
INTEIROS, TEMPOS = ("posicao", "carros", "volta"), ("lider_s", "frente_s", "atras_s", "ultima_volta_s")
FORMATO = {"type": "object", "additionalProperties": False, "required": [*INTEIROS, *TEMPOS, "modo"], "properties": {
    "modo": {"type": ["string", "null"], "enum": [*TIPOS, None]},
    **{c: {"type": ["integer", "null"]} for c in INTEIROS}, **{c: {"type": ["number", "null"]} for c in TEMPOS}}}


def pasta_da_foto():
    """Pasta nova, só do usuário, na memória RAM."""
    for base in ("/dev/shm", os.environ.get("XDG_RUNTIME_DIR")):
        if base and os.access(base, os.W_OK):
            return tempfile.mkdtemp(prefix="telematos-", dir=base)
    raise ValueError("falta a pasta /dev/shm, para as fotos não irem para o disco")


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
    saida["modo"] = d.get("modo") if d.get("modo") in TIPOS else None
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
        self.pedido = None           # quando a foto foi pedida
        self.parar = threading.Event()

    def _pedir(self):
        """Um arquivo vazio é o pedido de foto."""
        os.close(os.open(self.foto, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600))
        self.pedido = time.monotonic()

    def _apagar(self):
        """Apaga a foto. Devolve se ela não existe mais."""
        self.pedido = None
        try:
            os.unlink(self.foto)
        except OSError:
            pass
        return not os.path.lexists(self.foto)

    def olhar(self):
        """Uma leitura. Devolve quantos segundos esperar até a próxima."""
        if not self.correndo():      # no menu ou em pausa não gasta
            self._apagar()
            return 1
        try:
            if self.pedido is None:
                self._pedir()
                return 0.3
            with open(self.foto, "rb") as f:
                jpeg = f.read()
        except OSError:
            self.pedido, jpeg = None, b""
        if not jpeg:
            if self.pedido is None or time.monotonic() - self.pedido > ESPERA:
                self.aviso = "Para saber a posição, abra a tela do PS5 pelo botão desta página."
            return 0.3
        # A ordem importa: a foto é apagada primeiro, e só depois os números dela são usados e salvos.
        if not self._apagar():
            self.aviso = "Não consegui apagar a foto da tela, então não li nem salvei nada dela."
            return self.intervalo
        try:
            dados = self.ler(jpeg)
        except Exception as e:  # rede, limite, recusa
            self.falhas += 1
            self.aviso = "A IA não conseguiu ler a tela. Tentando de novo."
            print(f"Leitura da tela falhou: {type(e).__name__}: {e}", file=sys.stderr)
            return min(120, self.intervalo * 2 ** min(self.falhas, 4))
        del jpeg                     # nem a cópia em memória existe quando os números são salvos
        if self.parar.is_set():      # desligado enquanto a IA lia
            return 0
        self.falhas, self.aviso = 0, None
        self.entregar(dados)
        if not any(dados.values()):  # menu ou replay: olha com menos frequência
            return max(30, self.intervalo)
        return self.intervalo

    def run(self):
        while not self.parar.is_set():
            self.parar.wait(self.olhar())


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
