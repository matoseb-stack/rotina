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

ESQUEMA = """
CREATE TABLE IF NOT EXISTS ajuste (nome TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS carro (id INTEGER PRIMARY KEY, nome TEXT, manual INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS pista (id INTEGER PRIMARY KEY, nome TEXT, tracado BLOB NOT NULL,
  provisorio INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS volta (id INTEGER PRIMARY KEY, quando INTEGER NOT NULL,
  pista INTEGER NOT NULL REFERENCES pista(id), carro INTEGER NOT NULL REFERENCES carro(id),
  numero INTEGER NOT NULL, tempo_ms INTEGER NOT NULL, vmax REAL NOT NULL, gasto REAL NOT NULL,
  largada INTEGER NOT NULL, dados BLOB NOT NULL, valida INTEGER NOT NULL DEFAULT 1, piloto TEXT);
CREATE TABLE IF NOT EXISTS lida (id INTEGER PRIMARY KEY, quando INTEGER NOT NULL, jogo TEXT NOT NULL,
  numero INTEGER NOT NULL, tempo_ms INTEGER NOT NULL, pista TEXT, carro TEXT, piloto TEXT);
CREATE TABLE IF NOT EXISTS dica (jogo TEXT, pista TEXT, carro TEXT, quando INTEGER NOT NULL, dados TEXT NOT NULL,
  PRIMARY KEY (jogo, pista, carro));
CREATE INDEX IF NOT EXISTS volta_grupo ON volta (pista, carro, tempo_ms);
"""
CARRO_F1 = 1_000_000  # números a partir daqui são dos jogos de F1 (ver f1.py)
CAMPOS = ("t", "x", "z", "vel", "acel", "freio", "marcha", "rpm")
CASAS = (4, 2, 2, 1, 0, 0, None, 0)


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
        self.con = sqlite3.connect(caminho, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(ESQUEMA)
        # Bancos de versões antigas. `piloto` vazio: a volta é sua.
        for tabela, coluna, tipo in (("volta", "valida", "INTEGER NOT NULL DEFAULT 1"), ("volta", "piloto", "TEXT"),
                                     ("carro", "manual", "INTEGER NOT NULL DEFAULT 0"),
                                     ("lida", "pista", "TEXT"), ("lida", "carro", "TEXT"), ("lida", "piloto", "TEXT")):
            if coluna not in [r["name"] for r in self.con.execute(f"PRAGMA table_info({tabela})")]:
                self.con.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")
        self.con.commit()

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
            return self.con.execute(f"UPDATE {tipo} SET nome=? WHERE id=?", (nome or None, ident)).rowcount > 0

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
            r = self._um(f"SELECT id FROM carro WHERE nome=? COLLATE NOCASE AND id<{CARRO_F1}", nome)
            if r:
                return r[0]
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
        with self.trava, self.con:
            pista, dados["s"] = self._achar_pista(am, volta["largada"])
            self.con.execute("INSERT OR IGNORE INTO carro (id,nome) VALUES (?,?)",
                             (volta["carro"], volta.get("nome_carro")))
            if volta.get("nome_pista"):  # o F1 informa; o nome que você escreveu continua valendo
                self.con.execute("UPDATE pista SET nome=? WHERE id=? AND nome IS NULL", (volta["nome_pista"], pista))
            piloto = volta.get("piloto")
            if piloto:
                r = self._um("SELECT id FROM volta WHERE pista=? AND carro=? AND piloto=? AND tempo_ms=?",
                             pista, volta["carro"], piloto, volta["tempo_ms"])
                if r:
                    return r[0]
            return self.con.execute(
                "INSERT INTO volta (quando,pista,carro,numero,tempo_ms,vmax,gasto,largada,dados,valida,piloto) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (int(quando or time.time()), pista, volta["carro"], volta["numero"], volta["tempo_ms"],
                 round(vmax, 1), round(gasto, 2), int(volta["largada"]), _compactar(dados),
                 int(volta.get("valida", True)), piloto)).lastrowid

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
            return {"numero": r["numero"], "tempo_ms": r["tempo_ms"], "dados": _abrir(r["dados"])}
        with self.trava:
            # Largada parada e volta inválida distorcem a comparação.
            filtro = "FROM volta WHERE pista=? AND carro=? AND largada=0 AND valida=1 AND piloto IS NULL"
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
        return r and {"piloto": r["piloto"], "tempo_ms": r["tempo_ms"], "dados": _abrir(r["dados"]),
                      "outro_carro": r["nome_carro"] or "outro carro" if r["carro"] != carro else None}

    def nomes(self, pista, carro):
        """Os nomes que você deu, ou None em cada um que ainda não tem."""
        with self.trava:
            p, c = self._um("SELECT nome FROM pista WHERE id=?", pista), self._um("SELECT nome FROM carro WHERE id=?", carro)
        return p and p[0], c and c[0]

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
                    "SELECT id,quando,pista,carro,numero,tempo_ms,vmax,gasto,largada,valida,piloto FROM volta "
                    + filtro + " ORDER BY id DESC")],
                "pistas": {r["id"]: r["nome"] or f"Pista {r['id']}" for r in
                           self.con.execute("SELECT id,nome FROM pista")},
                "carros": {r["id"]: r["nome"] or f"Carro {r['id']}" for r in
                           self.con.execute("SELECT id,nome FROM carro")},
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
        """Melhor volta da pista e do carro desta volta, pronta para o acompanhamento ao vivo."""
        with self.trava:
            # Largada parada distorce o começo: só serve se não houver outra.
            r = self._um("SELECT o.carro, o.largada, o.dados, p.tracado FROM volta v JOIN volta o ON o.pista=v.pista "
                         "AND o.carro=v.carro AND o.piloto IS NULL JOIN pista p ON p.id=v.pista WHERE v.id=? "
                         "ORDER BY o.valida DESC, o.largada, o.tempo_ms LIMIT 1", ident)
            if not r:
                raise LookupError("volta não encontrada")
        return {**analise.guia(_abrir(r["dados"]), _abrir(r["tracado"])), "carro": r["carro"],
                "largada": bool(r["largada"])}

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
        w.writerow(["tempo_s", "distancia_m", "velocidade_kmh", "acelerador_pct", "freio_pct", "marcha", "rpm",
                    "x_m", "z_m"])
        w.writerows(zip(d["t"], d["s"], d["vel"], d["acel"], d["freio"], d["marcha"], d["rpm"], d["x"], d["z"]))
        return saida.getvalue()
