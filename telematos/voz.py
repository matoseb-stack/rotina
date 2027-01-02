#!/usr/bin/env python3
"""A voz do engenheiro: Piper, uma voz neural que roda no próprio computador, ou o espeak-ng se não houver nenhuma instalada.

Rode `python3 voz.py faber` para baixar uma voz. O Piper (licença MIT) vem de github.com/rhasspy/piper, e as vozes, de
github.com/k2-fsa/sherpa-onnx. Cada arquivo é conferido pelo SHA-256.
"""
import hashlib
import json
import os
import platform
import queue
import re
import select
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
from collections import deque

PASTA = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "telematos", "voz")
PIPER = ("https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_linux_x86_64.tar.gz",
         "a50cb45f355b7af1f6d758c1b360717877ba0a398cc8cbe6d2a7a3a26e225992")
ORIGEM = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-pt_BR-{}.tar.bz2"
# nome: (como aparece na página, arquivo, SHA-256)
VOZES = {
    "faber": ("Faber, masculina", "faber-medium", "7add3f923ad6bc25ca8a192805fd1a64d1b3893e4611c4a9719545a825039a83"),
    "dii": ("Dii, feminina (só para uso não comercial)", "dii-high",
            "76bdf009bb29e69b12336de833d0d219ffa558f4281330eb141e4a0569c108a2"),
    "cadu": ("Cadu, masculina e mais pausada", "cadu-medium",
             "aba78157d4b89acc17ddef15a70f4b2474f4c189d4de6035002ac7fec9d5d303"),
    "jeff": ("Jeff, masculina e mais pausada", "jeff-medium",
             "da4c870fc7b20600c74261b3e1dd1c816da2ce063e18c46e1f2cd86dea88f3f0"),
}
RITMO = {"cadu": "0.85", "jeff": "0.85"}   # estas falam devagar demais para o rádio
SISTEMA = "sistema"
FREIA = "Freia!"
FREIA_LEVE = "Freia leve!"


def modelo(nome, pasta=None):
    return os.path.join(pasta or PASTA, f"{nome}.onnx")


def programa(pasta=None):
    return os.path.join(pasta or PASTA, "piper", "piper")


def instaladas(pasta=None):
    if not os.access(programa(pasta), os.X_OK):
        return []
    return [n for n in VOZES if os.path.exists(modelo(n, pasta)) and os.path.exists(modelo(n, pasta) + ".json")]


def _buscar(endereco, soma, destino):
    conta = hashlib.sha256()
    with urllib.request.urlopen(endereco, timeout=60) as r, open(destino, "wb") as f:
        while parte := r.read(1 << 18):
            conta.update(parte)
            f.write(parte)
    if conta.hexdigest() != soma:
        raise ValueError("o arquivo baixado não confere com o esperado")


def baixar(nome, pasta=None):
    """Baixa o Piper, se ainda faltar, e a voz."""
    if nome not in VOZES:
        raise ValueError("voz desconhecida")
    if platform.machine() not in ("x86_64", "AMD64"):
        raise ValueError("as vozes naturais só funcionam em computadores de 64 bits (x86_64)")
    pasta = pasta or PASTA
    os.makedirs(pasta, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=pasta) as tmp:
        arquivo = os.path.join(tmp, "a")
        if not os.access(programa(pasta), os.X_OK):
            _buscar(*PIPER, arquivo)
            with tarfile.open(arquivo) as t:
                for m in t.getmembers():
                    # A soma já garante a origem; ainda assim, nada sai da pasta.
                    if m.name.startswith(("/", "..")) or "/../" in m.name or (m.issym() and "/" in m.linkname):
                        raise ValueError("arquivo inesperado no pacote do Piper")
                t.extractall(tmp)
            shutil.rmtree(os.path.join(pasta, "piper"), ignore_errors=True)
            os.replace(os.path.join(tmp, "piper"), os.path.join(pasta, "piper"))
        if nome not in instaladas(pasta):
            _, origem, soma = VOZES[nome]
            _buscar(ORIGEM.format(origem), soma, arquivo)
            with tarfile.open(arquivo) as t:
                for fim in (".json", ""):        # o modelo por último: só então a voz conta como instalada
                    with t.extractfile(f"vits-piper-pt_BR-{origem}/pt_BR-{origem}.onnx{fim}") as de, \
                            open(os.path.join(tmp, "m"), "wb") as para:
                        shutil.copyfileobj(de, para)
                    os.replace(os.path.join(tmp, "m"), modelo(nome, pasta) + fim)


def achar_tocadores():
    return [c for c in (["paplay"], ["pw-play"], ["aplay", "-q"]) if shutil.which(c[0])]


def achar_sistema():
    if shutil.which("espeak-ng"):
        return ["espeak-ng", "-v", "pt-br", "-s", "165", "--"]
    if shutil.which("spd-say"):
        return ["spd-say", "-w", "-l", "pt-BR", "--"]
    return None


