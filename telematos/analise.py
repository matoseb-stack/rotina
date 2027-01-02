"""Alinha voltas ao traçado da pista e compara duas voltas metro a metro."""
import math
from bisect import bisect_left, bisect_right

from telemetria import LUZ, MEDIDAS, TCS

INTEIRAS = ("fora", "aux", "sug")   # medidas que não têm meio-termo entre dois pontos
PASSO = 5.0  # metros entre os pontos do traçado de referência


def tracado(amostras):
    """Pontos (x, z) a cada PASSO metros ao longo da volta."""
    pontos = [(amostras[0][1], amostras[0][2])]
    falta = PASSO
    ax, az = pontos[0]
    for a in amostras[1:]:
        x, z = a[1], a[2]
        d = math.hypot(x - ax, z - az)
        while d >= falta:
            f = falta / d
            ax, az = ax + (x - ax) * f, az + (z - az) * f
            pontos.append((ax, az))
            d -= falta
            falta = PASSO
        falta -= d
        ax, az = x, z
    return pontos


def _no_segmento(x, z, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dz * dz
    f = 0.0 if n == 0 else max(0.0, min(1.0, ((x - a[0]) * dx + (z - a[1]) * dz) / n))
    return f, math.hypot(x - a[0] - f * dx, z - a[1] - f * dz)


def projetar(amostras, pista):
    """Distância de cada amostra ao longo do traçado e seu afastamento lateral."""
    s, afast = [], []
    i, maior = 0, 0.0
    ultimo = len(pista) - 2
    for a in amostras:
        x, z = a[1], a[2]
        melhor = None
        for alcance in (12, 80):  # só olha mais longe se o carro saiu do traçado
            for k in range(max(0, i - 2), min(ultimo, i + alcance) + 1):
                f, d = _no_segmento(x, z, pista[k], pista[k + 1])
                if melhor is None or d < melhor[0]:
                    melhor = (d, k, f)
            if melhor[0] < 30:
                break
        d, i, f = melhor
        maior = max(maior, (i + f) * PASSO)
        s.append(maior)
        afast.append(d)
    return s, afast


def mesma_pista(amostras, pista, largada):
    """Devolve as distâncias se a volta foi neste traçado e neste sentido; senão, None."""
    comprimento = (len(pista) - 1) * PASSO
    andou = sum(math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in zip(amostras, amostras[1:]))
    sobra = andou - comprimento
    if sobra < -0.06 * comprimento or sobra > 0.06 * comprimento + (600 if largada else 0):
        return None
    s, afast = projetar(amostras, pista)
    if largada:  # o grid fica antes da linha: esse pedaço não conta
        afast = [d for d, m in zip(afast, s) if m > 0]
    if s[-1] < 0.97 * comprimento or sorted(afast)[int(len(afast) * 0.95)] > 30:
        return None
    return s


def _em(eixo, valores, ponto):
    i = bisect_right(eixo, ponto)
    if i <= 0:
        return valores[0]
    if i >= len(eixo):
        return valores[-1]
    vao = eixo[i] - eixo[i - 1]
    f = (ponto - eixo[i - 1]) / vao if vao else 0
    return valores[i - 1] + (valores[i] - valores[i - 1]) * f


def _na_grade(v, grade, comprimento):
    # Cada volta cruza a chegada no seu tempo oficial, sem depender do último ponto medido.
    eixo = v["s"][:-1] + [max(comprimento, v["s"][-1])]
    saida = {c: [round(_em(eixo, v[c], g), 1) for g in grade]
             for c in ("vel", "acel", "freio", "rpm")}
    for c in ("x", "z"):
        saida[c] = [round(_em(eixo, v[c], g), 2) for g in grade]
    for c in MEDIDAS:            # voltas antigas e de outros programas não têm
        if c in v and c not in INTEIRAS:
            saida[c] = [round(_em(eixo, v[c], g), 2) for g in grade]
    onde = [max(0, min(bisect_right(eixo, g), len(eixo)) - 1) if g > 0 else 0 for g in grade]
    for c in ("marcha",) + INTEIRAS:
        if c in v:
            saida[c] = [v[c][i] for i in onde]
    saida["t"] = [_em(eixo, v["t"], g) for g in grade]
    return saida


def curvas(vel, queda=12):
    """Índices dos pontos mais lentos de cada curva: quedas de velocidade de pelo menos `queda` km/h."""
    achadas = []
    topo = fundo = 0
    descendo = False
    for i, v in enumerate(vel):
        if descendo:
            if v < vel[fundo]:
                fundo = i
            elif v > vel[fundo] + queda:
                achadas.append(fundo)
                descendo, topo = False, i
        elif v > vel[topo]:
            topo = i
        elif v < vel[topo] - queda:
            descendo, fundo = True, i
    return achadas


def _freada(grade, freio, inicio, apice):
    """Onde o piloto começou a frear para a curva, ou None."""
    for i in range(inicio, apice + 1):
        if freio[i] > 10:
            return grade[i]
    return None


def _solta(grade, freio, inicio, apice, fim):
    """Onde o piloto largou o freio na freada principal da curva, ou None. Toques leves soltos não contam."""
    i = max(range(inicio, apice + 1), key=lambda k: freio[k])
    if freio[i] < 20:
        return None
    while i < fim and freio[i] > 5:
        i += 1
    return grade[i]


def _retoma(grade, acel, apice, fim):
    """Onde ele voltou a acelerar depois do ápice, ou None."""
    for i in range(apice, fim + 1):
        if acel[i] > 50:
            return grade[i]
    return None


def reducoes(d):
    """(reduções de marcha feitas freando, quantas delas sem um toque no acelerador)."""
    total = sem = 0
    ultima = 0
    for i, m in enumerate(d["marcha"]):
        if m < 1:                # passa pelo ponto morto
            continue
        if m < ultima and d["freio"][i] > 10:
            total += 1
            t = d["t"][i]
            perto = [d["acel"][k] for k in range(max(0, i - 12), min(len(d["t"]), i + 9)) if abs(d["t"][k] - t) <= 0.4
                     and d["freio"][k] > 5]  # antes de frear ele ainda está acelerando: não conta
            sem += max(perto, default=0) <= 8
        ultima = m
    return total, sem


def _trechos(vel):
    """(começo, ponto mais lento, fim) de cada curva, em índices da grade."""
    apices = curvas(vel)
    limites = [0]
    for p, q in zip(apices, apices[1:]):
        limites.append(max(range(p, q + 1), key=lambda i: vel[i]))
    limites.append(len(vel) - 1)
    return list(zip(limites, apices, limites[1:]))


def _grade(pista):
    comprimento = (len(pista) - 1) * PASSO
    n = max(200, min(1200, int(comprimento / PASSO)))
    return comprimento, [comprimento * i / (n - 1) for i in range(n)]


def guia(v, pista):
    """O que é preciso da volta de referência para acompanhar a próxima ao vivo."""
    comprimento, grade = _grade(pista)
    g = _na_grade(v, grade, comprimento)
    return {"pista": pista, "s": grade, "t": g["t"], "curvas": [
        {"inicio": grade[i], "apice": grade[ap], "fim": grade[f], "vmin": min(g["vel"][i:f + 1]),
         "freada": _freada(grade, g["freio"], i, ap)} for i, ap, f in _trechos(g["vel"])]}


def _faixa(v, inicio, fim):
    return range(bisect_left(v["s"], inicio), max(bisect_right(v["s"], fim), bisect_left(v["s"], inicio) + 1))


def _tipo_de_freada(v, freou, lento):
    """(força, com o carro reto?, freio até o ápice?) da freada entre os dois pontos.

    Força: "forte", "média" ou "leve", pelo ponto mais fundo do pedal. Reto: None se a volta não traz a força lateral."""
    fundo = max(range(freou, lento + 1), key=lambda i: v["freio"][i])
    pico = v["freio"][fundo]
    fim = next((i for i in range(lento, freou, -1) if v["freio"][i] > 10), freou)
    forca = "forte" if pico >= 75 else "média" if pico >= 45 else "leve"
    reto = None
    if "gl" in v:
        # A primeira metade da freada diz como ela começa: virar só no fim é a técnica normal.
        meio = [abs(v["gl"][i]) for i in range(freou, lento + 1)
                if v["s"][i] <= (v["s"][freou] + v["s"][fim]) / 2] or [abs(v["gl"][freou])]
        reto = sum(meio) / len(meio) < 0.5
    arrasta = v["s"][lento] - v["s"][fim] < 12 and v["s"][fim] - v["s"][freou] > 25
    return forca, reto, arrasta


def frenagens(voltas, curvas):
    """O melhor ponto de freada de cada curva: o da passagem mais rápida por ela, entre as voltas dadas.

    `voltas`: [{"de": nome, "minha": bool, "dados"}], a referência primeiro. `curvas`: as de `guia`."""
    saida = []
    for k, c in enumerate(curvas):
        passagens = []
        for volta in voltas:
            v = volta["dados"]
            faixa = [i for i in _faixa(v, c["inicio"], c["fim"]) if i < len(v["s"])]
            freou = next((i for i in faixa if v["s"][i] <= c["apice"] and v["freio"][i] > 10), None)
            if freou is None or len(faixa) < 5:
                continue
            lento = min(faixa, key=lambda i: v["vel"][i])
            if lento <= freou or v["vel"][freou] - v["vel"][lento] < 8:
                continue         # só um toque: não vale um aviso
            forca, reto, arrasta = _tipo_de_freada(v, freou, lento)
            passagens.append({
                "tempo": _em(v["s"], v["t"], c["fim"]) - _em(v["s"], v["t"], c["inicio"]), "s": v["s"][freou],
                "vel": round(v["vel"][freou]), "vmin": round(v["vel"][lento]), "marcha": v["marcha"][lento],
                "g": round(max(abs(v["gl"][i]) for i in faixa), 2) if "gl" in v else None,
                "forca": forca, "reto": reto, "arrasta": arrasta, "de": volta["de"], "minha": volta["minha"]})
        if not passagens:
            continue
        m = min(passagens, key=lambda p: p["tempo"])
        minhas = [p for p in passagens if p["minha"]]
        dele = next((p for p in passagens if not p["minha"]), None)
        media = sum(p["s"] for p in minhas) / len(minhas) if minhas else None
        saida.append({"curva": k + 1, "s": round(m["s"], 1), "antes": max(0, 5 * round((c["apice"] - m["s"]) / 5)),
                      "forca": m["forca"], "reto": m["reto"], "arrasta": m["arrasta"],
                      "rival": dele and {"de": dele["de"], "antes": max(0, 5 * round((c["apice"] - dele["s"]) / 5)),
                                         "vel": dele["vel"], "forca": dele["forca"], "reto": dele["reto"],
                                         "arrasta": dele["arrasta"]},
                      "vel": m["vel"], "vmin": m["vmin"], "marcha": m["marcha"], "g": m["g"], "de": m["de"],
                      "voce": None if media is None else round(media - m["s"]),
                      "ganho": round(sum(p["tempo"] for p in minhas) / len(minhas) - m["tempo"], 2) if minhas else None})
    return saida


def ocorrencias(v, curvas):
    """O que as medidas do carro mostraram em cada curva, em segundos: [{"curva", "travou_d", "patinou", ...}]."""
    if "aux" not in v and "desl_d" not in v:
        return []
    n = len(v["s"])
    nada = [0] * n
    dd, dt, fora, aux = (v.get(c, nada) for c in ("desl_d", "desl_t", "fora", "aux"))
    if sum(f >= 3 for f in fora) > n * 0.3:
        fora = nada              # pista de terra ou neve: é assim mesmo
    saida = []
    for k, c in enumerate(curvas, 1):
        faixa = [i for i in _faixa(v, c["inicio"], c["fim"]) if 0 < i < n]

        def soma(vale):
            return round(sum(v["t"][i] - v["t"][i - 1] for i in faixa if vale(i)), 2)
        o = {"travou_d": soma(lambda i: v["freio"][i] >= 20 and v["vel"][i] > 30 and dd[i] <= -10),
             "travou_t": soma(lambda i: v["freio"][i] >= 20 and v["vel"][i] > 30 and dt[i] <= -10),
             "patinou": soma(lambda i: v["acel"][i] >= 40 and v["vel"][i] > 30 and max(dd[i], dt[i]) >= 10),
             "fora": soma(lambda i: fora[i] >= 3),
             "luz": soma(lambda i: aux[i] & LUZ), "tcs": soma(lambda i: aux[i] & TCS)}
        minimo = {"luz": 0.5, "tcs": 0.8}
        o = {nome: t for nome, t in o.items() if t >= minimo.get(nome, 0.09)}
        if o:
            saida.append({"curva": k, **o})
    return saida


def esforco(v, curvas):
    """Os maiores números da volta: forças em G, com a curva em que aconteceram, turbo e pneus."""
    if "gl" not in v:
        return None
    lado = max(range(len(v["gl"])), key=lambda i: abs(v["gl"][i]))
    return {"lateral": abs(v["gl"][lado]), "freada": max(0, -min(v["gx"])), "aceleracao": max(0, max(v["gx"])),
            "curva": next((k for k, c in enumerate(curvas, 1) if c["inicio"] <= v["s"][lado] <= c["fim"]), None),
            "pneus_d": round(sum(v["pneu_d"]) / len(v["pneu_d"])) if "pneu_d" in v else None,
            "pneus_t": round(sum(v["pneu_t"]) / len(v["pneu_t"])) if "pneu_t" in v else None,
            "turbo": max(v["turbo"]) if "turbo" in v else None}


def _menos(x, y):
    return None if x is None or y is None else round(x - y)


def _pico(g, i, f):
    """Maior força lateral no trecho, em G, ou None."""
    return max(map(abs, g["gl"][i:f + 1])) if "gl" in g else None


def _entre_linhas(ga, gb, mapa):
    """Metros entre as duas linhas em cada ponto. Positivo: `a` está mais à direita, no sentido da volta."""
    saida = []
    for i in range(len(mapa)):
        p, q = mapa[max(0, i - 1)], mapa[min(len(mapa) - 1, i + 1)]
        dx, dz = q[0] - p[0], q[1] - p[1]
        n = math.hypot(dx, dz) or 1
        saida.append(round(((ga["z"][i] - gb["z"][i]) * dx - (ga["x"][i] - gb["x"][i]) * dz) / n, 2))
    return saida


def _setores(ta, tb, comprimento, grade):
    """Três partes iguais da pista: os jogos não informam onde ficam os setores oficiais."""
    saida, marcas = [], [0, comprimento / 3, comprimento * 2 / 3, comprimento]
    for i, f in zip(marcas, marcas[1:]):
        saida.append({"inicio": round(i, 1), "fim": round(f, 1),
                      "a": round(_em(grade, ta, f) - _em(grade, ta, i) + (ta[0] if i == 0 else 0), 3),
                      "b": round(_em(grade, tb, f) - _em(grade, tb, i) + (tb[0] if i == 0 else 0), 3)})
    return saida


def comparar(a, b, pista):
    """Compara a volta `a` com a referência `b`. Diferença positiva: `a` está perdendo tempo."""
    comprimento, grade = _grade(pista)
    ga, gb = _na_grade(a, grade, comprimento), _na_grade(b, grade, comprimento)
    dif = [x - y for x, y in zip(ga["t"], gb["t"])]

    trechos = []
    for k, (i, ap, f) in enumerate(_trechos(gb["vel"])):
        fa, fb = (_freada(grade, g["freio"], i, ap) for g in (ga, gb))
        trechos.append({
            "inicio": round(grade[i], 1), "apice": round(grade[ap], 1), "fim": round(grade[f], 1),
            "dif": round(dif[f] - (dif[i] if k else 0), 3),
            "g_a": _pico(ga, i, f), "g_b": _pico(gb, i, f),
            "vmin_a": min(ga["vel"][i:f + 1]), "vmin_b": min(gb["vel"][i:f + 1]),
            "freada": None if fa is None or fb is None else round(fa - fb),
            "solta": _menos(*(_solta(grade, g["freio"], i, ap, f) for g in (ga, gb))),
            "retoma": _menos(*(_retoma(grade, g["acel"], ap, f) for g in (ga, gb))),
        })
    mapa = [[round(_em_lista(pista, g / PASSO, 0), 1), round(_em_lista(pista, g / PASSO, 1), 1)] for g in grade]
    linhas, setores = _entre_linhas(ga, gb, mapa), _setores(ga["t"], gb["t"], comprimento, grade)
    for g in (ga, gb):
        g["t"] = [round(t, 3) for t in g["t"]]
    return {"s": [round(g, 1) for g in grade], "a": ga, "b": gb, "dif": [round(d, 3) for d in dif],
            "curvas": trechos, "comprimento": comprimento,
            "mapa": mapa, "linha": linhas, "setores": setores}


def _em_lista(pista, posicao, eixo):
    i = min(int(posicao), len(pista) - 2)
    return pista[i][eixo] + (pista[i + 1][eixo] - pista[i][eixo]) * (posicao - i)
