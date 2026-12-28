#!/usr/bin/env python3
"""Traduz livros EPUB do inglês para o português do Brasil.

Sem argumentos abre uma janela; com o caminho de um livro, traduz pelo terminal.
Usa só a biblioteca padrão do Python (3.9+) e o serviço web gratuito do Google
Tradutor, que não exige chave mas também não é uma API oficial.
"""

import argparse
import html
import json
import os
import posixpath
import queue
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import NamedTuple

URL = "https://translate.googleapis.com/translate_a/t?client=gtx&sl=en&tl=pt&format=html"
IDIOMA = "pt-BR"
MAX_CARACTERES = 8000  # por pedido
MAX_TRECHOS = 60
INVALIDO = "Este arquivo não é um EPUB válido ou está danificado."
ESPERAS = (2, 5, 15, 30, 60)  # segundos entre novas tentativas


class ErroTraducao(Exception):
    """Erro com mensagem pronta para mostrar ao usuário."""


class TrechoRecusado(Exception):
    """O serviço não aceita este pedido, e repetir não adianta."""


# --------------------------------------------------------------------------
# Serviço de tradução
# --------------------------------------------------------------------------

def google(trechos):
    """Traduz uma lista de trechos em HTML e devolve a lista na mesma ordem."""
    corpo = urllib.parse.urlencode([("q", t) for t in trechos]).encode()
    for espera in (*ESPERAS, None):
        try:
            pedido = urllib.request.Request(URL, corpo, {"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(pedido, timeout=60) as resposta:
                traduzidos = json.load(resposta)
            if (isinstance(traduzidos, list) and len(traduzidos) == len(trechos)
                    and all(isinstance(t, str) for t in traduzidos)):
                return traduzidos
            motivo = "resposta inesperada"
        except urllib.error.HTTPError as erro:
            if erro.code in (400, 413):
                raise TrechoRecusado from erro
            motivo = f"erro HTTP {erro.code}"
            if erro.code == 429:
                motivo = "limite de uso atingido"
        except (OSError, ValueError) as erro:
            motivo = str(erro)
        if espera is not None:
            time.sleep(espera)
    raise ErroTraducao(
        f"O Google Tradutor não respondeu ({motivo}).\n"
        "O que já foi traduzido está guardado: espere um pouco, traduza o mesmo "
        "livro de novo e ele continua de onde parou.")


# --------------------------------------------------------------------------
# XHTML: só o texto é trocado; o resto do arquivo fica igual, byte a byte
# --------------------------------------------------------------------------

class Pedaco(NamedTuple):
    tipo: str  # texto, abre, fecha, solto (algo que não se traduz) ou bloco
    bruto: str
    nome: str = ""


MARCACAO = re.compile(
    r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<!DOCTYPE[^>\[]*(?:\[.*?\])?[^>]*>"
    r"|<(?P<fim>/?)(?P<nome>[A-Za-z][^\s>/]*)(?:\"[^\"]*\"|'[^']*'|[^'\">])*>",
    re.S | re.I)
EM_LINHA = set(
    "a abbr acronym b bdi bdo big br cite code data del dfn em font i img ins kbd "
    "label mark math q s samp small span strike strong sub sup svg time tt u var wbr".split())
SEM_FECHAMENTO = set("area base br col embed hr img input link meta source track wbr".split())
NAO_TRADUZIR = set("code docauthor kbd math pre samp script style svg tt".split())

LETRA = re.compile(r"[^\W\d_]")
ROMANO = re.compile(r"(?=[IVXLCDM])M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})")
ENDERECO = re.compile(r"(https?://|www\.)\S+|\S+@\S+\.\w+|\S+\.(jpe?g|png|gif|svg|webp)", re.I)


def traduzivel(texto):
    limpo = texto.strip(" \t\r\n\u00a0.:()[]–—-*")
    return bool(LETRA.search(limpo)
                and not ROMANO.fullmatch(limpo) and not ENDERECO.fullmatch(limpo))


def escapar(texto):
    return html.escape(texto, quote=False)


def normalizar(texto):
    return re.sub(r"[ \t\r\n]+", " ", html.unescape(texto))


def separar(documento):
    """Divide o documento em pedaços, juntando num só o que não se traduz."""
    pedacos, pos = [], 0
    pular, nivel, inicio = None, 0, 0
    for m in MARCACAO.finditer(documento):
        bruto, nome = m.group(), (m["nome"] or "").split(":")[-1].lower()
        fechado = bruto.endswith("/>") or nome in SEM_FECHAMENTO
        if pular:
            if nome == pular and not fechado:
                nivel += -1 if m["fim"] else 1
                if nivel == 0:
                    tipo = "solto" if pular in EM_LINHA else "bloco"
                    pedacos.append(Pedaco(tipo, documento[inicio:m.end()], pular))
                    pular, pos = None, m.end()
            continue
        if m.start() > pos:
            pedacos.append(Pedaco("texto", documento[pos:m.start()]))
        pos = m.end()
        if not nome:
            pedacos.append(Pedaco("solto", bruto))
        elif (not m["fim"] and not fechado
              and (nome in NAO_TRADUZIR or re.search(r"\stranslate\s*=\s*[\"']no[\"']", bruto))):
            pular, nivel, inicio = nome, 1, m.start()
            pos = m.start()
        elif nome not in EM_LINHA:
            pedacos.append(Pedaco("bloco", bruto, nome))
        elif fechado:
            pedacos.append(Pedaco("solto", bruto, nome))
        else:
            pedacos.append(Pedaco("fecha" if m["fim"] else "abre", bruto, nome))
    if pos < len(documento):
        pedacos.append(Pedaco("bloco" if pular else "texto", documento[pos:]))
    return pedacos


def pares(pedacos):
    """Mapa de índice abre->fecha e fecha->abre das tags bem aninhadas."""
    mapa, pilha = {}, []
    for i, p in enumerate(pedacos):
        if p.tipo == "abre":
            pilha.append(i)
        elif p.tipo == "fecha":
            if pilha and pedacos[pilha[-1]].nome == p.nome:
                j = pilha.pop()
                mapa[i], mapa[j] = j, i
            else:
                pilha.clear()  # nenhum par pode atravessar uma tag solta
    return mapa


def traduzir_documento(documento, tr):
    """Devolve o documento com cada parágrafo passado por `tr` (HTML -> HTML)."""
    saida, grupo = [], []

    def descarregar():
        mapa, trecho = pares(grupo), []
        for i, p in enumerate(grupo):
            if p.tipo in ("abre", "fecha") and i not in mapa:
                # Tag que começa num bloco e termina em outro: vira fronteira.
                saida.append(traduzir_trecho(trecho, tr))
                saida.append(traduzir_atributos(p.bruto, tr))
                trecho = []
            else:
                trecho.append(p)
        saida.append(traduzir_trecho(trecho, tr))
        grupo.clear()

    for p in separar(documento):
        if p.tipo == "bloco":
            descarregar()
            opaco = p.nome in NAO_TRADUZIR or not p.nome
            saida.append(p.bruto if opaco else traduzir_atributos(p.bruto, tr))
        else:
            grupo.append(p)
    descarregar()
    return "".join(saida)


def traduzir_atributos(tag, tr):
    """Traduz alt/title e troca lang="en" por português numa tag."""
    m = MARCACAO.fullmatch(tag)
    if not m or not m["nome"]:
        return tag

    def texto(m):
        if not traduzivel(html.unescape(m[3])):
            return m[0]
        novo = html.unescape(tr(escapar(normalizar(m[3]).strip())))
        return m[1] + m[2] + html.escape(novo) + m[2]

    tag = re.sub(r"(\s(?:alt|title)\s*=\s*)([\"'])(.*?)\2", texto, tag, flags=re.S)
    return re.sub(r"(\s(?:xml:)?lang\s*=\s*)([\"'])en(?:[-_]\w+)*\2",
                  rf"\g<1>\g<2>{IDIOMA}\g<2>", tag, flags=re.I)


def tem_letra(pedacos):
    return any(p.tipo == "texto" and LETRA.search(html.unescape(p.bruto)) for p in pedacos)


def bruto(pedacos, tr):
    return "".join(p.bruto if p.tipo == "texto" else traduzir_atributos(p.bruto, tr)
                   for p in pedacos)


def traduzir_trecho(pedacos, tr):
    """Traduz um parágrafo; as tags internas viajam como <b i=N> e <img i=N>."""
    if not traduzivel(html.unescape("".join(p.bruto for p in pedacos if p.tipo == "texto"))):
        return bruto(pedacos, tr)

    # Tira das pontas o que não é texto: tags que envolvem tudo, notas, imagens.
    mapa, ini, fim = pares(pedacos), 0, len(pedacos)
    while True:
        a, z = pedacos[ini], pedacos[fim - 1]
        if a.tipo == "solto" or (a.tipo == "texto" and not a.bruto.strip()):
            ini += 1
        elif z.tipo == "solto" or (z.tipo == "texto" and not z.bruto.strip()):
            fim -= 1
        elif a.tipo == "abre" and mapa[ini] == fim - 1:
            ini, fim = ini + 1, fim - 1
        elif a.tipo == "abre" and not tem_letra(pedacos[ini:mapa[ini]]):
            ini = mapa[ini] + 1
        elif z.tipo == "fecha" and not tem_letra(pedacos[mapa[fim - 1]:fim]):
            fim = mapa[fim - 1]
        else:
            break
    antes, depois = bruto(pedacos[:ini], tr), bruto(pedacos[fim:], tr)
    meio = pedacos[ini:fim]
    meio, capitular = separar_capitular(meio)

    # Monta o texto com marcadores no lugar das tags.
    mapa, origem, guardados, i = pares(meio), [], {}, 0
    while i < len(meio):
        p = meio[i]
        if p.tipo == "texto":
            origem.append(("texto", normalizar(p.bruto)))
        elif p.tipo == "solto":
            guardados[i] = (traduzir_atributos(p.bruto, tr), "")
            origem.append(("solto", i))
        elif p.tipo == "abre" and not tem_letra(meio[i:mapa[i]]):
            # Número de nota, âncora vazia: vai inteiro, sem traduzir.
            guardados[i] = (bruto(meio[i:mapa[i] + 1], tr), "")
            origem.append(("solto", i))
            i = mapa[i]
        elif p.tipo == "abre":
            guardados[i] = (traduzir_atributos(p.bruto, tr), meio[mapa[i]].bruto)
            origem.append(("abre", i))
        else:
            origem.append(("fecha", mapa[i]))
        i += 1
    esq = origem[0][0] == "texto" and origem[0][1][:1] == " "
    dir_ = origem[-1][0] == "texto" and origem[-1][1][-1:] == " "

    fonte = "".join(marcador(t, v) for t, v in origem).strip()
    resultado = ler_marcadores(tr(fonte))
    if resultado is None or (sorted(x for x in resultado if x[0] != "texto")
                             != sorted(x for x in origem if x[0] != "texto")):
        # O tradutor perdeu alguma tag: traduz texto por texto, sem risco.
        resultado = [("texto", traduzir_solto(v, tr)) if t == "texto" else (t, v)
                     for t, v in origem]
    else:
        resultado = ajustar_espacos(origem, resultado)
        if "“" in fonte and '"' not in fonte:
            resultado = curvar_aspas(resultado)

    if capitular:
        resultado = devolver_capitular(resultado, capitular)
    partes = []
    for tipo, valor in resultado:
        if tipo == "texto":
            partes.append(escapar(valor))
        elif tipo == "bruto":
            partes.append(valor)
        else:
            partes.append(guardados[valor][1 if tipo == "fecha" else 0])
    return antes + " " * esq + "".join(partes).strip(" ") + " " * dir_ + depois


def traduzir_solto(texto, tr):
    if not traduzivel(texto):
        return texto
    esq = " " * texto.startswith(" ")
    dir_ = " " * texto.endswith(" ")
    novo = re.sub(r"<[^>]*>", "", tr(escapar(texto.strip())))
    return esq + html.unescape(novo).strip() + dir_


def separar_capitular(meio):
    """Letra capitular (<span>O</span>nce): junta a letra à palavra para traduzir."""
    mapa = pares(meio)
    if meio[0].tipo != "abre":
        return meio, None
    fim = mapa[0]
    letra = normalizar("".join(p.bruto for p in meio[:fim] if p.tipo == "texto"))
    if (not re.fullmatch(r"[\"'“‘]?[^\W\d_]", letra)
            or any(p.tipo not in ("abre", "texto", "fecha") for p in meio[:fim])):
        return meio, None
    for j in range(fim + 1, len(meio)):
        if meio[j].tipo == "texto":
            if not LETRA.match(html.unescape(meio[j].bruto)):
                break
            resto = list(meio[fim + 1:])
            resto[j - fim - 1] = Pedaco("texto", escapar(letra) + meio[j].bruto)
            tags = [p.bruto for p in meio[:fim + 1] if p.tipo == "abre"]
            fechos = [p.bruto for p in meio[:fim + 1] if p.tipo == "fecha"]
            return resto, ("".join(tags), "".join(fechos))
        if meio[j].tipo != "abre":
            break
    return meio, None


def devolver_capitular(resultado, capitular):
    for i, (tipo, valor) in enumerate(resultado):
        if tipo == "texto" and valor.strip():
            m = re.match(r"\s*([\"'“‘—–]?\s?\w)(.*)", valor, re.S)
            if m:
                letra = ("bruto", capitular[0] + escapar(m[1]) + capitular[1])
                return [letra, *resultado[:i], ("texto", m[2]), *resultado[i + 1:]]
            break
    return resultado


def marcador(tipo, valor):
    if tipo == "texto":
        return escapar(valor)
    return {"abre": f"<b i={valor}>", "fecha": "</b>", "solto": f"<img i={valor}>"}[tipo]


def ler_marcadores(texto):
    """Lê a resposta do tradutor; None se as marcações vierem quebradas."""
    texto = texto.replace("\u200b", "").replace("&quot;", '"')  # espaços invisíveis do Google
    texto = re.sub(r"(</b>|<img [^>]*>)\s+(?=[\"”’]?[,.;:!?])", r"\1", texto)
    lista, pilha, pos = [], [], 0
    for m in re.finditer(r"<[^>]*>", texto):
        if m.start() > pos:
            lista.append(("texto", html.unescape(texto[pos:m.start()])))
        pos = m.end()
        tag = re.fullmatch(r"<(b|img) i=\"?(\d+)\"?\s*/?>", m.group())
        if tag:
            tipo = "abre" if tag[1] == "b" else "solto"
            lista.append((tipo, int(tag[2])))
            if tipo == "abre":
                pilha.append(int(tag[2]))
        elif m.group() == "</b>" and pilha:
            lista.append(("fecha", pilha.pop()))
        else:
            return None
    if pos < len(texto):
        lista.append(("texto", html.unescape(texto[pos:])))
    return None if pilha else lista


def ajustar_espacos(origem, resultado):
    """O tradutor às vezes come ou inventa espaços ao lado das tags."""
    def texto(lista, i):
        return lista[i][1] if 0 <= i < len(lista) and lista[i][0] == "texto" else None

    antes = {x for i, x in enumerate(origem) if (texto(origem, i - 1) or "").endswith(" ")}
    depois = {x for i, x in enumerate(origem) if (texto(origem, i + 1) or "").startswith(" ")}
    novo = list(resultado)
    for i, x in enumerate(novo):
        tipo = x[0]
        esq, dir_ = texto(novo, i - 1), texto(novo, i + 1)
        if tipo == "solto":
            if esq is not None:
                novo[i - 1] = ("texto", esq.rstrip(" ") + " " * (x in antes))
            if dir_ is not None:
                novo[i + 1] = ("texto", " " * (x in depois) + dir_.lstrip(" "))
        elif esq and dir_ and esq[-1].isalnum() and dir_[0].isalnum():
            if tipo == "abre" and x in antes:
                novo[i - 1] = ("texto", esq + " ")
            elif tipo == "fecha" and x in depois:
                novo[i + 1] = ("texto", " " + dir_)
    return novo


def curvar_aspas(resultado):
    """O tradutor devolve aspas retas mesmo quando o livro usa “curvas”."""
    novo, anterior = [], " "
    for tipo, valor in resultado:
        if tipo == "texto":
            letras = []
            for c in valor:
                if c == '"':
                    c = "“" if anterior.isspace() or anterior in "([—–" else "”"
                letras.append(c)
                anterior = c
            valor = "".join(letras)
        novo.append((tipo, valor))
    return novo


# --------------------------------------------------------------------------
# EPUB
# --------------------------------------------------------------------------

def decodificar(dados):
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
        texto = dados.decode("utf-16")
    else:
        m = re.search(rb"<\?xml[^>]*encoding\s*=\s*[\"']([\w.-]+)", dados[:200])
        codigos = ["utf-8-sig", m[1].decode() if m else "cp1252", "cp1252"]
        for codigo in codigos:
            try:
                texto = dados.decode(codigo)
                break
            except (UnicodeDecodeError, LookupError):
                continue
        else:
            texto = dados.decode("utf-8", "replace")
    # O arquivo é gravado em UTF-8, então as declarações precisam dizer isso.
    texto = re.sub(r"(<\?xml[^>]*encoding\s*=\s*[\"'])[\w.-]+", r"\g<1>utf-8", texto, count=1)
    return re.sub(r"(<meta[^>]*charset\s*=\s*[\"']?)[\w.-]+", r"\g<1>utf-8", texto,
                  count=1, flags=re.I)


def verificar_protecao(livro):
    """Recusa livros com DRM. Embaralhar fontes é comum e não impede a tradução."""
    if "META-INF/encryption.xml" not in livro.namelist():
        return
    fontes = ("http://www.idpf.org/2008/embedding", "http://ns.adobe.com/pdf/enc#RC")
    raiz = ET.fromstring(livro.read("META-INF/encryption.xml"))
    for dado in raiz.iter("{http://www.w3.org/2001/04/xmlenc#}EncryptedData"):
        metodo = dado.find("{http://www.w3.org/2001/04/xmlenc#}EncryptionMethod")
        if metodo is None or metodo.get("Algorithm") not in fontes:
            raise ErroTraducao("Este livro tem proteção contra cópia (DRM) e não pode ser lido.")


def localizar(livro):
    """Devolve (caminho do OPF, caminhos dos textos e índices do livro)."""
    raiz = ET.fromstring(livro.read("META-INF/container.xml"))
    opf = next(e.get("full-path") for e in raiz.iter() if e.tag.endswith("}rootfile"))
    nomes, textos = set(livro.namelist()), []
    for item in ET.fromstring(livro.read(opf)).iter():
        if item.tag.endswith("}item") and item.get("media-type") in (
                "application/xhtml+xml", "text/html", "application/x-dtbncx+xml"):
            caminho = posixpath.normpath(posixpath.join(
                posixpath.dirname(opf), urllib.parse.unquote(item.get("href", ""))))
            if caminho in nomes and caminho not in textos:
                textos.append(caminho)
    return opf, textos


def carregar(livro):
    """Lê tudo o que será traduzido: (caminho do OPF, {caminho: conteúdo})."""
    try:
        verificar_protecao(livro)
        opf, textos = localizar(livro)
        return opf, {nome: decodificar(livro.read(nome)) for nome in (opf, *textos)}
    except (KeyError, StopIteration, ET.ParseError) as erro:
        raise ErroTraducao(INVALIDO) from erro
    except RuntimeError as erro:  # zipfile usa RuntimeError para arquivo com senha
        raise ErroTraducao("Este arquivo está protegido por senha.") from erro


def traduzir_opf(opf, tr):
    def texto(m):
        if not traduzivel(html.unescape(m[2])):
            return m[0]
        return m[1] + escapar(html.unescape(tr(escapar(normalizar(m[2]).strip())))) + m[3]

    opf = re.sub(r"(<dc:(?:title|description)\b[^>]*(?<!/)>)([^<]*)(</dc:)", texto, opf)
    return re.sub(r"(<dc:language\b[^>]*>)\s*en[^<]*(</dc:)", rf"\g<1>{IDIOMA}\g<2>", opf,
                  flags=re.I)


def nome_de_saida(entrada):
    for n in range(1, 1000):
        sufixo = "" if n == 1 else f" {n}"
        saida = entrada.with_name(f"{entrada.stem} (português){sufixo}.epub")
        if not saida.exists():
            return saida
    raise ErroTraducao("Há cópias traduzidas demais nesta pasta.")


def ler_parcial(arquivo):
    memoria = {}
    if arquivo.exists():
        for linha in arquivo.read_text("utf-8", "replace").splitlines():
            try:
                fonte, traducao = json.loads(linha)
                memoria[fonte] = traducao
            except (ValueError, TypeError):
                pass  # linha cortada por uma interrupção
    return memoria


def lotes(trechos):
    lote, tamanho = [], 0
    for t in trechos:
        if lote and (tamanho + len(t) > MAX_CARACTERES or len(lote) >= MAX_TRECHOS):
            yield lote
            lote, tamanho = [], 0
        lote.append(t)
        tamanho += len(t)
    if lote:
        yield lote


def traduzir_lote(lote, tradutor):
    """Traduz o lote; trecho que o serviço recusar mesmo sozinho vira None."""
    try:
        return tradutor(lote)
    except TrechoRecusado:
        if len(lote) == 1:
            return [None]
        meio = len(lote) // 2
        return traduzir_lote(lote[:meio], tradutor) + traduzir_lote(lote[meio:], tradutor)


def traduzir_epub(entrada, saida=None, progresso=lambda fracao: None, tradutor=google):
    """Traduz o livro. Devolve (arquivo criado, trechos que ficaram em inglês)."""
    entrada = Path(entrada)
    saida = Path(saida) if saida else nome_de_saida(entrada)
    if saida.exists() and saida.samefile(entrada):
        raise ErroTraducao("O arquivo de saída não pode ser o próprio livro original.")
    parcial = saida.with_name(entrada.name + ".traducao-parcial")
    temporario = saida.with_name(saida.name + ".tmp")
    try:
        with zipfile.ZipFile(entrada) as livro:
            opf, documentos = carregar(livro)
            memoria = ler_parcial(parcial)
            prontos = traduzir_textos(documentos, opf, memoria, parcial, progresso, tradutor)
            recusados = sum(t is None for t in memoria.values())
            with zipfile.ZipFile(temporario, "w") as novo:
                # O padrão exige "mimetype" em primeiro lugar e sem compressão.
                novo.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
                for info in livro.infolist():
                    if info.filename != "mimetype":
                        texto = prontos.get(info.filename)
                        dados = livro.read(info) if texto is None else texto.encode("utf-8")
                        novo.writestr(info, dados)
        os.replace(temporario, saida)
    except FileNotFoundError as erro:
        raise ErroTraducao(f"Arquivo ou pasta não encontrado: {erro.filename}") from erro
    except zipfile.BadZipFile as erro:
        raise ErroTraducao(INVALIDO) from erro
    finally:
        temporario.unlink(missing_ok=True)
    parcial.unlink(missing_ok=True)
    return saida, recusados


def traduzir_textos(documentos, opf, memoria, parcial, progresso, tradutor):
    # Cada volta monta os documentos com o que já foi traduzido e anota o que
    # falta. A 2ª volta quase sempre basta; a 3ª cobre os trechos refeitos
    # texto por texto porque o tradutor perdeu alguma tag.
    while True:
        faltam = {}

        def tr(fonte):
            if fonte not in memoria:
                faltam[fonte] = True
            return memoria.get(fonte) or fonte

        prontos = {nome: (traduzir_opf if nome == opf else traduzir_documento)(texto, tr)
                   for nome, texto in documentos.items()}
        if not faltam:
            progresso(1.0)
            return prontos
        feito = sum(map(len, memoria))
        total = feito + sum(map(len, faltam))
        progresso(feito / total)
        with open(parcial, "a", encoding="utf-8") as arquivo:
            arquivo.write("\n")  # separa de uma linha cortada por interrupção
            for lote in lotes(faltam):
                for fonte, traducao in zip(lote, traduzir_lote(lote, tradutor)):
                    memoria[fonte] = traducao
                    if traducao is not None:
                        arquivo.write(json.dumps([fonte, traducao]) + "\n")
                    feito += len(fonte)
                arquivo.flush()
                progresso(min(feito / total, 0.99))


# --------------------------------------------------------------------------
# Janela e terminal
# --------------------------------------------------------------------------

def aviso_recusados(n):
    return f"\nAtenção: {n} trecho(s) ficaram em inglês porque o serviço os recusou." if n else ""


def janela():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    raiz = tk.Tk()
    raiz.title("Tradutor de EPUB")
    raiz.resizable(False, False)
    quadro = ttk.Frame(raiz, padding=24)
    quadro.grid()
    ttk.Label(quadro, text="Tradutor de EPUB", font=("", 16, "bold")).grid(sticky="w")
    ttk.Label(quadro, text="Do inglês para o português. O livro original não é alterado.").grid(
        sticky="w", pady=(4, 16))
    situacao = tk.StringVar(value="Escolha um livro para começar.")
    barra = ttk.Progressbar(quadro, length=440, maximum=1.0)
    mensagens = queue.Queue()

    def trabalhar(entrada):
        try:
            resultado = traduzir_epub(entrada, progresso=lambda f: mensagens.put(("progresso", f)))
            mensagens.put(("pronto", resultado))
        except ErroTraducao as erro:
            mensagens.put(("erro", str(erro)))
        except Exception as erro:  # a janela não pode ficar parada sem explicação
            mensagens.put(("erro", f"Erro inesperado: {erro!r}"))

    def escolher():
        entrada = filedialog.askopenfilename(
            title="Escolha o livro em inglês", filetypes=[("Livros EPUB", "*.epub")])
        if entrada:
            botao.state(["disabled"])
            barra["value"] = 0
            situacao.set("Abrindo o livro…")
            threading.Thread(target=trabalhar, args=(entrada,), daemon=True).start()

    def atualizar():
        while not mensagens.empty():
            tipo, valor = mensagens.get()
            if tipo == "progresso":
                barra["value"] = valor
                situacao.set(f"Traduzindo… {valor:.0%}")
                continue
            botao.state(["!disabled"])
            if tipo == "pronto":
                saida, recusados = valor
                situacao.set(f"Pronto: {saida.name}")
                messagebox.showinfo("Tradução pronta",
                                    f"Livro salvo em:\n{saida}{aviso_recusados(recusados)}")
            else:
                situacao.set("A tradução parou.")
                messagebox.showerror("Não deu certo", valor)
        raiz.after(100, atualizar)

    botao = ttk.Button(quadro, text="Escolher livro e traduzir", command=escolher)
    botao.grid(sticky="w")
    barra.grid(sticky="we", pady=(16, 6))
    ttk.Label(quadro, textvariable=situacao, wraplength=440).grid(sticky="w")
    atualizar()
    raiz.mainloop()


def principal():
    analisador = argparse.ArgumentParser(
        description="Traduz livros EPUB do inglês para o português do Brasil.")
    analisador.add_argument("livro", nargs="?", help="arquivo .epub (sem ele, abre a janela)")
    analisador.add_argument("-o", "--saida", help='padrão: "NOME (português).epub"')
    opcoes = analisador.parse_args()
    if not opcoes.livro:
        try:
            return janela()
        except ImportError:
            sys.exit("Falta o Tkinter para abrir a janela. No Debian/Ubuntu:\n"
                     "  sudo apt install python3-tk\n"
                     'Ou traduza pelo terminal:\n  python3 tradutor_epub.py "livro.epub"')
    try:
        saida, recusados = traduzir_epub(
            opcoes.livro, opcoes.saida,
            lambda f: print(f"\rTraduzindo… {f:4.0%}", end="", flush=True))
        print(f"\nPronto: {saida}{aviso_recusados(recusados)}")
    except ErroTraducao as erro:
        sys.exit(f"\n{erro}")
    except KeyboardInterrupt:
        sys.exit("\nInterrompido. Rode o mesmo comando para continuar de onde parou.")


if __name__ == "__main__":
    principal()
