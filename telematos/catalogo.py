"""Nomes dos carros e pistas do GT7 e as peças da oficina.

catalogo.json vem do gt7info, de Daniel Lee (github.com/ddm999/gt7info, licença MIT-0), até a versão 1.73.
SUGO e Autumn Ring, que faltavam lá, foram incluídas à mão a partir das notas das versões 1.72 e 1.73.
"""
import json
import os

with open(os.path.join(os.path.dirname(os.path.realpath(__file__)), "catalogo.json"), encoding="utf-8") as _f:
    _dados = json.load(_f)
CARROS = {int(k): v for k, v in _dados["carros"].items()}
PISTAS = _dados["pistas"]
_PELO_NOME = {v.casefold(): k for k, v in CARROS.items()}

PNEUS = ["Conforto: duro", "Conforto: médio", "Conforto: macio", "Esportivo: duro", "Esportivo: médio",
         "Esportivo: macio", "Corrida: duro", "Corrida: médio", "Corrida: macio", "Intermediário", "Chuva forte",
         "Terra", "Neve"]
# (grupo, [(código, nome, opções ou unidade)]). Com lista, a pessoa escolhe; com texto, escreve o valor.
PECAS = [
    ("Pneus", [("pneu_d", "Dianteiros", PNEUS), ("pneu_t", "Traseiros", PNEUS)]),
    ("Motor e potência", [
        ("turbo", "Turbo ou compressor", ["Turbo: baixa rotação", "Turbo: média rotação", "Turbo: alta rotação",
                                          "Turbo: rotação ultra-alta", "Compressor: baixa rotação",
                                          "Compressor: alta rotação"]),
        ("intercooler", "Intercooler", ["Esportivo", "Corrida"]),
        ("filtro", "Filtro de ar", ["Esportivo", "Corrida"]),
        ("escape", "Silenciador", ["Esportivo", "Semicorrida", "Corrida"]),
        ("coletor", "Coletor de escape", ["Corrida"]),
        ("catalisador", "Catalisador", ["Esportivo", "Corrida"]),
        ("ecu", "Central eletrônica (ECU)", ["Esportiva", "Totalmente ajustável"]),
        ("ecu_pct", "Potência na ECU", "%"), ("restritor", "Restritor de potência", "%"),
        ("motor", "Preparação do motor", "ex.: aumento de cilindrada, comando"),
        ("nitro", "Nitro", ["Instalado"]), ("potencia", "Potência total", "cv"), ("pp", "Pontos (PP)", "PP")]),
    ("Peso", [("leve", "Redução de peso", ["Estágio 1", "Estágio 2", "Estágio 3", "Estágio 4", "Estágio 5"]),
              ("rigidez", "Rigidez da carroceria", ["Reforçada"]),
              ("lastro", "Lastro", "kg"), ("lastro_pos", "Posição do lastro", "−50 a 50"), ("peso", "Peso total", "kg")]),
    ("Câmbio e embreagem", [
        ("cambio", "Câmbio", ["Esportivo", "Corrida", "Totalmente ajustável"]),
        ("vmax", "Velocidade máxima ajustada", "km/h"), ("marchas", "Relações das marchas", "1ª a última"),
        ("embreagem", "Embreagem e volante", ["Esportiva", "Semicorrida", "Corrida"]),
        ("cardan", "Eixo cardã", ["Carbono"])]),
    ("Diferencial", [
        ("lsd", "Diferencial (LSD)", ["1 via", "1,5 via", "2 vias", "Totalmente ajustável"]),
        ("lsd_ini", "Torque inicial", "diant. / tras."), ("lsd_acel", "Sensibilidade na aceleração", "diant. / tras."),
        ("lsd_freio", "Sensibilidade na frenagem", "diant. / tras."),
        ("torque", "Distribuição de torque", "diant. : tras.")]),
    ("Suspensão", [
        ("susp", "Suspensão", ["Rua", "Esportiva", "Esportiva com altura ajustável", "Totalmente ajustável"]),
        ("altura", "Altura", "mm, diant. / tras."), ("barra", "Barra estabilizadora", "diant. / tras."),
        ("compressao", "Amortecedor: compressão", "%, diant. / tras."),
        ("extensao", "Amortecedor: extensão", "%, diant. / tras."),
        ("frequencia", "Frequência natural", "Hz, diant. / tras."),
        ("cambagem", "Cambagem", "°, diant. / tras."), ("convergencia", "Convergência", "°, diant. / tras.")]),
    ("Freios", [("pastilha", "Pastilhas", ["Esportivas", "Corrida"]),
                ("disco", "Sistema de freio", ["Esportivo", "Corrida", "Carbono-cerâmica"]),
                ("balanco", "Balanço de freio", "−5 a 5")]),
    ("Aerodinâmica", [("aero_d", "Pressão dianteira", "número do jogo"), ("aero_t", "Pressão traseira", "número do jogo")]),
    ("Outras", [("outras", "Outras peças e ajustes", "escreva o que faltar")]),
]
CODIGOS = {codigo: nome if grupo not in ("Pneus",) else f"Pneus {nome.lower()}"
           for grupo, pecas in PECAS for codigo, nome, _ in pecas}


def carro(ident):
    return CARROS.get(ident)


def numero_do_carro(nome):
    """O número que o jogo usa para o carro com este nome, ou None."""
    return _PELO_NOME.get(nome.casefold())


def conferir(dados):
    """Só as peças conhecidas e preenchidas, com textos curtos."""
    if not isinstance(dados, dict):
        raise ValueError("modificações inválidas")
    saida = {c: str(dados[c]).strip()[:200 if c == "outras" else 60] for c in CODIGOS if dados.get(c)}
    return {c: v for c, v in saida.items() if v}


def por_extenso(dados):
    return {CODIGOS[c]: v for c, v in dados.items() if c in CODIGOS}
