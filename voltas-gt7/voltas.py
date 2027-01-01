#!/usr/bin/env python3
"""Voltas GT7: grava cada volta do Gran Turismo 7 e compara uma com a outra, no navegador."""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from banco import Banco
from simulador import Piloto
from telemetria import Receptor, Separador, ler

PORTA = 8061
AQUI = os.path.dirname(os.path.realpath(__file__))
DADOS = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def ip_valido(texto):
    partes = texto.split(".")
    return len(partes) == 4 and all(p.isascii() and p.isdigit() and int(p) < 256 for p in partes)


def ip_da_tela():
    """Se o tela-ps5 já foi pareado, aproveita o endereço."""
    try:
        with open(os.path.join(DADOS, "tela-ps5", "chaves"), encoding="ascii") as f:
            ip = f.readline().strip()
        return ip if ip_valido(ip) else None
    except (OSError, UnicodeDecodeError):
        return None


def achar_tela():
    # Aberto pelo menu, o PATH pode não ter ~/.local/bin.
    return shutil.which("tela-ps5") or shutil.which(os.path.expanduser("~/.local/bin/tela-ps5"))


class Simulado(threading.Thread):
    """Faz o papel do PS5 na demonstração."""
    erro = None
    ip = "demonstração"

    def __init__(self, separador):
        super().__init__(daemon=True)
        self.separador, self.atual = separador, None

    def recebendo(self):
        return self.atual is not None

    def run(self):
        piloto = Piloto()
        for n in range(1, 7):
            for d in piloto.volta(n, grid=3 if n == 1 else 0):
                self.separador.receber(ler(d))
        while True:
            n += 1
            for d in piloto.volta(n):
                self.atual = ler(d)
                self.separador.receber(self.atual)
                time.sleep(1 / 60)


