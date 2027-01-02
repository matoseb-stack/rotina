"""Guarda as voltas num arquivo SQLite."""
import csv
import io
import json
import os
import sqlite3
import threading
import time
import zlib

import analise
import catalogo
import pistas
from telemetria import MEDIDAS

ESQUEMA = """
CREATE TABLE IF NOT EXISTS ajuste (nome TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS carro (id INTEGER PRIMARY KEY, nome TEXT, manual INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS pista (id INTEGER PRIMARY KEY, nome TEXT, tracado BLOB NOT NULL,
  provisorio INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS volta (id INTEGER PRIMARY KEY, quando INTEGER NOT NULL,
  pista INTEGER NOT NULL REFERENCES pista(id), carro INTEGER NOT NULL REFERENCES carro(id),
  numero INTEGER NOT NULL, tempo_ms INTEGER NOT NULL, vmax REAL NOT NULL, gasto REAL NOT NULL,
  largada INTEGER NOT NULL, dados BLOB NOT NULL, valida INTEGER NOT NULL DEFAULT 1, piloto TEXT,
  preparo INTEGER, modo TEXT);
CREATE TABLE IF NOT EXISTS lida (id INTEGER PRIMARY KEY, quando INTEGER NOT NULL, jogo TEXT NOT NULL,
  numero INTEGER NOT NULL, tempo_ms INTEGER NOT NULL, pista TEXT, carro TEXT, piloto TEXT);
CREATE TABLE IF NOT EXISTS dica (jogo TEXT, pista TEXT, carro TEXT, quando INTEGER NOT NULL, dados TEXT NOT NULL,
  PRIMARY KEY (jogo, pista, carro));
CREATE TABLE IF NOT EXISTS extra (id INTEGER PRIMARY KEY, jogo TEXT NOT NULL, tipo TEXT NOT NULL, nome TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS nota (id INTEGER PRIMARY KEY, pista INTEGER NOT NULL, s REAL NOT NULL, texto TEXT NOT NULL,
  quando INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS preparo (id INTEGER PRIMARY KEY, carro INTEGER NOT NULL, nome TEXT NOT NULL,
  dados TEXT NOT NULL, em_uso INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS volta_grupo ON volta (pista, carro, tempo_ms);
"""
BOP = 0              # no lugar do conjunto de modificações, nas corridas com os ajustes bloqueados
CARRO_F1 = 1_000_000  # números a partir daqui são dos jogos de F1 (ver f1.py)
CAMPOS = ("t", "x", "z", "vel", "acel", "freio", "marcha", "rpm")
CASAS = (4, 2, 2, 1, 0, 0, None, 0)
CASAS_MEDIDAS = (2, 2, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, None, None, None, 1)


def _compactar(obj):
    return zlib.compress(json.dumps(obj, separators=(",", ":")).encode())


def _abrir(blob):
    return json.loads(zlib.decompress(blob))


def _amostras(dados):
    return list(zip(dados["t"], dados["x"], dados["z"]))


