"""Perguntas prontas para fazer ao engenheiro durante a corrida. As respostas são calculadas aqui, sem IA."""
from engenheiro import PNEU_MAX, ordinal, tempo_falado, voltas_txt
from guia import dica, motivo, num

PERGUNTAS = (("melhorar", "O que faço para melhorar a volta?"), ("perdendo", "Onde estou perdendo tempo?"),
             ("frear", "Onde é a próxima freada?"), ("pneus", "Como estão os pneus?"),
             ("combustivel", "O combustível dá até o fim?"), ("tempo", "Como foi minha última volta?"),
             ("posicao", "Qual é a minha posição?"), ("faltam", "Quantas voltas faltam?"), ("repetir", "Repita, por favor."))
RODAS = ("dianteiro esquerdo", "dianteiro direito", "traseiro esquerdo", "traseiro direito")
PNEU_FRIO = 60


def _piores(curvas, quantas):
    return sorted(((n, c) for n, c in enumerate(curvas, 1) if c["dif"] >= 0.05), key=lambda x: -x[1]["dif"])[:quantas]


def _melhorar(e, p):
    if not e.ultima:
        return "Ainda não tenho uma volta completa para analisar. Feche uma volta e pergunte de novo."
    if e.ultima["melhor_ms"] is None:
        return "Essa foi a sua primeira volta aqui. Complete mais uma para eu comparar."
    partes = [f"Na curva {n}, {t}." for n, c in _piores(e.ultima["curvas"], 5) if (t := dica(c))][:2]
    if partes:
        return " ".join(partes)
    if e.ultima["tempo_ms"] <= e.ultima["melhor_ms"]:
        return "Sua última volta foi a melhor. Repita o ritmo e arrisque frear um pouquinho depois, uma curva de cada vez."
    return "Você está perto do seu melhor. Capriche na saída das curvas que levam às retas."


def _perdendo(e, p):
    if not e.ultima or e.ultima["melhor_ms"] is None:
        return "Preciso de pelo menos duas voltas para comparar."
    piores = _piores(e.ultima["curvas"], 3)
    if not piores:
        return "Em nenhuma curva em especial. A última volta foi bem parecida com a melhor, ou até mais rápida."
    n, c = piores[0]
    return "Na última volta, você perdeu " + ", ".join(f"{num(c['dif'], 2)} na curva {n}" for n, c in piores) + "." + (
        motivo(c["freada"], c["vmin_a"], c["vmin_b"]))


def _frear(e, p):
    g = e.guia
    if not g or g.carro != p.carro or not g.alvos:
        return "Ainda não sei onde você freia aqui. Complete uma volta com este carro."
    if g.s is None or g.perdido:
        return "Não sei em que ponto da pista você está. Pergunte de novo depois da linha de chegada."
    k = next((k for k in sorted(g.alvos) if g.alvos[k]["s"] > g.s), min(g.alvos))
    return f"Curva {k + 1}: {g._instrucao(g.alvos[k], None)}."


def _pneus(e, p):
    if not any(p.pneus):
        return "O jogo não informou a temperatura dos pneus."
    k = max(range(4), key=lambda i: p.pneus[i])
    frente, tras = sum(p.pneus[:2]) / 2, sum(p.pneus[2:]) / 2
    texto = f"Dianteiros a {round(frente)} graus, traseiros a {round(tras)}."
    if p.pneus[k] > PNEU_MAX:
        texto += f" O {RODAS[k]} está quente demais. Alivie nas curvas."
    elif max(p.pneus) < PNEU_FRIO:
        texto += " Ainda estão frios, vá com calma nas freadas."
    elif abs(frente - tras) > 12:
        texto += " Os da frente trabalham mais: entre mais devagar e vire menos o volante." if frente > tras else \
            " Os de trás trabalham mais: acelere com mais calma na saída."
    else:
        texto += " Estão equilibrados."
    return texto + (" O desgaste o jogo não me conta." if p.nome_carro is None else "")


def _combustivel(e, p):
    da, faltam = e.autonomia(p), e.restantes(p)
    if da is None:
        return "Ainda não medi o consumo. Pergunte depois de uma volta completa."
    texto = f"O combustível dá para {num(da)} voltas."
    if faltam is None:
        return texto
    return texto + (f" Faltam {voltas_txt(faltam)}: dá até o fim." if da >= faltam else
                    f" Faltam {voltas_txt(faltam)}: não chega. Economize" + (" ou pare no box." if e.reabastece else "."))


def _tempo(e, p):
    if not e.ultima:
        return "Ainda não tenho uma volta completa."
    t, m = e.ultima["tempo_ms"], e.ultima["melhor_ms"]
    texto = f"Sua última volta foi {tempo_falado(t)}."
    if m is None:
        return texto
    return texto + (f" {num((t - m) / 1000, 3)} acima da sua melhor." if t > m else " Foi a sua melhor!" if t < m else " Igual à melhor.")


def _posicao(e, p):
    if e.posicao is None:
        return "O Gran Turismo 7 não me conta a posição. Ligue a leitura da tela em Ajustes para eu saber."
    frente, atras = e.tela.get("frente_s"), e.tela.get("atras_s")
    return f"Você está em {ordinal(e.posicao)}." + (f" O carro da frente está a {num(frente)}." if frente is not None else "") + (
        f" O de trás, a {num(atras)}." if atras is not None else "")


def _faltam(e, p):
    n = e.restantes(p)
    if n is None:
        return "Esta sessão não tem número de voltas. Se for por tempo, escreva a duração em Ajustes."
    return "A corrida acabou." if n == 0 else "Esta é a última volta!" if n == 1 else f"Faltam {n} voltas, contando esta."


RESPOSTAS = {"melhorar": _melhorar, "perdendo": _perdendo, "frear": _frear, "pneus": _pneus, "combustivel": _combustivel,
             "tempo": _tempo, "posicao": _posicao, "faltam": _faltam}
SEM_CARRO = ("melhorar", "perdendo", "tempo", "posicao")      # dá para responder até no box


def responder(qual, engenheiro, pacote):
    """O que o engenheiro diz. `pacote`: a telemetria de agora, ou None."""
    if qual not in RESPOSTAS:
        raise ValueError("pergunta desconhecida")
    if pacote is None and qual not in SEM_CARRO:
        return "Não estou recebendo os dados do carro agora."
    return RESPOSTAS[qual](engenheiro, pacote)
