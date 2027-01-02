"""Acompanha a volta em andamento, curva a curva, contra a sua melhor volta."""
from analise import PASSO, _em, _no_segmento

ANTES = 5.0      # segundos antes da freada em que a dica é dita
TARDE = 2.5      # com menos que isto não dá tempo de ouvir
CEDO = 3.5       # segundos: com menos que isto não dá para dizer o ponto de freada inteiro
NA_HORA = 0.5    # segundos antes do ponto em que sai o "Freia!": o tempo de ouvir e mexer o pé
AJUSTE = 0.35    # quanto o ponto de freada pode mudar quando você chega mais rápido ou mais devagar
SEGUIDOS = 6     # pacotes seguidos (um décimo de segundo) com a roda travada ou patinando para valer
MARCHAS = "primeira segunda terceira quarta quinta sexta sétima oitava".split()
LONGE = 60       # metros: diferença maior ao soltar o freio é outra forma de fazer a curva, não trail braking
MINIMO = 0.1     # segundos ganhos ou perdidos numa curva para valer um comentário


def num(v, casas=1):
    return f"{v:.{casas}f}".replace(".", ",")


def motivo(freada, vmin, vmin_ref):
    """Por que a curva foi pior que a da referência, ou texto vazio."""
    if freada is not None and abs(freada) >= 10:
        return f" Freou {abs(round(freada))} metros {'antes' if freada < 0 else 'depois'}."
    if vmin < vmin_ref - 2:
        return f" Passou {round(vmin_ref - vmin)} por hora mais lento."
    return ""


def dica(c):
    """O que fazer na próxima vez nesta curva da comparação, ou None."""
    if c["dif"] < 0.05:
        return None
    if c["freada"] is not None and abs(c["freada"]) >= 10:
        return f"freie uns {abs(c['freada'])} metros mais {'tarde' if c['freada'] < 0 else 'cedo'}"
    solta, retoma = c.get("solta"), c.get("retoma")
    if solta is not None and abs(solta) > LONGE:
        solta = None
    if solta is not None and solta <= -10:
        return f"estenda o freio uns {-solta} metros, aliviando aos poucos até o ápice: é o trail braking"
    if solta is not None and solta >= 15:
        return f"solte o freio uns {solta} metros antes: o trail braking está longo demais"
    if c["vmin_a"] < c["vmin_b"] - 2:
        return "leve mais velocidade até o ápice"
    if retoma is not None and retoma >= 10:
        return f"volte ao acelerador uns {retoma} metros antes na saída"
    return None


