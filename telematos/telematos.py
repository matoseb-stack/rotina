#!/usr/bin/env python3
"""TeleMatos: grava suas voltas no Gran Turismo 7 e no F1, compara, recomenda e fala com você na corrida."""
import argparse
import hashlib
import json
import os
import re
import secrets
import select
import shutil
import signal
import socket
import sqlite3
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

import analise
import catalogo
from banco import CARRO_F1, Banco
from voz import Voz
from engenheiro import Engenheiro, ia_do_ambiente
from f1 import PORTA as PORTA_F1, ReceptorF1
import guias
import importar
from olho import Olho, VoltasLidas, leitor, pasta_da_foto
import perguntas
import treino
from guia import Guia
from recorde import Recordista
from sessao import MODOS, Sessao, conferir_diarias, semana
from simulador import Piloto
from telemetria import PORTA_LOCAL as PORTA_GT7, Receptor, Separador, ler

PORTA = 8061
PORTA_CELULAR = 8062
AQUI = os.path.dirname(os.path.realpath(__file__))
# Lida uma vez só: atualizar o programa com ele aberto não pode tirar a página do ar.
with open(os.path.join(AQUI, "pagina.html"), encoding="utf-8") as _f:
    PAGINA = _f.read()
with open(os.path.join(AQUI, "icone.svg"), encoding="utf-8") as _f:
    ICONE = _f.read()


def _versao():
    """Muda quando qualquer arquivo do programa muda."""
    h = hashlib.sha256()
    for nome in sorted(os.listdir(AQUI)):
        if nome.endswith((".py", ".html", ".json")):
            with open(os.path.join(AQUI, nome), "rb") as f:
                h.update(f.read())
    return h.hexdigest()[:12]


VERSAO = _versao()
# No PS5 estes jogos não enviam telemetria: os tempos são anotados na página.
PELA_TELA = {"acc": "Assetto Corsa Competizione", "ac": "Assetto Corsa"}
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


