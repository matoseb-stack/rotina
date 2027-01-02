"""Que tipo de corrida é esta. O GT7 não informa: o programa junta as pistas que existem e diz de onde tirou."""
import time

MODOS = {"lobby": "Lobby online", "diaria": "Corrida diária", "sport": "Modo Sport", "corrida": "Corrida",
         "solo": "Treino ou contra o relógio"}
FIXOS = ("diaria", "sport")      # costumam usar o BoP, com os ajustes do carro bloqueados


def semana(agora=None):
    """As corridas diárias trocam toda segunda-feira."""
    dias = int(time.time() if agora is None else agora) // 86400
    return str((dias + 3) // 7)      # 1/1/1970 foi uma quinta


def _categoria(texto):
    """'Gr.3' e 'GR3' são iguais."""
    return "".join(x for x in str(texto or "").upper() if x.isalnum())


def conferir_diarias(lista):
    """As corridas da semana escritas por você: [{"pista", "voltas", "categoria", "bop"}]."""
    if not isinstance(lista, list) or len(lista) > 3:
        raise ValueError("são no máximo 3 corridas")
    saida = []
    for d in lista:
        if not isinstance(d, dict):
            raise ValueError("corrida inválida")
        pista = str(d.get("pista") or "").strip()[:80]
        if not pista:
            continue
        voltas = int(d.get("voltas") or 0)
        if not 1 <= voltas <= 200:
            raise ValueError("escreva quantas voltas tem cada corrida")
        saida.append({"pista": pista, "voltas": voltas, "categoria": str(d.get("categoria") or "").strip()[:20],
                      "bop": bool(d.get("bop"))})
    return saida


class Sessao:
    def __init__(self):
        self.escolha = None          # o que você marcou na página vale mais que tudo
        self.bop = None              # None: pelo tipo de corrida
        self.lida = None             # o que a IA leu na tela
        self.diarias = []
        self._limpar()

    def _limpar(self):
        self.na_corrida, self.total, self.categoria, self.grid, self.achada = False, 0, "", 0, None
        self.leituras = 0            # quantas vezes a IA já olhou o menu

    def receber(self, p, pista=None):
        """Cada pacote do GT7. `pista`: o nome, se já se sabe. Devolve True quando o tipo acabou de ser decidido."""
        if p.volta < 1 or (not p.na_pista and not p.carregando and not p.pausado):
            if self.na_corrida:      # voltou ao menu: a próxima pode ser outra
                self._limpar()
                self.lida = None
            if p.mais and (p.mais.carros or 0) > 1:
                self.grid = p.mais.carros       # o jogo só informa antes da largada
            return False
        nova = not self.na_corrida
        self.na_corrida, self.total = True, p.total
        self.categoria = (p.mais and p.mais.categoria) or ""
        self.achada = self._diaria(pista)
        return nova

    def _diaria(self, pista):
        """A corrida da semana que bate com esta, ou None. Voltas iguais não bastam: pista ou categoria também."""
        if not self.total:
            return None
        for d in self.diarias:
            certo = [a == b for a, b in ((pista, d["pista"]), (_categoria(self.categoria), _categoria(d["categoria"])))
                     if a and b]
            if d["voltas"] == self.total and certo and all(certo):
                return d
        return None

    def qual(self):
        """(tipo, de onde veio) ou (None, None)."""
        if self.escolha:
            return self.escolha, "você escolheu"
        if self.lida:
            return self.lida, "lido na tela"
        if not self.na_corrida:
            return None, None
        if self.achada:
            return "diaria", "pista, voltas ou categoria iguais às da semana"
        if self.total or self.grid:
            return "corrida", "o GT7 não diz se é online"
        return "solo", "sem número de voltas"

    def ajustes_bloqueados(self):
        """Se as modificações do carro não valem nesta corrida."""
        if self.bop is not None:
            return self.bop
        modo, _ = self.qual()
        if modo == "diaria" and self.achada:
            return self.achada["bop"]
        return modo in FIXOS

    def estado(self):
        modo, como = self.qual()
        return {"escolha": self.escolha or "", "modo": modo, "nome": MODOS.get(modo), "como": como,
                "bop": self.ajustes_bloqueados(), "diarias": self.diarias, "modos": MODOS}