class Guia:
    def __init__(self, ref, dicas=()):
        """`ref` vem de Banco.guia. `dicas`: pares (distância do meio da curva, texto)."""
        self.ref = ref
        self.carro = ref["carro"]
        self.alvos = {f["curva"] - 1: f for f in ref.get("frenagens", ())}
        self.frear = "tudo"     # dizer onde frear: "tudo", "hora" (só o "Freia!") ou "nada"
        self.dicas = {}
        self.por_distancia(dicas)
        self.nova_volta()

    def por_distancia(self, dicas):
        novas = {}
        for apice, texto in dicas:
            k = min(range(len(self.ref["curvas"])), default=None,
                    key=lambda i: abs(self.ref["curvas"][i]["apice"] - apice))
            if k is not None and abs(self.ref["curvas"][k]["apice"] - apice) < 60:
                novas[k] = texto
        self.dicas = novas

    def nova_volta(self):
        self.i, self.k = 0, 0
        self.calar = None       # curva em que não vale comparar: a volta recomeçou ali
        self.perdido = False
        self.ditas, self.avisadas = set(), set()
        self.s = None           # onde o carro está na volta
        self._nova_curva(None)

    def _nova_curva(self, atraso):
        self.entrada = atraso   # quanto já perdia ao entrar na curva
        self.freou, self.vmin = None, 1e9
        self.seguidos = {"frente": 0, "trás": 0, "saída": 0}
        self.rodas = set()      # quais delas passaram do limite nesta curva
        self.comentou = False

    def relocar(self, p):
        """O carro reapareceu em outro ponto. Acha onde e devolve o tempo da referência ali, ou None se é fora da pista."""
        self.nova_volta()
        pista, m = self.ref["pista"], p.mais
        rumo = (m.vx, m.vz) if m and m.vx is not None and p.vel > 3 else None
        melhor = (1e9, 0, 0)
        for k in range(len(pista) - 2, -1, -1):      # de trás para a frente: antes da linha é o fim da volta, não o começo
            a, b = pista[k], pista[k + 1]
            if rumo and (b[0] - a[0]) * rumo[0] + (b[1] - a[1]) * rumo[1] <= 0:
                continue         # a pista passa perto, no outro sentido
            f, d = _no_segmento(p.x, p.z, a, b)
            if d < melhor[0]:
                melhor = (d, k, f)
        if melhor[0] > 60:
            self.perdido = True
            return None
        self.i = melhor[1]
        s = self.s = (melhor[1] + melhor[2]) * PASSO
        curvas = self.ref["curvas"]
        self.k = self.calar = next((k for k, c in enumerate(curvas) if c["fim"] > s), len(curvas))
        return self._t(s)

    def cruzou(self, p):
        """Verdadeiro se o carro, que estava no fim da volta, já passou da linha. Para quando o contador do jogo não anda."""
        pista = self.ref["pista"]
        if self.perdido or self.i < 0.85 * len(pista):
            return False
        d, k, f = min((lambda r: (r[1], k, r[0]))(_no_segmento(p.x, p.z, pista[k], pista[k + 1]))
                      for k in range(min(12, len(pista) - 1)))
        return d < 30 and k + f > 0

    def _onde(self, p):
        """Distância na volta, ou None se o carro está fora do traçado."""
        pista = self.ref["pista"]
        melhor = (1e9, 0, 0)
        for alcance in (12, 80):
            for k in range(max(0, self.i - 2), min(len(pista) - 2, self.i + alcance) + 1):
                f, d = _no_segmento(p.x, p.z, pista[k], pista[k + 1])
                if d < melhor[0]:
                    melhor = (d, k, f)
            if melhor[0] < 30:
                break
        if melhor[0] > 60:
            return None
        self.i = max(self.i, melhor[1])
        return (melhor[1] + melhor[2]) * PASSO

    def passo(self, t, p):
        """Recebe o tempo da volta e o pacote. Devolve o que dizer agora, ou None."""
        r = self.ref
        if self.perdido:
            return None
        s = self.s = self._onde(p)
        if s is None:       # saiu do traçado, foi ao box ou é outra pista: cala até a próxima volta
            self.perdido = True
            return None
        if self.k >= len(r["curvas"]):
            return None
        t_ref = _em(r["s"], r["t"], s)
        atraso = t - t_ref
        if s >= r["curvas"][self.k]["fim"]:
            self.k += 1
            self._nova_curva(atraso)
            if self.k >= len(r["curvas"]):
                return None
        c = r["curvas"][self.k]
        if self.entrada is None and s >= c["inicio"]:
            self.entrada = atraso
        self.vmin = min(self.vmin, p.vel * 3.6)
        if self.freou is None and p.freio > 10 and c["inicio"] <= s <= c["apice"]:
            self.freou = s
        self._rodas(p)
        for k in (self.k, self.k + 1):  # a dica da próxima curva sai ainda na saída desta
            if k in self.ditas or k >= len(r["curvas"]):
                continue
            alvo, dica = self.alvos.get(k) if self.frear == "tudo" else None, self.dicas.get(k)
            ponto = alvo["s"] if alvo else r["curvas"][k]["freada"] if dica else None
            if ponto is None:
                continue
            falta = self._t(ponto) - t_ref
            if (TARDE if dica else CEDO) < falta <= ANTES:
                self.ditas.add(k)
                return f"Curva {k + 1}: {self._instrucao(alvo, dica)}."
        if not self.comentou and self.k != self.calar and t_ref >= max(self._t(c["apice"]) + 1.5, self._t(c["fim"]) - ANTES):
            self.comentou = True
            return self._comentar(self.k, atraso)
        return None

    @staticmethod
    def _instrucao(alvo, dica):
        """Onde frear. Se a dica é sobre outra coisa, ela vale mais: o "Freia!" sai de qualquer jeito."""
        if not alvo or (dica and not dica.startswith("freie uns")):
            return dica
        onde = f"{alvo['antes']} metros antes do ápice"
        forca = {"forte": " forte", "leve": " leve"}.get(alvo.get("forca"), "")
        como = {" forte": ", forte", " leve": ", leve"}.get(forca, "")
        if alvo.get("reto") is not None:
            forca += " em linha reta" if alvo["reto"] and forca == " forte" else "" if alvo["reto"] else " já virando"
        if dica:
            return f"freie mais {'tarde' if dica.endswith('tarde') else 'cedo'}, {onde}{como}"
        marcha = MARCHAS[alvo["marcha"] - 1] if 0 < alvo["marcha"] <= len(MARCHAS) else None
        return f"freie{forca}, {onde}" + (f", {marcha} marcha" if marcha else "")

    def hora_de_frear(self, p):
        """A força da freada ("forte", "média" ou "leve"), uma vez por curva, no instante de pisar; senão, None.

        Chame depois de `passo`."""
        if self.frear == "nada" or self.perdido or self.s is None:
            return None
        for k in (self.k, self.k + 1):
            alvo = self.alvos.get(k)
            if not alvo or k in self.avisadas:
                continue
            falta = (alvo["s"] - self._a_mais(k, alvo, p) - self.s) / max(p.vel, 5)
            if falta <= NA_HORA and p.vel * 3.6 > alvo.get("vmin", 0) + 5:    # mais devagar que isso, nem precisa
                self.avisadas.add(k)
                # Já freando ou já passou: cala.
                return alvo.get("forca", "forte") if falta > -0.2 and p.freio <= 10 else None
        return None

    def _a_mais(self, k, alvo, p):
        """Metros a mais de freada que a velocidade de agora pede, contra a da volta de referência neste ponto.

        A distância para frear cresce com o quadrado da velocidade: outro carro, mais potência ou um vácuo mudam o ponto."""
        r, chegava, minima = self.ref, alvo.get("vel", 0) / 3.6, alvo.get("vmin", 0) / 3.6
        antes = self.ref["curvas"][k]["apice"] - alvo["s"]
        a, b = max(0, self.s - PASSO), min(r["s"][-1], self.s + PASSO)
        t = self._t(b) - self._t(a)
        if antes <= 0 or chegava <= minima or t <= 0:
            return 0
        dif = p.vel - (b - a) / t
        if abs(dif) < 2:             # até 7 km/h é o normal de uma volta para outra
            return 0
        muda = ((chegava + dif) ** 2 - minima ** 2) / (chegava ** 2 - minima ** 2) - 1
        return antes * max(-AJUSTE, min(AJUSTE, muda))

    def _rodas(self, p):
        d = p.mais and p.mais.deslize
        if not d or p.vel < 8:
            return
        for nome, passou in (("frente", p.freio >= 20 and min(d[:2]) < -0.1), ("trás", p.freio >= 20 and min(d[2:]) < -0.1),
                             ("saída", p.acel >= 40 and max(d) > 0.1)):
            self.seguidos[nome] = self.seguidos[nome] + 1 if passou else 0
            if self.seguidos[nome] >= SEGUIDOS:
                self.rodas.add(nome)

    def _por_que(self):
        for nome, texto in (("frente", " Travou a roda da frente na freada."), ("trás", " Travou a roda de trás na freada."),
                            ("saída", " Patinou na saída.")):
            if nome in self.rodas:
                return texto
        return ""

    def _t(self, s):
        return _em(self.ref["s"], self.ref["t"], s)

    def _comentar(self, k, atraso):
        c = self.ref["curvas"][k]
        if self.entrada is None or (k == 0 and self.ref["largada"]):
            return None
        dif = atraso - self.entrada
        freada = None if self.freou is None or c["freada"] is None else self.freou - c["freada"]
        if dif >= MINIMO:
            return f"Curva {k + 1}: perdeu {num(dif)}." + (self._por_que() or motivo(freada, self.vmin, c["vmin"]))
        if dif <= -MINIMO:
            return f"Curva {k + 1}: ganhou {num(-dif)}." + (
                f" Freou {round(freada)} metros depois." if freada is not None and freada >= 10 else " Boa!")
        return None