class App:
    def __init__(self, banco, simular=False, **portas):
        self.banco = banco
        self.simular = simular
        self.novas = 0       # sobe a cada volta salva: a página sabe quando recarregar
        self.erro = None
        separador = Separador(self.ao_completar)
        if simular:
            self.fonte = Simulado(separador)
        else:
            self.fonte = Receptor(separador, **portas)
            self.fonte.ip = banco.ajuste("ip") or ip_da_tela()
        self.fonte.start()

    def ao_completar(self, volta):
        try:
            self.banco.salvar(volta)
            self.novas += 1
            self.erro = None
        except Exception as e:  # a gravação não pode derrubar a recepção
            self.erro = f"Não consegui salvar a última volta: {e}"
            print(self.erro, file=sys.stderr)

    def estado(self):
        p = self.fonte.atual if self.fonte.recebendo() else None
        return {"ip": self.fonte.ip, "recebendo": p is not None, "novas": self.novas, "simular": self.simular,
                "erro": self.erro or self.fonte.erro, "tela": achar_tela() is not None,
                "vivo": {"volta": p.volta, "vel": round(p.vel * 3.6), "marcha": p.marcha,
                         "na_pista": p.na_pista} if p else None}

    def definir_ip(self, ip):
        if self.simular:
            raise ValueError("na demonstração não há PS5")
        if not ip_valido(ip):
            raise ValueError("endereço inválido: use algo como 192.168.0.50")
        self.banco.definir_ajuste("ip", ip)
        self.fonte.ip = ip

    def abrir_tela(self):
        programa = achar_tela()
        if not programa:
            raise ValueError("o tela-ps5 não está instalado")
        filho = subprocess.Popen([programa], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
        threading.Thread(target=filho.wait, daemon=True).start()


class Pedido(BaseHTTPRequestHandler):
    app = None

    def log_message(self, *_):
        pass

    def _responder(self, codigo, corpo, tipo="application/json", **extra):
        if tipo == "application/json":
            corpo = json.dumps(corpo, ensure_ascii=False)
        corpo = corpo.encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for nome, valor in extra.items():
            self.send_header(nome.replace("_", "-"), valor)
        self.end_headers()
        self.wfile.write(corpo)

    def _tratar(self, acao):
        # Só este computador: recusa sites que tentem usar o endereço local por outro nome.
        if self.headers.get("Host", "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
            return self._responder(403, {"erro": "acesso só pelo próprio computador"})
        try:
            acao()
        except LookupError as e:
            self._responder(404, {"erro": str(e.args[0]) if e.args else "não encontrado"})
        except (ValueError, TypeError) as e:
            self._responder(400, {"erro": str(e)})

    def do_GET(self):
        self._tratar(self._get)

    def do_POST(self):
        self._tratar(self._post)

    def _get(self):
        url = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        banco = self.app.banco
        if url.path == "/":
            with open(os.path.join(AQUI, "pagina.html"), encoding="utf-8") as f:
                self._responder(200, f.read(), "text/html")
        elif url.path == "/api/estado":
            self._responder(200, self.app.estado())
        elif url.path == "/api/voltas":
            self._responder(200, banco.listar())
        elif url.path == "/api/comparar":
            self._responder(200, banco.comparar(int(q.get("a", 0)), int(q.get("b", 0))))
        elif url.path == "/api/csv":
            n = int(q.get("id", 0))
            self._responder(200, banco.csv(n), "text/csv",
                            Content_Disposition=f'attachment; filename="volta-{n}.csv"')
        else:
            raise LookupError("página não encontrada")

    def _post(self):
        if self.headers.get("X-Voltas") != "1":  # outro site não consegue mandar este cabeçalho
            return self._responder(403, {"erro": "pedido recusado"})
        tamanho = int(self.headers.get("Content-Length") or 0)
        if not 0 <= tamanho <= 10000:
            raise ValueError("pedido grande demais")
        d = json.loads(self.rfile.read(tamanho) or b"{}")
        if not isinstance(d, dict):
            raise ValueError("pedido inválido")
        app, caminho = self.app, self.path
        if caminho == "/api/ip":
            app.definir_ip(str(d.get("ip", "")).strip())
        elif caminho == "/api/nomear":
            if not app.banco.nomear(d.get("tipo"), int(d.get("id", 0)), str(d.get("nome", "")).strip()[:80]):
                raise LookupError("não encontrado")
        elif caminho == "/api/apagar":
            if not app.banco.apagar(int(d.get("id", 0))):
                raise LookupError("volta não encontrada")
        elif caminho == "/api/tela":
            app.abrir_tela()
        elif caminho == "/api/encerrar":
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        else:
            raise LookupError("página não encontrada")
        self._responder(200, {"ok": True})


def ja_aberto(porta):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/estado", timeout=2) as r:
            return "novas" in json.load(r)
    except (OSError, ValueError):
        return False


def main():
    arg = argparse.ArgumentParser(prog="voltas-gt7", description=__doc__)
    arg.add_argument("ip", nargs="?", help="endereço do PS5 (fica salvo)")
    arg.add_argument("--simular", action="store_true", help="demonstração sem PS5, sem mexer nas suas voltas")
    arg.add_argument("--sem-navegador", action="store_true", help="não abre o navegador")
    arg.add_argument("--porta", type=int, default=PORTA, help=f"porta da página (padrão {PORTA})")
    op = arg.parse_args()
    if op.ip and not ip_valido(op.ip):
        arg.error("endereço inválido: use algo como 192.168.0.50")
    endereco = f"http://127.0.0.1:{op.porta}/"

    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", op.porta), Pedido)
    except OSError:
        if not ja_aberto(op.porta):
            sys.exit(f"A porta {op.porta} está ocupada. Tente: voltas-gt7 --porta {op.porta + 1}")
        print("O Voltas GT7 já está aberto em", endereco)
        if not op.sem_navegador:
            webbrowser.open(endereco)
        return
    servidor.daemon_threads = True

    temp = tempfile.TemporaryDirectory() if op.simular else None
    banco = Banco(os.path.join(temp.name if temp else os.path.join(DADOS, "voltas-gt7"), "voltas.db"))
    try:
        app = App(banco, op.simular)
    except OSError:
        sys.exit("A porta da telemetria (33740) está ocupada. Feche o outro programa que lê o GT7, "
                 "como o engenheiro.py.")
    if op.ip and not op.simular:
        app.definir_ip(op.ip)
    Pedido.app = app

    def sair(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, sair)
    print("Voltas GT7 em", endereco, "(Ctrl+C encerra)", flush=True)
    if not op.sem_navegador:
        webbrowser.open(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    servidor.server_close()
    banco.fechar()
    if temp:
        temp.cleanup()


if __name__ == "__main__":
    main()