class Piper:
    """O programa fica aberto, com a voz carregada: assim cada frase sai em menos de um segundo."""
    ESPERA = 20

    def __init__(self, nome, pasta=None):
        memoria = "/dev/shm"
        self.sons = tempfile.TemporaryDirectory(prefix="telematos-voz-",
                                                dir=memoria if os.access(memoria, os.W_OK) else None)
        self.n = 0
        self.filho = subprocess.Popen(
            [programa(pasta), "-q", "-m", modelo(nome, pasta), "--json-input", "--sentence_silence", "0.15",
             "--length_scale", RITMO.get(nome, "1.0")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def gerar(self, texto):
        """Devolve o arquivo de som com a frase."""
        self.n += 1
        som = os.path.join(self.sons.name, f"{self.n}.wav")
        self.filho.stdin.write(json.dumps({"text": texto, "output_file": som}).encode() + b"\n")
        self.filho.stdin.flush()
        if not select.select([self.filho.stdout], [], [], self.ESPERA)[0] or not self.filho.stdout.readline():
            raise OSError("o Piper não respondeu")
        return som

    def fechar(self):
        self.filho.kill()
        self.filho.wait()
        self.filho.stdin.close()
        self.filho.stdout.close()
        self.sons.cleanup()


class Voz(threading.Thread):
    """Fala uma mensagem por vez. As urgentes passam na frente, e o aviso de freada corta as comuns.

    A voz do sistema, robótica, só entra se não houver nenhuma natural instalada: uma falha não muda a voz."""
    VALIDADE = 30  # segundos: mensagem comum velha não serve mais
    RADIO = "Rádio ligado. Estou com você!"     # a mensagem 0, para testar o som no celular

    def __init__(self, ligada=True, comando=None, nome=None, pasta=None, tocadores=None):
        super().__init__(daemon=True)
        self.ligada = ligada
        self.pasta = pasta
        self.tocadores = achar_tocadores() if tocadores is None else tocadores
        self.comando = comando or achar_sistema()
        self.fila = queue.PriorityQueue()
        self.ordem = 0
        self.trava = threading.Lock()
        self.historico = deque(maxlen=30)
        self.nome = SISTEMA
        self.trava_piper = threading.Lock()
        self.piper = None          # (nome, Piper) aberto; só com a trava_piper
        self.freia_leve = None
        self.freia = None          # o som de "Freia!", pronto para tocar na hora
        self.no_celular = 0.0      # quando um celular pediu som pela última vez
        self.sons = {}             # os últimos sons mandados para o celular
        self.tocando = self.aviso = None
        self.comum = True
        self.cortada = False
        self.falha = None
        self.baixando = None
        if not comando:
            self.escolher(nome)

    @property
    def natural(self):
        return self.nome != SISTEMA

    @property
    def funciona(self):
        return bool(self.tocadores) if self.natural else self.comando is not None

    def opcoes(self):
        prontas = instaladas(self.pasta)
        return [{"id": i, "nome": v[0], "instalada": i in prontas} for i, v in VOZES.items()]

    def escolher(self, nome):
        """Usa esta voz, se estiver instalada; senão, a primeira que houver."""
        prontas = instaladas(self.pasta)
        self.nome = nome if nome in prontas else (prontas + [SISTEMA])[0]
        self.falha = (None if self.natural and self.tocadores else
                      "Falta um programa para tocar o som: sudo apt-get install -y alsa-utils" if self.natural else
                      "A voz natural não está instalada. Escolha uma na lista para baixar.")
        self.fila.put((-1, 0, 0, 0, None))     # acorda a thread para carregar a voz

    def dizer(self, texto, urgente=False, validade=VALIDADE):
        with self.trava:
            self.ordem += 1
            self.historico.append({"n": self.ordem, "hora": int(time.time()), "texto": texto, "urgente": urgente})
            if self.ligada and self.funciona:
                # As dicas de curva vencem logo, então passam na frente do resumo da volta. Frase a frase, para isso caber.
                prioridade, ate = 0 if urgente else 1 if validade <= 5 else 2, time.monotonic() + validade
                for i, frase in enumerate(re.split(r"(?<=[.!?]) (?=[A-ZÀ-Ú])", texto)):
                    self.fila.put((prioridade, self.ordem, i, ate, frase))

    def frear(self, leve=False):
        """Diz "Freia!" ou "Freia leve!" neste instante, sem entrar na fila nem no histórico."""
        if not self.ligada or not self.funciona:
            return
        if self.natural:
            som = self.freia_leve if leve else self.freia
            comando = som and self.tocadores[0] + [som]
        else:
            comando = self.comando + [FREIA_LEVE if leve else FREIA]
        if not comando:
            return
        with self.trava:
            if self.tocando and self.comum:
                self.cortada = True
                self.tocando.terminate()
            try:
                self.aviso = self._abrir(comando)
            except OSError as e:
                print(f"A voz falhou: {e}", file=sys.stderr)

    def mensagens(self):
        with self.trava:
            return list(self.historico)[-12:]

    @staticmethod
    def _abrir(comando):
        return subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _tocar(self, comando, comum):
        """Devolve (código de saída, se o "Freia!" cortou). Cortado, cada tocador sai com um código."""
        if self.aviso:
            self._esperar(self.aviso)       # não fala por cima do "Freia!"
        with self.trava:
            self.cortada = False
            self.tocando, self.comum = self._abrir(comando), comum
        codigo = self._esperar(self.tocando)
        with self.trava:
            self.tocando = None
            return codigo, self.cortada

    @staticmethod
    def _esperar(filho):
        try:
            return filho.wait(30)
        except subprocess.TimeoutExpired:
            filho.kill()
            return filho.wait()

    def _carregar(self):
        """Abre a voz escolhida, se ainda não é a que está aberta. Chame com a trava_piper."""
        usar = self.nome if self.ligada or time.monotonic() - self.no_celular < 60 else SISTEMA
        if (self.piper[0] if self.piper else SISTEMA) == usar:
            return
        self._largar()
        if usar != SISTEMA:
            p = Piper(usar, self.pasta)
            self.piper = usar, p
            self.freia, self.freia_leve = p.gerar(FREIA), p.gerar(FREIA_LEVE)

    def _largar(self):
        self.freia = self.freia_leve = None
        if self.piper:
            self.piper[1].fechar()
            self.piper = None

    def _gerar(self, texto):
        """O arquivo de som da frase. Se o Piper parou, abre de novo e tenta mais uma vez."""
        with self.trava_piper:
            for ultima in (False, True):
                try:
                    self._carregar()
                    return self.piper[1].gerar(texto) if self.piper else None
                except (OSError, ValueError):
                    self._largar()
                    if ultima:
                        raise

    def _natural(self, texto, comum):
        """Devolve se a frase foi cortada."""
        som = self._gerar(texto)
        if not som:
            return False
        try:
            for _ in self.tocadores:
                codigo, cortada = self._tocar(self.tocadores[0] + [som], comum)
                if cortada or codigo == 0:
                    return cortada
                self.tocadores = self.tocadores[1:] + self.tocadores[:1]    # este não conseguiu: tenta o próximo
            raise OSError("nenhum programa conseguiu tocar o som")
        finally:
            os.unlink(som)

    def som(self, n):
        """A mensagem `n` do histórico em WAV, na voz natural, para o celular tocar."""
        texto = self.RADIO if n == 0 else next((m["texto"] for m in self.mensagens() if m["n"] == n), None)
        if texto is None or not self.natural:
            raise LookupError("som não encontrado")
        self.no_celular = time.monotonic()
        chave = self.nome, n
        if chave not in self.sons:
            try:
                arquivo = self._gerar(texto)
            except (OSError, ValueError) as e:
                raise LookupError("a voz natural não respondeu") from e
            with open(arquivo, "rb") as f:
                dados = f.read()
            os.unlink(arquivo)
            self.sons = dict([*self.sons.items()][-3:] + [(chave, dados)])
        return self.sons[chave]

    def run(self):
        while True:
            item = self.fila.get()
            prioridade, _, _, ate, texto = item
            try:
                if texto is None or not self.ligada:
                    with self.trava_piper:
                        self._carregar()
                elif prioridade and time.monotonic() > ate:
                    continue
                elif self.natural:
                    if self._natural(texto, bool(prioridade)):
                        self.fila.put(item)      # cortada pelo "Freia!": repete, se ainda der tempo
                    self.falha = None
                elif self.comando:
                    self._tocar(self.comando + [texto], bool(prioridade))
            except (OSError, ValueError) as e:
                print(f"A voz falhou: {e}", file=sys.stderr)
                self.falha = "O engenheiro não conseguiu falar a última mensagem. Confira o som do computador."

    def pedir(self, nome):
        """Troca de voz. Se ela não está no computador, baixa antes, em segundo plano."""
        if nome not in VOZES:
            raise ValueError("voz desconhecida")
        if nome in instaladas(self.pasta):
            self.escolher(nome)
            return
        with self.trava:
            if self.baixando:
                raise ValueError("já há uma voz sendo baixada")
            self.baixando = nome

        def trabalhar():
            try:
                baixar(nome, self.pasta)
                self.escolher(nome)
            except (OSError, ValueError, KeyError, tarfile.TarError) as e:
                print(f"Não consegui baixar a voz: {e}", file=sys.stderr)
                self.falha = "Não consegui baixar a voz. Confira a internet e o espaço no disco, e tente de novo."
            finally:
                self.baixando = None
        threading.Thread(target=trabalhar, daemon=True).start()

    def fechar(self):
        self.ligada = False
        with self.trava:
            for som in (self.tocando, self.aviso):
                if som and som.poll() is None:
                    som.terminate()
        with self.trava_piper:
            self._largar()
            self.nome = SISTEMA      # não abre de novo


if __name__ == "__main__":
    escolhida = sys.argv[1] if len(sys.argv) > 1 else "faber"
    try:
        baixar(escolhida)
    except (OSError, ValueError, KeyError, tarfile.TarError) as erro:
        sys.exit(f"Não consegui baixar a voz: {erro}")