class Banco:
    def __init__(self, caminho):
        pasta = os.path.dirname(caminho)
        if pasta:
            os.makedirs(pasta, exist_ok=True)
        self.trava = threading.RLock()
        self.comprimentos = {}
        self.ajustes_bloqueados = False      # corrida com BoP: as modificações do carro não valem
        self.con = sqlite3.connect(caminho, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(ESQUEMA)
        # Bancos de versões antigas. `piloto` vazio: a volta é sua.
        for tabela, coluna, tipo in (("volta", "valida", "INTEGER NOT NULL DEFAULT 1"), ("volta", "piloto", "TEXT"),
                                     ("volta", "preparo", "INTEGER"), ("volta", "modo", "TEXT"),
                                     ("carro", "manual", "INTEGER NOT NULL DEFAULT 0"),
                                     ("lida", "pista", "TEXT"), ("lida", "carro", "TEXT"), ("lida", "piloto", "TEXT")):
            if coluna not in [r["name"] for r in self.con.execute(f"PRAGMA table_info({tabela})")]:
                self.con.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")
        self.con.commit()
        self._batizar()

    def fechar(self):
        with self.trava:
            self.con.close()

    def _um(self, sql, *args):
        return self.con.execute(sql, args).fetchone()

    # ---------- ajustes e nomes ----------

    def ajuste(self, nome):
        with self.trava:
            r = self._um("SELECT valor FROM ajuste WHERE nome=?", nome)
            return r[0] if r else None

    def definir_ajuste(self, nome, valor):
        with self.trava, self.con:
            self.con.execute("INSERT OR REPLACE INTO ajuste VALUES (?,?)", (nome, valor))

    def nomear(self, tipo, ident, nome):
        if tipo not in ("pista", "carro"):
            raise ValueError("tipo desconhecido")
        with self.trava, self.con:
            achou = self.con.execute(f"UPDATE {tipo} SET nome=? WHERE id=?", (nome or None, ident)).rowcount > 0
            if achou and tipo == "carro" and nome and 0 < ident < CARRO_F1:
                # Carro que você adicionou antes de dirigir: as modificações passam para o número que o jogo usa.
                for r in self.con.execute("SELECT id FROM carro WHERE id<0 AND nome=? COLLATE NOCASE AND NOT EXISTS "
                                          "(SELECT 1 FROM volta WHERE carro=carro.id)", (nome,)).fetchall():
                    usa = self._um("SELECT 1 FROM preparo WHERE carro=? AND em_uso=1", ident)
                    self.con.execute(f"UPDATE preparo SET carro=?{', em_uso=0' if usa else ''} WHERE carro=?", (ident, r[0]))
                    self.con.execute("DELETE FROM carro WHERE id=?", (r[0],))
            return achou

    def _batizar(self):
        """Dá o nome às pistas do GT7 salvas antes de o programa saber reconhecê-las pelo formato."""
        with self.trava, self.con:
            for r in self.con.execute(
                    "SELECT id,tracado,provisorio FROM pista WHERE nome IS NULL AND EXISTS "
                    f"(SELECT 1 FROM volta WHERE pista=pista.id AND carro<{CARRO_F1})").fetchall():
                self._reconhecer(r["id"], _abrir(r["tracado"]), r["provisorio"])

    def _reconhecer(self, pista, pontos, largada):
        nome = pistas.reconhecer([tuple(p) for p in pontos], bool(largada))
        if nome:
            self.con.execute("UPDATE pista SET nome=? WHERE id=? AND nome IS NULL", (nome, pista))

    # ---------- garagem ----------

    def adicionar(self, jogo, tipo, nome):
        """Pista ou carro que você quer ter na lista, mesmo sem nenhuma volta."""
        if tipo not in ("pista", "carro"):
            raise ValueError("tipo desconhecido")
        if not nome:
            raise ValueError(f"escreva o nome {'da pista' if tipo == 'pista' else 'do carro'}")
        with self.trava, self.con:
            if any(r["nome"].casefold() == nome.casefold() for r in
                   self.con.execute("SELECT nome FROM extra WHERE jogo=? AND tipo=?", (jogo, tipo))):
                raise ValueError(f"{nome} já está na sua lista")
            self.con.execute("INSERT INTO extra (jogo,tipo,nome) VALUES (?,?,?)", (jogo, tipo, nome))
            return self.carro_pelo_nome(nome) if jogo == "gt7" and tipo == "carro" else None

    def remover(self, ident):
        """Tira da lista. Voltas e modificações ficam."""
        with self.trava, self.con:
            r = self._um("SELECT * FROM extra WHERE id=?", ident)
            if not r:
                return False
            self.con.execute("DELETE FROM extra WHERE id=?", (ident,))
            if r["jogo"] == "gt7" and r["tipo"] == "carro":
                self.con.execute("DELETE FROM carro WHERE id=? AND NOT EXISTS (SELECT 1 FROM volta WHERE carro=carro.id) "
                                 "AND NOT EXISTS (SELECT 1 FROM preparo WHERE carro=carro.id)",
                                 (self._numero(r["nome"]),))
            return True

    def extras(self, jogo):
        with self.trava:
            return [dict(r) for r in self.con.execute(
                "SELECT id,tipo,nome FROM extra WHERE jogo=? ORDER BY nome COLLATE NOCASE", (jogo,))]

    def salvar_preparo(self, ident, carro, nome, dados):
        """Conjunto de modificações de um carro do GT7. O que você salva passa a ser o que está em uso."""
        dados = catalogo.conferir(dados)
        if not dados:
            raise ValueError("preencha pelo menos uma modificação")
        nome = nome or "Modificado"
        with self.trava, self.con:
            if carro in catalogo.CARROS:            # dá para preparar o carro antes da primeira volta
                self.con.execute("INSERT OR IGNORE INTO carro (id) VALUES (?)", (carro,))
            if carro >= CARRO_F1 or not self._um("SELECT 1 FROM carro WHERE id=?", carro):
                raise LookupError("carro não encontrado")
            if ident:
                if not self.con.execute("UPDATE preparo SET nome=?, dados=? WHERE id=? AND carro=?",
                                        (nome, json.dumps(dados, ensure_ascii=False), ident, carro)).rowcount:
                    raise LookupError("modificações não encontradas")
            else:
                ident = self.con.execute("INSERT INTO preparo (carro,nome,dados) VALUES (?,?,?)",
                                         (carro, nome, json.dumps(dados, ensure_ascii=False))).lastrowid
            self.usar_preparo(carro, ident)
            return ident

    def usar_preparo(self, carro, ident):
        """As próximas voltas com este carro ficam marcadas com estas modificações. Zero: nenhuma."""
        with self.trava, self.con:
            if ident and not self._um("SELECT 1 FROM preparo WHERE id=? AND carro=?", ident, carro):
                raise LookupError("modificações não encontradas")
            self.con.execute("UPDATE preparo SET em_uso=(id=?) WHERE carro=?", (ident, carro))

    def apagar_preparo(self, ident):
        with self.trava, self.con:
            self.con.execute("UPDATE volta SET preparo=NULL WHERE preparo=?", (ident,))
            return self.con.execute("DELETE FROM preparo WHERE id=?", (ident,)).rowcount > 0

    def preparos(self):
        with self.trava:
            return [{**dict(r), "dados": json.loads(r["dados"])} for r in
                    self.con.execute("SELECT * FROM preparo ORDER BY nome COLLATE NOCASE, id")]

    def preparo_em_uso(self, carro):
        with self.trava:
            r = self._um("SELECT nome,dados FROM preparo WHERE carro=? AND em_uso=1", carro)
        return r and {"nome": r["nome"], "pecas": catalogo.por_extenso(json.loads(r["dados"]))}

    def _conjunto(self, carro):
        """O conjunto de modificações que vale agora: o número, BOP ou None se não há nenhum em uso."""
        if carro >= CARRO_F1:
            return None
        if self.ajustes_bloqueados:
            return BOP
        r = self._um("SELECT id FROM preparo WHERE carro=? AND em_uso=1", carro)
        return r and r[0]

    def _so_do_conjunto(self, pista, carro):
        """Trecho de SQL que deixa só as voltas com o conjunto de agora. Sem nenhuma, não filtra."""
        c = self._conjunto(carro)
        tem = self._um("SELECT 1 FROM volta WHERE pista=? AND carro=? AND largada=0 AND valida=1 AND piloto IS NULL "
                       "AND preparo IS ?", pista, carro, c)
        return f"AND preparo IS {'NULL' if c is None else int(c)}" if tem else ""

    def conjunto(self, pista, carro):
        """{"nome", "mesmo"}: o conjunto de agora e se as recomendações vêm de voltas com ele."""
        with self.trava:
            c = self._conjunto(carro)
            r = self._um("SELECT nome FROM preparo WHERE id=?", c)
            return {"nome": "com BoP" if c == BOP else r and r[0], "mesmo": bool(self._so_do_conjunto(pista, carro))}

    def por_preparo(self, pista, carro):
        """[(modificações ou None, melhor tempo, voltas)], da mais rápida para a mais lenta."""
        with self.trava:
            return [tuple(r) for r in self.con.execute(
                f"SELECT CASE WHEN v.preparo={BOP} THEN 'com BoP' ELSE p.nome END, MIN(v.tempo_ms), COUNT(*) FROM volta v LEFT JOIN preparo p ON p.id=v.preparo "
                "WHERE v.pista=? AND v.carro=? AND v.largada=0 AND v.valida=1 AND v.piloto IS NULL "
                "GROUP BY v.preparo ORDER BY 2", (pista, carro))]

    def _numero(self, nome):
        r = self._um(f"SELECT id FROM carro WHERE nome=? COLLATE NOCASE AND id<{CARRO_F1}", nome)
        return r[0] if r else catalogo.numero_do_carro(nome)

    def definir_manual(self, carro, manual):
        """Carro com câmbio manual e embreagem: só nele faz sentido falar de ponta-taco."""
        with self.trava, self.con:
            return self.con.execute("UPDATE carro SET manual=? WHERE id=?", (int(manual), carro)).rowcount > 0

    def manual(self, carro):
        with self.trava:
            r = self._um("SELECT manual FROM carro WHERE id=?", carro)
            return bool(r and r[0])

    def carro_pelo_nome(self, nome):
        """Número do carro com este nome, criando um se for novo. Os criados são negativos: o jogo não os usa."""
        with self.trava, self.con:
            ident = self._numero(nome)
            if ident is not None:
                self.con.execute("INSERT OR IGNORE INTO carro (id) VALUES (?)", (ident,))
                return ident
            novo = min(0, self._um("SELECT COALESCE(MIN(id),0) FROM carro")[0]) - 1
            self.con.execute("INSERT INTO carro (id,nome) VALUES (?,?)", (novo, nome))
            return novo

    # ---------- voltas ----------

    def salvar(self, volta, quando=None):
        """Salva a volta, reconhecendo a pista pelo traçado. Devolve o número dela no banco."""
        todas = volta["amostras"]
        gasto = max(0.0, todas[0][8] - todas[-1][8])
        vmax = max(a[3] for a in todas)
        am = todas[:1]
        for a in todas:          # 20 pontos por segundo bastam
            if a[0] - am[-1][0] > 0.045:
                am.append(a)
        if am[-1] is not todas[-1]:
            am.append(todas[-1])
        dados = {c: [a[i] if CASAS[i] is None else round(a[i], CASAS[i]) for a in am]
                 for i, c in enumerate(CAMPOS)}
        mais = [a[9] for a in am if len(a) > 9 and a[9]]
        if len(mais) == len(am):
            for c, casas, valores in zip(MEDIDAS, CASAS_MEDIDAS, zip(*mais)):
                if None not in valores:      # cada jogo informa uma parte
                    dados[c] = [v if casas is None else round(v, casas) if casas else round(v) for v in valores]
        with self.trava, self.con:
            pista, dados["s"] = self._achar_pista(am, volta["largada"])
            self.con.execute("INSERT OR IGNORE INTO carro (id,nome) VALUES (?,?)",
                             (volta["carro"], volta.get("nome_carro")))
            if volta.get("nome_pista"):  # o F1 informa; o nome que você escreveu continua valendo
                self.con.execute("UPDATE pista SET nome=? WHERE id=? AND nome IS NULL", (volta["nome_pista"], pista))
            elif volta["carro"] < CARRO_F1:
                r = self._um("SELECT nome,tracado,provisorio FROM pista WHERE id=?", pista)
                if r["nome"] is None:
                    self._reconhecer(pista, _abrir(r["tracado"]), r["provisorio"])
            piloto = volta.get("piloto")
            if piloto:
                r = self._um("SELECT id FROM volta WHERE pista=? AND carro=? AND piloto=? AND tempo_ms=?",
                             pista, volta["carro"], piloto, volta["tempo_ms"])
                if r:
                    return r[0]
            uso = None if piloto else self._conjunto(volta["carro"])
            return self.con.execute(
                "INSERT INTO volta (quando,pista,carro,numero,tempo_ms,vmax,gasto,largada,dados,valida,piloto,preparo,modo) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (int(quando or time.time()), pista, volta["carro"], volta["numero"], volta["tempo_ms"],
                 round(vmax, 1), round(gasto, 2), int(volta["largada"]), _compactar(dados),
                 int(volta.get("valida", True)), piloto, uso, volta.get("modo"))).lastrowid

    def salvar_lida(self, jogo, numero, tempo_ms, pista=None, carro=None, piloto=None):
        """Só o tempo, sem telemetria: não dá para comparar curva a curva."""
        with self.trava, self.con:
            self.con.execute("INSERT INTO lida (quando,jogo,numero,tempo_ms,pista,carro,piloto) VALUES (?,?,?,?,?,?,?)",
                             (int(time.time()), jogo, numero, tempo_ms, pista, carro, piloto))

    def listar_lidas(self, jogo):
        with self.trava:
            return [dict(r) for r in self.con.execute(
                "SELECT id,quando,numero,tempo_ms,pista,carro,piloto FROM lida WHERE jogo=? ORDER BY id DESC LIMIT 500",
                (jogo,))]

    def apagar_lida(self, ident):
        with self.trava, self.con:
            return self.con.execute("DELETE FROM lida WHERE id=?", (ident,)).rowcount > 0

    # ---------- recomendações ----------

    def para_treino(self, pista, carro, quantas):
        """(melhor volta, outras recentes, traçado). Sem voltas, (None, [], None)."""
        def abrir(r):
            return {"id": r["id"], "numero": r["numero"], "tempo_ms": r["tempo_ms"], "dados": _abrir(r["dados"])}
        with self.trava:
            # Largada parada e volta inválida distorcem a comparação.
            filtro = "FROM volta WHERE pista=? AND carro=? AND largada=0 AND valida=1 AND piloto IS NULL " \
                + self._so_do_conjunto(pista, carro)
            m = self._um(f"SELECT * {filtro} ORDER BY tempo_ms LIMIT 1", pista, carro)
            if not m:
                return None, [], None
            outras = self.con.execute(f"SELECT * {filtro} AND id<>? ORDER BY id DESC LIMIT ?",
                                      (pista, carro, m["id"], quantas)).fetchall()
            pontos = self._um("SELECT tracado FROM pista WHERE id=?", pista)[0]
        return abrir(m), [abrir(r) for r in outras], _abrir(pontos)

    def rival(self, pista, carro):
        """A volta mais rápida de outro piloto nesta pista, de preferência com o mesmo carro, ou None."""
        with self.trava:
            r = self._um("SELECT v.*, c.nome AS nome_carro FROM volta v JOIN carro c ON c.id=v.carro WHERE v.pista=? "
                         "AND v.piloto IS NOT NULL ORDER BY v.carro<>?, v.tempo_ms LIMIT 1", pista, carro)
        return r and {"id": r["id"], "piloto": r["piloto"], "tempo_ms": r["tempo_ms"], "dados": _abrir(r["dados"]),
                      "outro_carro": r["nome_carro"] or catalogo.carro(r["carro"]) or "outro carro" if r["carro"] != carro else None}

    def traco(self, pista):
        with self.trava:
            r = self._um("SELECT tracado FROM pista WHERE id=?", pista)
        return r and _abrir(r[0])

    def nomes(self, pista, carro):
        """Os nomes que você deu, ou None em cada um que ainda não tem."""
        with self.trava:
            p, c = self._um("SELECT nome FROM pista WHERE id=?", pista), self._um("SELECT nome FROM carro WHERE id=?", carro)
        return p and p[0], c and (c[0] or catalogo.carro(carro))

    def salvar_dicas(self, jogo, pista, carro, dicas):
        with self.trava, self.con:
            self.con.execute("INSERT OR REPLACE INTO dica VALUES (?,?,?,?,?)",
                             (jogo, pista, carro, int(time.time()), json.dumps(dicas, ensure_ascii=False)))

    def dicas(self, jogo, pista, carro):
        with self.trava:
            r = self._um("SELECT quando,dados FROM dica WHERE jogo=? AND pista=? AND carro=?", jogo, pista, carro)
        return {"quando": r["quando"], "itens": json.loads(r["dados"])} if r else None

    def _achar_pista(self, am, largada):
        for r in self.con.execute("SELECT * FROM pista ORDER BY id DESC").fetchall():
            pontos = _abrir(r["tracado"])
            # Um traçado vindo da largada tem um pedaço a mais antes da linha de chegada.
            s = None
            if r["provisorio"] and not largada:
                proprio = analise.tracado(am)
                for v in self.con.execute("SELECT dados FROM volta WHERE pista=? AND largada=1 LIMIT 1", (r["id"],)):
                    if analise.mesma_pista(_amostras(_abrir(v["dados"])), proprio, True):
                        self._trocar_tracado(r["id"], proprio)
                        s = analise.projetar(am, proprio)[0]
            else:
                s = analise.mesma_pista(am, pontos, largada)
            if s:
                return r["id"], [round(d, 1) for d in s]
        pontos = analise.tracado(am)
        novo = self.con.execute("INSERT INTO pista (tracado, provisorio) VALUES (?,?)",
                                (_compactar(pontos), int(largada))).lastrowid
        return novo, [round(d, 1) for d in analise.projetar(am, pontos)[0]]

    def tracado(self, pista=None, nome=None):
        """(número, pontos) de uma pista, pelo número ou pelo nome que o F1 informa; ou None."""
        with self.trava:
            r = self._um("SELECT id,tracado FROM pista WHERE id=? OR (nome=? AND EXISTS (SELECT 1 FROM volta WHERE pista=pista.id AND "
                         "carro>=?)) ORDER BY id DESC LIMIT 1", pista, nome, CARRO_F1)
        return r and (r["id"], _abrir(r["tracado"]))

    def pista_da_volta(self, ident):
        with self.trava:
            r = self._um("SELECT pista FROM volta WHERE id=?", ident)
            return r and r[0]

    def _comprimentos(self):
        for r in self.con.execute("SELECT id,provisorio,tracado FROM pista").fetchall():
            if self.comprimentos.get(r["id"], (None,))[0] != r["provisorio"]:
                self.comprimentos[r["id"]] = r["provisorio"], round((len(_abrir(r["tracado"])) - 1) * analise.PASSO)
        return {i: m for i, (_, m) in self.comprimentos.items()}

    # ---------- anotações e filtros ----------

    def anotar_ponto(self, pista, s, texto):
        if not texto:
            raise ValueError("escreva a anotação")
        with self.trava, self.con:
            if not self._um("SELECT 1 FROM pista WHERE id=?", pista):
                raise LookupError("pista não encontrada")
            return self.con.execute("INSERT INTO nota (pista,s,texto,quando) VALUES (?,?,?,?)",
                                    (pista, max(0.0, s), texto, int(time.time()))).lastrowid

    def apagar_nota(self, ident):
        with self.trava, self.con:
            return self.con.execute("DELETE FROM nota WHERE id=?", (ident,)).rowcount > 0

    def salvar_filtros(self, filtros):
        if not isinstance(filtros, list) or len(filtros) > 30 or not all(
                isinstance(f, dict) and isinstance(f.get("nome"), str) and isinstance(f.get("campos"), dict) for f in filtros):
            raise ValueError("filtros inválidos")
        self.definir_ajuste("filtros", json.dumps(filtros, ensure_ascii=False))

    def _trocar_tracado(self, pista, pontos):
        self.con.execute("UPDATE pista SET tracado=?, provisorio=0 WHERE id=?", (_compactar(pontos), pista))
        for v in self.con.execute("SELECT id, dados FROM volta WHERE pista=?", (pista,)).fetchall():
            d = _abrir(v["dados"])
            d["s"] = [round(x, 1) for x in analise.projetar(_amostras(d), pontos)[0]]
            self.con.execute("UPDATE volta SET dados=? WHERE id=?", (_compactar(d), v["id"]))

    def listar(self, jogo=None):
        filtro = {"gt7": f"WHERE carro<{CARRO_F1}", "f1": f"WHERE carro>={CARRO_F1}", None: ""}.get(jogo, "WHERE 0")
        with self.trava:
            return {
                "voltas": [dict(r) for r in self.con.execute(
                    "SELECT id,quando,pista,carro,numero,tempo_ms,vmax,gasto,largada,valida,piloto,preparo,modo FROM volta "
                    + filtro + " ORDER BY id DESC")],
                "pistas": {r["id"]: r["nome"] or f"Pista {r['id']}" for r in
                           self.con.execute("SELECT id,nome FROM pista")},
                "carros": {r["id"]: r["nome"] or catalogo.carro(r["id"]) or f"Carro {r['id']}" for r in
                           self.con.execute("SELECT id,nome FROM carro")},
                "comprimentos": self._comprimentos(), "filtros": json.loads(self.ajuste("filtros") or "[]"),
                "notas": [dict(r) for r in self.con.execute("SELECT * FROM nota ORDER BY s")],
                "manuais": [r["id"] for r in self.con.execute("SELECT id FROM carro WHERE manual=1")],
            }

    def melhor_antes(self, ident):
        """Melhor volta anterior na mesma pista e com o mesmo carro, ou None."""
        with self.trava:
            r = self._um("SELECT o.id, o.tempo_ms FROM volta v JOIN volta o ON o.pista=v.pista AND o.carro=v.carro "
                         "AND o.id<v.id AND o.valida=1 AND o.piloto IS NULL WHERE v.id=? ORDER BY o.tempo_ms LIMIT 1", ident)
            return (r["id"], r["tempo_ms"]) if r else None

    def tempo_anterior(self, ident):
        """Tempo da volta logo antes desta, se foi na mesma pista, com o mesmo carro e há pouco; senão, None."""
        with self.trava:
            r = self._um("SELECT o.tempo_ms FROM volta v JOIN volta o ON o.pista=v.pista AND o.carro=v.carro "
                         "AND o.numero=v.numero-1 AND v.quando-o.quando<1800 AND o.piloto IS NULL WHERE v.id=? AND o.id<v.id "
                         "ORDER BY o.id DESC LIMIT 1", ident)
            return r["tempo_ms"] if r else None

    def guia(self, ident):
        """Melhor volta da pista e do carro desta volta, pronta para o acompanhamento ao vivo.

        Se você ainda não tem nenhuma, a de outro piloto com o mesmo carro."""
        with self.trava:
            # Largada parada distorce o começo: só serve se não houver outra.
            r = self._um("SELECT o.id, o.pista, o.numero, o.carro, o.largada, o.piloto, o.dados, p.tracado FROM volta v JOIN volta o ON o.pista=v.pista "
                         "AND o.carro=v.carro JOIN pista p ON p.id=v.pista WHERE v.id=? "
                         "ORDER BY o.piloto IS NOT NULL, o.valida DESC, o.largada, o.preparo IS NOT v.preparo, o.tempo_ms LIMIT 1", ident)
            if not r:
                raise LookupError("volta não encontrada")
            voltas = [{"de": r["piloto"] or f"volta {r['numero']}", "minha": not r["piloto"], "dados": _abrir(r["dados"])}]
            if not r["largada"]:
                voltas += self.para_frear(r["pista"], r["carro"], r["id"], 4)
        g = analise.guia(voltas[0]["dados"], _abrir(r["tracado"]))
        return {**g, "carro": r["carro"], "largada": bool(r["largada"]),
                "frenagens": analise.frenagens(voltas, g["curvas"])}

    def para_frear(self, pista, carro, menos, quantas):
        """Outras voltas em que procurar o melhor ponto de freada: as suas recentes e a do rival com o mesmo carro."""
        with self.trava:
            minhas = self.con.execute(
                "SELECT numero,dados FROM volta WHERE pista=? AND carro=? AND largada=0 AND valida=1 AND piloto IS NULL "
                + self._so_do_conjunto(pista, carro) + " AND id<>? ORDER BY id DESC LIMIT ?", (pista, carro, menos, quantas)).fetchall()
            rival = self._um("SELECT piloto,dados FROM volta WHERE pista=? AND carro=? AND piloto IS NOT NULL "
                             "ORDER BY tempo_ms LIMIT 1", pista, carro)
        return [{"de": f"volta {v['numero']}", "minha": True, "dados": _abrir(v["dados"])} for v in minhas] + (
            [{"de": rival["piloto"], "minha": False, "dados": _abrir(rival["dados"])}] if rival else [])

    def medidas(self, ident, curvas):
        """O que as medidas do carro mostraram nesta volta, por curva."""
        with self.trava:
            r = self._um("SELECT dados FROM volta WHERE id=?", ident)
        return analise.ocorrencias(_abrir(r["dados"]), curvas) if r else []

    def comparar(self, a, b):
        with self.trava:
            va, vb = (self._um("SELECT pista,dados FROM volta WHERE id=?", i) for i in (a, b))
            if not va or not vb:
                raise LookupError("volta não encontrada")
            if va["pista"] != vb["pista"]:
                raise ValueError("as voltas são de pistas diferentes")
            pontos = _abrir(self._um("SELECT tracado FROM pista WHERE id=?", va["pista"])[0])
        return analise.comparar(_abrir(va["dados"]), _abrir(vb["dados"]), pontos)

    def apagar(self, ident):
        with self.trava, self.con:
            return self.con.execute("DELETE FROM volta WHERE id=?", (ident,)).rowcount > 0

    def csv(self, ident):
        with self.trava:
            r = self._um("SELECT dados FROM volta WHERE id=?", ident)
        if not r:
            raise LookupError("volta não encontrada")
        d = _abrir(r["dados"])
        saida = io.StringIO()
        w = csv.writer(saida)
        mais = [c for c in MEDIDAS if c in d]
        w.writerow(["tempo_s", "distancia_m", "velocidade_kmh", "acelerador_pct", "freio_pct", "marcha", "rpm",
                    "x_m", "z_m"] + mais)
        w.writerows(zip(d["t"], d["s"], d["vel"], d["acel"], d["freio"], d["marcha"], d["rpm"], d["x"], d["z"],
                        *(d[c] for c in mais)))
        return saida.getvalue()