def meu_ip():
    """Endereço deste computador na rede, para escrever no F1."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # não envia nada: só descobre por qual placa sairia
            return s.getsockname()[0]
    except OSError:
        return None


def trazer_voltas_antigas(destino):
    """Na primeira vez, copia as voltas de quando o programa se chamava Voltas GT7. O arquivo antigo fica."""
    antigo = os.path.join(DADOS, "voltas-gt7", "voltas.db")
    if os.path.exists(destino) or not os.path.exists(antigo):
        return
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    parcial = destino + ".parcial"
    de, para = sqlite3.connect(antigo), sqlite3.connect(parcial)
    try:
        de.backup(para)
    finally:
        para.close()
        de.close()
    os.replace(parcial, destino)


def achar_tela():
    # Aberto pelo menu, o PATH pode não ter ~/.local/bin.
    return shutil.which("tela-ps5") or shutil.which(os.path.expanduser("~/.local/bin/tela-ps5"))


def achar_conta():
    """O programa do tela-ps5 que descobre o código da conta PSN."""
    return shutil.which("tela-ps5-conta") or shutil.which(os.path.expanduser("~/.local/bin/tela-ps5-conta"))


def perguntar_conta(endereco, espera):
    """Roda o tela-ps5-conta com este endereço como resposta. O endereço não vai na linha de comando nem em arquivo."""
    programa = achar_conta()
    if not programa:
        raise ValueError("instale antes o tela-ps5")
    try:
        return subprocess.run([programa], input=endereco + "\n", capture_output=True, text=True, timeout=espera)
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("o programa da conta não respondeu. Tente de novo") from None


def ultima_linha(texto, senao):
    return next((x.strip() for x in reversed(texto.splitlines()) if x.strip()), senao)


def codigo_novo():
    return "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(8))  # sem letras parecidas


class Presenca:
    """Sabe se a página está aberta em algum lugar. Cada página mantém uma ligação, que cai quando ela é fechada."""
    ESPERA = 8                 # segundos sem nenhuma página: dá tempo de recarregar
    ESPERA_CELULAR = 120       # o celular solta a ligação quando a tela apaga

    def __init__(self):
        self.trava = threading.Lock()
        self.abertas, self.fim = 0, None

    def entrar(self):
        with self.trava:
            self.abertas, self.fim = self.abertas + 1, None

    def saiu(self, remoto):
        with self.trava:
            self.abertas -= 1
            if not self.abertas:
                self.fim = time.monotonic() + (self.ESPERA_CELULAR if remoto else self.ESPERA)

    def acabou(self):
        """Falso enquanto nenhuma página foi aberta: o navegador pode demorar."""
        with self.trava:
            return self.fim is not None and time.monotonic() >= self.fim


def vigiar_presenca(presenca, encerrar):
    while not presenca.acabou():
        time.sleep(0.5)
    encerrar()


class Simulado(threading.Thread):
    """Faz o papel do PS5 na demonstração."""
    erro = None
    ip = "demonstração"

    def __init__(self, separador, engenheiro, ao_rival, antes):
        super().__init__(daemon=True)
        self.ao_rival, self.antes = ao_rival, antes
        self.separador, self.engenheiro, self.atual = separador, engenheiro, None
        self.pronto = self.pausado = False

    def recebendo(self):
        return not self.pausado and self.atual is not None

    def run(self):
        outro = Separador(lambda v: self.ao_rival({**v, "piloto": "Rival de mentira"}))
        rival = Piloto(sorte=5)
        for n in (1, 2, 3):
            for d in rival.volta(n):
                outro.receber(ler(d))
        piloto = Piloto()
        for n in range(1, 7):
            for d in piloto.volta(n, grid=3 if n == 1 else 0):
                self.separador.receber(ler(d))
        # Posições de mentira, para ouvir como o engenheiro fala delas.
        corrida = [(8, 9.4), (7, 8.8), (7, 8.1), (6, 7.0), (7, 7.5), (6, 6.2), (5, 5.1), (4, 4.0), (3, 2.6), (2, 0.9),
                   (1, None)]
        passos = 0
        self.pronto = True  # as primeiras voltas só enchem a lista, sem falar
        while True:
            n += 1
            for d in piloto.volta(n):
                while self.pausado:
                    time.sleep(0.2)
                self.atual = ler(d)
                self.antes(self.atual)
                self.engenheiro.receber(self.atual)
                self.separador.receber(self.atual)
                if passos % 1500 == 300:
                    pos, lider = corrida[min(passos // 1500, len(corrida) - 1)]
                    self.engenheiro.leitura({"posicao": pos, "carros": 12, "lider_s": lider})
                passos += 1
                time.sleep(1 / 60)


class Ponte:
    """Entrega cada pacote ao engenheiro e ao gravador de voltas."""

    def __init__(self, separador, engenheiro, antes=None):
        self.separador, self.engenheiro = separador, engenheiro
        self.antes = antes or (lambda p: None)     # recebe o pacote primeiro
        self.recordista = None   # gravando um replay: nada conta como volta sua, e o engenheiro cala

    def descartar(self):
        if self.recordista:
            self.recordista.descartar()
        self.separador.descartar()
        self.engenheiro.ant = None  # outra sessão: combustível e posição começam do zero

    def receber(self, p):
        r = self.recordista
        if r:
            r.receber(p)
            if r.pronto and (p.carregando or not p.na_pista):
                self.recordista = None     # o replay acabou: volta ao normal
                self.descartar()
            return
        self.antes(p)
        self.engenheiro.reabastece = p.nome_carro is None  # só o F1 informa o nome, e nele não há reabastecimento
        self.engenheiro.receber(p)
        self.separador.receber(p)


class App:
    def __init__(self, banco, simular=False, ia=None, mudo=False, ler_tela=None, porta_f1=PORTA_F1, economica=False, **portas):
        self.banco = banco
        self.simular = simular
        self.conta_psn, self.trava_parear = None, threading.Lock()     # o código da conta fica só na memória
        self.presenca, self.telas = Presenca(), []      # `telas`: as janelas do tela-ps5 abertas daqui
        self.novas = 0       # sobe a cada volta salva: a página sabe quando recarregar
        self.erro = None
        separador = self.separador_gt7 = Separador(self.ao_completar)
        self.separador_f1 = Separador(self.ao_completar)
        self.servidor_celular, self.codigo = None, banco.ajuste("codigo")
        self.voz = Voz(not mudo and banco.ajuste("voz") != "0", nome=banco.ajuste("qual_voz"))
        self.voz.start()
        self.engenheiro = Engenheiro(self.voz.dizer, ia, int(banco.ajuste("duracao") or 0), self.voz.frear)
        self.engenheiro.frear = banco.ajuste("frear") or "tudo"
        self.engenheiro.ao_vivo = banco.ajuste("ao_vivo") != "0"
        self.olho, self.ler_tela, self.economica = None, ler_tela, economica
        self.jogo = banco.ajuste("jogo")
        if self.jogo not in treino.JOGOS:
            self.jogo = "gt7"
        self.chave = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        self.busca = {"buscando": False, "feitas": 0, "erro": None}
        self.trava_busca = threading.Lock()
        self.lidas = VoltasLidas(self.ao_ler_volta)
        self.pista_agora = self.nome_agora = None
        self.sessao = Sessao()
        self.sessao.diarias = self._diarias()
        self.f1 = self.ponte = None
        self.recorde = None      # o que aconteceu com o último replay gravado
        if simular:
            self.gt7 = Simulado(separador, self.engenheiro, self.ao_rival, self.ao_pacote)
        else:
            self.ponte = Ponte(separador, self.engenheiro, self.ao_pacote)
            self.gt7 = Receptor(self.ponte, **portas)
            self.gt7.ip = banco.ajuste("ip") or ip_da_tela()
            self.f1 = ReceptorF1(Ponte(self.separador_f1, self.engenheiro), self.ao_placar_f1, porta_f1,
                                  self.ao_rival)
            self.f1.start()
        if ler_tela and not simular:
            self.definir_olho(True)
        self.gt7.start()

    @property
    def fonte(self):
        """De onde está vindo a telemetria agora."""
        return self.f1 if self.f1 and self.f1.recebendo() else self.gt7

    def ao_placar_f1(self, placar):
        return self.engenheiro.leitura(placar)

    # ---------- tipo de corrida e perguntas ----------

    def _diarias(self):
        """As corridas diárias anotadas, se ainda forem as desta semana."""
        d = json.loads(self.banco.ajuste("diarias") or "{}")
        return d.get("lista", []) if d.get("semana") == semana() else []

    def ao_pacote(self, p):
        s = self.sessao
        if p.volta < 1 and not s.na_corrida:
            self.nome_agora = None
        if s.receber(p, self.nome_agora):
            modo, _ = s.qual()
            if modo in ("lobby", "diaria", "sport"):
                self.engenheiro.dizer(f"{MODOS[modo]}. Boa corrida!", False, 10)
        self.banco.ajustes_bloqueados = s.ajustes_bloqueados()

    def definir_sessao(self, d):
        s = self.sessao
        if "diarias" in d:
            lista = conferir_diarias(d["diarias"])
            self.banco.definir_ajuste("diarias", json.dumps({"semana": semana(), "lista": lista}, ensure_ascii=False))
            s.diarias = lista
        if "modo" in d:
            if d["modo"] and d["modo"] not in MODOS:
                raise ValueError("tipo de corrida desconhecido")
            s.escolha, s.bop = d["modo"] or None, None
        if "bop" in d:
            s.bop = bool(d["bop"])
        self.banco.ajustes_bloqueados = s.ajustes_bloqueados()

    def perguntar(self, qual):
        """Responde na voz do engenheiro e devolve o texto."""
        if qual == "repetir":
            falas = self.voz.mensagens()
            texto = falas[-1]["texto"] if falas else "Ainda não falei nada."
        else:
            fonte = self.fonte
            texto = perguntas.responder(qual, self.engenheiro, fonte.atual if fonte.recebendo() else None)
        self.voz.dizer(texto, True)
        return texto

    def falta_para_ver(self):
        """O que impede o engenheiro de ver a tela, ou None."""
        if self.simular:
            return "na demonstração não há tela do PS5"
        if not self.ler_tela and not self.chave:
            return "abra o programa com a chave da API"
        if not self.ler_tela and not achar_tela():
            return "instale o tela-ps5"
        return None

    def definir_olho(self, ligar):
        """Liga ou desliga a leitura da tela. Não fica salvo: é pago, então começa sempre desligado."""
        if ligar and not self.olho:
            falta = self.falta_para_ver()
            if falta:
                raise ValueError(f"para o engenheiro ver a tela, {falta}")
            ler = self.ler_tela or leitor(self.chave, self.economica)
            self.foto = os.path.join(pasta_da_foto(), "tela.jpg")
            self.lidas = VoltasLidas(self.ao_ler_volta)
            self.olho = Olho(self.foto, lambda jpeg: ler(jpeg, PELA_TELA.get(self.jogo, "Gran Turismo 7")),
                             self.correndo, self.ao_ler_tela)
            self.olho.start()
        elif not ligar and self.olho:
            olho, self.olho = self.olho, None
            olho.parar.set()
            olho.join(1)
            shutil.rmtree(os.path.dirname(self.foto), ignore_errors=True)

    def ao_ler_tela(self, d):
        if self.jogo in PELA_TELA:
            self.engenheiro.leitura(d)
            self.lidas.receber(d)
            return
        s = self.sessao
        if s.na_corrida:
            self.engenheiro.leitura(d)
        else:
            s.leituras += 1
        if d.get("modo"):
            s.lida = d["modo"]

    def ao_ler_volta(self, numero, tempo_ms, melhor_ms, anterior_ms):
        self.banco.salvar_lida(self.jogo, numero, tempo_ms)
        self.novas += 1
        self.engenheiro.volta(numero, tempo_ms, melhor_ms, anterior_ms=anterior_ms)

    def definir_jogo(self, jogo):
        """A aba só escolhe o que a página mostra: a telemetria de qualquer jogo continua sendo gravada."""
        if jogo not in treino.JOGOS:
            raise ValueError("jogo desconhecido")
        self.jogo = jogo
        self.banco.definir_ajuste("jogo", jogo)
        self.busca["erro"] = None
        if self.olho:
            self.lidas = VoltasLidas(self.ao_ler_volta)
            self.engenheiro.ant = None
            self.engenheiro._nova_corrida()

    def anotar(self, d):
        """Volta escrita à mão, para os jogos sem telemetria."""
        if self.jogo not in PELA_TELA:
            raise ValueError("neste jogo as voltas são gravadas sozinhas")
        pista, carro, piloto = (str(d.get(c, "")).strip()[:80] for c in ("pista", "carro", "piloto"))
        if not pista or not carro:
            raise ValueError("escreva a pista e o carro")
        self.banco.salvar_lida(self.jogo, 0, treino.ler_tempo(d.get("tempo", "")), pista, carro, piloto or None)
        self.novas += 1

    def recomendar(self, pista, carro):
        """(o que a página mostra, o que vai para a IA)."""
        if self.jogo in PELA_TELA:
            nomes = str(pista or "").strip()[:80], str(carro or "").strip()[:80]
            lidas = [v for v in self.banco.listar_lidas(self.jogo) if (v["pista"], v["carro"]) == nomes]
            tempos = [v["tempo_ms"] for v in lidas if not v["piloto"]]
            manual = preparo = ref = foto = conjunto = None
            frenagens = []
            locais = {"itens": treino.dos_tempos(tempos), "curvas": []}
            melhor = min(tempos, default=None)
            rivais = treino.dos_rivais(melhor, [v for v in lidas if v["piloto"]])
        else:
            pista, carro = int(pista or 0), int(carro or 0)
            nomes = self.banco.nomes(pista, carro)
            m, outras, pontos = self.banco.para_treino(pista, carro, treino.VOLTAS)
            r = self.banco.rival(pista, carro)
            locais = treino.das_voltas(m, outras, pontos) if m else {"itens": [], "curvas": []}
            melhor = m and m["tempo_ms"]
            manual = self.banco.manual(carro)
            if m and manual:
                locais["itens"] += treino.da_embreagem(outras[0] if outras else m)
            locais["itens"] += treino.dos_preparos(self.banco.por_preparo(pista, carro))
            preparo = {"nome": "com BoP", "pecas": {}} if self.banco.ajustes_bloqueados and self.jogo == "gt7" else self.banco.preparo_em_uso(carro)
            conjunto = self.banco.conjunto(pista, carro) if self.jogo == "gt7" and m else None
            frenagens, rivais, curvas = [], [], []
            if m:
                curvas = analise.guia(m["dados"], pontos)["curvas"]
                frenagens = analise.frenagens(
                    [{"de": f"volta {m['numero']}", "minha": True, "dados": m["dados"]}]
                    + self.banco.para_frear(pista, carro, m["id"], 4), curvas)
                if outras:
                    locais["itens"] += treino.da_aderencia(analise.comparar(outras[0]["dados"], m["dados"], pontos)["curvas"])
                locais["itens"] += treino.das_medidas((outras or [m])[:3], curvas, preparo)
            elif r and not r["outro_carro"]:      # você ainda não andou: mostra como a outra pessoa freia
                curvas = analise.guia(r["dados"], self.banco.traco(pista))["curvas"]
                frenagens = analise.frenagens([{"de": r["piloto"], "minha": False, "dados": r["dados"]}], curvas)
            ref = m["id"] if m else r["id"] if r else None
            foto = treino.foto_da_pista(self.banco.traco(pista), curvas, frenagens, locais["curvas"])
            if foto and m:
                foto.update(numero=m["numero"], tempo_ms=m["tempo_ms"], outras=[v["numero"] for v in outras])
            if r:
                rivais = treino.contra(m, r, pontos) if m else treino.dos_rivais(None, [r])
        guia = guias.da_pista(nomes[0]) if self.jogo == "gt7" else None
        mostrar = {"conjunto": conjunto, "guias": guia, "ref": ref, "foto": foto, "voltas": locais["itens"], "rivais": rivais, "frenagens": frenagens, "pista": nomes[0], "carro": nomes[1], "jogo": treino.JOGOS[self.jogo],
                   "internet": self.banco.dicas(self.jogo, *nomes) if all(nomes) else None}
        enviar = {"jogo": treino.JOGOS[self.jogo], "pista": nomes[0], "carro": nomes[1],
                  "cambio_manual_com_embreagem": manual, "modificacoes_do_carro": preparo, "recomendacoes_ja_dadas": locais["itens"],
                  "pontos_de_frenagem": [{"curva": f["curva"], "metros_antes_do_ponto_mais_lento": f["antes"],
                                          "forca": f["forca"], "em_linha_reta": f["reto"], "aliviando_ate_o_apice": f["arrasta"],
                                          "medido_em": f["de"], "outro_piloto": f["rival"],
                                          "velocidade_kmh": f["vel"], "marcha": f["marcha"], "minima_kmh": f["vmin"],
                                          "ele_freia_em_media_m_depois": f["voce"]} for f in frenagens], "contra_outro_piloto": rivais,
                  "marcos_de_freada_de_guias_do_gt7": guia and [f"{i['onde']}: {i['marco']}" for i in guia["itens"]],
                  "melhor_volta": treino.relogio(melhor) if melhor else None,
                  "curvas_em_media_contra_a_melhor_volta": locais["curvas"]}
        return mostrar, enviar

    def buscar(self, pista, carro):
        """Pesquisa na internet em segundo plano. Só quando você clica: é pago."""
        if not self.chave:
            raise ValueError("para buscar na internet, abra o programa com a chave da API")
        jogo, (_, dados) = self.jogo, self.recomendar(pista, carro)
        if not dados["pista"] or not dados["carro"]:
            raise ValueError("dê antes o nome da pista e do carro")
        with self.trava_busca:
            if self.busca["buscando"]:
                raise ValueError("já há uma busca em andamento")
            self.busca.update(buscando=True, erro=None)

        def trabalhar():
            erro = None
            try:
                self.banco.salvar_dicas(jogo, dados["pista"], dados["carro"], treino.da_internet(dados, self.chave))
            except Exception as e:  # rede, limite, recusa, resposta estranha
                erro = treino.explicar(e)
                print(f"Busca na internet falhou: {type(e).__name__}: {e}", file=sys.stderr)
            self.busca.update(buscando=False, erro=erro, feitas=self.busca["feitas"] + 1)
        threading.Thread(target=trabalhar, daemon=True).start()

    def importar(self, piloto, carro_aberto, conteudo):
        """Volta de outro piloto, de um arquivo. Devolve o número dela no banco."""
        if self.jogo in PELA_TELA:
            raise ValueError("neste jogo, anote o tempo do outro piloto")
        piloto = str(piloto or "").strip()[:40] or "Outro piloto"
        amostras, tempo, nome, carro = importar.ler(conteudo)
        if self.jogo == "f1" or not (carro or nome):
            carro, nome = int(carro_aberto or 0) or self.banco.carro_pelo_nome("Carro importado"), None
        ident = self.banco.salvar({
            "amostras": amostras, "tempo_ms": tempo, "numero": 0, "largada": False, "piloto": piloto,
            "carro": carro or self.banco.carro_pelo_nome(nome), "nome_carro": nome})
        self.novas += 1
        return ident

    def ao_rival(self, volta):
        try:
            self.banco.salvar(volta)
            self.novas += 1
        except Exception as e:
            print(f"Não consegui salvar a volta do rival: {e}", file=sys.stderr)

    # ---------- recordes ----------

    def definir_recorde(self, ligar, piloto=""):
        """Liga a gravação da volta de um replay do GT7. Desliga sozinha depois de gravar uma."""
        if not self.ponte:
            raise ValueError("na demonstração não há PS5")
        r = self.ponte.recordista
        if ligar and not r:
            self.definir_pausa(False)
            piloto = str(piloto or "").strip()[:40] or "Recorde do GT7"
            self.recorde = None
            self.ponte.descartar()
            self.ponte.recordista = Recordista(lambda volta: self.ao_recorde({**volta, "piloto": piloto}))
        elif not ligar and r:
            r.parar()
            self.ponte.recordista = None
            self.ponte.descartar()
            if not r.pronto:
                self.recorde = {"erro": "Nenhuma volta inteira foi gravada. Deixe o replay passar do começo ao fim da volta."}

    def ao_recorde(self, volta):
        try:
            ident = self.banco.salvar(volta)
            pista = self.banco.pista_da_volta(ident)
            nomes = self.banco.nomes(pista, volta["carro"])
            freou = max(a[5] for a in volta["amostras"]) > 10
            self.recorde = {"id": ident, "pista": pista, "carro": volta["carro"], "texto":
                            f"Gravei a volta de {volta['piloto']}: {treino.relogio(volta['tempo_ms'])}, "
                            f"{nomes[0] or 'pista sem nome'}, {nomes[1] or 'carro sem nome'}."
                            + ("" if freou else " O jogo não informou o freio neste replay, então não dá para ver onde a pessoa freia.")}
            self.novas += 1
            self.engenheiro.guia = Guia(self.banco.guia(ident))    # já vale na próxima volta com este carro
        except Exception as e:
            self.recorde = {"erro": f"Não consegui salvar a volta do replay: {e}"}
            print(self.recorde["erro"], file=sys.stderr)

    # ---------- celular ----------

    def definir_celular(self, ligar, porta=PORTA_CELULAR):
        """Abre (ou fecha) a página para a rede de casa, só para quem tem o código."""
        if ligar and not self.servidor_celular:
            self.codigo = self.codigo or codigo_novo()
            try:
                s = ThreadingHTTPServer(("0.0.0.0", porta), PedidoCelular)
            except OSError:
                raise ValueError(f"a porta {porta} está ocupada por outro programa") from None
            s.daemon_threads = True
            self.servidor_celular = s
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.banco.definir_ajuste("codigo", self.codigo)
        elif not ligar:
            self.codigo = None       # quem tinha o endereço antigo não entra mais
            self.banco.definir_ajuste("codigo", "")
            s, self.servidor_celular = self.servidor_celular, None
            if s:
                s.shutdown()
                s.server_close()

    def endereco_celular(self):
        s = self.servidor_celular
        return f"http://{meu_ip() or 'IP-DO-COMPUTADOR'}:{s.server_port}/{self.codigo}" if s else None

    def menu_novo(self, p):
        """No GT7, olha até 3 vezes o menu antes da corrida, para saber o tipo dela."""
        s = self.sessao
        return bool(p and not p.pausado and not p.carregando and p.volta < 1 and not s.lida and not s.escolha and s.leituras < 3)

    def correndo(self):
        """Se vale a pena ler a tela agora."""
        if self.pausado:
            return False
        if self.fonte is self.f1:    # o F1 já informa tudo
            return False
        if self.jogo in PELA_TELA:
            return True
        p = self.gt7.atual if self.gt7.recebendo() else None
        return bool(p and p.na_pista and not p.pausado and not p.carregando and p.volta >= 1) or self.menu_novo(p)

    def fechar(self):
        if self.servidor_celular:
            self.servidor_celular.shutdown()
            self.servidor_celular.server_close()
        self.definir_olho(False)
        self.voz.fechar()
        for t in self.telas:
            if t.poll() is None:
                t.terminate()

    def ao_completar(self, volta):
        try:
            modo = self.sessao.qual()[0] if volta["carro"] < CARRO_F1 else None
            ident = self.banco.salvar({**volta, "modo": modo})
            self.novas += 1
            self.erro = None
            self.pista_agora = self.banco.pista_da_volta(ident)
            self.nome_agora = self.banco.nomes(self.pista_agora, volta["carro"])[0]
        except Exception as e:  # a gravação não pode derrubar a recepção
            self.erro = f"Não consegui salvar a última volta: {e}"
            print(self.erro, file=sys.stderr)
            return
        if self.simular and not self.gt7.pronto:
            return
        try:
            melhor = self.banco.melhor_antes(ident)
            curvas = self.banco.comparar(ident, melhor[0])["curvas"] if melhor and not volta["largada"] else ()
            ref = self.banco.guia(ident)
            self.engenheiro.volta(volta["numero"], volta["tempo_ms"], melhor and melhor[1], curvas,
                                  self.banco.tempo_anterior(ident), ref,
                                  treino.medidas_curtas(self.banco.medidas(ident, ref["curvas"])))
            if self.banco.manual(volta["carro"]):
                total, sem = analise.reducoes({"t": [a[0] for a in volta["amostras"]], **{
                    c: [a[i] for a in volta["amostras"]] for c, i in (("acel", 4), ("freio", 5), ("marcha", 6))}})
                if sem >= 2:
                    self.engenheiro.dizer(f"Faltou ponta-taco em {sem} de {total} reduções. "
                                          "Toque no acelerador ao reduzir, sem soltar o freio.")
        except Exception as e:
            print(f"O engenheiro não conseguiu comentar a volta: {e}", file=sys.stderr)

    def estado(self):
        fonte = self.fonte
        p = fonte.atual if fonte.recebendo() else None
        aviso = self.olho and self.olho.aviso
        if self.jogo in PELA_TELA and not self.olho:
            aviso = f"O {PELA_TELA[self.jogo]} não envia telemetria no PS5, então o engenheiro não fala nele."
        return {"versao": VERSAO, "ip": self.gt7.ip, "le_tela": self.olho is not None, "falta_para_ver": self.falta_para_ver(), "jogo": self.jogo,
                "fonte": "F1" if fonte is self.f1 else "GT7", "meu_ip": meu_ip(),
                "pausado": self.pausado, "gravando": bool(self.ponte and self.ponte.recordista), "recorde": self.recorde,
                "celular": self.endereco_celular(), "remoto": False,
                "sessao": self.sessao.estado(), "perguntas": perguntas.PERGUNTAS,
                "busca": {**self.busca, "tem_chave": bool(self.chave)}, "recebendo": p is not None, "novas": self.novas, "simular": self.simular,
                "erro": self.erro or self.gt7.erro or (self.f1 and self.f1.erro), "tela": achar_tela() is not None, "pareado": ip_da_tela(),
                "radio": {"mensagens": self.voz.mensagens(), "voz": self.voz.ligada,
                          "tem_voz": self.voz.funciona, "natural": self.voz.natural, "qual": self.voz.nome, "vozes": self.voz.opcoes(),
                          "baixando": self.voz.baixando, "falha_voz": self.voz.falha, "frear": self.engenheiro.frear, "duracao": self.engenheiro.duracao_min,
                          "ia": self.engenheiro.ia is not None, "ia_falhou": self.engenheiro.ia_falhou,
                          "ao_vivo": self.engenheiro.ao_vivo, "posicao": self.engenheiro.posicao,
                          "carros": self.engenheiro.tela.get("carros"), "lider": self.engenheiro.tela.get("lider_s"),
                          "aviso": aviso},
                "vivo": {"volta": p.volta, "vel": round(p.vel * 3.6), "marcha": p.marcha,
                         "na_pista": p.na_pista} if p else None}

    def ao_vivo(self, conhecida):
        """O que está acontecendo agora. O traçado só vai quando a página ainda não o tem."""
        fonte = self.fonte
        p = fonte.atual if fonte.recebendo() else None
        if not p:
            return {"eu": None, "carros": [], "pista": None}
        f1 = fonte is self.f1
        t = self.banco.tracado(None if f1 else self.pista_agora, p.nome_pista)
        if t and min((x - p.x) ** 2 + (z - p.z) ** 2 for x, z in t[1][::4]) > 300 ** 2:
            t = None                 # o piloto mudou de pista
        e = self.engenheiro
        saida = {"fonte": "F1" if f1 else "GT7", "pista": t and t[0],
                 "nome_pista": p.nome_pista or (t and self.banco.nomes(t[0], p.carro)[0]),
                 "nome_carro": p.nome_carro or self.banco.nomes(0, p.carro)[1] or f"Carro {p.carro}",
                 "carros": self.f1.tradutor.vivo if f1 else [],
                 "eu": {"x": round(p.x, 1), "z": round(p.z, 1), "vel": p.vel * 3.6, "marcha": p.marcha,
                        "acel": round(p.acel), "freio": round(p.freio), "rpm": round(p.rpm), "volta": p.volta,
                        "total": p.total, "combustivel": round(p.combustivel, 1), "ultima": max(0, p.ultima),
                        "pneus": [round(x) for x in p.pneus], "agua": round(p.agua), "oleo": round(p.oleo),
                        "na_pista": p.na_pista, "posicao": e.posicao, **self._por_dentro(p, f1)}}
        if t and t[0] != conhecida:
            saida["tracado"] = [[round(x, 1), round(z, 1)] for x, z in t[1][::2]]
        return saida

    def _por_dentro(self, p, f1):
        """O resto do que o jogo informa sobre o carro."""
        m = p.mais
        if not m:
            return {}
        g = (self.separador_f1 if f1 else self.separador_gt7).forca

        def arredondar(v, casas=0):
            if v is None:
                return None
            return [arredondar(x, casas) for x in v] if isinstance(v, tuple) else round(v, casas)
        saida = {c: arredondar(getattr(m, c), casas) for c, casas in (
            ("turbo", 2), ("oleo_bar", 1), ("tanque", 0), ("volante", 0), ("abs", 0), ("tc", 0), ("torque", 0),
            ("marchas", 3), ("freios", 0))}
        return {**saida, "g": arredondar(g, 2), "deslize": m.deslize and [round(x * 100) for x in m.deslize],
                "suspensao": m.suspensao and [round(x * 1000) for x in m.suspensao],
                "altura": None if m.altura is None else round(m.altura * 1000),
                **{c: getattr(m, c) for c in ("sugerida", "vmax", "luz", "auxilios", "fora", "categoria")},
                "posicao_jogo": m.posicao if (m.posicao or 0) > 0 else None,
                "hora": None if m.hora is None else m.hora // 60000 % 1440}

    def definir_ip(self, ip):
        if self.simular:
            raise ValueError("na demonstração não há PS5")
        if not ip_valido(ip):
            raise ValueError("endereço inválido: use algo como 192.168.0.50")
        self.banco.definir_ajuste("ip", ip)
        self.gt7.ip = ip

    @property
    def pausado(self):
        return self.gt7.pausado

    def definir_pausa(self, pausar):
        """Para ou retoma o ao vivo: telemetria, gravação de voltas, engenheiro e leitura da tela.

        Não fica salvo: o programa sempre abre ao vivo, para você não perder voltas sem perceber."""
        if pausar and self.ponte and self.ponte.recordista:
            self.definir_recorde(False)
        for fonte in (self.gt7, self.f1):
            if fonte:
                fonte.pausado = pausar

    def definir_radio(self, d):
        duracao = int(d.get("duracao", self.engenheiro.duracao_min) or 0)
        if not 0 <= duracao <= 1440:
            raise ValueError("a duração vai de 0 a 1440 minutos")
        self.voz.ligada = bool(d.get("voz", self.voz.ligada))
        self.engenheiro.duracao_min = duracao
        if "ao_vivo" in d:
            self.engenheiro.ao_vivo = bool(d["ao_vivo"])
            self.banco.definir_ajuste("ao_vivo", "1" if d["ao_vivo"] else "0")
        if "frear" in d:
            if d["frear"] not in ("tudo", "hora", "nada"):
                raise ValueError("opção desconhecida")
            self.engenheiro.frear = d["frear"]
            self.banco.definir_ajuste("frear", d["frear"])
        if "voz" in d:  # --mudo vale só para esta vez
            self.banco.definir_ajuste("voz", "1" if self.voz.ligada else "0")
        self.banco.definir_ajuste("duracao", str(duracao))

    def definir_voz(self, nome):
        self.voz.pedir(nome)
        self.banco.definir_ajuste("qual_voz", nome)

    def ouvir_voz(self):
        if not self.voz.ligada:
            raise ValueError("marque Falar em voz alta para ouvir")
        self.voz.dizer("Oi! Sou eu, seu engenheiro. Curva 6: freie 120 metros antes do ápice, terceira marcha. Vamos juntos!")

    def entrada_psn(self):
        """O endereço de login da Sony e se a conta já foi confirmada."""
        saida = perguntar_conta("", 10).stdout
        return {"endereco": next((x.strip() for x in saida.splitlines() if x.startswith("https://")), None),
                "confirmada": self.conta_psn is not None}

    def confirmar_conta(self, endereco):
        endereco = endereco.strip()
        if not endereco.startswith("https://remoteplay.dl.playstation.net/") or len(endereco.split()) != 1:
            raise ValueError("copie o endereço inteiro da página final, a que mostra só “redirect”")
        r = perguntar_conta(endereco, 50)
        conta = ultima_linha(r.stdout, "")
        if r.returncode or not re.fullmatch(r"[A-Za-z0-9+/]{11}=", conta):
            raise ValueError(ultima_linha(r.stderr, "não consegui confirmar a conta. Entre de novo"))
        self.conta_psn = conta

    def parear(self, ip, pin):
        programa = achar_tela()
        if not programa:
            raise ValueError("instale antes o tela-ps5")
        if not self.conta_psn:
            raise ValueError("confirme antes a conta do PS5")
        if not ip_valido(ip):
            raise ValueError("endereço inválido: use algo como 192.168.0.50")
        if not re.fullmatch("[0-9]{8}", pin):
            raise ValueError("o número que aparece no PS5 tem 8 dígitos")
        if not self.trava_parear.acquire(blocking=False):
            raise ValueError("o pareamento já está em andamento")
        try:
            r = subprocess.run([programa, "parear", ip, self.conta_psn, pin], stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=90)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("o PS5 não respondeu. Confira o IP e gere outro número") from None
        finally:
            self.trava_parear.release()
        if r.returncode:
            raise ValueError(ultima_linha(r.stderr, "não pareou. Gere outro número no PS5 e tente de novo"))
        self.conta_psn = None
        if not self.simular:
            self.definir_ip(ip)

    def abrir_tela(self):
        programa = achar_tela()
        if not programa:
            raise ValueError("o tela-ps5 não está instalado")
        if not ip_da_tela():
            raise ValueError("falta parear com o PS5: veja Tela do PS5, em Ajustes")
        comando = [programa]
        if self.olho:
            ajuda = subprocess.run([programa, "--help"], capture_output=True, text=True, timeout=10).stdout
            if "--foto-pedida" not in ajuda:
                raise ValueError("o tela-ps5 instalado é antigo: rode de novo o instalar.sh dele")
            comando += ["--720", "--foto-pedida", self.foto]  # 720p basta para ler os números e pesa menos
        filho = subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
        self.telas = [t for t in self.telas if t.poll() is None] + [filho]
        threading.Thread(target=filho.wait, daemon=True).start()


class Pedido(BaseHTTPRequestHandler):
    app = None
    remoto = False

    def log_message(self, *_):
        pass

    def _responder(self, codigo, corpo, tipo="application/json", **extra):
        if tipo == "application/json":
            corpo = json.dumps(corpo, ensure_ascii=False)
        if isinstance(corpo, str):
            corpo, tipo = corpo.encode(), tipo + "; charset=utf-8"
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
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
        self._executar(acao)

    def _executar(self, acao):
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
            self._responder(200, PAGINA, "text/html")
        elif url.path == "/api/estado":
            e = self.app.estado()
            self._responder(200, {**e, "remoto": True, "celular": None, "tela": False} if self.remoto else e)
        elif url.path == "/api/presenca":
            self._presenca()
        elif url.path == "/api/psn":
            self._responder(200, self.app.entrada_psn())
        elif url.path == "/icone.svg":
            self._responder(200, ICONE, "image/svg+xml")
        elif url.path == "/app.webmanifest":
            self._responder(200, json.dumps({
                "name": "TeleMatos", "short_name": "TeleMatos", "lang": "pt-BR", "display": "standalone",
                "start_url": f"/{self.app.codigo}" if self.remoto else "/", "scope": "/",
                "background_color": "#f4f5f7", "theme_color": "#ffffff",
                "icons": [{"src": "/icone.svg", "sizes": "any", "type": "image/svg+xml"}]}), "application/manifest+json")
        elif url.path == "/api/voltas":
            self._responder(200, {**banco.listar(self.app.jogo), "lidas": banco.listar_lidas(self.app.jogo),
                                  "extras": banco.extras(self.app.jogo), "preparos": banco.preparos()})
        elif url.path == "/api/aovivo":
            self._responder(200, self.app.ao_vivo(int(q.get("pista") or 0)))
        elif url.path == "/api/catalogo":
            self._responder(200, {"carros": sorted(catalogo.CARROS.items(), key=lambda c: c[1].casefold()), "pistas": catalogo.PISTAS,
                                  "pecas": catalogo.PECAS})
        elif url.path == "/api/comparar":
            self._responder(200, banco.comparar(int(q.get("a", 0)), int(q.get("b", 0))))
        elif url.path == "/api/recomendar":
            self._responder(200, self.app.recomendar(q.get("pista"), q.get("carro"))[0])
        elif url.path == "/api/fala":
            self._responder(200, self.app.voz.som(int(q.get("n", -1))), "audio/wav")
        elif url.path == "/api/csv":
            n = int(q.get("id", 0))
            self._responder(200, banco.csv(n), "text/csv",
                            Content_Disposition=f'attachment; filename="volta-{n}.csv"')
        else:
            raise LookupError("página não encontrada")

    def _presenca(self):
        """Segura a ligação enquanto a página estiver aberta."""
        self.close_connection = True
        presenca = self.app.presenca
        presenca.entrar()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b"retry: 1000\n\n")
            while not select.select([self.connection], [], [], 15)[0]:
                self.wfile.write(b":\n\n")     # descobre o celular que sumiu da rede sem avisar
        except OSError:
            pass
        finally:
            presenca.saiu(self.remoto)

    def _post(self):
        if self.headers.get("X-Voltas") != "1":  # outro site não consegue mandar este cabeçalho
            return self._responder(403, {"erro": "pedido recusado"})
        tamanho = int(self.headers.get("Content-Length") or 0)
        url = urllib.parse.urlparse(self.path)
        if not 0 <= tamanho <= (importar.MAXIMO if url.path == "/api/importar" else 10000):
            self.close_connection = True
            raise ValueError("pedido grande demais")
        if url.path == "/api/importar":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
            return self._responder(200, {"id": self.app.importar(q.get("piloto"), q.get("carro"), self.rfile.read(tamanho))})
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
        elif caminho == "/api/anotar":
            app.anotar(d)
        elif caminho == "/api/apagar-lida":
            if not app.banco.apagar_lida(int(d.get("id", 0))):
                raise LookupError("volta não encontrada")
        elif caminho == "/api/buscar":
            app.buscar(d.get("pista"), d.get("carro"))
        elif caminho == "/api/jogo":
            app.definir_jogo(str(d.get("jogo")))
        elif caminho == "/api/radio":
            app.definir_radio(d)
        elif caminho == "/api/sessao":
            app.definir_sessao(d)
        elif caminho == "/api/perguntar":
            return self._responder(200, {"texto": app.perguntar(str(d.get("qual")))})
        elif caminho == "/api/voz":
            app.definir_voz(str(d.get("nome")))
        elif caminho == "/api/ouvir":
            app.ouvir_voz()
        elif caminho == "/api/tela":
            app.abrir_tela()
        elif caminho == "/api/conta":
            app.confirmar_conta(str(d.get("endereco", "")))
        elif caminho == "/api/parear":
            app.parear(str(d.get("ip", "")).strip(), "".join(str(d.get("pin", "")).split()))
        elif caminho == "/api/manual":
            if not app.banco.definir_manual(int(d.get("id", 0)), bool(d.get("manual"))):
                raise LookupError("carro não encontrado")
        elif caminho == "/api/nota":
            return self._responder(200, {"id": app.banco.anotar_ponto(
                int(d.get("pista") or 0), float(d.get("s") or 0), str(d.get("texto", "")).strip()[:200])})
        elif caminho == "/api/apagar-nota":
            if not app.banco.apagar_nota(int(d.get("id", 0))):
                raise LookupError("anotação não encontrada")
        elif caminho == "/api/filtros":
            app.banco.salvar_filtros(d.get("filtros"))
        elif caminho == "/api/adicionar":
            carro = app.banco.adicionar(app.jogo, d.get("tipo"), str(d.get("nome", "")).strip()[:80])
            return self._responder(200, {"carro": carro})
        elif caminho == "/api/remover":
            if not app.banco.remover(int(d.get("id", 0))):
                raise LookupError("não está mais na lista")
        elif caminho == "/api/preparo":
            return self._responder(200, {"id": app.banco.salvar_preparo(
                int(d.get("id") or 0), int(d.get("carro") or 0), str(d.get("nome", "")).strip()[:40], d.get("dados"))})
        elif caminho == "/api/usar-preparo":
            app.banco.usar_preparo(int(d.get("carro") or 0), int(d.get("id") or 0))
        elif caminho == "/api/apagar-preparo":
            if not app.banco.apagar_preparo(int(d.get("id", 0))):
                raise LookupError("modificações não encontradas")
        elif caminho == "/api/pausa":
            app.definir_pausa(bool(d.get("pausar")))
        elif caminho == "/api/recorde":
            app.definir_recorde(bool(d.get("ligar")), d.get("piloto"))
        elif caminho == "/api/olho":
            app.definir_olho(bool(d.get("ligar")))
        elif caminho == "/api/celular":
            app.definir_celular(bool(d.get("ligar")))
        elif caminho == "/api/encerrar":
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        else:
            raise LookupError("página não encontrada")
        self._responder(200, {"ok": True})


class PedidoCelular(Pedido):
    """A mesma página, para o celular na rede de casa. Só entra quem abriu o endereço com o código."""
    remoto = True
    timeout = 60

    def _tratar(self, acao):
        codigo = self.app.codigo or ""
        caminho = urllib.parse.urlparse(self.path).path
        if codigo and self.command == "GET" and secrets.compare_digest(caminho.encode(), f"/{codigo}".encode()):
            self.send_response(302)
            self.send_header("Location", "/")
            self.send_header("Set-Cookie", f"telematos={codigo}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        enviado = next((c[10:] for c in self.headers.get("Cookie", "").split("; ") if c.startswith("telematos=")), "")
        if not codigo or not secrets.compare_digest(enviado.encode(), codigo.encode()):
            time.sleep(1)            # desanima quem tenta adivinhar
            self.close_connection = True
            return self._responder(403, "Abra o endereço completo que aparece no TeleMatos do computador.", "text/plain")
        if caminho in ("/api/encerrar", "/api/celular", "/api/tela", "/api/olho", "/api/voz", "/api/ouvir",
                       "/api/psn", "/api/conta", "/api/parear"):
            self.close_connection = True
            return self._responder(403, {"erro": "isso só dá para fazer no computador"})
        self._executar(acao)


def ja_aberto(porta):
    """A versão do TeleMatos que está nesta porta ("antiga" se ela não informa), ou None."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/estado", timeout=2) as r:
            e = json.load(r)
            return e.get("versao", "antiga") if "novas" in e else None
    except (OSError, ValueError, AttributeError):
        return None


def abrir_servidor(porta):
    return ThreadingHTTPServer(("127.0.0.1", porta), Pedido)


def substituir(porta):
    """Encerra a versão anterior, que ficou aberta durante a atualização, e assume a porta dela."""
    pedido = urllib.request.Request(f"http://127.0.0.1:{porta}/api/encerrar", b"{}", {"X-Voltas": "1"})
    try:
        urllib.request.urlopen(pedido, timeout=5).close()
    except OSError:
        pass                 # pode fechar antes de responder
    servidor, fim = None, time.monotonic() + 10
    while time.monotonic() < fim:
        try:
            servidor = servidor or abrir_servidor(porta)
            # As portas da telemetria só ficam livres quando o outro programa termina de vez.
            for p in (PORTA_GT7, PORTA_F1):
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.bind(("0.0.0.0", p))
            break
        except OSError:
            time.sleep(0.2)
    return servidor


def main():
    arg = argparse.ArgumentParser(prog="telematos", description=__doc__)
    arg.add_argument("ip", nargs="?", help="endereço do PS5 (fica salvo)")
    arg.add_argument("--simular", action="store_true", help="demonstração sem PS5, sem mexer nas suas voltas")
    arg.add_argument("--ia", action="store_true", help="comentário da Claude a cada volta (usa ANTHROPIC_API_KEY)")
    arg.add_argument("--ver-tela", action="store_true",
                     help="com --ia: lê a posição e a distância do líder na imagem do jogo (precisa do tela-ps5)")
    arg.add_argument("--economica", action="store_true", help="lê a tela com um modelo mais barato")
    arg.add_argument("--mudo", action="store_true", help="engenheiro só em texto")
    arg.add_argument("--sem-navegador", action="store_true", help="não abre o navegador")
    arg.add_argument("--porta", type=int, default=PORTA, help=f"porta da página (padrão {PORTA})")
    op = arg.parse_args()
    if op.ip and not ip_valido(op.ip):
        arg.error("endereço inválido: use algo como 192.168.0.50")
    ia = ia_do_ambiente() if op.ia else None
    if op.ia and not ia:
        arg.error("--ia precisa da variável ANTHROPIC_API_KEY neste terminal")
    if op.ver_tela and not ia:
        arg.error("--ver-tela precisa do --ia")
    if op.ver_tela and not achar_tela():
        arg.error("--ver-tela precisa do tela-ps5 instalado")
    ler_tela = leitor(os.environ["ANTHROPIC_API_KEY"].strip(), op.economica) if op.ver_tela else None
    endereco = f"http://127.0.0.1:{op.porta}/"

    try:
        servidor = abrir_servidor(op.porta)
    except OSError:
        aberta = ja_aberto(op.porta)
        if not aberta:
            sys.exit(f"A porta {op.porta} está ocupada. Tente: telematos --porta {op.porta + 1}")
        if aberta == VERSAO:
            print("O TeleMatos já está aberto em", endereco)
            if not op.sem_navegador:
                webbrowser.open(endereco)
            return
        print("Fechando a versão anterior, que ainda estava aberta…", flush=True)
        servidor = substituir(op.porta)
        if not servidor:
            sys.exit("A versão anterior não fechou. Reinicie o computador e abra de novo.")
    servidor.daemon_threads = True

    temp = tempfile.TemporaryDirectory() if op.simular else None
    arquivo = os.path.join(temp.name if temp else os.path.join(DADOS, "telematos"), "voltas.db")
    if not temp:
        trazer_voltas_antigas(arquivo)
    banco = Banco(arquivo)
    try:
        app = App(banco, op.simular, ia, op.mudo, ler_tela, economica=op.economica)
    except ValueError as e:
        sys.exit(f"Não consegui abrir: {e}.")
    except OSError:
        sys.exit("A porta da telemetria (33740) está ocupada. Feche o outro programa que lê o GT7.")
    if op.ip and not op.simular:
        app.definir_ip(op.ip)
    Pedido.app = app
    if app.codigo:
        try:
            app.definir_celular(True)
        except ValueError as e:
            app.erro = f"O acesso pelo celular não abriu: {e}."

    def sair(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, sair)
    print("TeleMatos em", endereco, "(fechar a página encerra)", flush=True)
    threading.Thread(target=vigiar_presenca, args=(app.presenca, servidor.shutdown), daemon=True).start()
    if not op.sem_navegador:
        webbrowser.open(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    servidor.server_close()
    app.fechar()
    banco.fechar()
    if temp:
        temp.cleanup()


if __name__ == "__main__":
    main()
